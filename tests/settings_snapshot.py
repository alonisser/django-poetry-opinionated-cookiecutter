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
    "DEFAULT_STORAGE": s.STORAGES["default"]["BACKEND"],
    "STATIC_STORAGE": s.STORAGES["staticfiles"]["BACKEND"],
    "AWS_STORAGE_BUCKET_NAME": getattr(s, "AWS_STORAGE_BUCKET_NAME", None),
    "RENDERERS": list(s.REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"]),
    "NUM_PROXIES": s.REST_FRAMEWORK.get("NUM_PROXIES"),
    "PASSWORD_HASHER": s.PASSWORD_HASHERS[0],
    "WHITENOISE": "whitenoise.middleware.WhiteNoiseMiddleware" in s.MIDDLEWARE,
    "SECURE_SSL_REDIRECT": s.SECURE_SSL_REDIRECT,
    "SECURE_PROXY_SSL_HEADER": list(s.SECURE_PROXY_SSL_HEADER or []),
    "USER_TZ": getattr(s, "USER_TZ", None),
    "MEDIA_ROOT": str(s.MEDIA_ROOT),
    "DB_ENGINE": db["ENGINE"],
    "DB_PORT": str(db.get("PORT", "")),
}, sort_keys=True))
"""

DEVELOPMENT = {
    "DEBUG": True,
    "ALLOWED_HOSTS": ["web", "localhost", "127.0.0.1"],
    "CORS_ALLOW_ALL_ORIGINS": True,
    "DEFAULT_STORAGE": "django.core.files.storage.FileSystemStorage",
    "STATIC_STORAGE": "django.contrib.staticfiles.storage.StaticFilesStorage",
    "RENDERERS": ["rest_framework.renderers.JSONRenderer", "rest_framework.renderers.BrowsableAPIRenderer"],
    "NUM_PROXIES": None,
    "PASSWORD_HASHER": "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "WHITENOISE": False,
    "SECURE_SSL_REDIRECT": False,
    "SECURE_PROXY_SSL_HEADER": [],
    "USER_TZ": "Asia/Jerusalem",
    "MEDIA_ROOT": "<project>/media",
    "DB_ENGINE": "django.db.backends.postgresql",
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
    "DEFAULT_STORAGE": "storages.backends.s3.S3Storage",
    "RENDERERS": ["rest_framework.renderers.JSONRenderer"],
    "NUM_PROXIES": 1,
}
# Heroku terminates TLS at its router, so deployed environments trust its proxy header.
HEROKU_DEPLOYED = {
    **DEPLOYED,
    "WHITENOISE": True,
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
