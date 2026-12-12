# The tag must match .python-version (enforced by {{cookiecutter.__project_slug}}/tests/test_python_version.py).
FROM python:{{cookiecutter.python_version}}-slim-trixie AS base

# Builds the locked runtime dependencies; uv and its cache stay out of the final image.
FROM base AS builder
# Must satisfy [tool.uv] required-version in pyproject.toml (enforced by the template's tests).
COPY --from=ghcr.io/astral-sh/uv:0.13.15 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0 \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /srv/app
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-dev --no-install-project

FROM base
# The venv lives outside /srv/app so docker-compose's source bind mount cannot hide it.
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 1000 app
COPY --from=builder /opt/venv /opt/venv
WORKDIR /srv/app
COPY . .
RUN python manage.py collectstatic --noinput
# Runs unprivileged; the code and collected static files stay read-only to it.
USER app
