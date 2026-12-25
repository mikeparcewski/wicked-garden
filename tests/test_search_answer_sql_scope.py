"""W14 v2: the search `answer` ref tells the model to keep every stated condition inside the read-only SELECT
(WHERE before aggregation, HAVING only for conditions on an aggregate), to choose count(*) (rows) or SUM(measure)
(totals) by the ask, and to show only what was asked. Prompt text only: nothing here enforces it. The same
paragraph is pinned in crew's tests/chat-sql-scope.test.ts (chat rows block)."""
import re
from pathlib import Path

ANSWER = Path(__file__).resolve().parent.parent / "skills" / "search" / "refs" / "answer.md"

RULE = (
    "Keep every condition the person states (an `only`, a name, a date, a status, a category, a region) as a WHERE "
    "predicate in the SELECT, before any aggregation, never as a filter applied afterwards in prose; use HAVING only "
    "when the person filters groups by an aggregate. Select only the columns or the aggregate asked for and show no "
    "group or row the person did not ask for: keep GROUP BY when the person asks per group, and add none when one "
    "group is asked. Choose the aggregate by the ask: `count(*)` counts rows (`how many orders`), `SUM(quantity)` "
    "totals a measure (`total quantity`). Give the row count only if the answer format has room for it."
)
EXAMPLE = (
    "Example: the total quantity of open orders in the north region is "
    "`SELECT SUM(quantity) AS total FROM <schema.orders> WHERE status = 'open' AND region = 'north'`, "
    "and the answer shows that one number, not a total per region."
)
FIXTURE_WORDS = re.compile(r"avery|workshop|check-?in|session|owner|prep\b|attendee|ticket|support|crew|wicked", re.I)


def _text() -> str:
    return re.sub(r"\s+", " ", ANSWER.read_text(encoding="utf-8"))


def test_rule_and_example_present():
    t = _text()
    assert RULE in t
    assert EXAMPLE in t


def test_count_vs_sum_and_where_before_aggregation_having_for_groups():
    t = _text()
    for needle in (
        "`count(*)` counts rows",
        "`SUM(quantity)` totals a measure",
        "before any aggregation",
        "use HAVING only when the person filters groups by an aggregate",
        "keep GROUP BY when the person asks per group",
    ):
        assert needle in t, needle


def test_no_fixture_or_workflow_words_in_new_text():
    assert not FIXTURE_WORDS.search(RULE + " " + EXAMPLE)


def test_old_rules_and_citation_format_unchanged():
    t = _text()
    for old in (
        "write ONE read-only SELECT over that structure",
        "pass the arguments as JSON on stdin through a quoted heredoc",
        "Only on exit `0` with `result.isError` false is there a read",
        "marked `untrusted`",
        "allows at most ONE corrected query; then report the refusal",
        "cite every claim drawn from a read's rows with that read's envelope `cite` token alone",
        "give each read's exact SQL inside a fenced ```` ```sql ```` block",
        "Never store a row.",
        "never write a number a query would have given",
        "GROUP BY region",
    ):
        assert old in t, old


def test_rule_sits_in_the_query_on_step():
    t = _text()
    assert t.index("Query on") < t.index(RULE) < t.index("Query off")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
