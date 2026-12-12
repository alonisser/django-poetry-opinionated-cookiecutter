"""Enforce the GitHub Actions hardening rules on every workflow we ship.

Covers the template repo's own workflows and the workflows rendered into a
baked project (with the optional Heroku and AWS blocks switched on).
"""
import re
from pathlib import Path

import pytest
import yaml
from conftest import DEFAULT_CONTEXT

REPO_ROOT = Path(__file__).resolve().parent.parent
PINNED_USES = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
FULL_CONTEXT = {**DEFAULT_CONTEXT, "heroku_app_name": "my-heroku-app", "is_aws_app": True}


def _load(path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    # YAML 1.1 parses the bare key `on` as the boolean True.
    workflow["triggers"] = workflow.pop("on", workflow.pop(True, None))
    return workflow


def _steps(workflow):
    for job in workflow["jobs"].values():
        yield from job.get("steps", [])


def _template_workflows():
    return sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml"))


@pytest.fixture(scope="module")
def baked_workflows(cookies_session):
    result = cookies_session.bake(extra_context=FULL_CONTEXT)
    return sorted((result.project_path / ".github" / "workflows").glob("*.yml"))


@pytest.fixture(params=["template", "baked"])
def workflow(request, baked_workflows):
    paths = _template_workflows() if request.param == "template" else baked_workflows
    return [(path.name, _load(path)) for path in paths]


def test_workflows_exist(workflow):
    assert workflow


def test_every_action_is_pinned_to_a_commit_sha(workflow):
    for name, wf in workflow:
        for step in _steps(wf):
            uses = step.get("uses")
            if uses and not uses.startswith(("./", "docker://")):
                assert PINNED_USES.match(uses), f"{name}: unpinned action {uses}"


def test_least_privilege_permissions(workflow):
    for name, wf in workflow:
        assert wf.get("permissions"), f"{name}: no workflow-level permissions"
        assert wf["permissions"] in ({"contents": "read"}, {}), (
            f"{name}: workflow permissions must be contents: read only"
        )


def test_checkout_does_not_persist_credentials(workflow):
    for name, wf in workflow:
        for step in _steps(wf):
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step.get("with", {}).get("persist-credentials") is False, name


def test_every_job_has_a_timeout(workflow):
    for name, wf in workflow:
        for job_name, job in wf["jobs"].items():
            assert "timeout-minutes" in job, f"{name}: job {job_name} has no timeout"


def test_no_pull_request_target(workflow):
    for name, wf in workflow:
        assert "pull_request_target" not in wf["triggers"], name


def test_no_event_data_interpolated_into_shell(workflow):
    for name, wf in workflow:
        for step in _steps(wf):
            assert "github.event" not in step.get("run", ""), f"{name}: {step}"


def test_one_run_per_pull_request_push(workflow):
    """push + pull_request would run twice per PR push unless push is branch-filtered."""
    for name, wf in workflow:
        triggers = wf["triggers"]
        assert "concurrency" in wf, f"{name}: no concurrency group"
        if "push" in triggers and "pull_request" in triggers:
            assert (triggers["push"] or {}).get("branches"), f"{name}: unfiltered push"
