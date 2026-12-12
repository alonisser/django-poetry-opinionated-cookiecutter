"""Shared by staging and production."""

from .base import *  # noqa: F403
from .base import {% if cookiecutter.heroku_app_name | length %}MIDDLEWARE, {% endif %}REST_FRAMEWORK, env

DEBUG = False
CORS_ALLOW_ALL_ORIGINS = False
AWS_STORAGE_BUCKET_NAME = env.str("S3_STORAGE", default=None)

REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    # Trust one proxy hop when reading X-Forwarded-For, so throttling can't be spoofed.
    "NUM_PROXIES": 1,
}
{%- if cookiecutter.heroku_app_name | length %}

# Heroku terminates TLS at its router: trust its header and redirect http to https.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
# Serves static files (e.g. the admin) straight after the security middleware.
MIDDLEWARE = [
    MIDDLEWARE[0],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
]
{%- endif %}
