"""Deployed environments pass Django's deployment checklist (`manage.py check --deploy`)."""
import pytest
from settings_snapshot import snapshot

pytestmark = pytest.mark.smoke

DEPLOYED = ["Staging", "Production"]
# HSTS and the http->https redirect are opt-in: both need every proxy and subdomain ready.
OPT_IN = {"DJANGO_SECURE_HSTS_SECONDS": "31536000", "DJANGO_SECURE_SSL_REDIRECT": "true"}


@pytest.mark.parametrize("environment", DEPLOYED)
def test_deployed_environment_passes_the_deployment_checklist(installed_project, environment):
    result = installed_project.run(
        "python", "manage.py", "check", "--deploy", "--fail-level", "WARNING", environment=environment
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("environment", DEPLOYED)
def test_deployed_environment_can_opt_in_to_hsts_and_https_redirect(installed_project, environment):
    values = snapshot(installed_project, environment, extra_env=OPT_IN)
    assert values["SECURE_HSTS_SECONDS"] == 31536000
    assert values["SECURE_SSL_REDIRECT"] is True
    # Behind a TLS-terminating proxy the redirect needs its header, or every request redirects.
    assert values["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]
