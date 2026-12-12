import os
import shutil
import subprocess
import sys

# From cookiecutter doc examples: https://cookiecutter.readthedocs.io/en/latest/advanced/hooks.html#example-conditional-files-directories

REMOVE_PATHS = [
    '{% if cookiecutter.heroku_app_name | length == 0 %}Procfile{% endif %}',
]


def remove_unused_paths():
    for path in REMOVE_PATHS:
        path = path.strip()
        if path and os.path.exists(path):
            os.unlink(path) if os.path.isfile(path) else os.rmdir(path)


def lock_dependencies():
    """Write uv.lock so `uv sync --locked` works in Docker and CI from the first commit."""
    uv = shutil.which("uv")
    if uv is None:
        sys.exit("ERROR: uv is required to generate this project: https://docs.astral.sh/uv/")
    result = subprocess.run([uv, "lock"], capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"ERROR: `uv lock` failed (it needs network access):\n{result.stderr}")


remove_unused_paths()
lock_dependencies()
