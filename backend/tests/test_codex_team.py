"""Validate the repository-scoped Codex configuration in the existing CI suite."""

import re
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
CODEX = ROOT / ".codex"
SKILLS = ROOT / ".agents" / "skills"
ROLES = {
    "ocr_engineer",
    "benchmark_auditor",
    "backend_engineer",
    "frontend_engineer",
    "test_engineer",
    "independent_reviewer",
}
WORKFLOWS = {"ocr-pdf-knowledge-map", "benchmark-first", "fullstack-integration", "release-verification"}


def test_project_agents():
    config = tomllib.loads((CODEX / "config.toml").read_text(encoding="utf-8"))
    agents = config["agents"]
    assert agents["enabled"] is True
    limit = agents["max_concurrent_threads_per_session"]
    assert type(limit) is int and limit == 4
    assert agents["default_subagent_reasoning_effort"] == "medium"
    assert {path.stem for path in (CODEX / "agents").glob("*.toml")} == ROLES


@pytest.mark.parametrize("role", sorted(ROLES))
def test_custom_agent(role):
    path = CODEX / "agents" / f"{role}.toml"
    agent = tomllib.loads(path.read_text(encoding="utf-8"))
    assert agent["name"] == role
    high_effort = role in {"independent_reviewer", "benchmark_auditor"}
    assert agent["model_reasoning_effort"] == ("high" if high_effort else "medium")
    for field in ("description", "developer_instructions"):
        assert isinstance(agent[field], str) and agent[field].strip()
    for doc in ("AGENTS.md", "docs/CODEX_TEAM.md"):
        assert role in (ROOT / doc).read_text(encoding="utf-8")


@pytest.mark.parametrize("name", sorted(WORKFLOWS))
def test_project_skill(name):
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    header, separator, body = text[4:].partition("\n---\n")
    assert separator and body.strip()
    metadata = yaml.safe_load(header)
    assert metadata["name"] == name
    description = metadata["description"]
    assert isinstance(description, str) and 0 < len(description.strip()) <= 1024
    if name == "ocr-pdf-knowledge-map":
        assert "backend/ocr/.claude/skills/ocr-pdf-knowledge-map/SKILL.md" in body


def test_team_document_links():
    docs = [ROOT / "AGENTS.md", ROOT / "docs/CODEX_TEAM.md", *SKILLS.glob("*/SKILL.md")]
    docs.extend((ROOT / "docs/ai").glob("*.md"))
    for doc in docs:
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            url = urlsplit(link)
            if not url.scheme and url.path:
                target = (doc.parent / unquote(url.path)).resolve()
                assert target.is_relative_to(ROOT) and target.exists(), (doc, link)
