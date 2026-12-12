"""Enforce the GitHub Actions hardening rules on every workflow we ship.

Runs on the template repo's own workflows and on a baked project's workflows
for every Heroku/AWS combination. See test_action_pins.py for the raw-text
checks that also cover commented-out blocks.
"""
import re

import pytest
from conftest import DEFAULT_CONTEXT
from workflow_rules import ACTION_PIN, ROOT_WORKFLOWS, load_workflow, steps, uses_refs, workflow_files

BAKE_VARIANTS = {
    f"heroku={bool(heroku)},aws={aws}": {**DEFAULT_CONTEXT, "heroku_app_name": heroku, "is_aws_app": aws}
    for heroku in ("", "my-heroku-app")
    for aws in (False, True)
}
DOCKER_PIN = re.compile(r"^docker://\S+@sha256:[0-9a-f]{64}$")
UNTRUSTED_EXPRESSION = re.compile(r"\$\{\{[^}]*github\.(event|head_ref)")
CONCURRENCY_GROUP = "${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}"
CANCEL_PR_RUNS_ONLY = "${{ github.event_name == 'pull_request' }}"
PUSH_BRANCHES = {"master", "main", "prod"}
FORBIDDEN_TRIGGERS = {"pull_request_target", "workflow_run"}
ALLOWED_PERMISSIONS = {"contents": "read", "id-token": "write"}


def _bake_workflows(cookies, context):
    result = cookies.bake(extra_context=context)
    assert result.exit_code == 0, result.exception
    return workflow_files(result.project_path / ".github" / "workflows")


@pytest.fixture(params=["template", *BAKE_VARIANTS])
def workflows(request, cookies_session):
    if request.param == "template":
        paths = workflow_files(ROOT_WORKFLOWS)
    else:
        paths = _bake_workflows(cookies_session, BAKE_VARIANTS[request.param])
    assert paths, f"no {request.param} workflows found"
    return [(path.name, load_workflow(path)) for path in paths]


@pytest.mark.parametrize("variant", BAKE_VARIANTS)
def test_deploy_jobs_match_the_chosen_platforms(cookies_session, variant):
    context = BAKE_VARIANTS[variant]
    (ci,) = _bake_workflows(cookies_session, context)
    jobs = set(load_workflow(ci)["jobs"])
    expected = {"test-job"}
    if context["heroku_app_name"]:
        expected.add("deploy")
    if context["is_aws_app"]:
        expected.add("deploy-aws")
    assert jobs == expected


def test_aws_deploy_uses_oidc_and_waits_for_configuration(cookies_session):
    (ci,) = _bake_workflows(cookies_session, {**DEFAULT_CONTEXT, "is_aws_app": True})
    job = load_workflow(ci)["jobs"]["deploy-aws"]
    assert job["needs"] == ["test-job"]
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    # Skipped, not failed, until the repository variables are set.
    assert job["if"] == (
        "github.ref == 'refs/heads/prod' && vars.AWS_DEPLOY_ROLE_ARN != ''"
        " && vars.AWS_REGION != '' && vars.AWS_PIPELINE_NAME != ''"
    )
    credentials = job["steps"][0]["with"]
    assert credentials["role-to-assume"] == "${{ vars.AWS_DEPLOY_ROLE_ARN }}"
    assert "aws-access-key-id" not in credentials


def test_every_action_is_pinned_to_a_commit_sha(workflows):
    for name, wf in workflows:
        for ref in uses_refs(wf):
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
            permissions = job.get("permissions") or {}
            assert isinstance(permissions, dict), f"{name}/{job_name}: use explicit scopes, not {permissions}"
            for scope, level in permissions.items():
                assert ALLOWED_PERMISSIONS.get(scope) == level, f"{name}/{job_name}: {scope}: {level}"


def test_checkout_does_not_persist_credentials(workflows):
    for name, wf in workflows:
        for step in steps(wf):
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
        for step in steps(wf):
            for script in (step.get("run", ""), step.get("with", {}).get("script", "")):
                assert not UNTRUSTED_EXPRESSION.search(script), f"{name}: {step.get('name')}"


def test_one_run_per_pull_request_push(workflows):
    """push + pull_request would run twice per PR push unless push is branch-filtered."""
    for name, wf in workflows:
        assert isinstance(wf.get("concurrency"), dict), f"{name}: concurrency must be a mapping"
        assert wf["concurrency"].get("group") == CONCURRENCY_GROUP, name
        assert wf["concurrency"].get("cancel-in-progress") == CANCEL_PR_RUNS_ONLY, name
        if "push" in wf["triggers"]:
            branches = set((wf["triggers"]["push"] or {}).get("branches", []))
            assert branches and branches <= PUSH_BRANCHES, f"{name}: push branches {branches}"
