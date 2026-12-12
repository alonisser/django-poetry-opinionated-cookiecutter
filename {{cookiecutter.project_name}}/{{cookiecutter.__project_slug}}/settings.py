"""Django settings for {{cookiecutter.project_name}}.

DJANGO_ENV selects the environment: Development, Testing, Staging or Production.
It is required (only manage.py falls back to Development, for local commands), and
so are DJANGO_SECRET_KEY and DATABASE_URL in Staging and Production. Values that vary
per deployment are read from environment variables with django-environ.

https://docs.djangoproject.com/en/6.1/topics/settings/
"""

import datetime
from pathlib import Path

import environ
from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP

env = environ.Env()


def env_list(var, default):
    """A comma-separated variable; items are stripped and empty ones dropped."""
    return [item.strip() for item in env.list(var, default=default) if item.strip()]


FLAG_VALUES = {"true": True, "1": True, "yes": True, "on": True}
FLAG_VALUES |= {"false": False, "0": False, "no": False, "off": False}


def env_flag(var, default):
    """A boolean variable. Unset or empty means `default`; anything unrecognised fails."""
    raw = env.str(var, default="").strip().lower()
    if not raw:
        return default
    if raw not in FLAG_VALUES:
        raise ImproperlyConfigured(
            f"{var} must be one of {', '.join(FLAG_VALUES)}, not {raw!r}"
        )
    return FLAG_VALUES[raw]


def env_int(var, default):
    """An integer variable. Unset or empty means `default`; anything else must parse."""
    raw = env.str(var, default="").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ImproperlyConfigured(f"{var} must be an integer, not {raw!r}") from None


ENVIRONMENTS = ("Development", "Testing", "Staging", "Production")
ENVIRONMENT_NAME = env.str("DJANGO_ENV")
if ENVIRONMENT_NAME not in ENVIRONMENTS:
    raise ImproperlyConfigured(
        f"DJANGO_ENV must be one of {', '.join(ENVIRONMENTS)}, not {ENVIRONMENT_NAME!r}"
    )
IS_TESTING = ENVIRONMENT_NAME == "Testing"
# Staging and Production run behind a proxy, serve JSON only and store files on S3.
IS_DEPLOYED = ENVIRONMENT_NAME in ("Staging", "Production")
# The OpenAPI schema and its UIs are served only in Development.
ENABLE_API_DOCS = ENVIRONMENT_NAME == "Development"


def local_default(value):
    """Deployed environments must set the variable; local ones fall back to `value`."""
    return env.NOTSET if IS_DEPLOYED else value


BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = env.str(
    "DJANGO_SECRET_KEY",
    default=local_default("{{ random_ascii_string(50) }}"),
)

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = not IS_DEPLOYED

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS",
    default=[] if IS_DEPLOYED else ["web", "localhost", "127.0.0.1"],
)
CORS_ALLOW_ALL_ORIGINS = not IS_DEPLOYED
CORS_ALLOWED_ORIGINS = env_list("DJANGO_CORS_ALLOWED_ORIGINS", default=[])
# For running in a container and needing the admin.
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    default=[] if IS_DEPLOYED else ["https://*.127.0.0.1"],
)

SILENCED_SYSTEM_CHECKS = []
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
# Heroku's router always serves https, so redirecting is safe there by default.
SSL_REDIRECT_DEFAULT = {% if cookiecutter.heroku_app_name | length %}True{% else %}False{% endif %}

if IS_DEPLOYED:
    # Deployments serve HTTPS (TLS ends at the load balancer or router in front).
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # The proxy in front (load balancer, Heroku router) sets X-Forwarded-Proto on every
    # request, so request.is_secure() and https CSRF origins work. The app must not be
    # reachable without that proxy, or clients could forge the header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    # Opt-in: browsers then refuse plain http to this host for this many seconds.
    # Set SECURE_HSTS_INCLUDE_SUBDOMAINS and SECURE_HSTS_PRELOAD here to extend it.
    SECURE_HSTS_SECONDS = env_int("DJANGO_SECURE_HSTS_SECONDS", default=0)
    SECURE_SSL_REDIRECT = env_flag(
        "DJANGO_SECURE_SSL_REDIRECT", default=SSL_REDIRECT_DEFAULT
    )
    # Load balancer health checks call over plain http.
    SECURE_REDIRECT_EXEMPT = [r"^health_check$"]
    # check --deploy warns about each opt-in left off; silence exactly those.
    SILENCED_SYSTEM_CHECKS += [
        check
        for check, enabled in (
            ("security.W004", SECURE_HSTS_SECONDS),
            ("security.W005", SECURE_HSTS_INCLUDE_SUBDOMAINS),
            ("security.W021", SECURE_HSTS_PRELOAD),
            ("security.W008", SECURE_SSL_REDIRECT),
        )
        if not enabled
    ]

