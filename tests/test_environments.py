"""Characterization tests: every settings environment of the generated project boots.

They pin today's behaviour before the settings library is replaced, so the swap
must keep each environment loading, serving, and importing its entry points.
"""
import pytest
from baked_project import ENVIRONMENTS

pytestmark = pytest.mark.smoke

HEALTH_CHECK = (
    "from django.test.utils import setup_test_environment; setup_test_environment()\n"
    "from django.test import Client\n"
    "status = Client().get('/health_check').status_code\n"
    "assert status == 200, status"
)


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_environment_passes_system_checks(installed_project, environment):
    result = installed_project.run("python", "manage.py", "check", environment=environment)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_health_check_returns_200(installed_project, environment):
    result = installed_project.run("python", "manage.py", "shell", "-c", HEALTH_CHECK, environment=environment)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_wsgi_application_imports(installed_project, environment):
    code = f"from {installed_project.slug}.wsgi import application"
    result = installed_project.run("python", "-c", code, environment=environment)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.xfail(strict=True, reason="asgi.py never installs the settings importer (fixed by the settings swap)")
@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_asgi_application_imports(installed_project, environment):
    code = f"from {installed_project.slug}.asgi import application"
    result = installed_project.run("python", "-c", code, environment=environment)
    assert result.returncode == 0, result.stdout + result.stderr
