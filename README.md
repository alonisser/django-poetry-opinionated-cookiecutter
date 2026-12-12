# A modern opinionated project generator for django

## Built with [cookiecutter](https://cookiecutter.readthedocs.io/)

## Opinionated means:

* Recent Python and Django: the `python_version` option (MAJOR.MINOR, default in `cookiecutter.json`)
  picks Python; the generated `pyproject.toml` pins one Django minor series

* Using [uv](https://docs.astral.sh/uv/) to manage Python, dependencies, lint and format (ruff)

* Using [django-environ](https://github.com/joke2k/django-environ) in a single settings file, with the
  environment selected by `DJANGO_ENV`, most configurations defined with environment variables

* Postgresql as a default db

* [Gunicorn](https://gunicorn.org/) for production serving

* Django's goodies including:
    * [django-storages](https://django-storages.readthedocs.io/en/latest/) for storage backends.
    * [django-extensions](https://django-extensions.readthedocs.io/en/stable/).
    * [django-import-export](https://django-import-export.readthedocs.io/en/stable/) plugin for the admin

* Cors middleware and [querycount](https://github.com/bradmontgomery/django-querycount) middleware, timezone middleware

* [Django rest framework](https://www.django-rest-framework.org/) for api

* My very own: poor man's service locator, helping to provide abstraction

* Deployable: Built in aws codebuild, Working dockerfile, nginx to serve static files, aws boto for s3 integration

* health check endpoint

* JWT authentication for the API, `LoginRequiredMiddleware` for everything else, and a
  report-only Content Security Policy to tighten and enforce
* Ready with initial ci for github actions or codebuild aws ci

### Easy local development for frontend users

Ability to run this whole project with

```bash
docker-compose up --build
```

## Expected configuration:

- project_name in underscore format
- git_repo link

## Prerequisite

1. [uv](https://docs.astral.sh/uv/getting-started/installation/) - runs cookiecutter, and
   generating a project runs `uv lock`, so it needs uv on `PATH` and network access.
   Generation fails if either is missing.

## How to work with this

1. Install the prerequisites
2. Run cookiecutter with this template
    ```shell
    uvx cookiecutter https://github.com/alonisser/django-poetry-opinionated-cookiecutter
    ```

## Running the tests

The template ships with its own test suite (in `tests/`) that bakes the
cookiecutter and verifies a generated project is sane. There are two tiers:

* **Fast tests** – bake the template and assert it renders with no leftover
  cookiecutter tags and that the post-gen hook behaves. No install or database
  needed.
* **Smoke tests** (`smoke` marker) – bake the default and Heroku variants, run
  `uv sync --locked`, and then, **without a database**, check every settings
  environment (Development, Testing, Staging, Production): system checks, the
  settings each one resolves to, the HTTP routes, the WSGI/ASGI entry points, and
  `check --deploy` for Staging and Production (zero warnings allowed).
  These need network access.
* **Database tests** (`database` marker) – run `migrate` and the generated project's own
  tests against the Postgres in `SMOKE_DATABASE_URL`. Locally they are skipped without it;
  in CI (a `db` service in the workflow) they fail without it:

  ```
  docker compose up -d db
  SMOKE_DATABASE_URL=postgresql://smoke:smoke@127.0.0.1:5434/smoke uv run pytest
  ```

  The root `docker-compose.yml`, the template CI and the generated project's compose
  use the same Postgres image; a test keeps them equal.
* **Docker tests** (`docker` marker) – build the generated image and run
  `manage.py check` in it; skipped without a docker daemon.

CI runs the suite for every entry of a Python × Django matrix in
`.github/workflows/test-template.yml`. To test another version, add it to the
matrix. A Django entry other than the template's pin is swapped into the generated
project with `uv add "Django>=X.Ya0,<X.Y+1"` (a pre-release when no final release
exists yet). Locally, run under that Python and set `SMOKE_DJANGO_VERSION=X.Y`.

The test tooling is managed with [uv](https://docs.astral.sh/uv/). The Python
version comes from `.python-version` and the dependencies from `uv.lock`:

```shell
uv sync
```

Run everything:

```shell
uv run pytest
```

Run only the fast tests (skip the slow install-and-run smoke test):

```shell
uv run pytest -m "not smoke"
```

CI runs the full suite on every pull request (see
`.github/workflows/test-template.yml`).
