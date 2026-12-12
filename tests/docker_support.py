"""Docker for the tests that need it: the generated image build and a throwaway Postgres."""
import shutil
import subprocess
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest


def require_docker() -> None:
    """Skip the calling test when no docker daemon is reachable."""
    if shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode:
        pytest.skip("docker is not available")


@contextmanager
def running_postgres(image: str, timeout: float = 90) -> Iterator[str]:
    """Run `image` on a free local port for the duration of the block; yields its DATABASE_URL."""
    name = f"cookiecutter-smoke-pg-{uuid.uuid4().hex[:8]}"
    subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", name, "-e", "POSTGRES_PASSWORD=smoke",
         "-e", "POSTGRES_DB=smoke", "-p", "127.0.0.1::5432", image],
        check=True, capture_output=True,
    )
    try:
        port = subprocess.run(
            ["docker", "port", name, "5432/tcp"], check=True, capture_output=True, text=True
        ).stdout.splitlines()[0].rsplit(":", 1)[1]
        _wait_until_ready(name, timeout)
        yield f"postgresql://postgres:smoke@127.0.0.1:{port}/smoke"
    finally:
        subprocess.run(["docker", "stop", name], capture_output=True)


def _wait_until_ready(name: str, timeout: float) -> None:
    # Over TCP: during initialisation the image's temporary server listens on the socket only.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ready = subprocess.run(["docker", "exec", name, "pg_isready", "-h", "127.0.0.1", "-U", "postgres"],
                               capture_output=True)
        if ready.returncode == 0:
            return
        time.sleep(1)
    raise TimeoutError(f"postgres in {name} was not ready after {timeout}s")
