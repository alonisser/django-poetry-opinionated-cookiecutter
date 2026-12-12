# What is this

## Technology

Django + drf + django-filter
DB in postgresql
django-environ settings, environment selected by `DJANGO_ENV`
Common practice middlewares (timezones, querycount)

## setup
### Setup for development

1. Python and dependencies:   
We use [uv](https://docs.astral.sh/uv/) to manage Python, the virtual environment and the dependencies.   
   **Install uv** - https://docs.astral.sh/uv/getting-started/installation/
        

2. Get the code:    
Clone this project    
   ```
   git clone {{cookiecutter.git_repo|default("still_missing", true)}}
   ```
   

3. Install dependencies:    
enter the project directory and sync. uv installs the Python version from `.python-version`
and the exact dependencies from `uv.lock` into `.venv`
   ```bash
      cd {{cookiecutter.project_name}}
      uv sync
   ```
   
---
### From this point, prefix commands with `uv run` (or activate `.venv`)

---

4. Database:    
We are currently using postgres. You need to set up a user,
   * After you have installed postgres, enter postgres cli client:    
   ```
   sudo su - postgres
   psql
   ```
   * create a database, a user and a role
    ```
    CREATE DATABASE {{cookiecutter.__project_slug}}_db;
    CREATE USER {{cookiecutter.__project_slug}}_user WITH PASSWORD '{{cookiecutter.__project_slug}}_pass';
    ALTER ROLE {{cookiecutter.__project_slug}}_user SET client_encoding TO 'utf8';
    GRANT ALL PRIVILEGES ON DATABASE {{cookiecutter.__project_slug}}_db TO {{cookiecutter.__project_slug}}_user;
    ALTER ROLE {{cookiecutter.__project_slug}}_user CREATEDB;
   ```
   * If PostgreSQL version is 15+
   ```
   \c {{cookiecutter.__project_slug}}_db
   GRANT ALL ON SCHEMA public TO {{cookiecutter.__project_slug}}_user;
   ```
   * to exit postgres cli:   
   `Ctrl+D`
   
     and then exit superuser shell   
   `exit`
   * Now you can migrate the data:
   ```   
   uv run python manage.py migrate   
   ```   

5. Create a superuser for yourself to start working
    ```
    uv run python manage.py createsuperuser 
   ```

6. Run the dev server
    ```
   uv run python manage.py runserver
   ```
 
### tests, lint and format

```bash
uv run pytest
uv run ruff check .
uv run ruff format .
```

### dependencies

```bash
uv add <package>          # runtime dependency
uv add --dev <package>    # dev-only dependency
uv lock --upgrade         # refresh uv.lock to the newest allowed versions
```
## Production

Ready to run as container (see dockerfile). The environment is selected with the DJANGO_ENV env variable:
`Development`, `Testing`, `Staging` or `Production`. Servers refuse to start without it; only `manage.py`
falls back to Development, for local commands. Staging and Production also require `DJANGO_SECRET_KEY` and
`DATABASE_URL`, and read `DJANGO_ALLOWED_HOSTS` and `S3_STORAGE`.
{%- if cookiecutter.heroku_app_name|length %}

On Heroku, set them as config vars, for example:

```bash
heroku config:set -a {{cookiecutter.heroku_app_name}} DJANGO_ENV=Production
```

The buildpack installs from `uv.lock` and takes the Python version from `.python-version`.
{%- endif %} Note that in non local dev environments DEBUG=False so django won't magically serve statics
You can use Nginx for that (before the django service, see, the [nginx.conf](./ecs/nginx.conf) for a reference)
or install [whitenoise](https://whitenoise.evans.io/) and add it as a middleware. This is a common pattern for PAAS deployments

## Setup for use in local environment as a "black box"
e.g when you work on the frontend

```bash
docker-compose up
```
First run would be quite long because of docker building

Postgres has some issues currently with start order, so if you see errors in the logs,
just restart the compose a few times until it work


### CI
Depends on where you run, we support an initial github actions CI out of the box -declared [here](./.github/workflows/ci.yml) and 
a full amazon environment with codebuild buildspec [file](./ecs/buildspec.yml) 

## Not included libraries you might consider adding
* [Django nested inlines](https://github.com/s-block/django-nested-inline) for "nesting inlines" in the admin
* [Celery](https://docs.celeryq.dev/en/stable/) for async, scheduled or "out of request/response cycle" behavior
* [django admin reorder](https://pypi.org/project/django-modeladmin-reorder/) to customize the admin further

### Linting and formatting

With [ruff](https://github.com/astral-sh/ruff), not automated yet as part of CI

```bash
ruff check . --fix
ruff format
```
