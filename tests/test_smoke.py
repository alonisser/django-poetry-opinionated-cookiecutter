"""End-to-end smoke tests: bake a project, install its deps, and run it.

These are slow (they install the generated project's dependencies) and need
network access, so they are marked ``smoke``. Run the fast tests alone with
``pytest -m 'not smoke'``.
"""
import re

import pytest

pytestmark = pytest.mark.smoke


def test_generated_app_passes_django_check(installed_project):
    # `check` validates apps, settings, URLs, etc. without touching the database.
    check = installed_project.run("python", "manage.py", "check")
    assert check.returncode == 0, check.stdout + check.stderr


def test_generated_project_ships_passing_tests(installed_project):
    result = installed_project.run("python", "manage.py", "test", environment="Testing")
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert re.search(r"Ran [1-9]\d* tests?", output), output
