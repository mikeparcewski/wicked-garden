"""An unattended Claude Code job must not be held by the setup gate.

A held prompt ends `claude -p` with exit 0 and `subtype: success`, but no work is
done, and nobody is there to run setup. Claude Code says so with
``CLAUDE_CODE_SESSION_ATTENDED=0``; an older one only names its entry point.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]


def _run(script: str, payload: dict, extra: dict) -> dict:
    with tempfile.TemporaryDirectory(prefix="wg-unattended-") as root:
        home = Path(root) / "home"
        tmp = Path(root) / "tmp"
        home.mkdir()
        tmp.mkdir()
        sid = f"unattended-{uuid.uuid4().hex}"
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(home), "USERPROFILE": str(home),
            "TMPDIR": str(tmp), "TEMP": str(tmp), "TMP": str(tmp),
            "CLAUDE_SESSION_ID": sid, "CLAUDE_PLUGIN_ROOT": str(_REPO),
            "WICKED_CONTEXT_BACKEND": "off", "WG_DAEMON_ENABLED": "false",
            **extra,
        }
        if os.name == "nt" and "SYSTEMROOT" in os.environ:
            env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        r = subprocess.run(
            [sys.executable, str(_REPO / "hooks" / "scripts" / script)],
            input=json.dumps({"session_id": sid, **payload}),
            capture_output=True, text=True, env=env, cwd=root, timeout=60,
        )
    assert r.returncode == 0, r.stderr
    return json.loads([ln for ln in r.stdout.splitlines() if ln.strip()][-1])


def _prompt(extra: dict) -> dict:
    return _run("prompt_submit.py", {"prompt": "fix the login bug", "hook_event_name": "UserPromptSubmit"}, extra)


def _start(extra: dict) -> dict:
    return _run("bootstrap.py", {"hook_event_name": "SessionStart", "source": "startup"}, extra)


class UnattendedJobs(unittest.TestCase):
    def test_the_prompt_goes_through_when_nobody_is_there(self) -> None:
        for extra in ({"CLAUDE_CODE_SESSION_ATTENDED": "0"}, {"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}):
            with self.subTest(extra=extra):
                self.assertNotEqual(_prompt(extra).get("decision"), "block")

    def test_a_person_is_still_asked_to_run_setup(self) -> None:
        for extra in (
            {},
            {"CLAUDE_CODE_SESSION_ATTENDED": "1"},
            {"CLAUDE_CODE_SESSION_ATTENDED": "1", "CLAUDE_CODE_ENTRYPOINT": "sdk-cli"},
            {"CLAUDE_CODE_ENTRYPOINT": "cli"},
        ):
            with self.subTest(extra=extra):
                self.assertEqual(_prompt(extra).get("decision"), "block")

    def test_a_person_on_another_device_is_still_asked(self) -> None:
        bridge = {"CLAUDE_CODE_ENVIRONMENT_KIND": "bridge", "CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}
        for extra in (bridge, {**bridge, "CLAUDE_CODE_SESSION_ATTENDED": "0"}):
            with self.subTest(extra=extra):
                self.assertEqual(_prompt(extra).get("decision"), "block")
                self.assertIn("setup", json.dumps(_start(extra)).lower())

    def test_an_unattended_session_is_not_told_to_start_the_wizard(self) -> None:
        self.assertNotIn("hookSpecificOutput", _start({"CLAUDE_CODE_SESSION_ATTENDED": "0"}))
        self.assertIn("setup", json.dumps(_start({"CLAUDE_CODE_SESSION_ATTENDED": "1"})).lower())


if __name__ == "__main__":
    unittest.main()
