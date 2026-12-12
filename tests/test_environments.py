"""Characterization tests: what every settings environment of the generated project resolves to.

They pin today's behaviour before the settings library is replaced, so the swap
must keep each environment selecting the same settings, serving, and importing
its entry points. Known bugs are xfailed on their exact symptom only.
"""
import pytest
from baked_project import DEPLOYED_ENVIRONMENT, ENVIRONMENTS
from settings_snapshot import EXPECTED, SNAPSHOT_CODE

pytestmark = pytest.mark.smoke

UNLISTED_HOST = "unlisted.invalid"
# secure=True: Heroku variants redirect plain HTTP to HTTPS.
HTTP_CODE = """
import json
from django.conf import settings
from django.test import Client
from django.test.utils import setup_test_environment
from django.urls import reverse
host = settings.ALLOWED_HOSTS[0]
setup_test_environment()
client = Client(HTTP_HOST=host)
health = client.get(reverse("healthcheck"), secure=True)
print(json.dumps({
    "health": [health.status_code, health.json() if health.status_code == 200 else None],
    "unlisted_host": Client(HTTP_HOST="%s").get(reverse("healthcheck"), secure=True).status_code,
    "schema": client.get("/api/schema/", secure=True).status_code,
}))
""" % UNLISTED_HOST


class KnownBug(Exception):
    """Raised only on a known bug's exact symptom, so any other failure still fails."""


def snapshot(project, environment):
    values = project.shell_json(SNAPSHOT_CODE, environment=environment)
    values["MEDIA_ROOT"] = values["MEDIA_ROOT"].replace(str(project.path), "<project>")
    return values


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_environment_passes_system_checks(installed_project, environment):
    result = installed_project.run("python", "manage.py", "check", environment=environment)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_environment_resolves_its_settings(installed_project, environment):
    values = snapshot(installed_project, environment)
    expected = EXPECTED[(installed_project.variant, environment)]
    assert {key: values[key] for key in expected} == expected


def test_project_defaults_to_development(installed_project):
    assert snapshot(installed_project, None) == snapshot(installed_project, "Development")


@pytest.mark.parametrize("environment", ["Staging", "Production"])
def test_deployed_secret_key_comes_from_the_environment(installed_project, environment):
    values = snapshot(installed_project, environment)
    assert values["SECRET_KEY"] == DEPLOYED_ENVIRONMENT["DJANGO_SECRET_KEY"]


@pytest.mark.xfail(strict=True, raises=KnownBug, reason="S3_STORAGE is read as DJANGO_S3_STORAGE")
@pytest.mark.parametrize("environment", ["Staging", "Production"])
def test_deployed_bucket_comes_from_s3_storage(installed_project, environment):
    bucket = snapshot(installed_project, environment)["AWS_STORAGE_BUCKET_NAME"]
    if bucket is None:
        raise KnownBug("AWS_STORAGE_BUCKET_NAME is unset")
    assert bucket == DEPLOYED_ENVIRONMENT["S3_STORAGE"]


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_http_routes_per_environment(installed_project, environment):
    responses = installed_project.shell_json(HTTP_CODE, environment=environment)
    assert responses == {
        "health": [200, {"status": "OK"}],
        "unlisted_host": 400,
        "schema": 200 if environment == "Development" else 404,
    }


@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_wsgi_application_imports(installed_project, environment):
    code = f"from {installed_project.slug}.wsgi import application"
    result = installed_project.run("python", "-c", code, environment=environment)
    assert result.returncode == 0, result.stdout + result.stderr


ASGI_BUG = "settings importer wasn't correctly installed"


@pytest.mark.xfail(strict=True, raises=KnownBug, reason="asgi.py never installs the configurations importer")
@pytest.mark.parametrize("environment", ENVIRONMENTS)
def test_asgi_application_imports(installed_project, environment):
    code = f"from {installed_project.slug}.asgi import application"
    result = installed_project.run("python", "-c", code, environment=environment)
    if ASGI_BUG in result.stderr:
        raise KnownBug(ASGI_BUG)
    assert result.returncode == 0, result.stdout + result.stderr
