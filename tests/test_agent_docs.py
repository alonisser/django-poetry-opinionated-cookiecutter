"""The generated project ships one agent doc, AGENTS.md, that CLAUDE.md points to."""
import pytest
from conftest import DEFAULT_CONTEXT

RETIRED_TERMS = ("poetry", "DJANGO_CONFIGURATION", "make init-dev", "KNOWLEDGEBASE")
VARIANTS = {
    "default": {},
    "heroku": {"heroku_app_name": "my-heroku-app"},
    "aws": {"is_aws_app": True},
}


@pytest.fixture(params=sorted(VARIANTS))
def project(cookies, request):
    result = cookies.bake(extra_context={**DEFAULT_CONTEXT, **VARIANTS[request.param]})
    assert result.exit_code == 0, result.exception
    return result.project_path


def test_agents_md_is_the_single_agent_doc(project):
    assert (project / "AGENTS.md").is_file()
    assert not (project / "KNOWLEDGEBASE.md").exists()
    assert "@AGENTS.md" in (project / "CLAUDE.md").read_text(encoding="utf-8")


def test_agent_docs_drop_retired_tooling(project):
    for doc in ("AGENTS.md", "CLAUDE.md"):
        text = (project / doc).read_text(encoding="utf-8")
        assert not [term for term in RETIRED_TERMS if term.lower() in text.lower()], doc


def test_agents_md_describes_only_the_chosen_deploy_targets(cookies):
    def agents_md(**context):
        result = cookies.bake(extra_context={**DEFAULT_CONTEXT, **context})
        return (result.project_path / "AGENTS.md").read_text(encoding="utf-8")

    plain = agents_md()
    assert "**Heroku**" not in plain and "**AWS**" not in plain
    assert "**Heroku**" in agents_md(heroku_app_name="my-heroku-app")
    assert "**AWS**" in agents_md(is_aws_app=True)
