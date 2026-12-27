# Daemon HTTP API

Use a [Garden source checkout](https://github.com/mikeparcewski/wicked-garden) for the daemon. The npm package omits `daemon/`.

Garden’s optional [Python daemon](../daemon/__init__.py#L51) defaults to
`127.0.0.1:7700`. It needs [Flask](../daemon/server.py#L52) and stores
state in [`.wicked-garden/garden.db`](../daemon/db.py#L79) under the working
directory by default. [Starting it with `block=False`](../daemon/__init__.py#L100)
starts the event consumer only. A standard skill installation does not
start an HTTP server.

Keep the development server on a trusted local interface. It can return
project information, write records and send a question to a model provider.
The routes below are for people integrating the Python package. For the
agent plugin, see [Claude Code hooks](whats-tested.md#claude-code-hooks).

## State endpoints

| Method | Path | Result |
|---|---|---|
| GET | [`/health`](../daemon/server.py#L71) | Daemon status and version |
| GET | [`/state`](../daemon/server.py#L80) | Current projector snapshot |
| POST | [`/council`](../daemon/server.py#L94) | Run a synchronous council request and return its session ID, verdict, confidence, rationale and votes |
| GET | [`/council/<session_id>`](../daemon/server.py#L150) | Stored session, or 404 for an unknown ID |
| POST | [`/hitl/respond`](../daemon/server.py#L314) | Save `response` for an existing `prompt_id` and mark the prompt as answered |

Send a JSON object to `POST /council` with `topic` and `question`.
Optional fields include a `criteria` list and `timeout_s`, which defaults
to 30. The [council implementation](../daemon/council.py#L181) tries a
single synthesis request through the Anthropic SDK and can fall back to
the Claude CLI. The [panel skill](../skills/jam-council/SKILL.md) has a
separate procedure for asking multiple signed-in agents.

The [task reader](../scripts/crew/_task_reader.py#L194) expects `/tasks`
routes and uses a [different default port](../scripts/crew/_task_reader.py#L57).
This Flask application does not serve those routes.

## Hook management

The HTTP endpoints manage [records in SQLite](../daemon/db.py#L69).
The [event dispatcher](../daemon/hook_dispatch.py#L98) looks for matching
files in the hooks directory. Registering a row alone does not install
a file or make a command run. Review any executable placed in that
directory. These records are separate from Claude Code’s plugin hooks.

| Method | Path | Result |
|---|---|---|
| POST | [`/hooks`](../daemon/server.py#L180) | Save `event_pattern`, `command` and an optional `description`. Return 201 and the saved row with `id` and `created_at`. |
| GET | [`/hooks`](../daemon/server.py#L164) | List rows in creation order. |
| DELETE | [`/hooks/<hook_id>`](../daemon/server.py#L231) | Return 200 and the deleted ID, or 404 if missing. |

## Council voting

[`POST /council/vote`](../daemon/server.py#L254) appends a vote to an
existing session. The caller supplies the voter ID. The optional comment
field is `reason`.

```json
{
  "session_id": "sess-uuid",
  "voter_id": "agent-1",
  "vote": "approve",
  "reason": "The example passed."
}
```

A successful response includes `ok`, `session_id` and `voter_id`. A missing
session returns 404. [Appending a vote](../daemon/server.py#L294) only
updates the recorded votes. It does not recompute the verdict.

## Error format

The [error helper](../daemon/server.py#L60) returns a nested object.

```json
{"error":{"code":"NOT_FOUND","message":"Hook not found"}}
```

The handlers use `INVALID_REQUEST` (400), `NOT_FOUND` (404),
`METHOD_NOT_ALLOWED` (405) and `INTERNAL_ERROR` (500).

[Back to the guide](README.md)
