from .base import *  # noqa: F403
from .base import env

ENVIRONMENT_NAME = "Development"
ENABLE_API_DOCS = True

CORS_ALLOW_ALL_ORIGINS = True
ALLOWED_HOSTS = env.list(
    "DJANGO_ALLOWED_HOSTS", default=["web", "localhost", "127.0.0.1"]
)
CSRF_TRUSTED_ORIGINS = env.list(
    "DJANGO_CSRF_TRUSTED_ORIGINS", default=["https://*.127.0.0.1"]
)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
