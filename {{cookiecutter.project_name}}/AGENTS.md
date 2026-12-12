# AI Agent Instructions

An opinionated Django REST API: Python {{cookiecutter.python_version}}, Django (one minor series, pinned in pyproject.toml), Django REST Framework, PostgreSQL, managed with uv.

## Commands

This is a **uv project**: run Python tools through `uv run`, never bare `python`, `python3` or `pip`. If a tool such as `ruff` is "command not found", run `uv sync` first.

```bash
uv sync                          # install the locked dependencies (uv.lock)
uv run pytest                    # tests; always use the Testing environment (see pyproject.toml)
uv run ruff check . --fix        # lint
uv run ruff format .             # format
uv run python manage.py <cmd>    # manage.py defaults DJANGO_ENV to Development
uv run python manage.py makemigrations --check --dry-run   # CI fails on missing migrations
uv add <package>                 # runtime dependency (uv add --dev for tooling); commit uv.lock
docker compose up --build        # full local stack on http://localhost:8000 (admin/admin)
```

The tests need PostgreSQL. `uv run pytest` expects the docker-compose database on port 5433, or set `DATABASE_URL`.

## Layout

- `{{cookiecutter.__project_slug}}/`: settings, urls, `locator.py`, `middleware.py`, and the project's own tests in `tests/`
- `ecs/` (Dockerfile, nginx, buildspec), `nginx_compose/`, `docker-compose.yml`: container and local stack
- `.github/workflows/ci.yml`, `.github/dependabot.yml`: CI, deploys and dependency updates

## Working Rules

- Before implementing, write a short plan: what changes, the approach, and the risks.
- Before finishing, run `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest`. CI runs the same checks plus `manage.py check` and a missing-migrations check.

## Settings and Environments

All configuration lives in `{{cookiecutter.__project_slug}}/settings.py`, read with django-environ. Code reads `django.conf.settings`, never `os.environ`.

`DJANGO_ENV` selects the environment and is required: servers (wsgi/asgi) refuse to start without it, and only `manage.py` falls back to Development.

| `DJANGO_ENV` | Storage | API | Notes |
|---|---|---|---|
| `Development` | FileSystemStorage (`media/`) | JSON + browsable API, Swagger/ReDoc | CORS open, DEBUG on |
| `Testing` | InMemoryStorage | as Development, no API docs | MD5 hasher; database on port 5433. pytest always uses it |
| `Staging`, `Production` | S3Storage (`S3_STORAGE`) | JSON only, `NUM_PROXIES = 1` | DEBUG off, secure cookies, `X-Forwarded-Proto` trusted; `DJANGO_SECRET_KEY` and `DATABASE_URL` required |

Per-environment differences key off `ENVIRONMENT_NAME`, `IS_TESTING` or `IS_DEPLOYED` in settings.py. Read new values with an explicit variable name: `env.str`, `env.db`, and the settings.py helpers `env_list` (comma-separated, stripped), `env_flag` and `env_int` (empty means the default, an unparseable value fails at startup). Deployed-only requirements use `local_default(...)`, which makes a variable required in Staging and Production.

