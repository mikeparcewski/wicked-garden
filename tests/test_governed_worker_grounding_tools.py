"""The governed-worker skill (the one skill every unit is directed to) names estate tools a seat can actually call.

core#2213: on a team run the seats were asked to use the graph, memory and knowledge, but the only skill they
opened named no tool for them, so they guessed `search.code` and `graph.callers`; the broker relay refused both
(`estate:not-relayed`). The names below mirror wicked-crew's relay allowlist
(packages/crew/src/mcp/estate-relay.ts: ESTATE_GRAPH_TOOLS, ESTATE_VISIBLE_TOOLS, MEMORY_*, RULES_RECALL_TOOL).
"""
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "governed-worker" / "SKILL.md"

RELAYED = {
    "SearchEntity", "RetrieveEntity", "TraverseGraph", "ExportScope", "FetchContent", "ContextBundle", "Path",
    "BlastRadius", "Lineage", "RankHotspots", "Communities", "RulesInventory",
    "rules.recall", "memory.recall", "memory.list", "proposal.list", "proposal.submit",
    "knowledge.recall", "knowledge.recall_about_code", "knowledge.source_catalog", "knowledge.neighbors",
}


def _text() -> str:
    return SKILL.read_text(encoding="utf-8")


def test_every_tool_named_in_a_call_example_is_relayed():
    named = set(re.findall(r'"tool"\s*:\s*"([^"]+)"', _text()))
    assert named, "the skill must show at least one call example"
    assert named <= RELAYED, f"not relayed: {sorted(named - RELAYED)}"


def test_skill_names_one_read_for_graph_memory_and_knowledge():
    text = _text()
    for tool in ("SearchEntity", "BlastRadius", "memory.recall", "knowledge.recall", "rules.recall"):
        assert f"`{tool}`" in text, tool


def test_skill_names_the_guessed_tools_only_as_non_tools():
    text = _text()
    for guessed in ("search.code", "graph.callers"):
        assert guessed in text and "are not\n  tools" in text
