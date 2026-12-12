"""The settings each generated environment resolves to, read inside the baked project."""

# Printed as JSON by `manage.py shell`; covers every setting the environments override.
SNAPSHOT_CODE = """
import json
from django.conf import settings as s
db = s.DATABASES["default"]
print(json.dumps({
    "DEBUG": s.DEBUG,
    "SECRET_KEY": s.SECRET_KEY,
    "ALLOWED_HOSTS": list(s.ALLOWED_HOSTS),
    "CORS_ALLOW_ALL_ORIGINS": getattr(s, "CORS_ALLOW_ALL_ORIGINS", None),
    "CORS_ALLOWED_ORIGINS": list(s.CORS_ALLOWED_ORIGINS),
    "CSRF_TRUSTED_ORIGINS": list(s.CSRF_TRUSTED_ORIGINS),
    "DEFAULT_STORAGE": s.STORAGES["default"]["BACKEND"],
    "STATIC_STORAGE": s.STORAGES["staticfiles"]["BACKEND"],
    "AWS_STORAGE_BUCKET_NAME": getattr(s, "AWS_STORAGE_BUCKET_NAME", None),
    "RENDERERS": list(s.REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"]),
    "NUM_PROXIES": s.REST_FRAMEWORK.get("NUM_PROXIES"),
    "PASSWORD_HASHER": s.PASSWORD_HASHERS[0],
    "MIDDLEWARE_HEAD": list(s.MIDDLEWARE[:2]),
    "SECURE_SSL_REDIRECT": s.SECURE_SSL_REDIRECT,
    "SECURE_PROXY_SSL_HEADER": list(s.SECURE_PROXY_SSL_HEADER or []),
    "SECURE_REDIRECT_EXEMPT": s.SECURE_REDIRECT_EXEMPT,
    "SECURE_HSTS_SECONDS": s.SECURE_HSTS_SECONDS,
    "SESSION_COOKIE_SECURE": s.SESSION_COOKIE_SECURE,
    "CSRF_COOKIE_SECURE": s.CSRF_COOKIE_SECURE,
    "USER_TZ": getattr(s, "USER_TZ", None),
    "CSP_REPORT_URI": s.SECURE_CSP_REPORT_ONLY.get("report-uri"),
    "MEDIA_ROOT": str(s.MEDIA_ROOT),
    "DB_ENGINE": db["ENGINE"],
    "DB_HOST": db["HOST"],
    "DB_NAME": db["NAME"],
    "DB_PORT": str(db.get("PORT", "")),
}, sort_keys=True))
"""

