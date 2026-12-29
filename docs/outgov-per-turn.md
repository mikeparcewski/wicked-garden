# Output checks in Claude Code

Garden can remind an agent which project rules apply and ask it to compare
the work with them. These **output checks are advisory**. A missing rule
store or unreadable rule file can leave the session quiet. Silence gives
you no verdict about the work.

Other [Claude Code hooks](whats-tested.md#claude-code-hooks) can still
hold a setup request or refuse particular tool calls. They do not answer
permission requests. To make a test mandatory, use a [repository check](compiler.md)
and require it in CI. For review in a Crew job, inspect the rules supplied
to the reviewer and the recorded result.

## Which rules appear

- **Session reminder.** When enabled, the
  [Stop hook](../hooks/scripts/stop.py#L129) tries once per session to
  recall policy rules through the read-only Estate client. It reports the
  count and up to three short entries with a command to list more. The
  attempt is recorded before recall. A failed lookup can therefore stay
  quiet for the rest of that session.
- **Pattern checks.** The [session cleanup code](../scripts/_heavy_cadence.py#L298)
  can run the [guard pipeline](../scripts/platform/guard_pipeline.py#L1234).
  Its `outgov_pattern` check reads rule bundles in
  `$WICKED_OUTGOV_RULES_DIR/rules/*.json`. It asks the agent to apply the
  [conformance rubric](../skills/engineering/refs/conformance.md). The
  selected profile and time budget can limit which rules reach the agent.

## Choose a mode

Set `WG_OUTGOV` in the environment where Claude Code runs. For a project
setting, use the `env` section of that project’s `.claude/settings.json`.
The [Stop hook](../hooks/scripts/stop.py#L135) and
[pattern check](../scripts/platform/guard_pipeline.py#L1128) recognize
the following values after trimming whitespace and converting to lowercase.

| Value | Session reminder | Pattern check |
|---|---|---|
| Unset or `warn` | Once if Estate has policy rules | Enabled when a rule directory is configured |
| `strict` | Also asks the agent to stop and explain a critical conflict | Same as `warn` |
| `off` or an unrecognized value | Silent | Skipped |

`WICKED_CONTEXT_BACKEND=off` also silences the session reminder. The
directory check has its own input. If you see no warnings, check the mode,
the active Estate store and the directory separately.

## Check a generated rule directory

Keep the generated policy files under `rules/`. A generator can write
`provenance.json` beside that directory after exporting the files from the
graph. The optional record contains `provenance_version`, `source`,
`generated_at` and `content_hash`.

To calculate the [current content hash](../scripts/platform/guard_pipeline.py#L1457)
from a Garden source checkout, set `WICKED_OUTGOV_RULES_DIR` to the directory
that contains `rules/` and run the following command.

```sh
python3 scripts/platform/guard_pipeline.py hash \
  --rules-dir "$WICKED_OUTGOV_RULES_DIR"
```

A generator can add `--stamp --source "estate-graph:<ref>"` after a fresh
export. That writes `provenance.json`. Stamping a stale export records the
stale files as the new baseline. The check can detect a difference from
the recorded files but cannot confirm that the graph is current or who
produced them.

The [pattern check](../scripts/platform/guard_pipeline.py#L1149) records
the current `rules_content_hash` and its comparison in `meta.provenance`.

| Result | Meaning |
|---|---|
| `verified` | Current and recorded hashes agree. |
| `stale` | Hashes differ. The check warns and still offers readable rules. Regenerate the directory from the graph. |
| `missing` | There is no readable provenance record. |
| `unverifiable` | The record exists but a usable hash could not be compared. |

## What the tests cover

The [session tests](../tests/hooks/test_stop_outgov.py#L75) exercise the
default message, [repeat stops](../tests/hooks/test_stop_outgov.py#L92),
[unavailable Estate](../tests/hooks/test_stop_outgov.py#L111) and
[the strict hint](../tests/hooks/test_stop_outgov.py#L129).
The [pattern fixtures](../tests/platform/test_outgov_pattern.py#L267)
exercise stale exports, [the generator and reader](../tests/platform/test_outgov_pattern.py#L313)
and [a missing directory](../tests/platform/test_outgov_pattern.py#L357).
These fixtures cover hook logic. Verify the current project’s settings
and results in the host you use.

[Back to the guide](README.md)
