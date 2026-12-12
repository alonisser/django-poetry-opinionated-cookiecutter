# Project Knowledgebase

This document captures important architectural decisions, technical patterns, and knowledge about this Django REST API project.

## Project Purpose

This is an opinionated Django REST API project built with best practices and modern tooling, designed for scalable web API development with multiple deployment options.

## Architecture Decisions

### Configuration Management: django-environ

**Decision**: One `settings.py`. `DJANGO_ENV` selects the environment, and deployment values are read from environment variables with django-environ.

**Rationale**: Plain Django settings (no custom importer), typed environment parsing, one explicit variable name per value, and every per-environment difference visible in one file.

**Implementation Pattern**:
```python
env = environ.Env()
ENVIRONMENT_NAME = env.str("DJANGO_ENV")  # required: no silent fallback
IS_DEPLOYED = ENVIRONMENT_NAME in ("Staging", "Production")
DEBUG = not IS_DEPLOYED
# Required when deployed; local environments fall back to a throwaway key.
SECRET_KEY = env.str("DJANGO_SECRET_KEY", default=local_default("..."))
```

**Environments** (`DJANGO_ENV`, required; a missing or unknown value fails at startup, and only `manage.py` falls back to Development for local commands):
- `Development`: Local development (file storage, CORS open, browsable API, API docs)
- `Testing`: Test configuration (in-memory storage, MD5 password hasher, port 5433). pytest always uses it
- `Staging`, `Production`: Deployed (S3 storage, JSON-only API, one trusted proxy, DEBUG off). `DJANGO_SECRET_KEY` and `DATABASE_URL` are required

**Key Pattern**: All configuration lives in `settings.py`; code reads `django.conf.settings`, never `os.environ`. Comma-separated variables go through `env_list`, which strips spaces around items.

### Service Locator Pattern

**Decision**: Implement a custom "poor man's service locator" for dependency injection.

**Location**: `locator.py` in the main project directory

**Purpose**:
- Allows swapping between real and fake services (especially useful for testing)
- Provides singleton management for services
- Enables easy provider replacement

**Usage Pattern**:
```python
# Define service in settings.py
MY_SERVICE = "path.to.MyServiceClass"


# Service class implementation
class MyServiceClass:
    service_name = "my_service"  # Required attribute


# Get service instance
service = ServiceLocator.get_service("my_service")
```

**Important**: Services must have a `service_name` attribute or ServiceNotRegisteredError will be raised.

### Timezone Handling

**Decision**: Custom middleware for timezone activation based on environment variable.

**Implementation**: `TimezoneMiddleware` in `middleware.py`

**Default Timezone**: Asia/Jerusalem (override with the `DJANGO_USER_TZ` environment variable, read once into `settings.USER_TZ`)

**Why Custom**: Allows runtime timezone configuration per deployment without code changes.

## Technology Stack Details

### Core Framework
- **Django**: pinned to one minor series in pyproject.toml
- **Python {{cookiecutter.python_version}}**: pinned in `.python-version`

### REST API Stack
- **Django REST Framework**: API framework. Its views are exempt from `LoginRequiredMiddleware` and authenticate with JWT instead
- **drf-spectacular**: OpenAPI 3.0 schema generation (Swagger/ReDoc)
- **djangorestframework-simplejwt**: JWT authentication with 30-day access tokens
- **drf-nested-routers**: Nested resource routing
- **django-filter**: Declarative filtering for APIs

### Database
- **PostgreSQL**: Only supported database
- **psycopg 3.2+**: Modern PostgreSQL adapter (psycopg3, not psycopg2)

### Package Management
- **uv**: Python, virtualenv and dependency management (`uv.lock` pins exact versions)
- **pyproject.toml**: Single source of truth for dependencies and tools
- **`[tool.uv] package = false`**: Project is an application, not a library

### Storage & Media
- **django-storages**: Pluggable storage backends
- **boto3**: AWS S3 integration
- **Environment-specific storage**:
  - Development: FileSystemStorage
  - Testing: InMemoryStorage
  - Staging/Production: S3Storage

