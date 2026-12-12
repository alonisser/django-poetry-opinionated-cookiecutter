#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys


def main():
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "{{cookiecutter.__project_slug}}.settings")
    # Local commands default to Development; servers (wsgi/asgi) require DJANGO_ENV.
    os.environ.setdefault("DJANGO_ENV", "Development")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
