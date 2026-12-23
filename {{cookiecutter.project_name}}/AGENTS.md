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
uv add <package>                 # runtime dependency (uv add --dev for tooling); commit uv.lock
docker compose up --build        # full local stack on http://localhost:8000 (admin/admin)
```

Database: docker-compose publishes Postgres on port 5433. `Testing` defaults to it, so `uv run pytest` works with compose running. `Development` defaults to port 5432 (a Postgres on the host), so for host commands against the compose database set `DATABASE_URL=postgresql://{{cookiecutter.__project_slug}}_user:{{cookiecutter.__project_slug}}_pass@127.0.0.1:5433/{{cookiecutter.__project_slug}}_db`.

## Layout

- `{{cookiecutter.__project_slug}}/`: settings, urls, `locator.py`, `middleware.py`, and the project's own tests in `tests/`
- `templates/`: project-level templates (`robots.txt`)
- `ecs/` (Dockerfile, nginx, buildspec), `nginx_compose/`, `docker-compose.yml`: container and local stack
{%- if cookiecutter.heroku_app_name|length %}
- `Procfile`: Heroku processes (the release phase runs `migrate`)
{%- endif %}
- `.github/workflows/ci.yml`, `.github/dependabot.yml`: CI, deploys and dependency updates

## Working Rules

