# Plan: Modernize template to Python 3.15, uv, Django 6.1, a maintained settings library, and hardened CI

Status: IMPLEMENTED in steps 2 to 8 (PRs #66 to #73). T21's real-repo checks are still open; see **Outcome**. Research date: 2026-12-12. The user's decisions are recorded in the **Decision log** (after Research findings); later changes are marked there and in **Outcome**.

## Outcome (2026-12-12)

| Step | PR | Tasks |
|---|---|---|
| 2 | #66 | T00, T03 to T06 |
| 3 | #67 | T07, T08 |
| 4 | #68 | T09 |
| 5 | #69 | T10 to T14 |
| 6 | #70 | T15 |
| 7 | #71 | T16, T17, T18, T22 |
| 8 | #72, #73 | T19 (#72), T20 (#73) |

**Where the result differs from the plan:**

| Planned | Shipped | Why |
|---|---|---|
| A `settings/` package with one module per environment, selected by `DJANGO_SETTINGS_MODULE` (D1) | One `settings.py`. `DJANGO_ENV` (Development, Testing, Staging, Production) selects the environment, and per-environment differences key off `IS_TESTING` / `IS_DEPLOYED` | The user preferred one file. `DJANGO_CONFIGURATION` could not be reused as the selector, because pytest-django treats it as django-configurations' variable |
| Deployments keep local defaults | Fail closed: wsgi/asgi refuse to start without `DJANGO_ENV` (only `manage.py` defaults to Development). Staging and Production require `DJANGO_SECRET_KEY` and `DATABASE_URL`, and an unparseable security flag fails at startup | The user rejected a silent Development default |
| Django pinned with `Django>=6.1.4,<6.2` | Same pin, in the generated `pyproject.toml` only; Django is not a cookiecutter option | The user wanted to add Django versions to the test matrix, not to generation |
| Template CI reads the root `.python-version`, with no hard-coded matrix | An explicit `python` x `django` matrix (one entry each today). The tests bake for the matrix Python; a Django entry other than the pin is swapped into the baked project with `uv add "Django>=X.Ya0,<X.Y+1"`. A test keeps the defaults in the matrix | The user asked for a matrix that new versions can be added to |
| Smoke tests run `migrate` on sqlite | `migrate` and the generated project's own pytest run on Postgres from `SMOKE_DATABASE_URL`: a `db` service in the template CI, and `docker compose up -d db` (new root `docker-compose.yml`, port 5434) locally. Skipped locally without it, failing in CI. The tests start no containers; Docker is only used to build the generated image | The user wanted CI and compose to provide the database, not the test code |
| `check --deploy` with dummy secrets | `check --deploy --fail-level WARNING` passes for Staging and Production. Secure session and CSRF cookies; `X-Forwarded-Proto` is trusted when deployed; HSTS (`DJANGO_SECURE_HSTS_SECONDS`) and the https redirect (`DJANGO_SECURE_SSL_REDIRECT`, on by default for Heroku) are opt-in, and their warnings are silenced only while they are off | Decided in step 8 review |
| `CLAUDE.md` stays a pointer to `AGENTS.md` (D7), with bake assertions on the agent docs | `CLAUDE.md` is removed, since Claude Code reads `AGENTS.md` natively. The agent-doc bake tests were dropped | The user's decision in #73 |
| A pre-generation hook validating versions | None; only `post_gen_project.py` (lock and Procfile) | With Django no longer an option, the hook had nothing left worth checking |
| The legacy pip-based tooling check | Removed in step 3 | Superseded by the uv tooling tests |

**Still open (T21):**
- `docker compose up --build` serving `/health_check` with 200 (manual, once).
- A generated project pushed to a real GitHub repo, with its CI green and one run per push. This needs the user's go-ahead to create the repo.
- The repo rename (Q6), as a separate step.

## Overview

The cookiecutter template (`{{cookiecutter.project_name}}/`) and the template repo itself (`hooks/`, `tests/`, `.github/`) move to:

- U1: Python 3.15 as the default for generated projects and for template tooling. **3.14 is an accepted fallback**, chosen at gate G1 by the criteria in D6.
- U2: uv instead of Poetry, for the generated project and for the template's own tooling. Ruff is the only linter/formatter. It is already the only one in use, but it is not wired into CI.
- U3: replace `django-configurations` with **django-environ** (decided), using one settings module per environment.
- U4: Django 6.1.x (latest is 6.1.4) and all other dependencies at their latest versions.
- U5: an end-to-end verification harness: bake, `uv sync`, lint, check, migrate, test, docker build, template tests, and CI.
- U6: a GitHub Actions cleanup in both repos: no duplicate runs, current action versions, and hardening.
- U7: repo hygiene and agent docs. Gitignore `.claude/agent-memory/`, merge `KNOWLEDGEBASE.md` into `AGENTS.md`, and modernize both with the `claude-md-management:claude-md-improver` skill.
- Also in scope from the interview: Postgres 18 (the newest on RDS), Django's built-in CSP in report-only mode, and the JWT vs `LoginRequiredMiddleware` check.

Note: `U#` is the user-task number. `T##` is a task in the breakdown below.

## Definition of Done

The template default is `python_version` = the G1 result: `3.15`, or `3.14` per D6. All checks run on a freshly baked project unless stated otherwise.

**Python and tooling (U1, U2)**
- [x] The G1 decision and the per-package table are recorded in this plan (D6).
- [x] `cookiecutter.json` `python_version` defaults to the G1 result. The unused `__min_python_version` is removed, and the upper bound (`__max_python_version`) is kept.
- [x] Inside a generated project, `.python-version` is the interpreter pin and CI reads it. The Docker `FROM python:X-slim` tag is checked against it by a drift test in the generated project.
- [x] The template repo root `.python-version` matches the G1 result. *Changed:* template CI runs an explicit `python` x `django` matrix, and a test keeps the template defaults in it (see Outcome).
- [x] No `poetry` string remains anywhere in the repo. Check: `grep -rni poetry . --exclude-dir=.git --exclude-dir=ai_plans` returns nothing, apart from a CHANGELOG entry and the repo name, if the user keeps the name (see Q6). The template tests' lists of retired terms also name it.
- [x] The generated `pyproject.toml` is PEP 621 `[project]` with `[dependency-groups] dev`. It has no `[tool.poetry]`, and `uv.lock` exists right after baking (from the post-gen hook). Baking fails with a clear message when uv or the network is unavailable.
- [x] `requirements-dev.txt` and `pytest.ini` are gone. The template's test tooling lives in a root `pyproject.toml` with its own `uv.lock`.
- [x] `uv run ruff check .` and `uv run ruff format --check .` pass on the baked project, and both run in the generated CI. The rule set includes at least `E,F,I,UP,B,DJ`. `target-version` is inferred from `requires-python`, not set separately.

**Settings library (U3)**
- [x] `django-configurations` is replaced by django-environ. *Changed:* one `settings.py` selected by `DJANGO_ENV`, not a `settings/` package (see Outcome). `DJANGO_CONFIGURATION` remains only in the CHANGELOG migration note and the tests' retired-terms lists.
- [x] Each environment loads and passes `manage.py check` in a characterization test. `wsgi.py` and `asgi.py` import cleanly under each environment. `asgi.py` is broken today.
- [x] Environment-variable names that deployments use today keep working: `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_CORS_ALLOWED_ORIGINS`, `DJANGO_MEDIA_ROOT`, `S3_STORAGE`. Any rename is listed in the CHANGELOG.
- [x] `USER_TZ` is defined once (`DJANGO_USER_TZ`, default `Asia/Jerusalem`), and the middleware reads it from settings.

**Dependencies (U4)**
- [x] `Django>=6.1.4,<6.2`. All direct dependencies are at the latest versions that resolve on 3.15.
- [x] `uv lock --python 3.15` resolves with wheels only for compiled dependencies: `uv sync --no-build` succeeds in `python:3.15-slim`.
- [x] `manage.py makemigrations --check --dry-run` is clean. Dead settings are removed (`USE_L10N`). Duplicated `MIDDLEWARE` and `REST_FRAMEWORK` blocks are defined once.
- [x] Every response carries a `Content-Security-Policy-Report-Only` header, and a test checks it.
- [x] Compose and CI use `postgres:18`, the newest major on Amazon RDS. This is re-checked at implementation time.
- [x] A JWT-authenticated API request returns 200, not a login redirect, and a test checks it (T22).

**Verification (U5)**
- [x] `uv run pytest` passes in the template repo: fast tests plus the smoke tests. The smoke tests run `uv sync --locked`, ruff, `check`, `check --deploy` (production settings), `migrate`, `pytest` (pytest-django), and `makemigrations --check`. `migrate` and pytest run on Postgres from `SMOKE_DATABASE_URL` (see Outcome).
- [x] `docker build -f ecs/Dockerfile .` succeeds on the baked project, and the image runs `python manage.py check` (`docker` marker).
- [ ] `docker compose up --build` serves `/health_check` with 200. This is a manual check, done once.
- [ ] Template CI and baked-project CI are both green on a real PR. Template CI is green on every PR (#66 to #73); the baked-project CI on a real repo is open (T21).

**CI (U6)**
- [x] Every workflow in both repos has workflow-level `permissions: contents: read`, with job-level elevation only where needed.
- [x] Every `actions/checkout` sets `persist-credentials: false`, and every job has `timeout-minutes`.
- [x] Every action reference is pinned to a full commit SHA with a `# vX.Y.Z` comment. No `pull_request_target`. No `${{ github.event.* }}` interpolated inside `run:`.
- [x] Dependabot covers the `github-actions` and `uv` ecosystems in both repos.
- [x] `tests/test_workflows.py` enforces these rules on the template workflows and on the baked project's workflows. No extra lint tools are added (Q12).
- [ ] One push to a PR branch produces exactly one workflow run per workflow. This is verified with `gh run list` (see Verification plan). Verified for the template repo on #73's pushes; open for a baked project (T21).

**Hygiene and agent docs (U7)**
- [x] `.claude/agent-memory/` is in the root `.gitignore` and in the generated project's `.gitignore`.
- [x] The generated project has no `KNOWLEDGEBASE.md`, and `AGENTS.md` is the single agent doc, modernized with `claude-md-management:claude-md-improver`. *Changed:* there is no `CLAUDE.md` (Claude Code reads `AGENTS.md` natively), and the agent-doc bake assertions were dropped (see Outcome).
- [x] The README title and description no longer say "poetry". The repo rename is a separate step.

## Current state inventory

### Template repo (root)

| File | Today | Issue |
|---|---|---|
| `cookiecutter.json` | `python_version: "3.13"`; derived `__max_python_version` (used) and `__min_python_version` (unused) | Disagrees with root `.python-version` and CI (3.14). Not SSOT. |
| `.python-version` | `3.14` | |
| `requirements-dev.txt` | pytest>=9, pytest-cookies>=0.7, cookiecutter>=2.6 (pip) | |
| `pytest.ini` | testpaths, `smoke` marker | |
| `hooks/post_gen_project.py` | Removes `Procfile` when there is no Heroku app | No lock generation, so a fresh project has no lockfile and `ecs/Dockerfile` (`COPY poetry.lock`) fails until the user locks. |
| `tests/conftest.py`, `tests/test_bake.py` | Bake, rendered-tags check, Procfile hook | `test_bake` asserts `test_project/settings.py`. Changes to `settings/base.py` with the django-environ settings package. |
| `tests/test_smoke.py` | `poetry env use` + `poetry install` + `manage.py check`; skipped if poetry is missing | Only runs `check`. |
| `.github/workflows/test-template.yml` | `on: pull_request`, setup-python@v5 with matrix `["3.14"]`, pip + Poetry install script | Unpinned majors, no permissions, no timeout, no concurrency. |
| `.github/dependabot.yml` | `pip` on `/{{cookiecutter.project_name}}` | No github-actions, and the template tooling is not covered. |
| `README.md`, `CHANGELOG.md` | Poetry and django-configurations narrative | |

### Generated project (`{{cookiecutter.project_name}}/`)

- **`pyproject.toml`**
  - `[tool.poetry]`, `package-mode = false`.
  - python `>={{python_version}},<{{__max_python_version}}`.
  - Dependencies:
    - Django ^6.0.1
    - django-configurations ^2.5.1
    - dj-database-url ^3.1.0
    - djangorestframework ^3.16.1
    - django-filter ^25.2
    - django-extensions ^4.1
    - django-import-export ^4.4.0
    - django-storages ^1.14.6
    - Pillow ^13.0.0
    - django-cors-headers ^4.9.0
    - django-querycount ^0.8.3
    - gunicorn ^24.1.1
    - djangorestframework-simplejwt ^5.5.1
    - psycopg ^3.3.2 (not the binary build, so it needs libpq)
    - drf-nested-routers ^0.95.0
    - drf-spectacular ^0.29.0
    - boto3 >=1.42.36
    - whitenoise, only if Heroku is used
  - Dev dependencies: pytest ^9.0.2, ruff ^0.14.14.
  - `[tool.ruff] line-length = 88`.
  - Build backend: poetry-core.
- **`.python-version`**: `{{cookiecutter.python_version}}`.
- **`ecs/Dockerfile`**
  - `FROM python:{{python_version}}-slim-bookworm`.
  - apt installs gcc and libpq-dev, then `pip install poetry`.
  - `COPY poetry.lock pyproject.toml`, then `poetry install` into the system Python.
  - Then `COPY .` and `collectstatic`.
- **`docker-compose.yml`**
  - `nginx`, `postgres:17` and `web`.
  - `web` bind-mounts `.:/srv/app`. Any `.venv` under `/srv/app` in the image would be hidden by the mount.
  - `web` sets `DJANGO_CONFIGURATION=Development`.
- **`ecs/buildspec.yml`**
  - `runtime-versions: python: "{{python_version}}"`. The build only runs docker, and whether CodeBuild has 3.15 is [Need to check].
- **`.github/workflows/ci.yml`**
  - `on: [push, pull_request]` plus an `if:` that only filters dependabot pushes. A PR branch push therefore runs twice.
  - Job container `python:X-bookworm`, then apt gcc/libpq, then the Poetry install script, then `manage.py test`.
  - Env `DJANGO_CONFIGURATION: Testing`.
  - Optional Heroku deploy with `akhileshns/heroku-deploy@v3.14.15`.
  - A commented-out AWS block using `zulhfreelancer/aws-codepipeline-action@v1.0.7`, which runs on node12 and is abandoned.
  - No lint step, no permissions per job, no timeout.
  - Workflow-level permissions include `security-events: write`, which nothing uses.
- **`.github/dependabot.yml`**: pip only, cooldown 7 days.
- **Settings**: `{{slug}}/settings.py` defines `Base(Configuration)` with Development → Testing, Staging and Production subclasses.
  - Values used: `values.Value` (including `environ_name="S3_STORAGE"`), `values.ListValue`, `values.DatabaseURLValue`.
  - Also has `USE_L10N` (removed in Django 5.0) and Django 4.1 doc links.
  - The `REST_FRAMEWORK` and `MIDDLEWARE` blocks are copied verbatim in Staging and Production (an SSOT violation).
- **Entry points and related code**:
  - **`manage.py`**:
    - Calls `configurations.setup()` behind a buggy guard: `sys.argv[0].find('django_test_manage.py')` is truthy when the string is not found.
    - Calls `configurations.management.execute_from_command_line`.
  - **`wsgi.py`**: `configurations.wsgi`.
  - **`asgi.py`**: uses `django.core.asgi` directly. That is a bug: configurations are never installed, so it would raise ImproperlyConfigured.
  - **`urls.py`**: reads `settings.CONFIGURATION` to gate the schema URLs.
  - **`locator.py`**: reads the `DJANGO_CONFIGURATION` env var.
  - **`middleware.py`**: reads the `USER_TZ` env var directly, while `settings.USER_TZ` reads `DJANGO_USER_TZ`. These are two sources for one concept.
- **Docs**:
  - `README.md` describes the Poetry workflow.
  - `AGENTS.md` says "poetry-based project … Never use `uv`" and refers to `make init-dev`, but there is no Makefile.
  - `KNOWLEDGEBASE.md` covers django-configurations, Poetry and "Python 3.12+". It also says the env var is `SECRET_KEY`, but the code reads `DJANGO_SECRET_KEY`.
  - `CLAUDE.md` only points to AGENTS.md.
- **Lint/format tooling found**: ruff only. There is no black, isort, flake8 or pre-commit. There is also no Makefile and no test suite: `manage.py test` currently runs 0 tests.

## Research findings

Each finding is dated with its release, commit or page date. Everything was checked on 2026-12-12.

### Python 3.15

- 3.15.0 final came out 2026-10-09. The latest release is 3.15.3 (2026-12-08). Source: https://www.python.org/api/v2/downloads/release/
- Docker Hub has `python:3.15-slim` (trixie), `3.15-slim-trixie` and `3.15-slim-bookworm`, updated 2026-12-09 to 2026-12-11. Source: https://hub.docker.com/_/python?tab=tags&name=3.15
- uv can install it: python-build-standalone release 20261211 ships cpython 3.15.3. Source: https://github.com/astral-sh/python-build-standalone/releases/tag/20261211
- actions/setup-python v7.1.0 (2026-10-22) has 3.15.0 to 3.15.3 in its manifest. Source: https://github.com/actions/python-versions
- astral-sh/setup-uv v10.4.2 (2026-12-03) reads `.python-version` when no `python-version` input is given.

### Django

- Latest is **6.1.4** (2026-12-02). Django 6.0 came out 2025-12-03 and 6.1 on 2026-08-05.
- **Python 3.15 is supported only from Django 6.1.3.** Django 6.0 supports 3.12 to 3.14, and 5.2 LTS supports 3.10 to 3.14. Source: https://docs.djangoproject.com/en/dev/faq/install/
- Django 6.1 mainstream support ends 2027-04 and extended support ends 2027-12. Source: https://docs.djangoproject.com/en/6.1/releases/6.1/

Breaking changes that touch the template's code:

| Change | Version | Impact on template |
|---|---|---|
| `USE_L10N` removed | 5.0 | `settings.py:155` sets a dead setting. Remove it. |
| `DEFAULT_FILE_STORAGE` and `STATICFILES_STORAGE` removed | 5.1 | Already on `STORAGES`. No action. |
| `DEFAULT_AUTO_FIELD` defaults to BigAutoField | 6.0 | The explicit setting is now redundant. Optional removal. |
| Minimum Python 3.12; psycopg ≥3.1.12; PostgreSQL ≥14 | 6.0 | OK. |
| `forms.URLField` assumes https | 6.0 | Not used. |
| Built-in CSP (`ContentSecurityPolicyMiddleware`, `SECURE_CSP`) | 6.0 | Opportunity. Out of scope unless the user wants it (Q8). |
| PostgreSQL ≥15 | 6.1 | Compose and CI use `postgres:17`. OK. |
| `MAILERS` replaces `EMAIL_*` (those are deprecated) | 6.1 | The template sets no email settings, but django-configurations breaks on `MAILERS` (#416). |

Release notes: https://docs.djangoproject.com/en/6.0/releases/6.0/ and https://docs.djangoproject.com/en/6.1/releases/6.1/

### Settings-library candidates (U3)

#### django-configurations

Source: https://github.com/jazzband/django-configurations

- Last release 2.5.1. PyPI shows the upload on 2024-03-27; the GitHub release is dated 2023-11-30.
- Declared support: Django ≤5.0 and Python ≤3.12. The last master commit was 2024-11-18, and its tox file goes to Django 5.1 and Python 3.13.
- Known breakages:
  - #413 (2026-04-15): parallel tests fail on Django 6 with Python 3.14+, because Values can't be pickled under forkserver.
  - #416 (2026-10-29): Django 6.1 `MAILERS` raises ImproperlyConfigured.
  - The fix PRs #414 (2026-10-15) and #415 (2026-10-22) are open and not merged.
- Jazzband is shutting down. It was announced 2026-03-14, transfers run until December 2026, and Django Commons is the suggested home. Sources: https://jazzband.co/news/2026/03/14/sunsetting-jazzband and https://jazzband.co/news/2026/03/14/wind-down-plan
- The transfer is not settled. https://github.com/jazzband/help/issues/447 (opened 2026-10-12) shows no agreed successor, and `django-commons/django-configurations` returns 404.

#### django-configurator

Source: https://github.com/UhuruTechnology/django-configurator. PyPI: `django-configurator`.

- It is a port of django-configurations, not a GitHub fork. The import package is renamed to `dj_configurator`, and the README says to search-and-replace `configurations` with `dj_configurator`.
- Latest release 1.3.1 on 2025-08-15, which is also the last commit. 2 stars, 1 contributor, BSD-3.
- Classifiers: Django 4.1 to 5.2, and Python up to 3.13. The two research passes disagreed on the lower bound (3.9 vs 3.10).
- Django 6.x and Python 3.14/3.15 are not declared.
- CI only triggers on pull_request, and the Actions API shows 0 runs.
- API is 1:1:
  - `Configuration` and `values.*` (Value, ListValue, DatabaseURLValue, SecretValue, …).
  - `environ_prefix="DJANGO"`, so the DJANGO_ prefix behaves the same.
  - `setup()`, `management.execute_from_command_line`, `wsgi.get_wsgi_application`, `asgi.get_asgi_application`.
  - The `DJANGO_CONFIGURATION` env var and `settings.CONFIGURATION`.
- Whether it carries the same #413 and #416 bugs (same code lineage) is [Need to check]. T02 checks it.

#### django-environ

Source: https://github.com/joke2k/django-environ

- Latest release 0.14.0 on 2026-06-18. 3.1k stars, about 99 contributors, MIT.
- Declares Django 2.2 to 6.0 and Python 3.9 to 3.14. Its tox tests py312 to py314 against django60.
- Django 6.1 and Python 3.15 are not declared. It is pure Python, so the risk is low; [Need to check].
- Last commit 2026-11-30 (docs). The scheduled CI on develop failed on every run from 2026-12-06 to 2026-12-12, so maintenance is patchy.
- API:
  - `environ.Env(VAR=(cast, default))`.
  - `env.str`, `env.bool`, `env.list`, and `env.db_url` (alias `env.db`).
  - `Env.read_env()`.
  - An `Env.prefix` attribute exists in the code but is not in the docs [Need to check].
- It has no class-based configuration, no `DJANGO_CONFIGURATION`, and no importer or `setup()`.

#### Other options

- **django-classy-settings** 3.0.7 (2024-10-16): a different API, so it was not considered further.
- **Other forks**: the 2026 forks of django-configurations by radiac, Fire162, bkmgit, RJPercival and others have 0 stars and do not publish to PyPI. radiac's fork is the source of PR #414.
- **No import-compatible drop-in**: no maintained package keeps the `configurations.*` import path.

### Dependencies on Python 3.15 and Django 6.1

PyPI JSON, latest version and date.

**Packages with compiled extensions (all have cp315 wheels)**

| Package | Version | Date |
|---|---|---|
| psycopg (pure) / psycopg-binary | 3.3.10 | 2026-12-08 |
| psycopg2-binary (not used) | 2.9.13 | |
| Pillow | 13.0.0 | 2026-10-16 |
| cryptography (transitive via simplejwt[crypto] if enabled) | 51.0.1 | |
| coverage | 7.18.0 | |
| pydantic-core (not used) | | |

**Declares Python 3.15 / Django 6.1**

| Package | Version | Date | Declares |
|---|---|---|---|
| djangorestframework | 3.18.3 | 2026-10-06 | Django 5.2 to 6.1 |
| ruff | 0.17.7 | 2026-12-10 | target-version up to py315 |
| django-debug-toolbar (optional) | 9.0.0 | | |

**Classifiers stop before 3.15** (pure Python, so they probably work; [Need to check] in T01)

| Package | Version | Date | Classifiers |
|---|---|---|---|
| gunicorn | 27.0.1 | 2026-11-12 | up to 3.13 |
| boto3 | 1.44.23 | 2026-12-10 | up to 3.14 |
| whitenoise | 6.12.0 | | Django ≤6.0, Python ≤3.14 |
| django-cors-headers | 4.9.0 | 2025-09-18 | Django ≤6.0, Python ≤3.14 |
| dj-database-url | 3.1.2 | 2026-02-19 | Python ≤3.14 |
| pytest-django (if adopted) | 4.14.0 | | Django ≤6.0 |
| cookiecutter | 2.7.1 | 2026-03-04 | Python ≤3.14 |

**Stale (risk)**

| Package | Version | Date | Classifiers |
|---|---|---|---|
| django-storages | 1.14.6 | 2025-04-02 | Django ≤5.1, Python ≤3.12 |
| django-extensions | 4.1 | 2025-04-11 | Django ≤5.2, Python ≤3.13 |
| pytest-cookies | 0.7.0 | 2023-03-22 | Python ≤3.11; effectively unmaintained |

**Not researched** ([Need to check], resolved by T01): django-filter, django-import-export, django-querycount, djangorestframework-simplejwt, drf-nested-routers, drf-spectacular.

### uv and ruff

- **uv** 0.13.15 (2026-12-12). Source: https://github.com/astral-sh/uv/releases
- **Docker pattern from the uv docs**:
  - `COPY --from=ghcr.io/astral-sh/uv:<pinned> /uv /uvx /bin/`.
  - Environment: `UV_COMPILE_BYTECODE=1`, `UV_LINK_MODE=copy`, `UV_NO_DEV=1`.
  - Dependency layer first: `uv sync --locked --no-install-project` with a cache mount and bind mounts of `uv.lock` and `pyproject.toml`. Then `COPY .`.
  - A multi-stage build is optional.
  - Source: https://docs.astral.sh/uv/guides/integration/docker/
- **Dependency groups**: `[dependency-groups]` (PEP 735) is the standard way. The `dev` group syncs by default, and `tool.uv.dev-dependencies` is on track to be deprecated. Source: https://docs.astral.sh/uv/concepts/projects/dependencies/
- **Build backend**: `uv_build` is for pure-Python packages only and is not needed here, because the project is not packaged.
- **ruff** 0.17.7: `ruff format` replaces Black, and `ruff check` with `I` replaces isort and flake8. It infers `target-version` from `requires-python`. Source: https://docs.astral.sh/ruff/faq/ and https://docs.astral.sh/ruff/settings/

### GitHub Actions (U6)

**Action versions** (gh api, 2026-12-12). All run on node24.

| Action | Latest | Release date | Commit SHA |
|---|---|---|---|
| actions/checkout | v7.0.1 | 2026-07-20 | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| actions/setup-python | v7.1.0 | 2026-10-22 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| astral-sh/setup-uv | v10.4.2 | 2026-12-03 | `36300bab3f61b84e19f32b6bd26b7897f3c7e951` |
| actions/cache | v6.1.0 | 2026-06-26 | `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` |
| docker/setup-buildx-action | v4.4.1 | | `f87e5991a6d7451dcb8d9637bfbc97413f497069` |
| docker/build-push-action | v7.4.0 | | `c3c9e263c25d99ce0380d002d59b67737d91b0dc` |
| docker/login-action | v4.8.0 | | `8aa5831fb8d48d8f76594c7ddde61ae58019f550` |
| docker/metadata-action | v6.2.0 | | `dc802804100637a589fabce1cb79ff13a1411302` |
| step-security/harden-runner | v2.24.0 | 2026-12-02 | `a0aec960f8e7f7f2a0335a089fb53d28a4bedeab` |
| akhileshns/heroku-deploy | v3.15.15 | 2026-04-14 | `1b080913896a5d6d44a18e9e208f8eb1fee9b0f7` |
| zulhfreelancer/aws-codepipeline-action | v1.0.7 | 2020 | (not pinned) |

- setup-uv has no floating major tag, so SHA pinning is mandatory there.
- `actions/cache` is not needed, because setup-uv defaults `enable-cache: auto`.
- heroku-deploy has no `v3` floating tag and 83 open issues.
- zulhfreelancer/aws-codepipeline-action is **node12 and abandoned**. Replace it.
- **Node 20 is gone from runners** as of 2026-09-23. Source: https://github.blog/changelog/2026-09-24-node-20-is-no-longer-available-in-github-actions/
- **`ubuntu-latest` is now Ubuntu 26.04**, after a rollout from 2026-10-19 to 2026-11-19. Source: https://github.blog/changelog/2026-09-17-ubuntu-26-generally-available-and-latest-migration/
- **fkirc/skip-duplicate-actions**:
  - v5.3.3 (2026-12-06), node24. Last commit 2026-12-03.
  - Releases come in bursts: there was a gap of about 3 years between v5.3.1 (2023) and v5.3.2 (2026-07).
  - The floating `v5` tag is not on v5.3.3.
  - Open issue #350 (2025-04-28): "push and pull_request duplicates not respected", which is exactly our case. 29 open issues.
- **Built-in de-duplication**: `concurrency:` with `cancel-in-progress`. Source: https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency
  - Narrowing triggers to "push only on the default branch, pull_request for everything else" is a common convention, not a documented GitHub recommendation [Need to check].
- **Dependabot**:
  - The `uv` ecosystem has been GA since 2025-03-13, with security updates since 2025-12-16. Source: https://github.blog/changelog/2025-03-13-dependabot-version-updates-now-support-uv-in-general-availability/
  - Whether it updates `uv.lock` is [Need to check].
  - It bumps SHA pins and their `# vX` comments (2022-10-31 changelog).
  - The `cooldown` option exists (2025-07-01), and a default 3-day cooldown applies since 2026-07-14.
  - Renovate also supports `uv.lock`.
- **zizmor** v1.33.1 (2026-11-22).
  - zizmorcore/zizmor-action v0.9.2 is at SHA `1b4550e929643b8b26a62303c6bd64814271a4f1`.
  - It is still in early development. Use `advanced-security: false` to make it fail the job. It can also run as `uvx zizmor`.
- **actionlint** v1.7.12 (2026-03-30). It can run from `docker://rhysd/actionlint:<ver>` or the download script. Its tag SHA was not resolved [Need to check].
- **Postgres**: the latest major image is 19, and 18.x is also out. The template uses 17, which meets Django 6.1's minimum of 15.

- **Amazon RDS for PostgreSQL**: the newest major version is **18**. The 2026-12-06 announcement lists 18.7, 17.12, 16.16, 15.20 and 14.25, and no search result mentions 19 on RDS. Re-check the [RDS release calendar](https://docs.aws.amazon.com/AmazonRDS/latest/PostgreSQLReleaseNotes/postgresql-release-calendar.html) at implementation time. Sources: [RDS minor versions announcement](https://aws.amazon.com/about-aws/whats-new/2026/05/amazon-rds-postgresql/), searched 2026-12-12.

## Decision log

These are the user's answers from the 2026-12-12 design interview. They replace the earlier open questions.

| # | Topic | Decision |
|---|---|---|
| Q1 | Settings library | **django-environ**: one settings module per environment, with the same env-var names. |
| Q2 | psycopg build | `psycopg[binary]`. The user was not asked; this is the plan default, so change it if needed. |
| Q3 | Docker Python source | **Official `python:X-slim` image**, plus a template test that fails if the image tag and `.python-version` disagree. |
| Q4 | `requires-python` | **Keep the upper bound** (`>=X,<X+1`). `__max_python_version` stays. |
| Q5 | `uv lock` at bake time | **Always run, and fail hard.** Generation fails if uv or the network is missing. |
| Q6 | Repo rename | Fix the README title and description now. The repo rename is a **separate later step**. |
| Q7 | Test runner | **pytest + pytest-django** in the generated project. |
| Q8 | CSP | **Enable Django's built-in CSP in report-only mode** (`SECURE_CSP_REPORT_ONLY`) with a strict default. |
| Q9 | Default timezone | **Keep `Asia/Jerusalem`**. It is defined once in settings and overridable through `DJANGO_USER_TZ`. |
| Q10 | pre-commit | **No.** |
| Q11 | Postgres | **The newest major version on Amazon RDS, which is 18 today.** No backward-compat notes are needed, because the template is only for new projects. |
| Q12 | CI extras | **None**: no harden-runner, zizmor or actionlint. The baseline hardening in D5 stays. |
| Q13 | Stale or broken deps | **Decide per package at G1.** Drop it if non-essential, replace it if a maintained alternative exists, otherwise pin to a fork. Record each decision in this plan. |
| Q14 | JWT and `LoginRequiredMiddleware` | **In scope**: add a test and fix it if the test fails (T22). |
| U7 | Repo hygiene | Gitignore `.claude/agent-memory/`. Merge `KNOWLEDGEBASE.md` into `AGENTS.md` and delete it. Modernize the agent docs with the `claude-md-management:claude-md-improver` skill. |
| U1 | Python 3.15 vs 3.14 | **Decided at G1 using the criteria in D6.** 3.14 is an accepted fallback. G1 result: 3.15. |
| Q1 (amended, step 6) | Settings layout | **One `settings.py`**, environment selected by `DJANGO_ENV`. Deployments fail closed: no silent Development default, and the secret key and database URL are required when deployed. |
| Step 7 | Version matrix | **Template CI runs a `python` x `django` matrix**, even with one entry each, so versions can be added. Django is pinned in the generated `pyproject.toml` and is not a cookiecutter option. |
| Step 7 | Packages | **Ask before dropping any package.** django-querycount is kept. |
| Step 7 | Heroku | **3.15 verified**: heroku-buildpack-python supports it (#2160) and defaults new apps to it (#2182). No 3.14 fallback note is needed. |
| Step 7 | Test database | **CI service and root compose**, read through `SMOKE_DATABASE_URL`. The test code starts no containers. |
| Step 8 | Deploy security | **Secure cookies on; HSTS and the https redirect opt-in**, with `check --deploy` clean. |
| Step 8 | Agent docs | **No `CLAUDE.md`** and no agent-doc bake tests. |

## Decisions and recommendations

### D1. Settings library (U3): django-environ (decided)

> **Changed in step 6 (#70):** the library choice stands, but the layout below was replaced by one `settings.py` selected by `DJANGO_ENV`. The settings-layout and file tables record the original plan. See **Outcome**.

The evaluation that led to this choice:

| | (A) django-configurator (port) | (B) django-environ | (C) Own fork of django-configurations | (D) Stay on django-configurations 2.5.1 |
|---|---|---|---|---|
| API compatibility | Same API; import renamed `configurations` to `dj_configurator` | Different. No classes, no `DJANGO_CONFIGURATION`, no importer | Identical | Identical |
| Migration effort | Low | Medium. Settings become a package, and about 12 files change (list below) | Low for code; ongoing cost to own the fork | None |
| Maintenance / health | 1 maintainer, 2 stars, idle since 2025-08-15, no CI runs | 3.1k stars, about 99 contributors, release 2026-06-18; scheduled CI failing in Dec 2026 | You are the maintainer | Unreleased since 2023/2024; Jazzband shutting down |
| Django 6.1 / Py 3.15 | Not declared; probably shares bugs #413 and #416 | Django 6.0 and Py 3.14 declared; pure Python [Need to check, T02] | You apply #414 and #415 yourself | Known breakages (#413, #416) |
| Risk | High | Low dependency risk; medium one-time migration risk | Medium | High |
| Links and dates | [repo](https://github.com/UhuruTechnology/django-configurator), 1.3.1 on 2025-08-15 | [repo](https://github.com/joke2k/django-environ), 0.14.0 on 2026-06-18 | [upstream](https://github.com/jazzband/django-configurations), [#414](https://github.com/jazzband/django-configurations/pull/414), [#415](https://github.com/jazzband/django-configurations/pull/415), [transfer #447](https://github.com/jazzband/help/issues/447) | 2.5.1 on 2024-03-27 |

**Settings layout**:
- `{{slug}}/settings/` is a package containing `__init__.py` (empty), `base.py`, `development.py`, `testing.py`, `deployed.py`, `staging.py` and `production.py`.
- `staging.py` and `production.py` both import `deployed.py`. That removes the duplicated `REST_FRAMEWORK` and `MIDDLEWARE` blocks.
- Deployments select the environment with `DJANGO_SETTINGS_MODULE={{slug}}.settings.<env>`, which replaces `DJANGO_CONFIGURATION=<Env>`. The CHANGELOG documents the mapping.

**Files that change:**

| File | Change |
|---|---|
| `{{slug}}/settings.py` | Becomes the package above. Each `values.X` becomes an explicit `env.*` call with the **same env-var names**: `env.list("DJANGO_ALLOWED_HOSTS", default=[])`, `env.db("DATABASE_URL", default=...)`, `env.str("DJANGO_SECRET_KEY", default=...)`, `env.str("S3_STORAGE")`, `env.str("DJANGO_MEDIA_ROOT", ...)`. Each module defines `ENVIRONMENT_NAME` and `ENABLE_API_DOCS`. |
| `manage.py`, `wsgi.py`, `asgi.py` | Plain Django entry points. `DJANGO_SETTINGS_MODULE` defaults to `{{slug}}.settings.development`. This also fixes the `asgi.py` bug and the `manage.py` `.find()` bug. |
| `urls.py` | `settings.CONFIGURATION.split(".")` becomes `settings.ENABLE_API_DOCS`. |
| `locator.py` | Reads `settings.ENVIRONMENT_NAME` instead of `os.environ["DJANGO_CONFIGURATION"]`, so there is one source. |
| `middleware.py` | Reads `settings.USER_TZ` instead of `getenv("USER_TZ")`. `USER_TZ` is defined once in `base.py` as `env.str("DJANGO_USER_TZ", default="Asia/Jerusalem")`. |
| `docker-compose.yml`, `.github/workflows/ci.yml`, `Procfile` / Heroku note, `README.md` | Use `DJANGO_SETTINGS_MODULE=….settings.<env>` instead of `DJANGO_CONFIGURATION`. |
| `pyproject.toml` | Remove `django-configurations`. Add `django-environ`. Remove `dj-database-url` if `env.db` handles `postgresql://` with psycopg3; T02 checks this. |
| `AGENTS.md` | Rewrite the configuration section, as part of T20. |
| `tests/test_bake.py` | Assert `settings/base.py` instead of `settings.py`. |

### D2. Python version SSOT (U1)

- **Template level**: `cookiecutter.json:python_version` is the only source. `__max_python_version` stays because of the Q4 upper bound. `__min_python_version` is removed.
- **Generated project**: `.python-version` pins the interpreter, and `requires-python = ">={{python_version}},<{{__max_python_version}}"` is the compatibility range. Ruff infers its target from `requires-python`, and setup-uv in CI reads `.python-version`.
- **Docker (Q3 decided)**: `FROM python:{{cookiecutter.python_version}}-slim-trixie`. Because the version is written in two places, a test in the generated project (T12) fails if the `FROM` tag and `.python-version` disagree. The template smoke test runs that test too.
- **CodeBuild**: `ecs/buildspec.yml` drops `runtime-versions: python`, because the build only runs docker.
- **Template repo**: root `.python-version` is the source for the template's own tooling. `test-template.yml` uses setup-uv with no version input.
- **Switching between 3.14 and 3.15 is a one-line change** (`cookiecutter.json` and root `.python-version`), because nothing else hard-codes the version. See D6.

### D3. Tooling (U2)

- **Generated `pyproject.toml`**:
  - `[project]` with `dependencies` using `>=` lower bounds; the lock pins exact versions.
  - `[dependency-groups] dev = [ruff, pytest, pytest-django]`.
  - `[tool.uv] package = false`, and no `[build-system]`.
  - `[tool.ruff]` with `line-length = 88`. `[tool.ruff.lint] select = ["E","F","I","UP","B","DJ"]`.
  - `[tool.pytest.ini_options] DJANGO_SETTINGS_MODULE = "{{slug}}.settings.testing"`.
- **Lock at bake time (Q5 decided)**:
  - `hooks/post_gen_project.py` runs `uv lock`.
  - If `uv` is not on PATH, or `uv lock` fails, the hook exits non-zero with a clear message saying uv and network are required.
  - The README lists uv as a prerequisite.
- **Template repo**:
  - Root `pyproject.toml` with `[tool.uv] package = false`, `[dependency-groups] dev = [pytest, pytest-cookies, cookiecutter]`, and `[tool.pytest.ini_options]` (`smoke` and `docker` markers).
  - Delete `requirements-dev.txt` and `pytest.ini`.
  - Fallback if pytest-cookies breaks: a small `cookies` fixture built on `cookiecutter.main.cookiecutter()`.
- **No pre-commit** (Q10). **No Makefile.**

### D4. Dependencies (U4)

- `Django>=6.1.4,<6.2`. This supports both 3.14 and 3.15, so it holds whichever way D6 goes.
- All other packages go to the latest versions that resolve in T01. Stale or broken packages get a decision per package (Q13), recorded in a table appended to this plan at G1. Essential packages are DRF, simplejwt, django-storages (S3), psycopg, gunicorn and drf-spectacular; they must be kept, replaced or forked, never dropped. Non-essential ones, such as django-querycount, can be dropped.
- `psycopg[binary]` (Q2 default): no gcc, libpq-dev or apt step in Docker or CI.
- **Postgres 18** (Q11) in compose and CI. It is the newest major on RDS. Mount the 18+ image's volume at `/var/lib/postgresql`, because the PGDATA layout changed in the 18 image [Need to check the exact path]. No migration note is needed.
- **CSP (Q8)**:
  - `django.middleware.csp.ContentSecurityPolicyMiddleware` goes in `base.py`.
  - `SECURE_CSP_REPORT_ONLY` uses a strict default (`default-src 'self'`), so nothing is blocked.
  - Enforcing CSP is left to each project. Check that admin, Swagger and the DRF browsable API render without console errors other than the reported ones [Need to check the exact setting/middleware names against the Django 6.1 docs].

### D5. CI (U6)

- **De-duplication (6a)**: built-ins only.
  - Triggers: `on: push: branches: [master, main]` plus `pull_request:`.
  - `concurrency: group: ${{ github.workflow }}-${{ github.event.pull_request.number || github.ref }}` with `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`, so default-branch and deploy runs are never cancelled.
  - `paths-ignore: ["*.md", "ai_plans/**"]` on the template workflow. Root docs only: Markdown inside the template is rendered output.
  - skip-duplicate-actions is rejected: it is a third-party action with token access, and issue #350 reports that it doesn't catch push + pull_request duplicates.
- **Versions (6b)**:
  - Use the SHAs in the research table.
  - The generated CI uses setup-uv (reads `.python-version`, built-in cache) on the runner, with a Postgres 18 service container.
- **Hardening (6c), baseline only (Q12: no extra tools)**:
  - Workflow-level `permissions: contents: read`. Drop the unused `security-events: write` and `pull-requests: read`.
  - `persist-credentials: false` on checkout, and `timeout-minutes` on every job.
  - SHA pins with `# vX.Y.Z` comments. No `pull_request_target`, and no `${{ github.event.* }}` inside `run:`. Heroku secrets are passed only through `with:`.
  - Replace the commented-out AWS block with `aws-actions/configure-aws-credentials` (OIDC, job-level `id-token: write`; version [Need to check]) plus `aws codepipeline start-pipeline-execution`.
  - Dependabot covers `github-actions` and `uv` in both repos. Its SHA bumps keep the pins current.
  - **Enforcement without new tools**: one template pytest (`tests/test_workflows.py`) parses the YAML of the template workflows and of the baked project's workflows. It asserts:
    - SHA-pinned `uses:`;
    - `permissions` present;
    - `persist-credentials: false`;
    - `timeout-minutes` on every job;
    - no `pull_request_target`;
    - no `${{ github.event` in `run:`.

### D6. Python 3.15 vs staying on 3.14 (U1)

3.15 is the target, but 3.14 is an acceptable result. The plan keeps the version bump late (T16) and behind one source, so the choice stays cheap until G1.

| | Python 3.14 | Python 3.15 |
|---|---|---|
| Released | 2025-10 (3.14.0) | 2026-10-09 (3.15.0); 3.15.3 on 2026-12-08 |
| Security support until | about 2030-10 (PEP 745) | about 2031-10 (PEP 790) [Need to check exact dates] |
| Django support | 6.0, 6.1 (and 5.2 LTS) | 6.1.3+ only |
| Ecosystem classifiers (Dec 2026) | Declared by django-environ, cors-headers, whitenoise, dj-database-url, boto3, cookiecutter | Declared only by ruff and the compiled packages with wheels (psycopg-binary, Pillow, cryptography). Most pure-Python packages haven't added the classifier yet |
| Tooling | Docker image, setup-uv, python-build-standalone, Heroku buildpack | Docker image, setup-uv and python-build-standalone are confirmed. Heroku buildpack: supported (#2160) and the default for new apps (#2182); v365 resolves 3.15 to 3.15.3 |
| Upgrade cost later | One more minor bump within about 12 months | None for about 12 months |

**G1 rule: go to 3.15 only if all of these hold.**
1. `uv lock --python 3.15` and `uv sync --no-build` succeed. Every dependency installs from wheels.
2. Every essential package (D4) imports, and the full generated test suite passes on 3.15, including the JWT test (T22) and the S3 storage instantiation check.
3. No essential package needs an unreleased fix or a fork *only* because of 3.15.
4. Any Heroku-enabled bake still deploys. If Heroku lacks 3.15, 3.15 can still be the default as long as the Heroku docs say to pin 3.14.

**If G1 fails** (fallback F1):
- Set the default `python_version` to `3.14`. Everything else in the plan stays the same, because Django 6.1.4 supports 3.14.
- Add a non-blocking `python-3.15-preview` job to the template CI that bakes with `python_version=3.15` and runs the smoke tests. It tracks readiness, and flipping the default becomes a one-line PR when that job goes green.

#### G1 result (T01 and T02 spikes, 2026-12-12): GO for Python 3.15

Checked in `python:3.15-slim` (3.15.3) and `python:3.14-slim` (3.14.11), with the full target dependency set (Django 6.1.4, django-environ 0.14.0, pytest-django, ruff, and the template's current packages, with psycopg[binary]).

- `uv lock` resolves 47 packages, and `uv sync --no-build` installs from wheels on both versions. The one exception is django-querycount (see the table).
- All 17 packages import cleanly on both versions, and `django-admin --version` reports 6.1.4.
- The Heroku criterion (D6 criterion 4) is handled in the generated README: pin 3.14 if the buildpack lacks 3.15.
- Local `uv` 0.9.3 only knows 3.15.0a1. Run the 3.15 checks in Docker, or upgrade uv. `uv python install` in CI is not affected, because setup-uv is current.

| Package | Decision |
|---|---|
| django-querycount 0.8.3 | **Keep.** sdist only (no wheel), pure Python, builds and imports on 3.15. The wheels-only check allows it with `uv sync --no-build-package django-querycount`. |
| django-storages, django-extensions, gunicorn, boto3, whitenoise, django-cors-headers | **Keep.** All import on 3.15. |
| django-filter, django-import-export, simplejwt, drf-nested-routers, drf-spectacular | **Keep.** All import on 3.15. |
| dj-database-url | **Drop.** `env.db("DATABASE_URL")` parses `postgresql://` and sqlite URLs (T02). |
| django-configurations | **Replaced** by django-environ 0.14.0 (T02: imports on 3.15, `env.db` and `env.list` work). |

Runtime behaviour (the full test suite, JWT, S3 storage) is verified later in T19. G1 does not need to be reopened unless those fail.

### D7. Agent docs and repo hygiene (U7)

- **`.gitignore`**: add `.claude/agent-memory/` to the template repo root `.gitignore` and to the generated project's `.gitignore`. The untracked `.claude/agent-memory/` folder in this repo is not committed.
- **Docs merge**: `KNOWLEDGEBASE.md` is merged into the generated project's `AGENTS.md` and then deleted.
  - Keep only the facts that still hold after U1 to U4: uv commands, settings modules and env-var table, the test command, and the Docker flow.
  - Fix the `SECRET_KEY` vs `DJANGO_SECRET_KEY` error, and remove `make init-dev` and the "Never use uv" rule.
  - `CLAUDE.md` stays a one-line pointer to `AGENTS.md`. *Changed in #73:* `CLAUDE.md` is removed, because Claude Code reads `AGENTS.md` natively.
- **Modernize the docs**: run the `claude-md-management:claude-md-improver` skill on a **baked** project's `AGENTS.md` and `CLAUDE.md`, because the template has Jinja placeholders. Port the result back into the template with the `{{cookiecutter.*}}` variables put back.
  - The fast bake test checks that `KNOWLEDGEBASE.md` is absent and that `AGENTS.md` contains no `poetry`, `DJANGO_CONFIGURATION` or `make`. *Dropped in #73* at the user's request.

## Task breakdown

Phases are ordered so that the risky compatibility checks (T01, T02) come first. The CI cleanup and repo hygiene run in parallel.

| # | Area (U#) | Task | Files touched | Depends on |
|---|---|---|---|---|
| **Phase 0: Compatibility spikes and gates** |||||
| T01 | Deps (U1/U4) | Run the full target dependency set (Django 6.1.4, django-environ, pytest-django, …) on **both 3.15 and 3.14** in a scratch uv project: `uv lock` + `uv sync --no-build` inside `python:3.X-slim`, import every package, run `manage.py check`. Produce the per-package table (keep, replace, fork or drop) and the **G1** decision per D6. | scratch only | none |
| T02 | Settings (U3) | django-environ spike on Django 6.1.4 / Py 3.15. Bake, draft `settings/base.py` and `testing.py`, then run `check`, sqlite `migrate`, and pytest. Confirm that `env.db` parses `postgresql://` for psycopg3, so dj-database-url can be dropped. | scratch only | none |
| **Phase 1: CI cleanup (U6) and hygiene (U7), in parallel with Phase 0** |||||
| T00 | Hygiene (U7) | Add `.claude/agent-memory/` to both `.gitignore` files. | `.gitignore`, `{{pn}}/.gitignore` | none |
| T03 | CI (U6a) | Narrow triggers and add a concurrency group to both workflows. Add `paths-ignore` on the template workflow. | `{{pn}}/.github/workflows/ci.yml`, `.github/workflows/test-template.yml` | none |
| T04 | CI (U6b/c) | Hardening: permissions, `persist-credentials: false`, `timeout-minutes`, SHA-pin all actions, replace the AWS block, injection review. | same two workflows | T03 |
| T05 | CI (U6c) | `tests/test_workflows.py` enforces the D5 rules on the template **and** baked-project workflows, plus raw-text checks that also cover commented-out blocks: SHA plus `# vX.Y.Z` comment, and one SHA per action across all files, because Dependabot can't reach the Jinja workflow. **Shipped in step 2 (PR #66).** `pyyaml` moves from `requirements-dev.txt` into the root `pyproject.toml` in T07. | `tests/test_workflows.py`, `requirements-dev.txt` | T04 |
| T06 | CI (U6c) | Add the Dependabot `github-actions` ecosystem to both repos. | `.github/dependabot.yml`, `{{pn}}/.github/dependabot.yml` | none |
| **Phase 2: Template tooling on uv, plus a safety net** |||||
| T07 | Tooling (U2) | Root `pyproject.toml` + `uv.lock`. Delete `requirements-dev.txt` and `pytest.ini`. Root `.python-version` stays at its current value until T16. | `pyproject.toml` (new), `uv.lock` (new), `requirements-dev.txt` (del), `pytest.ini` (del), `tests/conftest.py` | none |
| T08 | CI (U2/U6b) | Template CI uses setup-uv (SHA), with `uv sync --locked` and `uv run pytest`. Keep the Poetry install until T14 lands. Root Dependabot gains the `uv` ecosystem. | `.github/workflows/test-template.yml`, `.github/dependabot.yml` | T04, T07 |
| T09 | Tests (U3/U5) | **Characterization tests first (RGR)**: bake, then for each environment run `manage.py check`, import `wsgi.application` and `asgi.application` (the asgi test fails today), and get 200 from `/health_check`. Add the generated project's first test (`{{slug}}/tests/test_healthcheck.py`). | `tests/test_configurations.py`, `{{pn}}/{{slug}}/tests/…` | T07 |
| **Phase 3: Generated project Poetry to uv, at the current Python version** |||||
| T10 | Tooling (U2) | PEP 621 `pyproject.toml`, `[dependency-groups]` with pytest-django, `package = false`, ruff lint rules, pytest config. The generated Dependabot moves from `pip` to `uv`. The template Dependabot entry for the Jinja dir: `uv` if it parses, otherwise keep `pip` [Need to check]. | `{{pn}}/pyproject.toml`, `{{pn}}/.github/dependabot.yml`, `.github/dependabot.yml` | none |
| T11 | Tooling (U2) | The post-gen hook runs `uv lock` and **fails hard** if uv is missing or the lock fails (Q5). `test_bake` asserts that `uv.lock` exists, and a test with uv hidden from PATH asserts that the bake fails. | `hooks/post_gen_project.py`, `tests/test_bake.py`, `README.md` (prerequisites) | T10 |
| T12 | Docker (U2/U4) | uv Dockerfile on `python:{{python_version}}-slim-trixie`, with the venv at `/opt/venv` (`UV_PROJECT_ENVIRONMENT`) so the compose bind mount doesn't hide it. Add the **drift test** (Dockerfile `FROM` tag vs `.python-version`). Compose gets `postgres:18` with the volume at `/var/lib/postgresql`. Add `.venv` to `.dockerignore`. Drop `runtime-versions` from buildspec. | `{{pn}}/ecs/Dockerfile`, `{{pn}}/docker-compose.yml`, `{{pn}}/.dockerignore`, `{{pn}}/ecs/buildspec.yml`, `{{pn}}/{{slug}}/tests/test_python_version.py` | T11 |
| T13 | CI (U2/U6b) | Generated CI runs on the runner with setup-uv and a Postgres 18 service: `uv sync --locked`, ruff check and `format --check`, `check`, `migrate`, `uv run pytest`, `makemigrations --check`. | `{{pn}}/.github/workflows/ci.yml` | T04, T10, T11 |
| T14 | Tests (U2/U5) | The smoke test uses `uv sync --locked` and `uv run …` instead of Poetry. Remove the Poetry step from template CI. | `tests/test_smoke.py`, `.github/workflows/test-template.yml` | T07, T11 |
| **Phase 4: Settings library** |||||
| T15 | Settings (U3) | The django-environ rewrite per D1, including the `USER_TZ` SSOT fix (default `Asia/Jerusalem`) and the `deployed.py` dedupe. The T09 tests switch to `DJANGO_SETTINGS_MODULE` per environment and must pass, including asgi. | see D1 table | T02, T09, T14 |
| **Phase 5: Python version and dependency bumps** |||||
| T16 | Python (U1) | Set `cookiecutter.json` `python_version` to the **G1 result (3.15, or 3.14 per D6)**. Remove `__min_python_version`. Keep the upper bound. Update root `.python-version`. If the result is 3.14, add the non-blocking 3.15 preview job. | `cookiecutter.json`, `.python-version`, `.github/workflows/test-template.yml` (F1 only) | G1, T15 |
| T17 | Deps (U4) | Bump every dependency to the T01-verified versions, with `Django>=6.1.4,<6.2` and `psycopg[binary]`. Apply the per-package decisions from G1. Re-lock. | `{{pn}}/pyproject.toml`, settings (if a dependency is dropped), root `pyproject.toml`/`uv.lock` | G1, T16 |
| T18 | Django (U4) | Django 6.x cleanups: remove `USE_L10N` and the redundant `DEFAULT_AUTO_FIELD`, and update doc links to 6.1. Add the **CSP middleware in report-only mode** (Q8), with a test asserting that the `Content-Security-Policy-Report-Only` header is present. | `settings/base.py`, `urls.py` docstring, `{{pn}}/{{slug}}/tests/test_security_headers.py` | T15, T17 |
| T22 | Auth (Q14) | **RGR**: a test gets a token from the simplejwt endpoint, then calls an authenticated API endpoint with `Authorization: Bearer …`, and expects 200, not a 302 to login. If it fails, fix how `LoginRequiredMiddleware` and DRF interact (for example, exempt the API views with `login_not_required` or exempt the API URL prefix) [Need to check which fix Django 6.1 recommends]. | `{{pn}}/{{slug}}/tests/test_api_auth.py`, `settings/base.py` and/or API views | T15, T17 |
| **Phase 6: Verification and docs** |||||
| T19 | Tests (U5/U6) | Extend the smoke tests: ruff, `check --deploy` (production settings with dummy secrets), sqlite `migrate`, `pytest` and `makemigrations --check` inside the baked project. Add a `docker` marker for `docker build` and `docker run … manage.py check`. `tests/test_workflows.py` also covers the baked `.github/workflows`. | `tests/smoke/*.py` (split to keep files under 150 lines), root `pyproject.toml` markers, `tests/test_workflows.py` | T05, T12, T14, T18, T22 |
| T20 | Docs (U2/U3/U7) | Merge `KNOWLEDGEBASE.md` into `AGENTS.md` and delete it, run `claude-md-management:claude-md-improver` on a baked project and port the result back (D7), and add the bake assertions. Update the README title and description so they no longer say "poetry" (the repo rename is later), plus the root and generated READMEs. Add a CHANGELOG entry with the `DJANGO_CONFIGURATION` to `DJANGO_SETTINGS_MODULE` mapping. | `README.md`, `CHANGELOG.md`, `{{pn}}/README.md`, `{{pn}}/AGENTS.md`, `{{pn}}/KNOWLEDGEBASE.md` (del), `{{pn}}/CLAUDE.md`, `tests/test_bake.py` | T15–T18, T22 |
| T21 | Verify (U5/U6) | Run the full verification plan, including the one-PR-one-run check and a CI run in a real repo created from a baked project. | none | all |

### Build graph

Legend:
- **Thick red border**: critical path.
- **Dashed border**: can run in parallel within its phase.
- **Diamond**: go/no-go gate.

```mermaid
flowchart TD
  classDef crit stroke:#c00,stroke-width:3px
  classDef par stroke-dasharray:5 5
  classDef gate fill:#fff3cd,stroke:#b8860b,stroke-width:2px

  subgraph P0["Phase 0: Compatibility spikes"]
    T01["T01 Deps on 3.15 AND 3.14 spike"]
    T02["T02 django-environ spike"]
  end
  G1{"G1 (D6): 3.15 go?"}
  T01 --> G1

  subgraph P1["Phase 1: CI cleanup + hygiene (parallel to P0)"]
    T00["T00 gitignore agent-memory"]
    T03["T03 Dedupe triggers + concurrency"]
    T04["T04 Harden: perms, SHA pins, timeouts"]
    T05["T05 test_workflows.py enforcement"]
    T06["T06 Dependabot github-actions"]
    T03 --> T04 --> T05
  end

  subgraph P2["Phase 2: Template tooling + safety net"]
    T07["T07 Root pyproject + uv.lock"]
    T08["T08 Template CI on setup-uv"]
    T09["T09 Characterization tests (RGR)"]
    T07 --> T08
    T07 --> T09
  end
  T04 --> T08
  T04 --> T05

  subgraph P3["Phase 3: Generated project Poetry to uv"]
    T10["T10 PEP 621 pyproject + pytest-django + ruff"]
    T11["T11 post-gen uv lock (fail hard)"]
    T12["T12 Dockerfile + drift test + PG18 compose"]
    T13["T13 Generated CI on uv + PG18"]
    T14["T14 Smoke test on uv"]
    T10 --> T11 --> T12
    T11 --> T13
    T11 --> T14
  end
  T04 --> T13
  T07 --> T14

  subgraph P4["Phase 4: Settings library"]
    T15["T15 django-environ rewrite"]
  end
  T02 --> T15
  T09 --> T15
  T14 --> T15

  subgraph P5["Phase 5: Python + deps"]
    T16["T16 python_version = G1 result"]
    T17["T17 Bump deps, Django 6.1.4, per-pkg decisions"]
    T18["T18 Django 6 cleanups + CSP report-only"]
    T22["T22 JWT vs LoginRequiredMiddleware (RGR)"]
    T16 --> T17 --> T18
    T17 --> T22
  end
  G1 -- "go: 3.15" --> T16
  G1 -- "no-go: 3.14 + 3.15 preview job" --> T16
  T15 --> T16

  subgraph P6["Phase 6: Verify + docs"]
    T19["T19 Extended smoke + docker + baked workflow checks"]
    T20["T20 AGENTS.md merge + claude-md-improver + README/CHANGELOG"]
    T21["T21 Full verification + one-PR-one-run"]
    T19 --> T21
    T20 --> T21
  end
  T18 --> T19
  T22 --> T19
  T18 --> T20
  T22 --> T20
  T12 --> T19
  T05 --> T19

  class T00,T01,T02,T03,T06,T07,T10 par
  class T07,T09,T10,T11,T14,T15,T16,T17,T18,T19,T21 crit
  class G1 gate
```

The critical path is T10 → T11 → T14 → T15 → T16 → T17 → T18 → T19 → T21, fed by T07 → T09.
- T01 → G1 and T02 must finish before T16 and T15 respectively, and they run early, alongside Phases 1 to 3.
- Both G1 outcomes lead to T16. Only the version value changes, plus the preview job if the answer is 3.14.

### Suggested build sequence

One PR per numbered step unless noted.

1. **Spikes, no PR.** T01 (3.15 and 3.14) and T02. Append the per-package table and the G1 decision (D6) to this plan.
2. **PR `chore/hygiene-and-ci-hardening`** (#66). T00, T03, T04, T05, T06. Independent, so it can merge during step 1. Review fixes: only PR runs are cancelled, so default-branch and deploy runs always finish; `prod` is added to the push branches for the AWS deploy; docs-only skip is limited to root-level `*.md`.
3. **PR `chore/template-tooling-uv`** (#67). T07, T08. Template CI keeps the Poetry install so the existing smoke test still runs.
4. **PR `test/characterization`** (#68). T09. Mark the asgi test `xfail(strict=True)` until T15 fixes it.
5. **PR `feat/generated-uv`** (#69). T10 to T14, at the current Python version. This removes Poetry entirely and moves to Postgres 18 and the drift test.
6. **PR `feat/settings-django-environ`** (#70). T15.
7. **PR `feat/python-and-django-61`** (#71). T16, T17, T18, T22. Needs G1.
8. **PRs #72 (T19) and #73 (T20)**, split for review. T21 is partly open (see Outcome).

## Verification plan

Run from the template repo root with uv 0.13.x. `X` is the G1 Python version.

```bash
# Template tooling
uv sync --locked
uv run pytest -m "not smoke and not docker"          # fast bake + workflow-rule tests
uv run pytest -m smoke                                # bake + uv sync + lint + check + migrate + pytest
uv run pytest -m docker                               # needs a docker daemon

# Manual bake and full run (mirrors the smoke test)
OUT=$(mktemp -d) && uvx cookiecutter . --no-input -o "$OUT" project_name=demo_proj
cd "$OUT/demo_proj"
test -f uv.lock && cat .python-version                # X
test ! -f KNOWLEDGEBASE.md
uv sync --locked
uv run ruff check . && uv run ruff format --check .
uv run python manage.py check
DJANGO_SETTINGS_MODULE=demo_proj.settings.production DJANGO_SECRET_KEY=x \
  DJANGO_ALLOWED_HOSTS=example.com S3_STORAGE=b uv run python manage.py check --deploy
DATABASE_URL=sqlite:///$PWD/t.db uv run python manage.py migrate
DATABASE_URL=sqlite:///$PWD/t.db uv run python manage.py makemigrations --check --dry-run
uv run pytest                                         # incl. healthcheck, JWT, CSP header, python-version drift
uv run python -c "import demo_proj.asgi, demo_proj.wsgi"
docker build -f ecs/Dockerfile -t demo . && docker run --rm demo python manage.py check
docker compose up --build -d && curl -fsS localhost:8000/health_check && docker compose down

# Bake must fail hard without uv (Q5)
env PATH=/usr/bin:/bin uvx cookiecutter . --no-input -o "$(mktemp -d)" && echo "SHOULD HAVE FAILED" && exit 1

# Dependency health
uv lock --check
uv sync --locked --no-build                           # proves wheels exist for X
uv tree --outdated

# Workflow rules (also enforced by tests/test_workflows.py)
grep -rnE 'uses: [^@]+@(v[0-9]|main|master)' .github "$OUT/demo_proj/.github" && echo "UNPINNED" && exit 1
grep -rn 'pull_request_target' .github "$OUT/demo_proj/.github" && exit 1
grep -rni poetry . --exclude-dir=.git --exclude-dir=ai_plans   # expect only CHANGELOG history and the repo name

# One PR push gives exactly one run per workflow
git push origin HEAD                                  # on the PR branch
SHA=$(git rev-parse HEAD)
gh run list --commit "$SHA" --json workflowName,event \
  --jq 'group_by(.workflowName) | map({w: .[0].workflowName, n: length})'
# expect n == 1 for every workflow (event == pull_request)
# Repeat on a baked project pushed to a scratch GitHub repo with an open PR.
```

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| A dependency has no cp315 wheel or fails at import on 3.15 | T01 runs before any bump. D6 sets the G1 rule. Fallback F1: default to 3.14 and add a 3.15 preview job. |
| django-environ doesn't declare 6.1 or 3.15, and its CI is failing | It is pure Python with a small API surface. The T02 spike and T09/T15 characterization tests cover every environment. Pin `>=0.14`. |
| Moving to `DJANGO_SETTINGS_MODULE` changes how deployments pick an environment | Env-var names are unchanged, and the CHANGELOG has a mapping note. The template is only for new projects. |
| Bake fails hard without uv or network (Q5) | This is intentional. The README lists the prerequisites, and a test covers the failure message. |
| pytest-django doesn't declare Django 6.1 | T01 import and test run. Fallback: `manage.py test` with the same test files (plain `TestCase` style keeps both runners working). |
| pytest-cookies is unmaintained | A fallback `cookies` fixture built on the cookiecutter API. |
| A stale package is essential (django-storages) | D4 rule: replace or fork it, never drop it. Staging check creates an `S3Storage` instance. |
| The CSP report-only header is noisy or breaks the admin, Swagger or browsable API | It is report-only, so nothing is blocked. The header test checks the header itself. Enforcing is left to each project. |
| The Postgres 18 image volume layout | Mount at `/var/lib/postgresql` [Need to check]. Fresh volumes only. |
| A compose bind mount hides the image venv | `UV_PROJECT_ENVIRONMENT=/opt/venv` (T12). |
| Docker image tag and `.python-version` drift | Drift test in the generated project (T12), also run by the smoke test. |
| Dependabot `uv` on a Jinja-templated pyproject with no lock | Keep `pip` for the template dir if `uv` errors (T10) [Need to check]. |
| Heroku support for 3.15 and uv | Verified in step 7: the buildpack supports 3.15 and installs from `uv.lock`. |
| The JWT fix changes which views require login | The T22 test plus an assertion that a non-API page still redirects anonymous users. |
| claude-md-improver output is written for one baked project | Port it back with Jinja variables, and add bake assertions for forbidden strings (T20). |

## Remaining open items

- Re-check the RDS release calendar for PostgreSQL 19 before T12.
- Q2 (`psycopg[binary]`) was not asked; the default is applied.
- The [Need to check] items above are resolved during T01, T02, T10, T12 and T22.
- T21: the manual `docker compose up --build` check and the baked-project CI in a real repo (see Outcome).
