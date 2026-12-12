import re
import sys

# The generated settings use Django 6.0+ features (CSP middleware, BigAutoField by default).
MIN_DJANGO = (6, 0)
VERSIONS = {
    "python_version": "{{ cookiecutter.python_version }}",
    "django_version": "{{ cookiecutter.django_version }}",
}

for option, value in VERSIONS.items():
    if not re.fullmatch(r"\d+\.\d+", value):
        sys.exit(f"ERROR: {option} must be MAJOR.MINOR (for example 3.15 or 6.1), not {value!r}")

if tuple(int(part) for part in VERSIONS["django_version"].split(".")) < MIN_DJANGO:
    sys.exit(f"ERROR: django_version must be {'.'.join(map(str, MIN_DJANGO))} or later, not {VERSIONS['django_version']!r}")
