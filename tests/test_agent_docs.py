"""The generated project ships one agent doc, AGENTS.md, that CLAUDE.md points to."""
import re

import pytest
from conftest import DEFAULT_CONTEXT

RETIRED_TERMS = ("poetry", "DJANGO_CONFIGURATION", "make init-dev", "KNOWLEDGEBASE")
LEFTOVER_TEMPLATE_SYNTAX = re.compile(r"\{\{|\{%|cookiecutter\.")
# Environment variable names: quoted in settings.py, in backticks in AGENTS.md.
VARIABLE_NAME = r"DJANGO_[A-Z_]+|DATABASE_URL|S3_STORAGE"
READ_IN_SETTINGS = re.compile(rf'"({VARIABLE_NAME})"')
LISTED_IN_DOC = re.compile(rf"`({VARIABLE_NAME})`")
# Variant -> the deploy sections AGENTS.md must contain.
VARIANTS = {
    "default": ({}, set()),
    "heroku": ({"heroku_app_name": "my-heroku-app"}, {"**Heroku**"}),
    "aws": ({"is_aws_app": True}, {"**AWS**"}),
    "heroku+aws": ({"heroku_app_name": "my-heroku-app", "is_aws_app": True}, {"**Heroku**", "**AWS**"}),
}
DEPLOY_SECTIONS = {"**Heroku**", "**AWS**"}


@pytest.fixture(params=sorted(VARIANTS))
def baked(cookies, request):
    context, sections = VARIANTS[request.param]
    result = cookies.bake(extra_context={**DEFAULT_CONTEXT, **context})
    assert result.exit_code == 0, result.exception
    return result.project_path, sections


def read(project, name):
    return (project / name).read_text(encoding="utf-8")


def test_agents_md_is_the_single_agent_doc(baked):
    project, _ = baked
    assert (project / "AGENTS.md").is_file()
    assert not (project / "KNOWLEDGEBASE.md").exists()
    assert "@AGENTS.md" in read(project, "CLAUDE.md")


def test_agent_docs_are_rendered_and_drop_retired_tooling(baked):
    project, _ = baked
    for doc in ("AGENTS.md", "CLAUDE.md"):
        text = read(project, doc)
        assert not [term for term in RETIRED_TERMS if term.lower() in text.lower()], doc
        assert not LEFTOVER_TEMPLATE_SYNTAX.search(text), doc


def test_agents_md_describes_only_the_chosen_deploy_targets(baked):
    project, sections = baked
    text = read(project, "AGENTS.md")
    assert {section for section in DEPLOY_SECTIONS if section in text} == sections


def test_agents_md_lists_exactly_the_variables_settings_reads(baked):
    project, _ = baked
    settings = read(project, f"{project.name}/settings.py")
    documented = set(LISTED_IN_DOC.findall(read(project, "AGENTS.md")))
    assert documented == set(READ_IN_SETTINGS.findall(settings))
