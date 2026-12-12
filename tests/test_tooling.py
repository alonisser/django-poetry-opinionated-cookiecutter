"""The template's own test tooling is uv-managed and installs from a lockfile."""
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_CI = REPO_ROOT / ".github" / "workflows" / "test-template.yml"


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
def test_root_lockfile_matches_pyproject():
    check = subprocess.run(
        ["uv", "lock", "--check"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert check.returncode == 0, check.stdout + check.stderr


def test_legacy_pip_tooling_is_gone():
    assert not (REPO_ROOT / "requirements-dev.txt").exists()
    assert not (REPO_ROOT / "pytest.ini").exists()


def test_template_ci_installs_from_the_lockfile_and_runs_through_uv():
    workflow = yaml.safe_load(TEMPLATE_CI.read_text(encoding="utf-8"))
    commands = [
        step.get("run", "")
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
    ]
    assert any("uv sync --locked" in command for command in commands)
    assert any("uv run pytest" in command for command in commands)
