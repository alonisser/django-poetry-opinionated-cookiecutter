"""End-to-end smoke tests: bake a project, install its deps with uv, and run it.

These are slow (they install the generated project's dependencies) and need
network access, so they are marked ``smoke``. Run the fast tests alone with
``uv run pytest -m 'not smoke'``.
"""
import re

import pytest

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("command", [("ruff", "check", "."), ("ruff", "format", "--check", ".")])
def test_generated_code_passes_lint_and_format(installed_project, command):
    result = installed_project.run(*command)
    assert result.returncode == 0, result.stdout + result.stderr


def test_generated_project_has_no_missing_migrations(installed_project):
    result = installed_project.run("python", "manage.py", "makemigrations", "--check", "--dry-run")
    assert result.returncode == 0, result.stdout + result.stderr


def test_generated_project_ships_passing_tests(installed_project):
    # The shell selects Development; the project's pytest config must still pick Testing.
    result = installed_project.run("pytest", environment="Development")
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    # The generated test_locator checks that the run resolved the Testing configuration.
    assert re.search(rf"settings: {installed_project.slug}\.settings \(from option\)", output), output
    assert re.search(r"\b[1-9]\d* passed", output), output
