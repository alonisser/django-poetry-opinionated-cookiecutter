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
}
ENVIRONMENTS = {
    "Development": {},
    "Testing": {},
    "Staging": DEPLOYED_ENVIRONMENT,
    "Production": DEPLOYED_ENVIRONMENT,
}


# Read by the generated settings; a developer's shell must not leak them into the tests.
_LEAKY_PREFIXES = ("DJANGO_", "DATABASE_URL", "S3_STORAGE", "USER_TZ")


def _poetry_env() -> dict[str, str]:
    """`uv run` exports VIRTUAL_ENV, which Poetry would otherwise install into."""
    env = {
        key: value for key, value in os.environ.items()
        if key != "VIRTUAL_ENV" and not key.startswith(_LEAKY_PREFIXES)
    }
    return {**env, "POETRY_VIRTUALENVS_IN_PROJECT": "1"}


@dataclass(frozen=True)
class BakedProject:
    path: Path
    slug: str
    variant: str

    def settings_env(self, environment: str | None) -> dict[str, str]:
        """Variables selecting `environment`; None relies on the project's own defaults."""
        if environment is None:
            return {}
        return {
            "DJANGO_SETTINGS_MODULE": f"{self.slug}.settings",
            "DJANGO_CONFIGURATION": environment,
            **ENVIRONMENTS[environment],
        }

    def run(self, *args: str, environment: str | None = "Development") -> subprocess.CompletedProcess:
        return subprocess.run(
            ["poetry", "run", *args], cwd=self.path, env={**_poetry_env(), **self.settings_env(environment)},
            capture_output=True, text=True,
        )

    def shell_json(self, code: str, environment: str | None = "Development"):
        """Run `code` in `manage.py shell`; it must print one JSON document as its last line."""
        result = self.run("python", "manage.py", "shell", "-c", code, environment=environment)
        assert result.returncode == 0, result.stdout + result.stderr
        return json.loads(result.stdout.strip().splitlines()[-1])

    def install(self, python_bin: str) -> None:
        for command in (["poetry", "env", "use", python_bin], ["poetry", "install", "--no-interaction"]):
            result = subprocess.run(command, cwd=self.path, env=_poetry_env(), capture_output=True, text=True)
            assert result.returncode == 0, result.stdout + result.stderr
        # The baked project must get its own venv, never the venv running these tests.
        env_path = subprocess.run(
            ["poetry", "env", "info", "--path"], cwd=self.path, env=_poetry_env(), capture_output=True, text=True
        )
        assert env_path.stdout.strip() == str(self.path / ".venv"), env_path.stdout + env_path.stderr
