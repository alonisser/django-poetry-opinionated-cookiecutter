"""The generated project is uv-managed end to end: lockfile, Docker, CI."""
import os
import shutil

import pytest
from conftest import DEFAULT_CONTEXT
from workflow_rules import load_workflow

BUILD_FILES = ("pyproject.toml", "ecs/Dockerfile", "ecs/buildspec.yml", "docker-compose.yml", ".github/workflows/ci.yml")
DOC_FILES = ("README.md", "AGENTS.md", "KNOWLEDGEBASE.md")


@pytest.fixture(scope="module")
def baked(cookies_session):
    result = cookies_session.bake(extra_context=DEFAULT_CONTEXT)
    assert result.exit_code == 0, result.exception
    return result.project_path


def test_bake_writes_a_lockfile(baked):
    assert (baked / "uv.lock").is_file()


def test_build_files_and_docs_no_longer_use_poetry(baked):
    for name in BUILD_FILES + DOC_FILES:
        assert "poetry" not in (baked / name).read_text(encoding="utf-8").lower(), name


def test_bake_fails_without_uv(cookies, monkeypatch):
    uv_dir = os.path.dirname(shutil.which("uv"))
    path = [entry for entry in os.environ["PATH"].split(os.pathsep) if entry != uv_dir]
    monkeypatch.setenv("PATH", os.pathsep.join(path))
    result = cookies.bake(extra_context=DEFAULT_CONTEXT)
    assert result.exit_code != 0


def test_generated_ci_runs_through_uv_with_every_gate(baked):
    workflow = load_workflow(baked / ".github" / "workflows" / "ci.yml")
    job = workflow["jobs"]["test-job"]
    commands = "\n".join(step.get("run", "") for step in job["steps"])
    assert "container" not in job
    assert job["services"]["postgres"]["image"] == "postgres:18"
    assert any(step.get("uses", "").startswith("astral-sh/setup-uv@") for step in job["steps"])
    for gate in ("uv sync --locked", "ruff check", "ruff format --check", "manage.py check",
                 "manage.py migrate", "uv run pytest", "makemigrations --check"):
        assert gate in commands, gate


def test_compose_uses_postgres_18(baked):
    assert "image: postgres:18" in (baked / "docker-compose.yml").read_text(encoding="utf-8")
