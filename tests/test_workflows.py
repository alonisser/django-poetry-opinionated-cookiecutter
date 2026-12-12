"""Enforce the GitHub Actions hardening rules on every workflow we ship.

Parsed-YAML rules run on the template repo's own workflows and on a baked
project's workflows (Heroku and AWS blocks switched on). Raw-text rules also
cover commented-out blocks, which YAML parsing drops.
"""
import re
from collections import defaultdict
from pathlib import Path

import pytest
import yaml
from conftest import DEFAULT_CONTEXT

REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_WORKFLOW_DIRS = (
    REPO_ROOT / ".github" / "workflows",
    REPO_ROOT / "{{cookiecutter.project_name}}" / ".github" / "workflows",
)
FULL_CONTEXT = {**DEFAULT_CONTEXT, "heroku_app_name": "my-heroku-app", "is_aws_app": True}

ACTION_PIN = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
DOCKER_PIN = re.compile(r"^docker://\S+@sha256:[0-9a-f]{64}$")
USES_LINE = re.compile(r"^[\s#-]*uses:\s*(?P<ref>\S+)(?P<rest>.*)$", re.MULTILINE)
VERSION_COMMENT = re.compile(r"^\s*#\s*v\d+\.\d+\.\d+\s*$")
UNTRUSTED_EXPRESSION = re.compile(r"\$\{\{[^}]*github\.(event|head_ref)")
CONCURRENCY_GROUP = "${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}"
CANCEL_PR_RUNS_ONLY = "${{ github.event_name == 'pull_request' }}"
PUSH_BRANCHES = {"master", "main", "prod"}
FORBIDDEN_TRIGGERS = {"pull_request_target", "workflow_run"}
ALLOWED_PERMISSIONS = {"contents": "read", "id-token": "write"}


def _workflow_files(directory):
    return sorted(p for pattern in ("*.yml", "*.yaml") for p in directory.glob(pattern))


def _normalise_triggers(triggers):
    if isinstance(triggers, str):
        return {triggers: None}
    if isinstance(triggers, list):
        return dict.fromkeys(triggers)
    return triggers or {}


def _load(path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    # YAML 1.1 parses the bare key `on` as the boolean True.
    workflow["triggers"] = _normalise_triggers(workflow.pop("on", workflow.pop(True, None)))
    return workflow


def _uses_refs(workflow):
    for job in workflow["jobs"].values():
        if "uses" in job:  # reusable workflow
            yield job["uses"]
        yield from (step["uses"] for step in job.get("steps", []) if "uses" in step)


def _steps(workflow):
    for job in workflow["jobs"].values():
        yield from job.get("steps", [])


@pytest.fixture(scope="module")
def baked_workflows(cookies_session):
    result = cookies_session.bake(extra_context=FULL_CONTEXT)
    return _workflow_files(result.project_path / ".github" / "workflows")


@pytest.fixture(params=["template", "baked"])
def workflows(request, baked_workflows):
    paths = _workflow_files(SOURCE_WORKFLOW_DIRS[0]) if request.param == "template" else baked_workflows
    assert paths, f"no {request.param} workflows found"
    return [(path.name, _load(path)) for path in paths]


def test_every_action_is_pinned_to_a_commit_sha(workflows):
    for name, wf in workflows:
        for ref in _uses_refs(wf):
            if ref.startswith("./"):
                continue
            pattern = DOCKER_PIN if ref.startswith("docker://") else ACTION_PIN
            assert pattern.match(ref), f"{name}: unpinned {ref}"


def test_least_privilege_permissions(workflows):
    for name, wf in workflows:
        assert wf.get("permissions") in ({"contents": "read"}, {}), (
            f"{name}: workflow permissions must be `contents: read` or `{{}}`"
        )
        for job_name, job in wf["jobs"].items():
            for scope, level in (job.get("permissions") or {}).items():
                assert ALLOWED_PERMISSIONS.get(scope) == level, f"{name}/{job_name}: {scope}: {level}"


def test_checkout_does_not_persist_credentials(workflows):
    for name, wf in workflows:
        for step in _steps(wf):
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step.get("with", {}).get("persist-credentials") is False, name


def test_every_job_has_a_timeout(workflows):
    for name, wf in workflows:
        for job_name, job in wf["jobs"].items():
            if "uses" not in job:  # reusable workflows set their own timeouts
                assert "timeout-minutes" in job, f"{name}: job {job_name} has no timeout"


def test_no_privileged_fork_triggers(workflows):
    for name, wf in workflows:
        assert not FORBIDDEN_TRIGGERS & wf["triggers"].keys(), name


def test_no_untrusted_input_interpolated_into_scripts(workflows):
    for name, wf in workflows:
        for step in _steps(wf):
            for script in (step.get("run", ""), step.get("with", {}).get("script", "")):
                assert not UNTRUSTED_EXPRESSION.search(script), f"{name}: {step.get('name')}"


def test_one_run_per_pull_request_push(workflows):
    """push + pull_request would run twice per PR push unless push is branch-filtered."""
    for name, wf in workflows:
        assert wf.get("concurrency", {}).get("group") == CONCURRENCY_GROUP, name
        assert wf["concurrency"].get("cancel-in-progress") == CANCEL_PR_RUNS_ONLY, name
        if "push" in wf["triggers"]:
            branches = set((wf["triggers"]["push"] or {}).get("branches", []))
            assert branches and branches <= PUSH_BRANCHES, f"{name}: push branches {branches}"


def _source_uses_lines():
    for directory in SOURCE_WORKFLOW_DIRS:
        for path in _workflow_files(directory):
            for match in USES_LINE.finditer(path.read_text(encoding="utf-8")):
                yield path.relative_to(REPO_ROOT), match["ref"], match["rest"]


def test_every_pin_has_a_version_comment_including_commented_blocks():
    for path, ref, rest in _source_uses_lines():
        if "@" in ref and not ref.startswith(("./", "docker://")):
            assert ACTION_PIN.match(ref), f"{path}: unpinned {ref}"
            assert VERSION_COMMENT.match(rest), f"{path}: {ref} lacks a `# vX.Y.Z` comment"


def test_each_action_is_pinned_to_one_sha_across_all_workflows():
    """Dependabot only bumps the root workflows, so the template copies must not drift."""
    shas = defaultdict(set)
    for _, ref, rest in _source_uses_lines():
        if ACTION_PIN.match(ref):
            action, sha = ref.split("@")
            shas[action].add((sha, rest.strip()))
    drifted = {action: pins for action, pins in shas.items() if len(pins) > 1}
    assert not drifted, f"actions pinned differently across workflows: {drifted}"
