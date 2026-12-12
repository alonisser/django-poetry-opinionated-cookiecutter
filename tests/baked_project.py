"""A baked, dependency-installed project that smoke tests can run commands in.

This module is the single place that knows how the generated project installs
and runs, and how each settings environment is selected.
"""
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEPLOYED_ENVIRONMENT = {
    "DJANGO_SECRET_KEY": "smoke-test-secret-key-0123456789-0123456789-0123456789",
    "DJANGO_ALLOWED_HOSTS": "example.com",
    "S3_STORAGE": "smoke-test-bucket",
    "DATABASE_URL": "postgresql://deploy_user:deploy_pass@db.deployed:5432/deployed_db",
}
ENVIRONMENTS = {
    "Development": {},
    "Testing": {},
    "Staging": DEPLOYED_ENVIRONMENT,
    "Production": DEPLOYED_ENVIRONMENT,
}


# Read by the generated settings; a developer's shell must not leak them into the tests.
_LEAKY_PREFIXES = ("DJANGO_", "DATABASE_URL", "S3_STORAGE", "USER_TZ", "UV_")


def _isolated_env() -> dict[str, str]:
    """`uv run` exports VIRTUAL_ENV for the template's own tooling venv; never reuse it."""
    return {
        key: value for key, value in os.environ.items()
        if key != "VIRTUAL_ENV" and not key.startswith(_LEAKY_PREFIXES)
    }


def pin_django(path: Path, version: str) -> None:
    """Swap the baked project's Django for the `version` series (MAJOR.MINOR), relocking.

    The `a0` floor lets a series with only pre-releases out resolve, under uv's default
    pre-release mode (which the lock records); a final release still wins when one exists.
    """
    major, minor = (int(part) for part in version.split("."))
    result = subprocess.run(
        ["uv", "add", "--no-sync", f"Django>={version}a0,<{major}.{minor + 1}"],
        cwd=path, env=_isolated_env(), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@dataclass(frozen=True)
class BakedProject:
    path: Path
    slug: str
    variant: str
    django_version: str

    def settings_env(self, environment: str | None) -> dict[str, str]:
        """Variables selecting `environment`; None relies on the project's own defaults."""
        if environment is None:
            return {}
        return {
            "DJANGO_SETTINGS_MODULE": f"{self.slug}.settings",
            "DJANGO_ENV": environment,
            **ENVIRONMENTS[environment],
        }

    def run(
        self, *args: str, environment: str | None = "Development", extra_env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess:
        env = {**_isolated_env(), **self.settings_env(environment), **(extra_env or {})}
        return subprocess.run(["uv", "run", "--no-sync", *args], cwd=self.path, env=env, capture_output=True, text=True)

    def shell_json(self, code: str, environment: str | None = "Development", extra_env: dict[str, str] | None = None):
        """Run `code` in `manage.py shell`; it must print one JSON document as its last line."""
        result = self.run("python", "manage.py", "shell", "-c", code, environment=environment, extra_env=extra_env)
        assert result.returncode == 0, result.stdout + result.stderr
        return json.loads(result.stdout.strip().splitlines()[-1])

    def install(self, python_version: str) -> None:
        result = subprocess.run(
            ["uv", "sync", "--locked", "--python", python_version], cwd=self.path,
            env=_isolated_env(), capture_output=True, text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        # The baked project must get its own venv, never the venv running these tests.
        prefix = self.run("python", "-c", "import sys; print(sys.prefix)")
        assert prefix.stdout.strip() == str(self.path / ".venv"), prefix.stdout + prefix.stderr
