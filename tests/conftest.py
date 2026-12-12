import json
import os
import re
import sys
from pathlib import Path

import pytest
from baked_project import BakedProject, pin_django

# The default cookiecutter context used by most tests. `project_name` is the only
# required key (it is `null` in cookiecutter.json).
DEFAULT_CONTEXT = {"project_name": "test_project"}
TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DEFAULTS = json.loads((TEMPLATE_ROOT / "cookiecutter.json").read_text(encoding="utf-8"))
# The Django series the template pins, read from the one place it is set.
DEFAULT_DJANGO = re.search(
    r'"Django>=(\d+\.\d+)\.',
    (TEMPLATE_ROOT / "{{cookiecutter.project_name}}" / "pyproject.toml").read_text(encoding="utf-8"),
)[1]
# The template CI's matrix: bakes target the Python running the tests (setup-uv's
# matrix Python in CI). The smoke tests swap in SMOKE_DJANGO_VERSION's Django when set.
MATRIX_CONTEXT = {"python_version": f"{sys.version_info.major}.{sys.version_info.minor}"}
MATRIX_DJANGO = os.environ.get("SMOKE_DJANGO_VERSION") or DEFAULT_DJANGO


def bake_for_matrix(cookies, context):
    """Bake `context` for the matrix Python, then pin the matrix Django if it isn't the template's."""
    result = cookies.bake(extra_context={**context, **MATRIX_CONTEXT})
    assert result.exit_code == 0, result.exception
    if MATRIX_DJANGO != DEFAULT_DJANGO:
        pin_django(result.project_path, MATRIX_DJANGO)
    return result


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
    result = bake_for_matrix(cookies_session, SMOKE_VARIANTS[request.param])
    project = BakedProject(
        path=result.project_path, slug=result.context["__project_slug"], variant=request.param,
        django_version=MATRIX_DJANGO,
    )
    project.install(MATRIX_CONTEXT["python_version"])
    return project
