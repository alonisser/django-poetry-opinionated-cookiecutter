"""Deployed environments pass Django's deployment checklist (`manage.py check --deploy`)."""
import pytest
from settings_snapshot import snapshot

pytestmark = pytest.mark.smoke

DEPLOYED = ["Staging", "Production"]
# HSTS and the http->https redirect are opt-in: both need every proxy and subdomain ready.
OPT_IN = {"DJANGO_SECURE_HSTS_SECONDS": "31536000", "DJANGO_SECURE_SSL_REDIRECT": "true"}


def deploy_check(project, environment, extra_env=None):
    return project.run(
        "python", "manage.py", "check", "--deploy", "--fail-level", "WARNING",
        environment=environment, extra_env=extra_env,
    )


@pytest.mark.parametrize("extra_env", [None, OPT_IN], ids=["defaults", "opted-in"])
@pytest.mark.parametrize("environment", DEPLOYED)
def test_deployed_environment_passes_the_deployment_checklist(installed_project, environment, extra_env):
    result = deploy_check(installed_project, environment, extra_env)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("environment", DEPLOYED)
def test_deployed_environment_can_opt_in_to_hsts_and_https_redirect(installed_project, environment):
    values = snapshot(installed_project, environment, extra_env=OPT_IN)
    assert values["SECURE_HSTS_SECONDS"] == 31536000
    assert values["SECURE_SSL_REDIRECT"] is True


@pytest.mark.parametrize("value", ["false", "0", "no", "off"])
def test_https_redirect_can_be_turned_off(installed_project, value):
    values = snapshot(installed_project, "Production", extra_env={"DJANGO_SECURE_SSL_REDIRECT": value})
    assert values["SECURE_SSL_REDIRECT"] is False
    assert values["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]


def test_empty_security_variables_keep_their_defaults(installed_project):
    empty = {"DJANGO_SECURE_HSTS_SECONDS": "", "DJANGO_SECURE_SSL_REDIRECT": ""}
    assert snapshot(installed_project, "Production", extra_env=empty) == snapshot(installed_project, "Production")


@pytest.mark.parametrize(
    "variable, value",
    [("DJANGO_SECURE_SSL_REDIRECT", "ture"), ("DJANGO_SECURE_HSTS_SECONDS", "1y")],
)
def test_unparseable_security_variable_fails_clearly(installed_project, variable, value):
    result = deploy_check(installed_project, "Production", {variable: value})
    assert result.returncode != 0
    assert variable in result.stderr, result.stderr
