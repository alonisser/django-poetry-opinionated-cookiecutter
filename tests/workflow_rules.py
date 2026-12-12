"""Shared constants and loaders for the workflow hardening tests."""
import re
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
ROOT_WORKFLOWS = REPO_ROOT / ".github" / "workflows"
TEMPLATE_WORKFLOWS = REPO_ROOT / "{{cookiecutter.project_name}}" / ".github" / "workflows"

ACTION_PIN = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
USES_LINE = re.compile(r"^[\s#-]*uses:\s*(?P<ref>\S+)(?P<rest>.*)$", re.MULTILINE)


def workflow_files(directory):
    return sorted(p for pattern in ("*.yml", "*.yaml") for p in directory.glob(pattern))


def _normalise_triggers(triggers):
    if isinstance(triggers, str):
        return {triggers: None}
    if isinstance(triggers, list):
        return dict.fromkeys(triggers)
    return triggers or {}


def load_workflow(path):
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    # YAML 1.1 parses the bare key `on` as the boolean True.
    workflow["triggers"] = _normalise_triggers(workflow.pop("on", workflow.pop(True, None)))
    return workflow


def uses_refs(workflow):
    for job in workflow["jobs"].values():
        if "uses" in job:  # reusable workflow
            yield job["uses"]
        yield from (step["uses"] for step in job.get("steps", []) if "uses" in step)


def steps(workflow):
    for job in workflow["jobs"].values():
        yield from job.get("steps", [])


def source_action_refs(directory):
    """Yield (file, ref, trailing text) for every action `uses:` line, commented ones included."""
    for path in workflow_files(directory):
        for match in USES_LINE.finditer(path.read_text(encoding="utf-8")):
            ref = match["ref"]
            if "@" in ref and not ref.startswith(("./", "docker://")):
                yield path.relative_to(REPO_ROOT), ref, match["rest"]
