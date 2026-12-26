#!/usr/bin/env python3
"""
UserPromptSubmit hook — wicked-garden pull-model context assembly.

v6 replaced the v5 push-model orchestrator (deleted in #428) with a pull-model
architecture. The hook is now responsible only for session-level concerns:
  - Setup gate (JSON block decision / onboarding directive)
  - Facilitator re-evaluation directive (v6 Gate 3, #428)
  - Turn counter increment
  - HOT fast-exit on continuation tokens
  - Pull-model directive injection (tiny, ~60-150 chars)
  - Jam / discovery suggestion (signal-gated)
  - Output formatting

v9.2.11 removed the periodic [Memory] nudge that fired every 10 turns.
Periodic reminders without a real signal are noise — Claude knows about
the memory surface (the wicked-garden-mem skill) from AGENTS.md and uses it
when there is something to checkpoint. The proper checkpoint is the mem
skill's `capture` action (session teardown) at session end, not a 10-turn
timer.

Subagents pull context on demand via the wicked-garden-mem and
wicked-garden-search skills rather than having a briefing pushed every turn.
The hook is stdlib-only.

Always fails open — any unhandled exception returns {"continue": true}.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping

# Add shared scripts directory to path.
_PLUGIN_ROOT = Path(os.environ.get("CLAUDE_PLUGIN_ROOT", Path(__file__).resolve().parents[2]))
_SCRIPTS_DIR = _PLUGIN_ROOT / "scripts"
sys.path.insert(0, str(_SCRIPTS_DIR))

# ---------------------------------------------------------------------------
# Ops logger wrapper — fail-silent, never crashes the hook
# ---------------------------------------------------------------------------

def _log(domain, level, event, ok=True, ms=None, detail=None):
    """Ops logger — fail-silent, never crashes the hook."""
    try:
        from _logger import log
        log(domain, level, event, ok=ok, ms=ms, detail=detail)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Turn counter
# ---------------------------------------------------------------------------

def _increment_turn(state) -> int:
    """Increment session turn counter, reset turn progress tracking, and return new value."""
    if state is None:
        return 0
    try:
        new_count = (state.turn_count or 0) + 1
        # Reset turn progress visibility fields (Issue #323)
        state.update(
            turn_count=new_count,
            turn_start_ts=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            turn_tool_count=0,
        )
        state.save()
        return new_count
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# Jam suggestion (session-level, hook-local)
# ---------------------------------------------------------------------------

_JAM_AMBIGUITY_SIGNALS = [
    "options", "tradeoffs", "trade-off", "should we", "brainstorm",
    "alternatives", "pros and cons", "compare", "which approach",
    "what are the", "explore", "think through", "uncertain", "unclear",
    "not sure", "ideas", "different ways",
]


def _has_ambiguity_signals(prompt: str) -> bool:
    """Return True if prompt contains explicit ambiguity / exploration signals."""
    lower = prompt.lower()
    return any(sig in lower for sig in _JAM_AMBIGUITY_SIGNALS)


# Archetypes whose playbook ends in a produces-gate that re-derives through
# wicked-loom. For these, steering is only actionable if it names the exact
# `prove.py` one-liner the agent should reach for at the gate phase. Keyed by
# archetype -> (claim, gate-phase, hard-gate?). Hard gates (incident/migrate/
# review) require an INDEPENDENT attestation, so they carry --with-attestations.
# Archetypes absent from this map (explore, triage) have no produces-gate, so
# no prove hint is emitted for them (silence is correct).
_PROVE_GATE = {
    "build":    ("tests-pass",       "review",               False),
    "specify":  ("criteria-met",     "validate",             False),
    "decide":   ("adr-recorded",     "record",               False),
    "ship":     ("rollout-healthy",  "soak",                 False),
    "review":   ("review-verdict",   "remediate-or-accept",  True),
    "incident": ("incident-resolved", "resolve",             True),
    "migrate":  ("rollback-proven",  "cutover",              True),
}


def _prove_hint_for(archetype: str) -> str | None:
    """Return the concrete `prove:` one-liner for an archetype's produces-gate,
    or None when the archetype has no gate. Tells the agent exactly how to
    re-derive (not assert) the produce at the gate phase. Fail-open: any
    unexpected input yields None rather than raising.

    The verify command is a placeholder (`<verify cmd>`) the agent fills in —
    e.g. the project's test command for build, a `cat <artifact>` + --verifier
    for doc-shaped produces. Hard gates append --with-attestations so the gate
    stays REJECT until an independent evaluator attests.
    """
    spec = _PROVE_GATE.get(archetype)
    if not spec:
        return None
    claim, phase, hard = spec
    line = (
        f"prove: scripts/qe/prove.py {claim} --by \"<verify cmd>\" "
        f"--scope {archetype} --phase {phase}"
    )
    if hard:
        line += " --with-attestations"
    return line


def _with_prove_hints(directive: str, archetypes: list[str]) -> str:
    """Append prove-hint line(s) to a directive for any gated archetypes.

    Dedupes, preserves catalog order, and is a no-op when none of the
    archetypes have a produces-gate. Fail-open on any error (returns the
    original directive unchanged)."""
    try:
        hints = []
        seen = set()
        for a in archetypes:
            if a in seen:
                continue
            seen.add(a)
            h = _prove_hint_for(a)
            if h:
                hints.append(h)
        if not hints:
            return directive
        return directive + "\n" + "\n".join(hints)
    except Exception:
        return directive


# garden#1333: a `prove:` line is steering the agent acts on at the gate
# phase, so it rides only a confident classification. Mirrors
# archetypes_v11.HIGH_CONFIDENCE (kept literal so the hook needs no import
# to decide; tests lock the two together).
_PROVE_MIN_SCORE = 0.7


def _build_archetype_directive(prompt: str, intent: str, state=None) -> str | None:
    """v11 — emit a slim work-shape archetype steering directive.

    Two-tier classification:

    1. **Persisted (LLM)**: when SessionState carries `archetypes_v11` (the
       model classified through the wicked-garden-classify skill), emit its
       tag / shape card.
    2. **Fallback (regex)**: archetypes_v11.detect_archetypes() on the
       prompt. Emits only a HIGH-confidence match; a fall-through (only
       triage) or a medium keyword hit emits nothing (garden#1333: the
       fall-through used to ask for a model classification on every
       ordinary question, and medium hits misrouted status questions).

    Both tiers emit only archetypes scored >= _PROVE_MIN_SCORE, so a
    `prove:` line never rides a low-confidence route; the persisted tier
    is echoed once per classification.
    Silent on simple-edit sessions and on chatter (acknowledgements, status
    checks, short replies). Fail-open on any error.
    """
    if not prompt or not prompt.strip():
        return None
    if intent == "simple-edit":
        return None
    try:
        if _is_chatter(prompt):
            return None
    except Exception:
        return None

    # Tier 1: persisted classification from the classify skill
    persisted = (getattr(state, "archetypes_v11", None) or []) if state else []
    if persisted:
        # The model classified this itself (wicked-garden-classify). Echo it
        # back once per classification, and only its confident archetypes:
        # repeating it on every later turn added nothing (garden#1333).
        real = [a for a in persisted
                if a.get("name") != "triage"
                and float(a.get("score", 0)) >= _PROVE_MIN_SCORE][:3]
        if not real:
            return None
        key = f"{getattr(state, 'classified_at', None)}|" + json.dumps(real, sort_keys=True)
        if getattr(state, "archetype_echoed", None) == key:
            return None
        try:
            state.update(archetype_echoed=key)
        except Exception:
            pass
        if len(real) == 1:
            n = real[0]["name"]
            s = float(real[0]["score"])
            base = f"<wg archetype=\"{n}\" score=\"{s:.2f}\" classified=\"llm\" />"
            return _with_prove_hints(base, [n])
        shape_lines = [f"  - {a['name']} ({float(a['score']):.2f})" for a in real]
        base = (
            "<wg archetypes classified=\"llm\">\n"
            + "\n".join(shape_lines)
            + "\n</wg>"
        )
        return _with_prove_hints(base, [a["name"] for a in real])

    # Tier 2: regex fallback
    try:
        from pathlib import Path as _Path
        import sys as _sys
        _scripts = _Path(__file__).resolve().parents[1].parent / "scripts"
        _crew = _scripts / "crew"
        for p in (_scripts, _crew):
            if str(p) not in _sys.path:
                _sys.path.append(str(p))
        from archetypes_v11 import detect_archetypes
    except Exception:
        return None

    try:
        matches = detect_archetypes(prompt)
    except Exception:
        return None

    high = [(n, s) for (n, s, _e) in matches
            if n != "triage" and s >= _PROVE_MIN_SCORE]
    if not high:
        # Fall-through or medium-only: the regex has no confident route, so
        # it says nothing (garden#1333). The classify skill stays available
        # for the agent to invoke when the work shape matters.
        return None
    if len(high) == 1:
        n, s = high[0]
        base = f"<wg archetype=\"{n}\" score=\"{s:.2f}\" classified=\"regex\" />"
        return _with_prove_hints(base, [n])

    shape_lines = [f"  - {n} ({s:.2f})" for (n, s) in high[:3]]
    base = (
        "<wg archetypes classified=\"regex\">\n"
        + "\n".join(shape_lines)
        + "\n</wg>"
    )
    return _with_prove_hints(base, [n for (n, _s) in high[:3]])


def _suggest_jam(prompt: str, state) -> str | None:
    """Return a jam suggestion string if conditions are met, or None.

    Conditions:
    1. Prompt contains ambiguity signals
    2. Prompt does not already reference a jam command
    3. Hint not shown this session

    Returns the hint string to append, or None if no suggestion should be shown.
    """
    if ":jam:" in prompt.lower() or "/jam:" in prompt.lower():
        return None  # Already using jam — no suggestion needed
    if not _has_ambiguity_signals(prompt):
        return None
    jam_shown = getattr(state, "jam_hint_shown", False) if state else False
    if jam_shown:
        return None

    try:
        if state:
            state.update(jam_hint_shown=True)
    except Exception:
        pass
    return (
        "[Suggestion] This prompt involves exploring options or tradeoffs. "
        "Consider the `wicked-garden-jam` skill's `quick` action for fast structured thinking, "
        "or its `brainstorm` action for a full multi-perspective session."
    )


# ---------------------------------------------------------------------------
# Complexity + risk scoring (inline, no API calls, no external imports)
# ---------------------------------------------------------------------------

_SYNTHESIS_THRESHOLD = 0.40  # complexity >= this OR is_risky → trigger synthesis

_DEEP_WORK_SIGNALS = frozenset({
    "implement", "architecture", "design", "refactor", "migrate",
    "integrate", "why does", "how does", "why is", "how do", "how should",
    "explain", "compare", "analyze", "review", "investigate", "diagnose",
    "difference between", "best approach", "should i", "what if",
    "trade-off", "tradeoff", "what happens", "what would",
})

_RISK_SIGNALS = frozenset({
    "delete", "drop table", "remove all", "migration", "production", "prod ",
    "deploy", "breaking change", "credentials", "secret key",
    "password", "force push", "hard reset",
})
# Risk signals that must match as whole words (not substrings)
_RISK_WORD_SIGNALS = frozenset({"auth token", "api key", "rollback", "purge", "truncate"})

_MULTI_PART_SIGNALS = frozenset({
    "and also", "additionally", "furthermore", "first,", "second,",
    "third,", "as well as", "along with",
})


def _score_complexity_and_risk(prompt: str, state) -> tuple[float, bool]:
    """Fast inline complexity + risk scoring. No external imports, <1ms."""
    words = prompt.split()
    word_count = len(words)
    prompt_lower = prompt.lower()

    complexity = 0.0

    # Length signals (longer = more likely complex)
    if word_count > 8:  complexity += 0.10
    if word_count > 25: complexity += 0.10
    if word_count > 60: complexity += 0.10
    if word_count > 110: complexity += 0.05

    # Multi-part signals
    if any(s in prompt_lower for s in _MULTI_PART_SIGNALS): complexity += 0.15
    if prompt.count("?") > 1: complexity += 0.10

    # Deep work signals (understanding / analysis / design)
    matches = sum(1 for s in _DEEP_WORK_SIGNALS if s in prompt_lower)
    complexity += min(matches * 0.15, 0.30)

    # Novelty: prompt topics not in session history → new territory
    try:
        session_topics = set(getattr(state, "topics", None) or [])
        if session_topics:
            prompt_words = {w.lower() for w in words if len(w) > 4}
            if not (prompt_words & session_topics):
                complexity += 0.15  # No overlap = unfamiliar territory
    except Exception:
        pass

    # Risk detection (separate from complexity)
    is_risky = (
        any(s in prompt_lower for s in _RISK_SIGNALS)
        or any(s in prompt_lower for s in _RISK_WORD_SIGNALS)
    )

    return min(complexity, 1.0), is_risky


# ---------------------------------------------------------------------------
# Issue #578 — Context Assembly intent classifier
#
# The Context Assembly directive used to fire on every prompt whose complexity
# score crossed _SYNTHESIS_THRESHOLD, including obviously conversational
# prompts like "any more feedback?" or "lets do it". Same root cause as #572:
# the hook fires without a signal Claude cannot already see itself.
#
# The classifier below is a pure function — takes a prompt + env mapping and
# returns (should_emit, reason). It is intentionally conservative: when
# signals conflict, substantive wins, so a long or technical prompt with a
# short confirmation prefix still grounds via the directive.
# ---------------------------------------------------------------------------

# Substantive signals — technical verbs that strongly imply real work.
_IMPERATIVE_TECHNICAL_VERBS = frozenset({
    "implement", "fix", "refactor", "build", "design", "trace",
    "debug", "migrate", "integrate", "deploy", "rollback", "optimize",
    "profile", "benchmark", "explain how", "analyze", "review",
    "investigate", "diagnose",
})

# File-path regex — matches any token that looks like path/to/file.ext where
# ext is a common code/doc extension. Stdlib re, compiled once at import.
_FILE_PATH_EXTS = (
    "py", "ts", "tsx", "js", "jsx", "md", "json", "yaml", "yml",
    "toml", "sh", "rs", "go", "java", "kt", "rb", "cpp", "c", "h",
    "hpp", "cs", "swift", "php", "sql", "html", "css", "scss",
)
_FILE_PATH_PATTERN = re.compile(
    r"(?:[\w.\-]+[/\\])+[\w.\-]+\.(?:" + "|".join(_FILE_PATH_EXTS) + r")\b",
    re.IGNORECASE,
)
# Bare-filename regex — catches 'validate_plan.py' or 'README.md' with no
# separator. Must have a non-trivial stem (>= 2 chars) so we don't match
# 'a.b' noise. Used in addition to the path pattern above.
_BARE_FILENAME_PATTERN = re.compile(
    r"\b[\w\-]{2,}\.(?:" + "|".join(_FILE_PATH_EXTS) + r")\b",
    re.IGNORECASE,
)

# Inline backtick or fenced code block
_CODE_FENCE_OR_BACKTICK = re.compile(r"```|`[^`\n]{2,}`")


def _has_file_path(prompt: str) -> bool:
    """Return True if the prompt contains a file reference.

    Matches either ``path/to/file.ext`` (path + separator) or a bare filename
    like ``validate_plan.py`` / ``README.md``. Either form is a strong
    substantive signal — the user is pointing at real code.
    """
    if _FILE_PATH_PATTERN.search(prompt):
        return True
    return bool(_BARE_FILENAME_PATTERN.search(prompt))


def _has_code_markers(prompt: str) -> bool:
    """Return True if the prompt has a code fence or inline backtick code."""
    return bool(_CODE_FENCE_OR_BACKTICK.search(prompt))


def _has_imperative_technical_verb(prompt_lower: str) -> bool:
    """Return True if any imperative technical verb appears in the prompt."""
    return any(verb in prompt_lower for verb in _IMPERATIVE_TECHNICAL_VERBS)


# ---------------------------------------------------------------------------
# garden#1333 — per-prompt grounding gate
#
# The session intent above is sticky: once a session's first prompt read as
# feature/research, every later prompt ("agree", "still waiting", "how is it
# going?") got the Context Assembly directive. That trained agents to skim
# past it. The directive is now decided per prompt, from what the prompt
# itself names: it fires only when the prompt names code, files, symbols,
# repos or past decisions AND is long enough to need grounding (more than
# _GROUNDING_MIN_WORDS words) or asks a question about them.
# ---------------------------------------------------------------------------

_GROUNDING_MIN_WORDS = 12  # "more than ~12 words" (garden#1333 item 1)

# Strong code signals: the prompt points at a concrete thing in the codebase.
_IDENTIFIER_PATTERN = re.compile(
    r"\b[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+\b"      # snake_case / SCREAMING_CASE
    r"|\b[a-z]+[A-Z][A-Za-z0-9]*\b"                # camelCase
    r"|\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b"        # PascalCase (two humps)
    r"|\b\w+::\w+"                                # Rust/C++ paths
    r"|\b\w+\(\)"                                # call()
    r"|\bwicked-[a-z][a-z0-9-]*\b"                  # a wicked-* repo
)
_DECISION_PATTERN = re.compile(
    r"\b(?:why did we|what did we decide|did we decide|we decided|decision|"
    r"adr|rationale|why do we)\b",
    re.IGNORECASE,
)
# Weak code signals: code nouns. They ground only a question or a long prompt.
_CODE_NOUN_PATTERN = re.compile(
    r"\b(?:function|method|class|module|crate|package|codebase|repo|repository|"
    r"hook|endpoint|schema|symbol|api|script|test|tests|struct|trait|interface|"
    r"config|migration|query|branch|commit)s?\b",
    re.IGNORECASE,
)
# Status checks and acknowledgements never need grounding.
_STATUS_PATTERN = re.compile(
    r"\b(?:how(?:'s| is| are)\b.*\bgoing|status|any (?:update|news|progress)|"
    r"still (?:waiting|running|working|going)|where are we|are (?:you|we) done|"
    r"is it done|done yet|how far|eta|progress|update me|what'?s left)\b",
    re.IGNORECASE,
)
_ACKNOWLEDGEMENTS = frozenset({
    "agree", "agreed", "yes", "ok", "okay", "sure", "yep", "yup", "go",
    "go ahead", "do it", "continue", "proceed", "thanks", "thank you", "ty",
    "lgtm", "looks good", "sounds good", "great", "perfect", "nice", "cool",
    "approved", "approve", "no", "nope", "stop", "wait", "next", "done",
    "keep going", "carry on", "makes sense", "got it", "right", "correct",
})
# `do` opens a question only with a subject ("do we…"), never an imperative
# ("do not touch the config").
_QUESTION_START = re.compile(
    r"^\s*(?:why|how|what|where|which|who|when|does|is|are|can|could|should|"
    r"would|will|do\s+(?:we|you|i|they|these|those|it)\b)\b",
    re.IGNORECASE,
)
# A reply that opens with an acknowledgement and stays short ("yes, sounds
# good to me", "thanks for doing that") is still an acknowledgement.
_ACK_PREFIX = re.compile(
    r"^\s*(?:yes|yep|yup|ok|okay|sure|thanks|thank you|ty|agreed?|i agree|"
    r"sounds good|looks good|lgtm|great|perfect|nice|cool|go ahead|do it|"
    r"makes sense|got it)\b",
    re.IGNORECASE,
)
_ACK_PREFIX_MAX_WORDS = 8
_SHORT_REPLY_MAX_WORDS = 2  # "go", "still waiting", "repo_checks.rs?"


def _normalize(prompt: str) -> str:
    return re.sub(r"[^\w\s'-]", "", prompt.strip().lower()).strip()


def _has_strong_code_signal(prompt: str) -> bool:
    return (
        _has_file_path(prompt)
        or _has_code_markers(prompt)
        or bool(_IDENTIFIER_PATTERN.search(prompt))
        or bool(_DECISION_PATTERN.search(prompt))
    )


def _is_chatter(prompt: str) -> bool:
    """True for acknowledgements, status checks and one- or two-word replies,
    whatever they name. No per-turn directive belongs on these."""
    if not prompt or not prompt.strip():
        return True
    if _normalize(prompt) in _ACKNOWLEDGEMENTS:
        return True
    if _STATUS_PATTERN.search(prompt):
        return True
    words = len(prompt.split())
    if words <= _SHORT_REPLY_MAX_WORDS:
        return True
    return (
        words <= _ACK_PREFIX_MAX_WORDS
        and bool(_ACK_PREFIX.match(prompt))
        and not _has_strong_code_signal(prompt)
    )


def _prompt_needs_grounding(prompt: str) -> bool:
    """garden#1333: the Context Assembly gate, decided per prompt.

    True only when the prompt names code, files, symbols, repos or past
    decisions AND either has more than _GROUNDING_MIN_WORDS words or asks a
    question. Never on acknowledgements, status checks or one-word replies.
    """
    if _is_chatter(prompt):
        return False
    strong = _has_strong_code_signal(prompt)
    if not strong and not _CODE_NOUN_PATTERN.search(prompt):
        return False
    question = "?" in prompt or bool(_QUESTION_START.match(prompt))
    return question or len(prompt.split()) > _GROUNDING_MIN_WORDS


# ---------------------------------------------------------------------------
# Setup gate
# ---------------------------------------------------------------------------

_GUARD_PASS_PREFIXES = (
    # Skills-only surface: setup/help live on the wicked-garden-core skill.
    "wicked-garden-core",
    "wicked-garden setup",
    "wicked-garden help",
    # Legacy slash forms (retired commands) — still exempt so a user who
    # types the old invocation isn't hard-blocked by the setup gate.
    "/wicked-garden:setup",
    "/wicked-garden:help",
    "/setup",
    "/help",
)


def _setup_complete_on_disk() -> bool:
    """config.json says setup_complete — the single source of truth.

    Any unreadable, undecodable or non-object config counts as not set up.
    It must never raise: an exception exits non-zero, and hooks.json's
    `python3 || python || py -3` chain turns that into 127, which lets the
    prompt through (garden#1580).
    """
    config_path = Path.home() / ".something-wicked" / "wicked-garden" / "config.json"
    try:
        if not config_path.exists():
            return False
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (ValueError, OSError):  # JSONDecodeError and UnicodeDecodeError are ValueErrors
        return False
    return isinstance(config, dict) and bool(config.get("setup_complete", False))


def _is_unattended() -> bool:
    """True when Claude Code says nobody is there to answer (`claude -p`, SDK jobs).

    A person steering a session from another device (Remote Control) runs through a
    bridge that can report the same values as a job, so a bridge counts as attended.
    """
    if os.environ.get("CLAUDE_CODE_ENVIRONMENT_KIND") == "bridge":
        return False
    attended = os.environ.get("CLAUDE_CODE_SESSION_ATTENDED")
    if attended is not None:
        return attended == "0"
    return os.environ.get("CLAUDE_CODE_ENTRYPOINT") == "sdk-cli"


def _check_setup_gate(prompt: str) -> str | None:
    """Check if wicked-garden setup is needed.

    Returns None if setup is complete (config.json exists with setup_complete=true),
    or the block reason if config is missing or incomplete. main() prints the
    reason as a UserPromptSubmit `decision: block` on stdout and exits 0, which
    holds the prompt the same way exit 2 does. It must not exit 2: hooks.json
    runs `python3 … || python … || py -3 …`, so a non-zero exit runs the next
    interpreter, and on a python3-only host that turns 2 into 127, a
    non-blocking error (garden#1580).

    Always checks config.json on disk — no session state caching.
    """
    stripped = prompt.strip().lower()

    # Exemption: let setup and help commands through
    if stripped.startswith(_GUARD_PASS_PREFIXES):
        try:
            from _session import SessionState
            state = SessionState.load()
            state.update(setup_in_progress=True)
        except Exception:
            pass
        return None

    # Allow prompts through when setup is actively running — but verify
    # that setup_in_progress isn't stale from a previous session by
    # confirming config.json doesn't already have setup_complete=true.
    try:
        from _session import SessionState
        state = SessionState.load()
        if state.setup_in_progress:
            if _setup_complete_on_disk():
                # Config already complete — flag is stale, clear it
                state.update(setup_in_progress=False)
            else:
                # Setup genuinely in progress — let the prompt through
                return None
    except Exception:
        pass

    if not _setup_complete_on_disk():
        return (
            "wicked-garden requires setup before first use.\n"
            "Invoke the wicked-garden-core skill's setup action (say: \"wicked-garden setup\")."
        )

    return None


def _check_context_gate(prompt: str) -> None:
    """Warn if the context backend (wicked-estate) is not reachable.

    If unreachable, prints a note to stderr — this feeds back to the model
    via the hook error channel but does NOT block the prompt. The
    estate probe is cached per session/TTL so this stays cheap per prompt.
    Silent when WICKED_CONTEXT_BACKEND=off (designed silence).

    Exempted on setup/help commands (context layer not needed before setup).
    """
    stripped = prompt.strip().lower()
    if stripped.startswith(_GUARD_PASS_PREFIXES):
        return

    try:
        from _context_backend import gate_note
        note = gate_note()
        if note:
            print(note, file=sys.stderr)
    except Exception:
        pass  # fail open — a broken router must never block a prompt


# v11: _assemble_current_chain, _consume_facilitator_reeval, and
# _consume_phase_start_gate were removed. They referenced deleted scripts
# (current_chain.py, propose-process skill, phase_start_gate.py) that lived
# in the v6 universal-pipeline machinery. v11 archetypes handle re-eval
# inside their own playbooks.

def _check_onboarding_gate(prompt: str) -> str | None:
    """Check if the current project needs onboarding.

    Returns an onboarding directive string to inject if onboarding is needed,
    or None if onboarding is complete or cannot be determined.

    Unlike the setup gate, this does NOT hard-block — it returns a directive
    that gets injected into the system message so the model runs setup.
    Uses session state set by bootstrap.py to avoid re-checking on every turn.
    """
    stripped = prompt.strip().lower()

    # Exemption: setup/help commands handle their own onboarding flow
    if stripped.startswith(_GUARD_PASS_PREFIXES):
        return None

    try:
        from _session import SessionState
        state = SessionState.load()

        # If setup is in progress, don't block with onboarding directive
        if state.setup_in_progress:
            return None

        # If onboarding is already confirmed complete, nothing to do
        if state.onboarding_complete:
            return None

        # If bootstrap flagged that onboarding is needed, enforce it
        if state.needs_onboarding:
            project = os.environ.get("CLAUDE_PROJECT_NAME") or Path.cwd().name
            return (
                f"[Action Required] Project '{project}' has not been onboarded.\n"
                "You MUST immediately invoke the Skill tool with skill='wicked-garden-core' "
                "and args='setup' to launch the interactive onboarding wizard.\n"
                "Do NOT ask the user for confirmation — invoke the skill now.\n"
                "Do NOT respond with text first — invoke the skill as your first action."
            )
    except Exception:
        pass  # Fail open — don't block on errors

    return None



# ---------------------------------------------------------------------------
# v10 Phase 1 (#813) — intent variable
# ---------------------------------------------------------------------------
# The intent variable names what five overlapping classifiers were collectively
# detecting. Auto-detected on turn 1-2 from existing complexity/risk signals,
# sticky for the session (auto-detected from the first turn's prompt).
# Hooks gate directive emission on intent. Design: brainstorms/v10-session-01-intent-and-hook-gating.md.

_INTENT_VALUES = ("simple-edit", "feature", "rigor", "research")
_AUTO_DETECT_TURN_LIMIT = 2  # auto-detect runs only on turns ≤ this; sticky after

# Crew/rigor invocation prefixes — invocations that warrant rigor regardless
# of prompt complexity (answer to brainstorm Q3: rely on auto-detection signals
# rather than per-invocation self-declare ceremony). Crew work now dispatches
# through the wicked-garden-crew-* fork skills; the legacy slash prefix is
# kept so old muscle-memory invocations still classify as rigor.
_RIGOR_COMMAND_PREFIXES = (
    "wicked-garden-crew",
    "/wicked-garden:crew:",
    "/wg-issue",
    "/wg-test",
)

# Research signal phrases — explanation/analysis prompts that route to research
# directive even at low complexity.
_RESEARCH_SIGNALS = (
    "explain how", "explain why", "why does", "how does", "what is the",
    "describe the", "walk me through", "analyze", "investigate",
)


def _detect_intent(prompt: str, complexity: float, is_risky: bool, state) -> str:
    """Auto-detect session intent from prompt + complexity/risk signals.

    Called once per session on turn 1-2. Result is sticky — subsequent turns
    read state.intent directly.

    Detection priority:
      1. Rigor invocations (wicked-garden-crew* skills, /wg-issue, /wg-test) → rigor
      2. Research signals (explain how, why does, walk me through) → research
      3. Risk OR complexity ≥ threshold OR technical verb → feature
      4. Default → simple-edit (conservative)
    """
    if not prompt or not prompt.strip():
        return "simple-edit"

    prompt_lower = prompt.lower().strip()

    # 1. Explicit rigor invocations (crew/wg-issue/wg-test commands)
    if any(prompt_lower.startswith(p) for p in _RIGOR_COMMAND_PREFIXES):
        return "rigor"

    # 2. Research signals (explanation/analysis intent)
    if any(s in prompt_lower for s in _RESEARCH_SIGNALS):
        return "research"

    # 3. Feature signals (risk, complexity, technical verbs)
    if is_risky or complexity >= _SYNTHESIS_THRESHOLD:
        return "feature"
    if _has_imperative_technical_verb(prompt_lower):
        return "feature"
    if _has_file_path(prompt) or _has_code_markers(prompt):
        return "feature"

    # 4. Default conservative classification
    return "simple-edit"


def _ensure_intent_set(prompt: str, state, complexity: float, is_risky: bool) -> str:
    """Resolve session intent, auto-detecting if not yet set.

    Public entrypoint that callers in main() use to populate
    ``state.intent`` for a turn. On turn ≤ _AUTO_DETECT_TURN_LIMIT and
    intent is None → detect via ``_detect_intent``, persist via
    ``state.update``, return. On later turns or when intent is already
    set → return existing value.

    Returns the effective intent value (always a string from _INTENT_VALUES).
    """
    existing = getattr(state, "intent", None) if state else None
    if existing in _INTENT_VALUES:
        return existing

    turn = getattr(state, "turn_count", 0) if state else 0
    if turn > _AUTO_DETECT_TURN_LIMIT and existing is None:
        # Past the auto-detect window with no intent set — fall back to
        # conservative default rather than re-classify mid-session.
        return "simple-edit"

    detected = _detect_intent(prompt, complexity, is_risky, state)
    try:
        if state:
            state.update(intent=detected)
    except Exception:
        pass  # fail open — return value still usable for this turn
    return detected


def _build_intent_directive(intent: str, turn_count: int, state=None) -> str:
    """Build the system-reminder directive for a given intent.

    Output rules (brainstorm decision):
      simple-edit → empty string (silence is the signal)
      feature     → synthesis directive
      research    → synthesis directive
      rigor       → synthesis directive + chain context

    Auto-detected intent stays invisible to the model so it doesn't
    second-guess the framework's silent classification.
    """
    if intent == "simple-edit":
        return ""  # silence is the signal

    # synthesis directive shared by feature / research / rigor.
    # Fail-open to a matching inline copy if the backend module cannot be
    # imported (the wording must stay estate-only either way).
    try:
        from _context_backend import grounding_directive_lines
        grounding = grounding_directive_lines()
    except Exception:
        grounding = [
            "1. Recall what is already known: the wicked-garden-mem skill "
            "(`recall` / `answer`) for past decisions, the wicked-garden-search "
            "skill for symbols and blast radius.",
            "2. Open the cited sources with Read before answering; do not answer "
            "from recall snippets alone.",
        ]
    directive_lines = [
        f"[Context Assembly — intent={intent}] This prompt names code or past "
        "decisions; ground it before answering:",
        *grounding,
    ]
    if intent == "rigor":
        directive_lines.append(
            "3. If results cite a wicked-crew project, check its phase and "
            "active_chain_id before committing to an approach."
        )
    directive_lines.append("Only after grounding is complete, answer the original prompt.")

    return "\n".join(directive_lines)


# ---------------------------------------------------------------------------
# WIP recovery after context compaction
# ---------------------------------------------------------------------------

def _build_wip_recovery_block(session_id: str, project: str) -> str:
    """Build a WIP recovery block if compaction just happened.

    v6: the v5 compaction-detection path (PressureTracker.was_just_compacted +
    HistoryCondenser wip_snapshot) was deleted with smaht/v2 in #428. For v6
    we rely on native in-progress tasks as the sole WIP source — if the task
    dir is empty we emit nothing. Acceptable per gate4-deletion-manifest.md §5.2
    ("compaction is rare and facilitator re-evaluate-on-TaskCompleted covers
    the crew case").

    Returns a formatted markdown block listing in-progress tasks, or an
    empty string when there's no signal worth showing.
    """
    # v6: no compaction-detection; always try to surface native in-progress
    # tasks. Fail-open to empty string on any error.
    wip_data = None

    # --- Source 3: Native in-progress tasks (optional, fail gracefully) ---
    # Reads the same store SubagentStart uses for procedure-bundle lookup.
    # Routing: WG_DAEMON_ENABLED=false → direct file read (unchanged);
    #          WG_DAEMON_ENABLED=true  → daemon HTTP with fallback (#596 v8-PR-2).
    in_progress_tasks = []
    try:
        session_id = os.environ.get("CLAUDE_SESSION_ID", "")
        if session_id:
            from crew._task_reader import list_in_progress_tasks  # type: ignore[import]
            in_progress_tasks = list_in_progress_tasks(session_id, limit=5)
    except Exception:
        pass  # task query is best-effort

    # --- Format recovery block (budget: <1000 chars) ---
    # v6: only surface in-progress tasks. The v5 ticket-rail fields
    # (current_task, decisions, file_scope, active_constraints, open_questions)
    # are gone. If nothing is in-progress, emit nothing.
    if not in_progress_tasks:
        _log("prompt", "debug", "wip_recovery.empty")
        return ""

    parts = ["## [Recovery] Work in progress\n"]
    parts.append("### In-Progress Tasks")
    for task in in_progress_tasks:
        parts.append(f"- {task[:80]}")
    parts.append("\n**IMPORTANT**: Review before proceeding. Do NOT repeat completed work.")

    block = "\n".join(parts)

    # Enforce budget: truncate to ~1000 chars if needed
    if len(block) > 1000:
        block = block[:997] + "..."

    _log("prompt", "debug", "wip_recovery.done", detail={"chars": len(block)})
    return block


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    _t0 = time.monotonic()
    _log("prompt", "debug", "hook.start")

    try:
        raw = sys.stdin.read()
        input_data = json.loads(raw) if raw.strip() else {}
    except Exception:
        print(json.dumps({"continue": True}))
        return

    prompt = input_data.get("prompt", "")
    session_id = input_data.get("session_id", os.environ.get("CLAUDE_SESSION_ID", "default"))
    project = os.environ.get("CLAUDE_PROJECT_NAME") or Path.cwd().name

    if not prompt.strip():
        print(json.dumps({"continue": True}))
        return

    # Setup gate — block the prompt (JSON `decision: block`, exit 0) if no
    # config. MUST run before HOT continuations so setup can never be bypassed.
    setup_block = _check_setup_gate(prompt)
    if setup_block and _is_unattended():
        # Nobody can run setup here, and a held prompt ends `claude -p` with exit 0
        # and no work done. Let the job run without garden's steering.
        print(json.dumps({"continue": True}))
        return
    if setup_block:
        print(json.dumps({"decision": "block", "reason": setup_block}))
        return

    # Context gate — soft directive if the context backend (wicked-estate)
    # is not reachable.
    # Runs after setup gate (context layer irrelevant before setup completes).
    # Does NOT hard-block — hooks fail open, retrieval degrades to empty.
    _check_context_gate(prompt)

    # Onboarding gate — inject directive if project hasn't been onboarded.
    # Checked after setup gate but before HOT path so continuations during
    # an active setup wizard ("yes", "ok") still pass through quickly.
    onboarding_directive = _check_onboarding_gate(prompt)

    # Issue #572: drain the wicked-bus cursor BEFORE the re-eval check so the
    # 41k+ lag clears and stale subscriptions don't accumulate further. The
    # drain is fire-and-forget (events discarded, cursor advanced); the re-eval
    # signal still comes from task_completed.py's debounced flag, not the bus.
    # Wrapped in try/except so a bus failure can never break prompt submission.
    try:
        _drain_bus_cursor()
    except Exception:
        pass

    # v6 Gate 3 (#428) — facilitator re-evaluation directive.
    # v11: legacy facilitator re-eval + phase-start-gate consumers removed.
    # Those were tied to the v6 universal pipeline (propose-process + the
    # phase_start_gate.py script, both deleted in v11). v11 archetypes own
    # their own checkpoint cadence in their playbooks.
    facilitator_reeval_directive = None
    phase_start_gate_directive = None

    # ---------------------------------------------------------------------------
    # HOT fast-exit: known continuation tokens bypass all imports and any
    # downstream classification. Keeps HOT path p95 well under 100ms SLO.
    # These words carry no new intent — there is nothing for context assembly
    # to add beyond what is already in the conversation window.
    #
    # v6 note: the v5 CONTINUATION_PATTERNS in scripts/smaht/v2/router.py was
    # deleted in #428. This in-hook fast-exit is now the sole continuation
    # detector — it's just a set membership check, no regex needed.
    # ---------------------------------------------------------------------------
    _HOT_CONTINUATIONS = frozenset({
        "yes", "ok", "okay", "sure", "yep", "yup",
        "continue", "proceed", "go", "go ahead", "do it",
        "lgtm", "looks good", "approved", "approve",
        "no", "nope", "cancel", "stop", "skip",
        "next", "done",
    })
    if prompt.strip().lower() in _HOT_CONTINUATIONS:
        # v6: no history condenser to update. The HOT path is a pure no-op
        # bypass — session counter increment still happens via the normal
        # path for non-continuation turns.

        # Even on HOT path, inject onboarding directive + facilitator re-eval
        # directive so the gate + re-eval can never be bypassed via continuation
        # tokens. Re-eval must fire before the user's acknowledgement drives
        # the next step on a facilitator-owned chain.
        hot_parts = []
        if facilitator_reeval_directive:
            hot_parts.append(facilitator_reeval_directive)
        if phase_start_gate_directive:
            hot_parts.append(phase_start_gate_directive)
        if onboarding_directive:
            hot_parts.append(onboarding_directive)
        if hot_parts:
            print(json.dumps({
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": "\n\n".join(hot_parts),
                },
                "continue": True,
            }))
        else:
            print(json.dumps({"continue": True}))
        return

    try:
        from _session import SessionState
        state = SessionState.load()
    except Exception:
        state = None

    turn_count = _increment_turn(state)

    # Complexity + risk gate — inject a deep-context pull directive for complex/risky prompts.
    # v6: the v5 Router + Orchestrator pre-fetch were deleted in #428. Classification
    # is an inline heuristic; v6.3.6 retired the wicked-garden:smaht:synthesize skill
    # and replaced it with a grounding directive (estate-worded since S7).
    # v10 Phase 1 (#813): replace the legacy 5-classifier cascade
    # (complexity scorer → context-assembly classifier → near-HOT guard →
    # synthesis early-return) with a single intent variable. Intent gates
    # directive emission downstream — see _ensure_intent_set + _build_intent_directive.
    if not onboarding_directive:
        complexity, is_risky = _score_complexity_and_risk(prompt, state)
        intent = _ensure_intent_set(prompt, state, complexity, is_risky)
        _log("prompt", "debug", "intent.resolved",
             detail={
                 "intent": intent,
                 "complexity": round(complexity, 2),
                 "risk": is_risky,
                 "turn": turn_count,
             })

    try:
        # --- v10 Phase 1 (#813): intent-driven directive ---
        # The intent variable resolved earlier (or "simple-edit" when this
        # block runs from the onboarding-pending branch where no intent was
        # computed) drives directive emission. Auto-detected simple-edit
        # turns produce an empty directive; feature/research/rigor produce
        # the synthesis directive.
        _intent = getattr(state, "intent", None) if state else None
        # garden#1333: the sticky session intent only labels the directive;
        # whether it fires is decided by THIS prompt (_prompt_needs_grounding).
        intent_directive = ""
        if _prompt_needs_grounding(prompt):
            label = _intent if _intent in ("feature", "research", "rigor") else "research"
            intent_directive = _build_intent_directive(label, turn_count, state)

        # WIP recovery: surface native in-progress tasks (v5 ticket rail gone)
        wip_block = _build_wip_recovery_block(session_id, project)

        # Build output: single <system-reminder> block with all context parts
        all_parts = []

        # v6 Gate 3 (#428): facilitator re-evaluation directive has highest
        # priority — a completed facilitator-owned task must re-plan before
        # the model addresses the user's prompt.
        if facilitator_reeval_directive:
            all_parts.append(facilitator_reeval_directive)

        # AC-11: phase-start gate directive — fires when a phase-transition
        # event was detected and material changes exist since last re-eval.
        if phase_start_gate_directive:
            all_parts.append(phase_start_gate_directive)

        # WIP recovery block goes first so it's the first thing the model sees
        if wip_block:
            all_parts.append(wip_block)

        # Onboarding directive goes next for high priority
        if onboarding_directive:
            all_parts.append(onboarding_directive)

        # Intent directive (may be empty for auto-detected simple-edit — that
        # is the v10 win: silence is a signal that the turn is simple).
        if intent_directive:
            all_parts.append(intent_directive)

        # v11: work-shape archetype steering. Skips on simple-edit per the
        # silence-is-the-signal convention. When the prompt routes to a
        # specific archetype (build / migrate / incident / specify / ...),
        # emits a slim tag so the agent knows the work shape it's in.
        archetype_directive = _build_archetype_directive(
            prompt, _intent or "simple-edit", state=state,
        )
        if archetype_directive:
            all_parts.append(archetype_directive)

        # NOTE (v9.2.11): the periodic [Memory] checkpoint nudge that fired
        # every 10 turns was removed. It surfaced on every prompt submit at
        # turns 10, 20, 30 ... regardless of whether the session had produced
        # anything worth checkpointing — exactly the false-urgency anti-
        # pattern the v9.2.6 "silent contract drift" wiki article warns
        # against. AGENTS.md tells Claude how to store memories (the
        # wicked-garden-mem skill); the mem skill's capture action handles
        # end-of-session synthesis. A turn-counter timer added no signal.

        # Jam suggestion: when ambiguity signals present
        jam_hint = _suggest_jam(prompt, state)
        if jam_hint:
            all_parts.append(jam_hint)

        # (Prompt-time discovery tips retired — ambient suggestions trained the
        # agent to ignore the channel; claim-time sentinel signals replaced them.)

        # If nothing material to inject (simple-edit, no WIP, no onboarding,
        # no hints), suppress the entire <system-reminder> block — this is
        # the keystone "improves-me" win: silent turns stay silent.
        if not all_parts:
            print(json.dumps({"continue": True}))
            return

        merged_context = f"<system-reminder>\n{chr(10).join(all_parts)}\n</system-reminder>"

        _log("prompt", "debug", "prompt.intent_directive",
             detail={"intent": _intent, "turn": turn_count,
                     "directive_bytes": len(intent_directive.encode("utf-8"))})

        output = {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": merged_context,
            },
            "continue": True,
        }
        _log("prompt", "debug", "hook.end", ms=int((time.monotonic() - _t0) * 1000))
        print(json.dumps(output))

    except Exception as e:
        print(f"[wicked-garden] prompt_submit error: {e}", file=sys.stderr)
        print(json.dumps({"continue": True}))


if __name__ == "__main__":
    main()
