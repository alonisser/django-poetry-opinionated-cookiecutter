"""The generated Docker image: pinned uv that satisfies the project, non-root, and it builds."""
import re
import subprocess
import tomllib

import pytest
from conftest import DEFAULT_CONTEXT, MATRIX_CONTEXT
from docker_support import require_docker
from packaging.specifiers import SpecifierSet

UV_IMAGE = re.compile(r"^COPY --from=ghcr\.io/astral-sh/uv:(?P<version>[\d.]+)\S* ", re.MULTILINE)


@pytest.fixture(scope="module")
def baked(cookies_session):
    # The matrix Python and Django, so each CI leg builds its own python:<version> image.
    result = cookies_session.bake(extra_context={**DEFAULT_CONTEXT, **MATRIX_CONTEXT})
    assert result.exit_code == 0, result.exception
    return result.project_path


def test_docker_uv_satisfies_the_project_required_version(baked):
    required = tomllib.loads((baked / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["uv"]["required-version"]
    image = UV_IMAGE.search((baked / "ecs" / "Dockerfile").read_text(encoding="utf-8"))
    assert image, "ecs/Dockerfile must copy uv from a pinned ghcr.io/astral-sh/uv image"
    assert image["version"] in SpecifierSet(required)


def test_codebuild_enables_buildkit(baked):
    # The Dockerfile's RUN --mount needs BuildKit, which older CodeBuild images leave off.
    assert 'DOCKER_BUILDKIT: "1"' in (baked / "ecs" / "buildspec.yml").read_text(encoding="utf-8")


@pytest.mark.docker
def test_image_builds_and_runs_as_non_root(baked):
    require_docker()
    tag = "cookiecutter-smoke:latest"
    build = subprocess.run(["docker", "build", "-q", "-t", tag, "-f", "ecs/Dockerfile", "."],
                           cwd=baked, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    run = subprocess.run(["docker", "run", "--rm", tag, "sh", "-c", "id -u && python manage.py check"],
                         capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert run.stdout.splitlines()[0] != "0", "the image must not run as root"
