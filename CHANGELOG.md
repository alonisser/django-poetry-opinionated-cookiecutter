12.12.26
* Generated projects default to Python 3.15 and Django 6.1. The `python_version` and `django_version` options pick other versions (MAJOR.MINOR, Django 6.0 or later)
* uv replaces poetry: generated projects ship `uv.lock` (locked at bake time), and ruff lints and formats
* django-environ replaces django-configurations, in one `settings.py`
* Report-only Content Security Policy, `LoginRequiredMiddleware`, and secure-only cookies in Staging and Production; `manage.py check --deploy` is clean
* Postgres 18 in docker-compose and CI
* Hardened GitHub Actions: pinned actions, least-privilege permissions, timeouts, and Dependabot for uv, Docker and Actions
* The generated project's agent doc is `AGENTS.md` (`CLAUDE.md` points to it); `KNOWLEDGEBASE.md` is merged into it

Migrating an existing generated project:
* `DJANGO_CONFIGURATION` becomes `DJANGO_ENV`, with the same values (`Development`, `Testing`, `Staging`, `Production`). `DJANGO_SETTINGS_MODULE` stays `<project>.settings`
* `DJANGO_ENV` is required by wsgi/asgi: set it on every deployment. Only `manage.py` defaults to `Development`
* Staging and Production require `DJANGO_SECRET_KEY` and `DATABASE_URL`; there are no fallback values
* `USER_TZ` becomes `DJANGO_USER_TZ`
* New optional variables: `DJANGO_CSP_REPORT_URI`, `DJANGO_SECURE_HSTS_SECONDS` and `DJANGO_SECURE_SSL_REDIRECT` (on by default only for Heroku)
* Deployments must serve https: session and CSRF cookies are now secure-only
* Staging and Production trust `X-Forwarded-Proto`: keep the app reachable only through the load balancer or router
* `DJANGO_SECURE_SSL_REDIRECT` and `DJANGO_SECURE_HSTS_SECONDS` must parse (e.g. `true`/`false`, an integer); a bad value fails at startup
* Non-API views need a login unless decorated with `login_not_required`
* The AWS deploy job is live (it was commented out) and authenticates with GitHub OIDC instead of AWS key secrets. Once the `AWS_DEPLOY_ROLE_ARN`, `AWS_REGION` and `AWS_PIPELINE_NAME` repository variables are set, every push to prod starts the CodePipeline. The role's trust policy must pin `token.actions.githubusercontent.com:sub` to the repo's prod ref
* Replace `poetry install` / `poetry run` with `uv sync` / `uv run`: move dependencies to `[project]` and `[dependency-groups]`, delete `[tool.poetry]` and `poetry.lock`, and run `uv lock`
* Postgres 18: docker-compose mounts `./data/postgres` at `/var/lib/postgresql` (versioned data directories). A database from an older major does not carry over: `pg_dump` it first and restore it into the new container

12.4.23
* Fixing docker image to be cachable correctly
* Update dependencies
* Django 4.2 new storages format in settings
* Better testing setup