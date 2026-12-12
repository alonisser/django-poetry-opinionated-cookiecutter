"""External services for the tests that need them: a docker daemon and the test Postgres."""
import os
import shutil
import subprocess

import pytest

# Set by `docker compose up -d db` locally (see docker-compose.yml) and by the template CI.
DATABASE_URL_VARIABLE = "SMOKE_DATABASE_URL"


def require_docker() -> None:
    """Skip the calling test when no docker daemon is reachable."""
    if shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode:
        pytest.skip("docker is not available")


def require_database() -> str:
    """The test Postgres URL. Skipped without one locally; CI must always provide it."""
    url = os.environ.get(DATABASE_URL_VARIABLE)
    if url:
        return url
    message = f"{DATABASE_URL_VARIABLE} is not set (run `docker compose up -d db`, see docker-compose.yml)"
    if os.environ.get("CI"):
        pytest.fail(message)
    pytest.skip(message)