### Development Tools
- **django-extensions**: Management command enhancements
- **django-querycount**: Query performance monitoring with thresholds (50/200 queries)
- **ruff**: Linting and formatting (line length: 88)
- **pytest**: Testing framework

### Admin Enhancements
- **django-import-export**: Bulk import/export in Django admin

### Production Serving
- **Gunicorn**: WSGI server with 180s timeout
- **nginx**: Static file serving (via docker-compose setup)
- **Heroku Option**: whitenoise for static files when deploying to Heroku

### Security & CORS
- **django-cors-headers**: CORS middleware
- **Environment-specific CORS**:
  - Development: `CORS_ALLOW_ALL_ORIGINS = True`
  - Staging/Production: `CORS_ALLOW_ALL_ORIGINS = False` (explicit origins required)

## Deployment Strategies

### Multi-Environment Support

The project supports three deployment targets with different configurations:

#### 1. Local Development (Docker Compose)
- **Command**: `docker-compose up --build`
- **Components**:
  - PostgreSQL 16 (port 5433)
  - Django app (behind nginx)
  - nginx (port 8000)
- **Auto-setup**: Creates superuser (admin/admin) automatically
- **Storage**: Local filesystem
- **Database**: PostgreSQL in Docker container

{%- if cookiecutter.heroku_app_name|length %}

#### 2. Heroku Deployment
- **Special middleware**: WhiteNoiseMiddleware for static files
- **SSL**: Force HTTPS redirect via `SECURE_PROXY_SSL_HEADER` and `SECURE_SSL_REDIRECT`
- **CI/CD**: GitHub Actions auto-deploys on push to master/main
- **Requirements**: `HEROKU_API_KEY` secret in GitHub
{%- endif %}

{%- if cookiecutter.is_aws_app %}

#### 3. AWS Deployment (ECS)
- **Components**:
  - ECS task definitions
  - Custom Dockerfile for ECS
  - CodePipeline integration (optional)
- **Storage**: S3 via django-storages
- **CI/CD**: Can trigger CodePipeline from GitHub Actions (commented out by default)
{%- endif %}

### Docker Implementation Details

**Dockerfile** (`ecs/Dockerfile`):
1. Uses the official Python slim image (tag kept equal to `.python-version` by a test)
2. Copies the pinned uv binary from its official image
3. Installs the locked runtime dependencies (`uv sync --locked --no-dev`) into `/opt/venv`, in a cached layer
4. Needs no compiler or libpq: `psycopg[binary]` ships wheels
5. Runs collectstatic during build

**Docker Compose Features**:
- Volume mounts for hot reloading (`.:/srv/app`)
- Shared static/media volumes between app and nginx
- Health check for PostgreSQL
- Auto-runs migrations, creates superuser, collects static on startup

## REST API Configuration

### Security Defaults
- **Authentication Required**: All endpoints require authentication by default
- **JWT Authentication**: Using djangorestframework-simplejwt
- **Access Token Lifetime**: 30 days (consider shortening for production)
- **Throttling**: Enabled in Staging/Production with `NUM_PROXIES: 1` for X-Forwarded-For handling

### Pagination
- **Default Pagination**: `PageNumberPagination`
- **Page Size**: 30 items per page

### Filtering
- **Default Backend**: `DjangoFilterBackend`
- **Pattern**: Prefer custom `filterset_class` over view-level filtering

### API Documentation
- **Schema Format**: OpenAPI 3.0 via drf-spectacular
- **Endpoints**: Swagger UI and ReDoc available
- **Requirement**: Use `@extend_schema` for custom actions

### Response Formats
- **Development**: JSON + Browsable API
- **Staging/Production**: JSON only (browsable API disabled for performance)

## Query Performance Monitoring

**Tool**: django-querycount middleware

**Thresholds**:
- Medium: 50 queries
- High: 200 queries
- Minimum time to log: 0ms
- Minimum query count to log: 5

**Best Practice**: Always use `select_related()` and `prefetch_related()` in admin and API views.

## CI/CD Pipeline

### GitHub Actions Workflow

**Triggers**: Pull requests, and pushes to master/main/prod