# Report-only: browsers log violations instead of blocking. Collect them at
# DJANGO_CSP_REPORT_URI, tighten the policy, then move it to SECURE_CSP to enforce.
SECURE_CSP_REPORT_ONLY = {"default-src": [CSP.SELF]}
if _csp_report_uri := env.str("DJANGO_CSP_REPORT_URI", default=""):
    SECURE_CSP_REPORT_ONLY["report-uri"] = _csp_report_uri

THIRD_PARTY_APPS = [
    "corsheaders",
    "rest_framework_simplejwt",
    "rest_framework",
    "django_extensions",
    "import_export",
    "drf_spectacular",
]
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]
{{cookiecutter.project_name|replace('-','_')|upper}}_APPS = []
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + {{cookiecutter.project_name|replace('-','_')|upper}}_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
{%- if cookiecutter.heroku_app_name | length %}
    # Serves static files (e.g. the admin) on Heroku.
    *(["whitenoise.middleware.WhiteNoiseMiddleware"] if IS_DEPLOYED else []),
{%- endif %}
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
    "{{cookiecutter.__project_slug}}.middleware.TimezoneMiddleware",
    "querycount.middleware.QueryCountMiddleware",
]
QUERYCOUNT = {
    "THRESHOLDS": {
        "MEDIUM": 50,
        "HIGH": 200,
        "MIN_TIME_TO_LOG": 0,
        "MIN_QUERY_COUNT_TO_LOG": 5,
    },
    "IGNORE_REQUEST_PATTERNS": [],
    "IGNORE_SQL_PATTERNS": [],
    "DISPLAY_DUPLICATES": None,
    "RESPONSE_HEADER": None,
}

ROOT_URLCONF = "{{cookiecutter.__project_slug}}.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # CSP nonces for templates (the admin uses them) once a policy adds CSP.NONCE.
                "django.template.context_processors.csp",
            ],
        },
    },
]

WSGI_APPLICATION = "{{cookiecutter.__project_slug}}.wsgi.application"

# Tests default to the docker-compose database, published on port 5433.
_local_db_port = 5433 if IS_TESTING else 5432
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=local_default(
            f"postgresql://{{cookiecutter.__project_slug}}_user:{{cookiecutter.__project_slug}}_pass@127.0.0.1:{_local_db_port}/{{cookiecutter.__project_slug}}_db"
        ),
    )
}

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
if IS_TESTING:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_FILTER_BACKENDS": ["django_filters.rest_framework.DjangoFilterBackend"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",)
    + (() if IS_DEPLOYED else ("rest_framework.renderers.BrowsableAPIRenderer",)),
    "PAGE_SIZE": 30,
}
if IS_DEPLOYED:
    # Trust one proxy hop when reading X-Forwarded-For, so throttling can't be spoofed.
    REST_FRAMEWORK["NUM_PROXIES"] = 1

SIMPLE_JWT = {
    # More options: https://django-rest-framework-simplejwt.readthedocs.io/en/latest/settings.html
    "ACCESS_TOKEN_LIFETIME": datetime.timedelta(days=30)
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
# The timezone TimezoneMiddleware activates for every request.
USER_TZ = env.str("DJANGO_USER_TZ", default="Asia/Jerusalem")

STATIC_ROOT = BASE_DIR / "static"
STATIC_URL = "/static/"
_file_storage = {
    "Development": "django.core.files.storage.FileSystemStorage",
    "Testing": "django.core.files.storage.InMemoryStorage",
}.get(ENVIRONMENT_NAME, "storages.backends.s3.S3Storage")
STORAGES = {
    "default": {"BACKEND": _file_storage},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
AWS_STORAGE_BUCKET_NAME = env.str("S3_STORAGE", default=None)
MEDIA_ROOT = env.str("DJANGO_MEDIA_ROOT", default=str(BASE_DIR / "media"))
MEDIA_URL = "/media/"
