import json
import os
import sys
from pathlib import Path

import pytest
from baked_project import BakedProject

# The default cookiecutter context used by most tests. `project_name` is the only
# required key (it is `null` in cookiecutter.json).
DEFAULT_CONTEXT = {"project_name": "test_project"}
TEMPLATE_DEFAULTS = json.loads((Path(__file__).resolve().parent.parent / "cookiecutter.json").read_text(encoding="utf-8"))
# The template CI's Django matrix axis; local runs use the template default.
SMOKE_DJANGO_VERSION = os.environ.get("SMOKE_DJANGO_VERSION") or TEMPLATE_DEFAULTS["django_version"]


@pytest.fixture(autouse=True, scope="session")
def _redirect_cookiecutter_replay(tmp_path_factory):
    """Keep cookiecutter's replay/clone dirs inside the test sandbox.

    By default cookiecutter writes a replay file to ``~/.cookiecutter_replay``,
    which fails in read-only/sandboxed environments. Pointing it at a temp dir
    keeps every bake hermetic and side-effect free.
    """
    base = tmp_path_factory.mktemp("cookiecutter-home")
    config = base / "config.yaml"
    config.write_text(
        f'cookiecutters_dir: "{base / "cc"}"\n'
        f'replay_dir: "{base / "replay"}"\n'
    )
    previous = os.environ.get("COOKIECUTTER_CONFIG")
    os.environ["COOKIECUTTER_CONFIG"] = str(config)
    yield
    if previous is None:
        os.environ.pop("COOKIECUTTER_CONFIG", None)
    else:
        os.environ["COOKIECUTTER_CONFIG"] = previous


# Template variants whose generated settings differ.
SMOKE_VARIANTS = {
    "default": {"project_name": "smoke_project"},
    "heroku": {"project_name": "smoke_heroku", "heroku_app_name": "smoke-heroku"},
}


@pytest.fixture(scope="session", params=SMOKE_VARIANTS)
def installed_project(request, cookies_session):
    """Bake each variant once per session and install the generated project's dependencies with uv."""
    # Bake against the running interpreter so the project's python constraint matches it.
    running_python = f"{sys.version_info.major}.{sys.version_info.minor}"
    result = cookies_session.bake(
        extra_context={
            **SMOKE_VARIANTS[request.param],
            "python_version": running_python,
            "django_version": SMOKE_DJANGO_VERSION,
        }
    )
    assert result.exit_code == 0, result.exception
    project = BakedProject(
        path=result.project_path, slug=result.context["__project_slug"], variant=request.param,
        django_version=SMOKE_DJANGO_VERSION,
    )
    project.install(running_python)
    return project
