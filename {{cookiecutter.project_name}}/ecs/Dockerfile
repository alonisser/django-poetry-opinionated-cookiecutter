# The tag must match .python-version (enforced by {{cookiecutter.__project_slug}}/tests/test_python_version.py).
FROM python:{{cookiecutter.python_version}}-slim-trixie

COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /uvx /bin/

# The venv lives outside /srv/app so docker-compose's source bind mount cannot hide it.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /srv/app

# Dependencies first, in their own cached layer.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project

COPY . .

RUN python manage.py collectstatic --noinput