Environment variables:
- `DJANGO_ENV`, `DJANGO_SECRET_KEY`, `DATABASE_URL`, `S3_STORAGE`: see the table above
- `DJANGO_ALLOWED_HOSTS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated
- `DJANGO_USER_TZ`: timezone `TimezoneMiddleware` activates per request (default Asia/Jerusalem)
- `DJANGO_MEDIA_ROOT`: media files path
- `DJANGO_CSP_REPORT_URI`: where browsers send Content Security Policy reports
- `DJANGO_SECURE_HSTS_SECONDS` (default 0) and `DJANGO_SECURE_SSL_REDIRECT` (default `SSL_REDIRECT_DEFAULT` in settings.py): opt-in HSTS and http-to-https redirect for Staging and Production. `/health_check` is exempt from the redirect

When you add or change a variable: read it in settings.py, document it in README.md, and add it to the docker-compose.yml environment.

## Architecture

- **Apps**: add project apps to `{{cookiecutter.project_name|replace('-','_')|upper}}_APPS` in settings.py (Django and third-party apps have their own lists). Register models in the app's `admin.py`; put tests in the app's `tests/`.
- **Service locator** (`locator.py`): `ServiceLocator.get_service("name")` returns a singleton of the class whose import string is an uppercase setting. The class must define `service_name`, or `ServiceNotRegisteredError` is raised. Provide a fake implementation for tests.
- **Timezone**: `TimezoneMiddleware` (`middleware.py`) activates `settings.USER_TZ` for every request.
- **Middleware order matters**: SecurityMiddleware{% if cookiecutter.heroku_app_name|length %}, then WhiteNoise (static files on Heroku){% endif %}, sessions, CORS, common, CSRF, authentication, `LoginRequiredMiddleware`, messages, clickjacking, CSP, timezone, and `QueryCountMiddleware` last so it counts every query (it logs requests above 50 and 200 queries).

## Security

- `LoginRequiredMiddleware` guards every non-API view; mark public views with `login_not_required`.
- DRF views are exempt from that middleware (DRF opts every APIView out). `DEFAULT_PERMISSION_CLASSES` (`IsAuthenticated`, via simplejwt JWT) is their only guard, so a view with `permission_classes = [AllowAny]` is fully public. Access tokens last 30 days.
- Content Security Policy is report-only (`SECURE_CSP_REPORT_ONLY`, `default-src 'self'`). Collect reports with `DJANGO_CSP_REPORT_URI`, tighten the policy, then move it to `SECURE_CSP` to enforce. Swagger UI and ReDoc load assets from a CDN and report violations.
- Staging and Production trust `X-Forwarded-Proto`: the app must only be reachable through the load balancer or router that sets it.
- HSTS covers this host only; set `SECURE_HSTS_INCLUDE_SUBDOMAINS` or `SECURE_HSTS_PRELOAD` in settings.py to extend it.
- `manage.py check --deploy` reports nothing for Staging and Production; keep it that way. Its warnings are silenced only for the security opt-ins left off.
- Never commit secrets; read them with the `env` reader and document them in README.md.

## Django REST Framework

- Limit access with permission classes, and limit objects to the user's own by overriding `get_queryset()`.
- Use `ReadOnlyModelViewSet` for configuration-like data, and leave out destructive mixins (such as delete) unless needed.
- Prefer custom actions when HTTP semantics don't fit (e.g. `POST /posts/1/like`).
- Prefer a `filterset_class` (django-filter) over filtering in views. For search, use `filters.SearchFilter` with explicit `search_fields`.
- Describe custom actions and non-default serializers with `@extend_schema` (drf-spectacular). The schema, Swagger UI and ReDoc are served in Development only, under `/api/schema/`.
- Pagination is `PageNumberPagination` with 30 items per page.

## Django Admin

- Register with `@admin.register(Model)` and descriptive class names (`ProductAdmin`).
- Order class attributes: `list_display`, `list_filter`, `search_fields`, `filter_horizontal`, then `inlines`.
- Don't put properties in `list_display` unless they are backed by `select_related`.
- Override `get_queryset()` with `select_related()` (foreign keys) and `prefetch_related()` (many-to-many and reverse relations).
- Inlines: `extra = 0`, `show_change_link = True` where useful, `min_num`/`max_num` for limits.
- Use readonly fields for sensitive data and check permissions in admin actions.
- django-import-export is installed: add a `Resource` class per model that needs bulk import or export.

## Python Standards

- PEP 8, enforced by ruff (rules `E,F,I,UP,B,DJ`; target version from `requires-python`).
- Type hints on every function signature; docstrings on modules, classes and non-trivial functions.
- Return dataclasses or named tuples, never anonymous tuples.
- Raise application-specific exception classes, not generic ones.
- Name constants in `UPPER_SNAKE_CASE`, and prefer string-enum classes over repeated string literals. No magic numbers.
- Descriptive names (`is_active`, `has_permission`); avoid generic `helpers`/`utils` modules for business logic.
- Prefer small modules and reuse over duplication.

## Deployment and CI

- **Python version**: `.python-version` is the pin (uv, CI and Heroku read it). `requires-python` allows that minor series only, and a test keeps the `ecs/Dockerfile` `FROM` tag equal to it.
- **Docker** (`ecs/Dockerfile`): multi-stage. It installs the locked runtime dependencies with uv into `/opt/venv`, runs `collectstatic`, and runs as a non-root user. `psycopg[binary]` needs no compiler.
- **docker-compose**: Postgres 18 (published on port 5433), the app on gunicorn behind nginx on port 8000. On startup it runs migrations, creates the `admin`/`admin` superuser, and collects static files.
- **CI** (`.github/workflows/ci.yml`): runs on pull requests and on pushes to master, main and prod. Against a Postgres 18 service (the compose image) it runs ruff, `manage.py check`, the missing-migrations check, `migrate` and pytest.
{%- if cookiecutter.heroku_app_name|length %}
- **Heroku**: pushes to master/main deploy after the tests pass (`HEROKU_API_KEY` secret). WhiteNoise serves static files, and the buildpack installs from `uv.lock`. Set `DJANGO_ENV` as a config var.
{%- endif %}
{%- if cookiecutter.is_aws_app %}
- **AWS**: pushes to prod start the CodePipeline named by `vars.AWS_PIPELINE_NAME`, through GitHub OIDC (`vars.AWS_DEPLOY_ROLE_ARN`, `vars.AWS_REGION`). The job is skipped until all three variables are set. S3 storage uses django-storages.
{%- endif %}
- **Dependencies**: `pyproject.toml` has lower bounds only and `uv.lock` pins versions. Dependabot updates uv, GitHub Actions and Docker. Upgrade with `uv lock --upgrade`.

## Documentation

Keep README.md current: setup, environment variables (with an example `.env` without real values), custom management commands and the API docs link.
