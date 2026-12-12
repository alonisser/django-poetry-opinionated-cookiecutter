"""Docker for the tests that need it: the generated image build and a throwaway Postgres."""
import secrets
import shutil
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

# Marks containers this suite starts, so ones left by a killed run are removed next time.
LABEL = "cookiecutter-template-tests"


def require_docker() -> None:
    """Skip the calling test when no docker daemon is reachable."""
    if shutil.which("docker") is None or subprocess.run(["docker", "info"], capture_output=True).returncode:
        pytest.skip("docker is not available")


def _docker(*args: str) -> str:
    result = subprocess.run(["docker", *args], capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"docker {' '.join(args[:2])} failed: {result.stderr.strip()}")
    return result.stdout


@contextmanager
def running_postgres(image: str, timeout: float = 90) -> Iterator[str]:
    """Run `image` on a free local port for the duration of the block; yields its DATABASE_URL."""
    stale = _docker("ps", "-q", "--filter", f"label={LABEL}").split()
    if stale:
        _docker("rm", "-f", *stale)
    password = secrets.token_hex(16)
    container = _docker(
        "run", "-d", "--rm", "--label", LABEL, "-e", f"POSTGRES_PASSWORD={password}",
        "-e", "POSTGRES_DB=smoke", "-p", "127.0.0.1::5432", image,
    ).strip()
    try:
        # e.g. "127.0.0.1:55001"
        port = _docker("port", container, "5432/tcp").splitlines()[0].rsplit(":", 1)[1]
        _wait_until_ready(container, timeout)
        yield f"postgresql://postgres:{password}@127.0.0.1:{port}/smoke"
    finally:
        subprocess.run(["docker", "rm", "-f", container], capture_output=True)


def _wait_until_ready(container: str, timeout: float) -> None:
    # Over TCP: during initialisation the image's temporary server listens on the socket only.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        ready = subprocess.run(["docker", "exec", container, "pg_isready", "-h", "127.0.0.1", "-U", "postgres"],
                               capture_output=True)
        if ready.returncode == 0:
            return
        time.sleep(1)
    raise TimeoutError(f"postgres in container {container[:12]} was not ready after {timeout}s")
