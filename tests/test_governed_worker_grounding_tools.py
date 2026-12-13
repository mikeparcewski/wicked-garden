"""The governed-worker skill (the one skill every unit is directed to) names estate tools a seat can actually call.

core#2213: on a team run the seats were asked to use the graph, memory and knowledge, but the only skill they
opened named no tool for them, so they guessed `search.code` and `graph.callers`; the broker relay refused both
(`estate:not-relayed`). The names below mirror wicked-crew's relay allowlist
(packages/crew/src/mcp/estate-relay.ts: ESTATE_GRAPH_TOOLS, ESTATE_VISIBLE_TOOLS, MEMORY_*, RULES_RECALL_TOOL).
"""
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "governed-worker" / "SKILL.md"

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import _estate_client  # noqa: E402

# The shim's own list of what crew relays (`BROKER_TOOLS`, mirroring estate-relay.ts).
RELAYED = set(_estate_client.BROKER_TOOLS)


def _text() -> str:
    return SKILL.read_text(encoding="utf-8")


def test_every_tool_named_in_a_call_example_is_relayed():
    named = set(re.findall(r'"tool"\s*:\s*"([^"]+)"', _text()))
    assert named, "the skill must show at least one call example"
    assert named <= RELAYED, f"not relayed: {sorted(named - RELAYED)}"


def test_every_backticked_tool_in_a2a_is_relayed():
    text = _text()
    block = text[text.index("- **A2a"):text.index("- **A3")]
    named = {t for t in re.findall(r"`([A-Za-z][A-Za-z_.]*)`", block) if t[0].isupper() or "." in t}
    named -= {"search.code", "graph.callers", "estate:not-relayed", "BROKER_TOOLS"}
    assert {"SearchEntity", "BlastRadius", "memory.recall", "knowledge.recall", "rules.recall"} <= named
    assert named <= RELAYED, f"not relayed: {sorted(named - RELAYED)}"


def test_skill_names_one_read_for_graph_memory_and_knowledge():
    text = _text()
    for tool in ("SearchEntity", "BlastRadius", "memory.recall", "knowledge.recall", "rules.recall"):
        assert f"`{tool}`" in text, tool


def test_skill_names_the_guessed_tools_only_as_non_tools():
    flat = " ".join(_text().split())
    assert "`search.code` and `graph.callers` are not tools" in flat


def test_a2a_does_not_claim_exclusivity_over_the_shim_list():
    text = _text()
    block = " ".join(text[text.index("- **A2a"):text.index("- **A3")].split())
    assert "any other is refused" not in block
    named = set(re.findall(r"`([A-Za-z][A-Za-z_.]*)`", block))
    extra = {t for t in RELAYED if t[0].isupper() or "." in t} - named
    # Every shim-listed read the skill does not name must be covered by a pointer to the list itself.
    # (proposal.submit is written by the capture flow in A7, not a grounding read.)
    extra -= {"proposal.submit"}
    assert not extra or "`BROKER_TOOLS`" in block, f"unnamed relayed reads with no pointer: {sorted(extra)}"
