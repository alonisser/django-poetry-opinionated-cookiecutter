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


# Lock modes only make sense for a project that already has a lockfile, and the
# project's own .python-version must pick its Python (CI's setup-uv exports UV_PYTHON).
INHERITED_UV_SETTINGS = ("UV_LOCKED", "UV_FROZEN", "UV_PYTHON")


def lock_dependencies():
    """Write uv.lock so `uv sync --locked` works in Docker and CI from the first commit."""
    uv = shutil.which("uv")
    if uv is None:
        sys.exit("ERROR: uv is required to generate this project: https://docs.astral.sh/uv/")
    env = {key: value for key, value in os.environ.items() if key not in INHERITED_UV_SETTINGS}
    # uv's own progress and errors stream straight to the terminal.
    if subprocess.run([uv, "lock"], env=env).returncode != 0:
        sys.exit(
            "ERROR: `uv lock` failed (see uv's output above). Resolving needs access to PyPI. "
            "Re-run with --keep-project-on-failure to keep the generated files."
        )


remove_unused_paths()
lock_dependencies()
