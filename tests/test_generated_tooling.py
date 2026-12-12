"""The generated project is uv-managed end to end: lockfile, hook, CI, dependency updates."""
import tomllib

import pytest
import yaml
from conftest import DEFAULT_CONTEXT, MATRIX_CONTEXT
from packaging.specifiers import SpecifierSet
from workflow_rules import load_workflow

UNSCANNED = {"uv.lock"}
RETIRED = ("poetry", "django-configurations", "django_configuration", "import configurations", "from configurations", "configurations.")


@pytest.fixture(scope="module")
def baked(cookies_session):
    result = cookies_session.bake(extra_context={**DEFAULT_CONTEXT, **MATRIX_CONTEXT})
    assert result.exit_code == 0, result.exception
    return result.project_path


def test_bake_writes_a_lockfile(baked):
    assert (baked / "uv.lock").is_file()


def test_no_generated_file_mentions_retired_tools(baked):
    for path in baked.rglob("*"):
        if path.is_file() and path.name not in UNSCANNED and ".venv" not in path.parts:
            text = path.read_text(encoding="utf-8").lower()
            for term in RETIRED:
                assert term not in text, f"{path.relative_to(baked)} mentions {term}"


def test_bake_fails_without_uv(cookies, monkeypatch, tmp_path, capfd):
    # The hook runs with the current interpreter, so an empty PATH hides only uv.
    monkeypatch.setenv("PATH", str(tmp_path))
    result = cookies.bake(extra_context=DEFAULT_CONTEXT)
    assert result.exit_code != 0
    assert "uv is required" in capfd.readouterr().err


def test_bake_fails_when_uv_lock_fails(cookies, monkeypatch, tmp_path, capfd):
    monkeypatch.setenv("UV_OFFLINE", "1")
    monkeypatch.setenv("UV_CACHE_DIR", str(tmp_path))
    result = cookies.bake(extra_context=DEFAULT_CONTEXT)
    assert result.exit_code != 0
    assert "`uv lock` failed" in capfd.readouterr().err


# setup-uv exports UV_PYTHON for a whole CI job; a project must still lock for its own Python.
@pytest.mark.parametrize("variable, value", [("UV_LOCKED", "1"), ("UV_FROZEN", "1"), ("UV_PYTHON", "3.14")])
def test_bake_ignores_inherited_uv_settings(cookies, monkeypatch, variable, value):
    monkeypatch.setenv(variable, value)
    result = cookies.bake(extra_context={**DEFAULT_CONTEXT, "python_version": "3.15"})
    assert result.exit_code == 0, result.exception


@pytest.mark.parametrize("option, value", [
    ("django_version", "5.2"), ("django_version", "6.1.4"), ("django_version", "latest"),
    ("python_version", "3"), ("python_version", "3.15.3"),
])
def test_bake_rejects_unsupported_versions(cookies, capfd, option, value):
    result = cookies.bake(extra_context={**DEFAULT_CONTEXT, option: value})
    assert result.exit_code != 0
    assert f"{option}" in capfd.readouterr().err


def test_generated_ci_runs_through_uv_with_every_gate(baked):
    job = load_workflow(baked / ".github" / "workflows" / "ci.yml")["jobs"]["test-job"]
    commands = "\n".join(step.get("run", "") for step in job["steps"])
    assert "container" not in job
    assert any(step.get("uses", "").startswith("astral-sh/setup-uv@") for step in job["steps"])
    for gate in ("uv sync --locked", "ruff check", "ruff format --check", "manage.py check",
                 "manage.py migrate", "uv run pytest", "makemigrations --check"):
        assert gate in commands, gate


def test_ci_tests_against_the_compose_postgres(baked):
    compose = yaml.safe_load((baked / "docker-compose.yml").read_text(encoding="utf-8"))
    job = load_workflow(baked / ".github" / "workflows" / "ci.yml")["jobs"]["test-job"]
    assert compose["services"]["db"]["image"].startswith("postgres:")
    assert job["services"]["postgres"]["image"] == compose["services"]["db"]["image"]


def test_tests_always_select_the_testing_configuration(baked):
    pytest_ini = tomllib.loads((baked / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["pytest"]
    # Both outrank DJANGO_SETTINGS_MODULE and DJANGO_ENV from the shell, CI or compose.
    assert pytest_ini["ini_options"]["addopts"] == "--ds=test_project.settings"
    assert pytest_ini["ini_options"]["env"] == ["DJANGO_ENV=Testing"]


def test_dependabot_tracks_every_pin(baked):
    config = yaml.safe_load((baked / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    tracked = {(update["package-ecosystem"], update["directory"]) for update in config["updates"]}
    assert {("uv", "/"), ("github-actions", "/"), ("docker", "/ecs")} <= tracked


def test_bake_locks_the_chosen_django(baked):
    lock = tomllib.loads((baked / "uv.lock").read_text(encoding="utf-8"))
    django = next(package for package in lock["package"] if package["name"] == "django")
    assert django["version"].startswith(f"{MATRIX_CONTEXT['django_version']}."), django["version"]


def test_project_requires_exactly_the_chosen_python_minor(baked):
    minor = MATRIX_CONTEXT["python_version"]
    requires = SpecifierSet(tomllib.loads((baked / "pyproject.toml").read_text(encoding="utf-8"))["project"]["requires-python"])
    major, minor_number = (int(part) for part in minor.split("."))
    assert f"{minor}.0" in requires and f"{minor}.99" in requires
    assert f"{major}.{minor_number - 1}.99" not in requires and f"{major}.{minor_number + 1}.0" not in requires