**Test Job**:
1. Sets up uv (Python from `.python-version`) and runs `uv sync --locked`
2. PostgreSQL 18 service container
3. Lints and format-checks with ruff
4. Runs `manage.py check`, a missing-migrations check and migrations
5. Runs pytest with the Testing configuration

**Deploy Job** (conditional):
{%- if cookiecutter.heroku_app_name|length %}
- **Heroku**: Auto-deploys from master/main after tests pass
- **Required Secrets**: `HEROKU_API_KEY`
{%- endif %}
{%- if cookiecutter.is_aws_app %}
- **AWS**: CodePipeline trigger available (commented out, requires manual setup)
- **Required Secrets**: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
{%- endif %}

## Common Patterns & Conventions

### Settings Organization
- **DJANGO_APPS**: Built-in Django apps
- **THIRD_PARTY_APPS**: External packages
- **{PROJECT_NAME}_APPS**: Project-specific apps
- **Pattern**: Always group apps by category

### Middleware Order (Important)
1. SecurityMiddleware
{%- if cookiecutter.heroku_app_name|length %}
2. WhiteNoiseMiddleware (must be #2 for Heroku static file serving)
{%- endif %}
3. SessionMiddleware
4. CorsMiddleware (early for CORS headers)
5. CommonMiddleware
6. CsrfViewMiddleware
7. AuthenticationMiddleware
8. LoginRequiredMiddleware
9. MessageMiddleware
10. XFrameOptionsMiddleware
11. ContentSecurityPolicyMiddleware (report-only policy, see Security Considerations)
12. TimezoneMiddleware (custom)
13. QueryCountMiddleware (last for accurate counting)

### Environment Variables

**Required**:
- `DJANGO_ENV`: Development/Testing/Staging/Production (`manage.py` alone defaults to Development)
- `DATABASE_URL`: PostgreSQL connection string (staging and production; local environments default to the compose database)
- `DJANGO_SECRET_KEY`: Django secret key (staging and production)
- `S3_STORAGE`: S3 bucket name (staging and production)

**Optional**:
- `DJANGO_ALLOWED_HOSTS`: Comma-separated list
- `DJANGO_CORS_ALLOWED_ORIGINS`: Comma-separated origins
- `DJANGO_CSRF_TRUSTED_ORIGINS`: Comma-separated origins
- `DJANGO_USER_TZ`: Timezone string (default: Asia/Jerusalem)
- `DJANGO_MEDIA_ROOT`: Media files path
- `DJANGO_CSP_REPORT_URI`: Where browsers send Content Security Policy violation reports
- `DJANGO_SECURE_HSTS_SECONDS`: HSTS max-age for staging and production (empty or unset: 0, off)
- `DJANGO_SECURE_SSL_REDIRECT`: Redirect http to https in staging and production (true/false, 1/0, yes/no, on/off; empty or unset: `SSL_REDIRECT_DEFAULT` in settings.py). Any other value fails at startup

### Python Version
- `.python-version` pins the interpreter (uv, CI and Heroku read it); `requires-python` in pyproject.toml allows that minor series only
- The `FROM` tag in `ecs/Dockerfile` must match `.python-version`; a test fails if they differ

## Security Considerations

### Production Security Settings
- `DEBUG = False` in Staging/Production
- `CORS_ALLOW_ALL_ORIGINS = False` (must explicitly set allowed origins)
- LoginRequiredMiddleware enabled: non-API views need a session login unless decorated with `login_not_required`
- DRF API views are exempt from that middleware (DRF opts every APIView out), so `DEFAULT_PERMISSION_CLASSES` (`IsAuthenticated`, via JWT) is their only guard: a view with `permission_classes = [AllowAny]` is fully public
- Content Security Policy in report-only mode (`SECURE_CSP_REPORT_ONLY = {"default-src": [CSP.SELF]}`): browsers log violations without blocking. Set `DJANGO_CSP_REPORT_URI` to collect the reports, tighten the policy, then move it to `SECURE_CSP` to enforce. Swagger UI and ReDoc load assets from a CDN, so they report violations
- CSRF protection enabled
- Clickjacking protection enabled
- Secure-only session and CSRF cookies
- `X-Forwarded-Proto` is trusted in staging and production (`SECURE_PROXY_SSL_HEADER`): the app must only be reachable through the load balancer or router that sets it
- HSTS and the http-to-https redirect are opt-in (`DJANGO_SECURE_HSTS_SECONDS`, `DJANGO_SECURE_SSL_REDIRECT`). `/health_check` is exempt from the redirect, for load balancer checks over http. HSTS covers this host only: set `SECURE_HSTS_INCLUDE_SUBDOMAINS` or `SECURE_HSTS_PRELOAD` in settings.py to extend it
- `check --deploy` warnings are silenced only for the opt-ins left off, so `manage.py check --deploy` reports nothing

### Secret Management
- Never commit secrets to version control
- Read secrets from environment variables with the `env` reader in `settings.py`
- Document all required secrets in README.md

### Admin Security
- Readonly fields for sensitive data
- Permission checks in admin actions
- QuerySet filtering to limit user access
- Avoid exposing properties in list_display unless select_related

## Known Patterns & Gotchas

### Database Port Differences
- **Local development**: Port 5432 (host or within container)
- **Testing configuration**: Port 5433 (assumes docker-compose is running)
- **Reason**: Avoids port conflicts when running tests against docker-compose database

### Storage Backend Confusion
Storage is environment-dependent:
- Check `DJANGO_ENV` to know which storage backend is active
- Testing uses InMemoryStorage (files won't persist)
- Development uses FileSystemStorage (media in `data/media/`)
- Staging/Production use S3Storage (requires S3_STORAGE env var)

### Ruff Configuration
- Line length: 88 (matches Black)
- E501 (line too long) can be ignored by uncommenting in pyproject.toml
- Always run `ruff check .` before committing

### Django Admin Import/Export
This project includes django-import-export:
- Create Resource classes for each model you want to import/export
- Useful for bulk data operations in admin
- Refer to django-import-export documentation for implementation details

## Future Considerations

### When Adding New Services
1. Define import string in settings.py (uppercase)
2. Create service class with `service_name` attribute
3. Use `ServiceLocator.get_service('service_name')` to retrieve
4. Consider providing fake implementation for testing

### When Adding New Apps
1. Add to `{PROJECT_NAME}_APPS` list in settings.py
2. Follow lowercase_with_underscores naming for directories
3. Register models in app's admin.py
4. Create tests in app's tests directory

### When Changing Configuration
1. Read the value in settings.py with the `env` reader (`env.str`, `env_list`, `env.db`, ...)
2. Document in README.md
3. Update docker-compose.yml environment section
4. Add to example .env documentation

### When Adding Dependencies
1. Use `uv add <package>` (runtime) or `uv add --dev <package>` (dev)
2. Commit the updated uv.lock
3. Consider environment-specific dependencies (e.g., whitenoise for Heroku)

## Performance Best Practices

### Database Queries
- Override `get_queryset()` in admin and viewsets
- Use `select_related()` for foreign keys
- Use `prefetch_related()` for many-to-many and reverse foreign keys
- Monitor with QueryCountMiddleware (watch for >50 queries)

### Static Files
- Use nginx to serve static files in production
- Run `collectstatic` during deployment
- Consider CDN for static files in high-traffic scenarios

### API Performance
- Keep page size reasonable (default: 30)
- Use filtering to reduce dataset size
- Consider caching for read-heavy endpoints
- Disable browsable API in production (already configured)

## Maintenance Notes

### Dependency Updates
- `pyproject.toml` holds lower bounds only; `uv.lock` pins the exact versions
- The PostgreSQL image is set in docker-compose.yml; CI uses the same image (enforced by the template's tests)
- Regularly update dependencies via `uv lock --upgrade` (Dependabot also opens PRs)

### Testing
- Default test command: `uv run pytest` (pyproject.toml selects the Testing configuration)
- Uses Testing configuration (fast password hasher)
- Requires PostgreSQL service running
- GitHub Actions provides PostgreSQL 16 service container