- Before implementing, write a short plan: what changes, the approach, and the risks.
- Before finishing, run the checks in `.github/workflows/ci.yml`'s test job (ruff lint and format check, `manage.py check`, the missing-migrations check, pytest).
- For an accessibility audit (WCAG 2.2 A/AA, Hebrew/RTL, Israeli standard IS 5568), use the external [accessibility-audit](https://github.com/ChenPeleg/skills/tree/main/skills/accessibility-audit) skill. If it isn't installed, ask the user to install it (steps in its README).

## Settings and Environments

All configuration lives in `{{cookiecutter.__project_slug}}/settings.py`, read with django-environ. Code reads `django.conf.settings`, never `os.environ`.

`DJANGO_ENV` selects the environment and is required: servers (wsgi/asgi) refuse to start without it, and only `manage.py` falls back to Development.

| `DJANGO_ENV` | Storage | API | Notes |
|---|---|---|---|
| `Development` | FileSystemStorage (`media/`) | JSON + browsable API, Swagger/ReDoc | CORS open, DEBUG on |
| `Testing` | InMemoryStorage | as Development, no API docs | MD5 hasher; database on port 5433. pytest always uses it |
| `Staging`, `Production` | S3Storage (`S3_STORAGE`) | JSON only, `NUM_PROXIES = 1` | DEBUG off, secure cookies, `X-Forwarded-Proto` trusted; `DJANGO_SECRET_KEY` and `DATABASE_URL` required at startup |

Per-environment differences key off `ENVIRONMENT_NAME`, `IS_TESTING` or `IS_DEPLOYED` in settings.py. Read new values with an explicit variable name: `env.str`, `env.db`, and the settings.py helpers `env_list` (comma-separated, stripped), `env_flag` and `env_int` (empty means the default, an unparseable value fails at startup). Deployed-only requirements use `local_default(...)`, which makes a variable required in Staging and Production.

Environment variables:
- `DJANGO_ENV`, `DJANGO_SECRET_KEY`, `DATABASE_URL`: see the table above
- `S3_STORAGE`: the media bucket in Staging and Production. Not checked at startup, so a missing value fails on the first upload
- `DJANGO_ALLOWED_HOSTS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated. All three default to empty in Staging and Production, where an unset `DJANGO_ALLOWED_HOSTS` answers every request with 400
- `DJANGO_USER_TZ`: timezone `TimezoneMiddleware` activates per request (default Asia/Jerusalem)
- `DJANGO_MEDIA_ROOT`: media files path (docker-compose sets `/media/`, bind-mounted from `./data/media`)
- `DJANGO_CSP_REPORT_URI`: where browsers send Content Security Policy reports
- `DJANGO_SECURE_HSTS_SECONDS` (default 0) and `DJANGO_SECURE_SSL_REDIRECT` (default `SSL_REDIRECT_DEFAULT` in settings.py): opt-in HSTS and http-to-https redirect for Staging and Production. `/health_check` is exempt from the redirect

This list is the variable reference. When you add a variable, read it in settings.py, list it here, and set it in docker-compose.yml if local runs need it.

## Architecture

- **Apps**: add project apps to the project's own `*_APPS` list in settings.py, after the Django and third-party app lists. Register models in the app's `admin.py`; put tests in the app's `tests/`.
- **Service locator** (`locator.py`): `ServiceLocator.get_service("name")` returns a singleton of the class whose import string is an uppercase setting. The class must define `service_name`, or `ServiceNotRegisteredError` is raised. Provide a fake implementation for tests.
- **Timezone**: `TimezoneMiddleware` (`middleware.py`) activates `settings.USER_TZ` for every request.
- **Middleware**: order matters; see `MIDDLEWARE` in settings.py. `CorsMiddleware` sits early, before `CommonMiddleware`. `QueryCountMiddleware` is last so it sees every query. It is active only with DEBUG on (Development, Testing) and logs requests with 5 or more queries, flagging 50 and 200 as medium and high.{% if cookiecutter.heroku_app_name|length %} WhiteNoise follows `SecurityMiddleware` in Staging and Production to serve static files on Heroku.{% endif %}

## Security

- `LoginRequiredMiddleware` guards every non-API view; mark public views with `login_not_required`.
- DRF views are exempt from that middleware (DRF opts every APIView out). `DEFAULT_PERMISSION_CLASSES` (`IsAuthenticated`, via simplejwt JWT) is their only guard, so a view with `permission_classes = [AllowAny]` is fully public. Access tokens last 30 days (`SIMPLE_JWT` in settings.py); consider shortening that for production.
- Content Security Policy is report-only (`SECURE_CSP_REPORT_ONLY`, `default-src 'self'`). Collect reports with `DJANGO_CSP_REPORT_URI`, tighten the policy, then move it to `SECURE_CSP` to enforce. Swagger UI and ReDoc load assets from a CDN and report violations.
- Staging and Production trust `X-Forwarded-Proto`: the app must only be reachable through the load balancer or router that sets it.
- HSTS covers this host only; set `SECURE_HSTS_INCLUDE_SUBDOMAINS` or `SECURE_HSTS_PRELOAD` in settings.py to extend it.
- `manage.py check --deploy` reports nothing for Staging and Production; keep it that way. Its warnings are silenced only for the security opt-ins left off.
- Never commit secrets; read them from environment variables in settings.py.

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
- **docker-compose**: Postgres 18 (published on port 5433), the app on gunicorn (`--reload`, 180s timeout; the project directory is bind-mounted) behind nginx on port 8000. On startup it runs migrations, creates the `admin`/`admin` superuser, and collects static files.
- **CI** (`.github/workflows/ci.yml`): runs on pull requests and on pushes to master, main and prod. The test job uses a Postgres service with the compose image.
{%- if cookiecutter.heroku_app_name|length %}
- **Heroku**: pushes to master/main deploy after the tests pass. Before the first deploy, replace `YOUR_HEROKU_EMAIL_HERE` in ci.yml, add the `HEROKU_API_KEY` secret, and set the config vars `DJANGO_ENV`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` and `S3_STORAGE` (the Postgres add-on provides `DATABASE_URL`). The buildpack installs from `uv.lock`, the release phase migrates, and WhiteNoise serves static files.
{%- endif %}
{%- if cookiecutter.is_aws_app %}
- **AWS**: pushes to prod start the CodePipeline named by `vars.AWS_PIPELINE_NAME`, through GitHub OIDC (`vars.AWS_DEPLOY_ROLE_ARN`, `vars.AWS_REGION`). The job is skipped until all three variables are set. S3 storage uses django-storages.
{%- endif %}
- **Dependencies**: `pyproject.toml` has lower bounds only and `uv.lock` pins versions. Dependabot updates uv, GitHub Actions and Docker. Upgrade with `uv lock --upgrade`.

## Documentation

Keep README.md current for people: setup, custom management commands and the API docs link. Environment variables are listed in this file (see Settings and Environments).
