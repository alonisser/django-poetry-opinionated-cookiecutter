from .development import *  # noqa: F403
from .development import env

ENVIRONMENT_NAME = "Testing"
ENABLE_API_DOCS = False

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
# Defaults to the docker-compose database, published on port 5433.
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgresql://{{cookiecutter.__project_slug}}_user:{{cookiecutter.__project_slug}}_pass@127.0.0.1:5433/{{cookiecutter.__project_slug}}_db",
    )
}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
