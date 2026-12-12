#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys

from {{cookiecutter.__project_slug}}.settings import DEFAULT_SETTINGS_MODULE


def main():
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", DEFAULT_SETTINGS_MODULE)
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
