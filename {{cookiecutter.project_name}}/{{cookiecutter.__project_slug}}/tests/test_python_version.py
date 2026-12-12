import re

from django.conf import settings


def test_docker_image_matches_python_version():
    pinned = (settings.BASE_DIR / ".python-version").read_text().strip()
    dockerfile = (settings.BASE_DIR / "ecs" / "Dockerfile").read_text()
    image = re.search(r"^FROM python:(\S+?)-slim", dockerfile, re.MULTILINE)
    assert image, (
        "ecs/Dockerfile must start from an official python:<version>-slim image"
    )
    assert image.group(1) == pinned, (
        f"Dockerfile uses {image.group(1)}, .python-version is {pinned}"
    )
