"""The template's own test tooling is uv-managed and installs from a lockfile."""
import subprocess
import tomllib
from pathlib import Path

import yaml
from conftest import TEMPLATE_DEFAULTS

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_CI = REPO_ROOT / ".github" / "workflows" / "test-template.yml"


def _template_ci_steps():
    workflow = yaml.safe_load(TEMPLATE_CI.read_text(encoding="utf-8"))
    return [step for job in workflow["jobs"].values() for step in job.get("steps", [])]


def test_root_lockfile_matches_pyproject():
    check = subprocess.run(
        ["uv", "lock", "--check", "--offline"], cwd=REPO_ROOT, capture_output=True, text=True
    )
    assert check.returncode == 0, check.stdout + check.stderr


def test_python_version_satisfies_requires_python():
    pinned = tuple(int(part) for part in (REPO_ROOT / ".python-version").read_text().strip().split(".")[:2])
    requires = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]["requires-python"]
    minimum = tuple(int(part) for part in requires.removeprefix(">=").split(",")[0].split(".")[:2])
    assert pinned >= minimum, f".python-version {pinned} is below requires-python {requires}"


def test_template_tooling_runs_the_default_python():
    assert (REPO_ROOT / ".python-version").read_text().strip() == TEMPLATE_DEFAULTS["python_version"]
    assert "__min_python_version" not in TEMPLATE_DEFAULTS


def test_template_ci_matrix_covers_the_defaults():
    job = yaml.safe_load(TEMPLATE_CI.read_text(encoding="utf-8"))["jobs"]["test"]
    matrix = job["strategy"]["matrix"]
    assert TEMPLATE_DEFAULTS["python_version"] in matrix["python"]
    assert TEMPLATE_DEFAULTS["django_version"] in matrix["django"]
    setup_uv = next(step for step in job["steps"] if step.get("uses", "").startswith("astral-sh/setup-uv@"))
    # The tests bake for the Python running them, so the matrix Python must run the tests.
    assert setup_uv["with"]["python-version"] == "${{ matrix.python }}"
    run_tests = next(step for step in job["steps"] if "uv run pytest" in step.get("run", ""))
    assert run_tests["env"]["SMOKE_DJANGO_VERSION"] == "${{ matrix.django }}"


def test_template_ci_runs_only_through_uv():
    steps = _template_ci_steps()
    uses = [step.get("uses", "") for step in steps]
    commands = [step.get("run", "") for step in steps]
    assert any(ref.startswith("astral-sh/setup-uv@") for ref in uses)
    assert not any(ref.startswith("actions/setup-python@") for ref in uses)
    assert not any("pip install" in command for command in commands)
    assert any("uv sync --locked" in command for command in commands)
    assert any("uv run pytest" in command for command in commands)
