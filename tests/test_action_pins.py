"""Raw-text checks on action pins, covering commented-out blocks that YAML parsing drops.

Dependabot cannot read the Jinja template workflow, so every action it uses must also be
pinned in a root workflow (`.github/workflows/action-pins.yml` for template-only actions),
and the template must use the same SHA. A Dependabot bump stays red until the template matches.
"""
import re
from collections import defaultdict

from workflow_rules import ACTION_PIN, ROOT_WORKFLOWS, TEMPLATE_WORKFLOWS, source_action_refs

VERSION_COMMENT = re.compile(r"^\s*#\s*v\d+\.\d+\.\d+\s*$")


def _all_refs():
    yield from source_action_refs(ROOT_WORKFLOWS)
    yield from source_action_refs(TEMPLATE_WORKFLOWS)


def test_every_pin_is_a_sha_with_a_version_comment():
    for path, ref, rest in _all_refs():
        assert ACTION_PIN.match(ref), f"{path}: unpinned {ref}"
        assert VERSION_COMMENT.match(rest), f"{path}: {ref} lacks a `# vX.Y.Z` comment"


def test_every_template_action_is_pinned_in_a_root_workflow():
    def actions(directory):
        return {ref.split("@")[0] for _, ref, _ in source_action_refs(directory)}

    missing = actions(TEMPLATE_WORKFLOWS) - actions(ROOT_WORKFLOWS)
    assert not missing, f"add these to .github/workflows/action-pins.yml: {missing}"


def test_each_action_is_pinned_to_one_sha_across_all_workflows():
    pins = defaultdict(set)
    for _, ref, rest in _all_refs():
        action, sha = ref.split("@")
        pins[action].add((sha, rest.strip()))
    drifted = {action: found for action, found in pins.items() if len(found) > 1}
    assert not drifted, f"actions pinned differently across workflows: {drifted}"
