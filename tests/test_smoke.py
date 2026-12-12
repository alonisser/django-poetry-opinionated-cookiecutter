"""End-to-end smoke tests: bake a project, install its deps with uv, and run it.

These are slow (they install the generated project's dependencies) and need
network access, so they are marked ``smoke``. Run the fast tests alone with
``uv run pytest -m 'not smoke'``.
"""
import re

import pytest
import yaml
from docker_support import require_docker, running_postgres

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("command", [("ruff", "check", "."), ("ruff", "format", "--check", ".")])
def test_generated_code_passes_lint_and_format(installed_project, command):
    result = installed_project.run(*command)
    assert result.returncode == 0, result.stdout + result.stderr


def test_generated_project_has_no_missing_migrations(installed_project):
    result = installed_project.run("python", "manage.py", "makemigrations", "--check", "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr


def test_generated_project_runs_the_matrix_django(installed_project):
    result = installed_project.run("python", "-c", "import django; print(django.get_version())")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip().startswith(f"{installed_project.django_version}."), result.stdout


@pytest.mark.docker
def test_generated_project_ships_passing_tests(installed_project):
    require_docker()
    compose = yaml.safe_load((installed_project.path / "docker-compose.yml").read_text(encoding="utf-8"))
    # The suite's database tests run against the same Postgres image as docker-compose and CI.
    with running_postgres(compose["services"]["db"]["image"]) as database_url:
        # The shell selects Development; the project's pytest config must still pick Testing.
        result = installed_project.run("pytest", environment="Development", extra_env={"DATABASE_URL": database_url})
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    # The generated test_locator checks that the run resolved the Testing configuration.
    assert re.search(rf"settings: {installed_project.slug}\.settings \(from option\)", output), output
    assert re.search(r"\b[1-9]\d* passed", output), output
