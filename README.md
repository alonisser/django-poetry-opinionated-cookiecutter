# A modern opinionated project generator for django

## Built with [cookiecutter](https://cookiecutter.readthedocs.io/)

## Opinionated means:

* Using [uv](https://docs.astral.sh/uv/) to manage Python, dependencies, lint and format (ruff)

* Using [django-environ](https://github.com/joke2k/django-environ) with one settings module per
  environment (`DJANGO_SETTINGS_MODULE=<project>.settings.<environment>`), most configurations defined with environment variables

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
  settings each one resolves to, the HTTP routes, and the WSGI/ASGI entry points.
  They also run the generated project's own tests. These need network access.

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