DEVELOPMENT = {
    "DEBUG": True,
    "ALLOWED_HOSTS": ["web", "localhost", "127.0.0.1"],
    "CORS_ALLOW_ALL_ORIGINS": True,
    "CORS_ALLOWED_ORIGINS": [],
    "CSRF_TRUSTED_ORIGINS": ["https://*.127.0.0.1"],
    "DEFAULT_STORAGE": "django.core.files.storage.FileSystemStorage",
    "STATIC_STORAGE": "django.contrib.staticfiles.storage.StaticFilesStorage",
    "RENDERERS": ["rest_framework.renderers.JSONRenderer", "rest_framework.renderers.BrowsableAPIRenderer"],
    "NUM_PROXIES": None,
    "PASSWORD_HASHER": "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "MIDDLEWARE_HEAD": [
        "django.middleware.security.SecurityMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
    ],
    "SECURE_SSL_REDIRECT": False,
    "SECURE_PROXY_SSL_HEADER": [],
    "SECURE_REDIRECT_EXEMPT": [],
    "SECURE_HSTS_SECONDS": 0,
    "SESSION_COOKIE_SECURE": False,
    "CSRF_COOKIE_SECURE": False,
    "USER_TZ": "Asia/Jerusalem",
    "CSP_REPORT_URI": None,
    "MEDIA_ROOT": "<project>/media",
    "DB_ENGINE": "django.db.backends.postgresql",
    "DB_HOST": "127.0.0.1",
    "DB_NAME": "<slug>_db",
    "DB_PORT": "5432",
}
TESTING = {
    **DEVELOPMENT,
    "DEFAULT_STORAGE": "django.core.files.storage.InMemoryStorage",
    "PASSWORD_HASHER": "django.contrib.auth.hashers.MD5PasswordHasher",
    "DB_PORT": "5433",
}
DEPLOYED = {
    **DEVELOPMENT,
    "DEBUG": False,
    "ALLOWED_HOSTS": ["example.com"],
    "CORS_ALLOW_ALL_ORIGINS": False,
    "CSRF_TRUSTED_ORIGINS": [],
    "DEFAULT_STORAGE": "storages.backends.s3.S3Storage",
    "RENDERERS": ["rest_framework.renderers.JSONRenderer"],
    "NUM_PROXIES": 1,
    # Deployments serve HTTPS, so cookies are never sent over plain http.
    "SESSION_COOKIE_SECURE": True,
    "CSRF_COOKIE_SECURE": True,
    # Every deployment sits behind a proxy (ALB, Heroku router) that sets this header,
    # so request.is_secure() and https CSRF origins work whether or not it redirects.
    "SECURE_PROXY_SSL_HEADER": ["HTTP_X_FORWARDED_PROTO", "https"],
    # Load balancer health checks call over plain http.
    "SECURE_REDIRECT_EXEMPT": [r"^health_check$"],
    "DB_HOST": "db.deployed",
    "DB_NAME": "deployed_db",
}
# Heroku terminates TLS at its router, so deployed environments trust its proxy header.
HEROKU_DEPLOYED = {
    **DEPLOYED,
    # WhiteNoise serves static files right after the security middleware.
    "MIDDLEWARE_HEAD": [
        "django.middleware.security.SecurityMiddleware",
        "whitenoise.middleware.WhiteNoiseMiddleware",
    ],
    "SECURE_SSL_REDIRECT": True,
    "SECURE_PROXY_SSL_HEADER": ["HTTP_X_FORWARDED_PROTO", "https"],
}
EXPECTED = {
    ("default", "Development"): DEVELOPMENT,
    ("default", "Testing"): TESTING,
    ("default", "Staging"): DEPLOYED,
    ("default", "Production"): DEPLOYED,
    ("heroku", "Development"): DEVELOPMENT,
    ("heroku", "Testing"): TESTING,
    ("heroku", "Staging"): HEROKU_DEPLOYED,
    ("heroku", "Production"): HEROKU_DEPLOYED,
}

# Every deployment-specific variable, with the spacing people write by hand.
OVERRIDES = {
    "DJANGO_ALLOWED_HOSTS": "a.example, b.example",
    "DJANGO_CORS_ALLOWED_ORIGINS": "https://a.example, https://b.example",
    "DJANGO_CSRF_TRUSTED_ORIGINS": "https://a.example, https://b.example",
    "DJANGO_USER_TZ": "America/New_York",
    "DJANGO_CSP_REPORT_URI": "https://reports.example/csp",
    "DJANGO_MEDIA_ROOT": "/srv/media",
    "DATABASE_URL": "postgresql://user:pass@db.example:6543/override_db",
}
OVERRIDDEN = {
    "ALLOWED_HOSTS": ["a.example", "b.example"],
    "CORS_ALLOWED_ORIGINS": ["https://a.example", "https://b.example"],
    "CSRF_TRUSTED_ORIGINS": ["https://a.example", "https://b.example"],
    "USER_TZ": "America/New_York",
    "CSP_REPORT_URI": "https://reports.example/csp",
    "MEDIA_ROOT": "/srv/media",
    "DB_HOST": "db.example",
    "DB_NAME": "override_db",
    "DB_PORT": "6543",
}


def snapshot(project, environment, extra_env=None):
    """The settings `environment` resolves to, with machine-specific paths normalised."""
    values = project.shell_json(SNAPSHOT_CODE, environment=environment, extra_env=extra_env)
    values["MEDIA_ROOT"] = values["MEDIA_ROOT"].replace(str(project.path), "<project>")
    values["DB_NAME"] = values["DB_NAME"].replace(project.slug, "<slug>")
    return values
