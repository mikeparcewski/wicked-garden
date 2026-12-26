"""Tests for prove.py — the one-line re-derivation verb.

Unit layer (no peers): verifier parsing + fail-closed when the backend is
disabled (deterministic). Integration layer (skip when node/vault are absent):
real PASS / REJECT through the actual CLI, proving the verb re-derives rather
than asserts. Loom is in-process (scripts/loom/, absorbed from the retired
wicked-loom package); ``WICKED_LOOM_BIN`` is honoured only as an explicit
override.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
for _p in (_REPO / "scripts", _REPO / "scripts" / "qe"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import prove as pv  # noqa: E402
import vault_gate  # noqa: E402  — reuse the gate's vault resolver

_PROVE_CLI = _REPO / "scripts" / "qe" / "prove.py"


def _resolve_vault_argv():
    """Resolve the vault the SAME way the gate does, so the E2E tests RUN
    whenever the gate would have a backend — not only when a sibling checkout
    exists or WICKED_VAULT_BIN is set.

    Headline bug (GREEN-BUT-HOLLOW): the old detection only honoured
    ``WICKED_VAULT_BIN`` or a sibling ``../wicked-vault`` checkout, so a vault
    installed via ``npm i -g wicked-vault`` (exactly what CI does) made the
    trust-spine ProveEndToEnd tests SKIP — CI was green without ever exercising
    prove -> loom -> vault. We now mirror ``vault_gate.resolve_vault`` (env ->
    config -> PATH -> node_modules) — the concrete-install probe (no npx) — so a
    globally-installed vault satisfies the peer requirement and the tests run.

    Returns ``(argv_list, bin_string)`` or ``(None, None)``. ``argv_list`` is the
    full invocation prefix (e.g. ``["node", "...vault.mjs"]`` or
    ``["/usr/local/bin/wicked-vault"]``); ``bin_string`` is the single target the
    subprocess passes back via ``WICKED_VAULT_BIN`` (prove/the gate re-apply
    ``_argv_for`` to it, so it must be the bare path/name, not the node prefix).
    """
    explicit = os.environ.get("WICKED_VAULT_BIN")
    if explicit:
        return vault_gate._argv_for(explicit), explicit
    # Sibling dev checkout takes precedence when present (dev-loop ergonomics).
    sib = _REPO.parent / "wicked-vault" / "bin" / "wicked-vault.mjs"
    if sib.exists():
        return ["node", str(sib)], str(sib)
    # Installed/resolvable vault (PATH, config, node_modules) — the CI path.
    argv = vault_gate.resolve_vault(allow_npx=False)
    if argv:
        # The bin string is the last element (argv is [bin] or ["node", script]).
        return argv, argv[-1]
    return None, None


_VAULT_ARGV, _VAULT = _resolve_vault_argv()
# Loom runs in-process (scripts/loom/); an external binary is only an explicit override.
_LOOM = os.environ.get("WICKED_LOOM_BIN")
_PEERS = bool(shutil.which("node") and _VAULT_ARGV)


def _peer_env() -> dict:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "WICKED_LOOM_BIN")}
    env.update(WICKED_VAULT_BIN=_VAULT, WICKED_LOOM_CUTOVER="on")
    if _LOOM:
        env["WICKED_LOOM_BIN"] = _LOOM
    return env


class VerifierParsingTests(unittest.TestCase):
    def test_exit_code_eq_parses(self):
        self.assertEqual(pv._parse_verifier("exit_code_eq:0"),
                         {"kind": "exit_code_eq", "params": {"code": 0}})

    def test_defaults_to_zero(self):
        self.assertEqual(pv._parse_verifier("exit_code_eq"),
                         {"kind": "exit_code_eq", "params": {"code": 0}})

    def test_unknown_verifier_raises(self):
        with self.assertRaises(ValueError):
            pv._parse_verifier("magic:1")

    def test_output_verifiers_parse(self):
        self.assertEqual(pv._parse_verifier("regex_match:## Decision"),
                         {"kind": "regex_match", "params": {"pattern": "## Decision"}})
        self.assertEqual(pv._parse_verifier("not_contains:TODO"),
                         {"kind": "not_contains", "params": {"pattern": "TODO"}})
        self.assertEqual(pv._parse_verifier("jq_pred:.a>=2"),
                         {"kind": "jq_pred", "params": {"expr": ".a>=2"}})

    def test_content_verifier_requires_argument(self):
        with self.assertRaises(ValueError):
            pv._parse_verifier("regex_match")  # no pattern


class AttestationForwardingTests(unittest.TestCase):
    """--with-attestations must reach the gate (hard gates require an
    independent attestation). Mocked — no peers, deterministic."""

    def test_with_attestations_forwarded_to_gate(self):
        import unittest.mock as mock
        captured = {}

        def fake_gate(pd, scope, phase, with_attestations=False):
            captured["wa"] = with_attestations
            return {"satisfied": True, "re_derived": True, "overall": "PASS"}

        with mock.patch.object(pv.vault_gate, "resolve_vault", return_value=["echo"]), \
             mock.patch.object(pv, "_vault", lambda *a, **k: subprocess.CompletedProcess([], 0, "", "")), \
             mock.patch.object(pv.vault_gate, "gate_satisfied", fake_gate):
            pv.prove("c", "true", with_attestations=True)
        self.assertTrue(captured.get("wa"), "with_attestations not forwarded to gate")


class FailedVaultStepTests(unittest.TestCase):
    """garden#1653: a vault step that did not take leaves an earlier run's contract and evidence in
    place, and the gate would pass on them. No verdict may come from that."""

    def _prove(self, failing):
        import unittest.mock as mock

        def fake_vault(prefix, pd, *args):
            code = 1 if args[0] == failing else 0
            return subprocess.CompletedProcess([], code, "", "disk full" if code else "")

        stale_pass = mock.Mock(return_value={"satisfied": True, "re_derived": True, "overall": "PASS"})
        with mock.patch.object(pv.vault_gate, "resolve_vault", return_value=["vault"]), \
             mock.patch.object(pv, "_vault", fake_vault), \
             mock.patch.object(pv.vault_gate, "gate_satisfied", stale_pass):
            return pv.prove("c", "true"), stale_pass

    def test_each_failed_step_ends_without_a_pass(self):
        for step in ("init", "declare-contract", "record"):
            with self.subTest(step=step):
                out, gate = self._prove(step)
                self.assertFalse(out["satisfied"])
                self.assertFalse(out["re_derived"])
                self.assertIn(f"{step} failed (exit 1): disk full", out["error"])
                gate.assert_not_called()

    def test_with_every_step_done_the_gate_decides(self):
        out, gate = self._prove(None)
        self.assertTrue(out["satisfied"])
        gate.assert_called_once()


class FailClosedTests(unittest.TestCase):
    """No peers needed: with the loom cutover disabled the backend is
    unresolvable, so prove must fail closed — never a vacuous pass."""

    def test_backend_disabled_fails_closed(self):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["WICKED_LOOM_CUTOVER"] = "off"
        with tempfile.TemporaryDirectory() as d:
            proc = subprocess.run(
                [sys.executable, str(_PROVE_CLI), "tests-pass", "--by", "true",
                 "--project-dir", d],
                capture_output=True, text=True, env=env, cwd=str(_REPO), timeout=60)
            out = json.loads(proc.stdout)
            self.assertFalse(out["satisfied"])
            self.assertEqual(out["gate"], "unavailable")
            self.assertEqual(proc.returncode, 3, "fail-closed must use exit 3")


# CI guard against silent regression of the GREEN-BUT-HOLLOW bug: when
# WICKED_REQUIRE_E2E is set (CI sets it once the peers are installed), these
# trust-spine tests MUST run — a skip becomes a hard failure instead of a
# silent green. Locally the flag is unset, so a dev with no peers still skips.
_REQUIRE_E2E = os.environ.get("WICKED_REQUIRE_E2E", "").strip().lower() in (
    "1", "true", "yes", "on")


def _e2e_guard(cls):
    if _PEERS:
        return cls  # peers resolvable -> RUN (the CI-green path we want)
    if _REQUIRE_E2E:
        # Demanded but unresolvable -> fail loudly, never skip.
        def _fail(self):
            self.fail(
                "WICKED_REQUIRE_E2E is set but the trust-spine peers are not "
                f"resolvable (node={bool(shutil.which('node'))}, "
                f"vault_argv={_VAULT_ARGV}). These ProveEndToEnd "
                "tests MUST run in CI — a skip here is the GREEN-BUT-HOLLOW "
                "regression. Install: npm i -g wicked-vault.")
        return type(cls.__name__, (unittest.TestCase,),
                    {"test_e2e_peers_required": _fail})
    return unittest.skip("needs node + wicked-vault")(cls)


@_e2e_guard
class ProveEndToEndTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.proj = Path(self._tmp.name)
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
               "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
        subprocess.run(["git", "init", "-q"], cwd=self.proj, check=True)
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", "i"],
                       cwd=self.proj, env=env, check=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _prove(self, command: str):
        env = _peer_env()
        proc = subprocess.run(
            [sys.executable, str(_PROVE_CLI), "tests-pass", "--by", command,
             "--project-dir", str(self.proj)],
            capture_output=True, text=True, env=env, cwd=str(_REPO), timeout=120)
        return proc, json.loads(proc.stdout)

    def test_true_command_proves_PASS(self):
        proc, out = self._prove("true")
        self.assertTrue(out["satisfied"])
        self.assertTrue(out["re_derived"])
        self.assertEqual(out["overall"], "PASS")
        self.assertEqual(proc.returncode, 0)

    def test_false_command_is_REJECTED(self):
        proc, out = self._prove("false")
        self.assertFalse(out["satisfied"])
        self.assertTrue(out["re_derived"])
        self.assertEqual(out["overall"], "REJECT")
        self.assertEqual(proc.returncode, 1)

    def test_with_attestations_rejects_until_independent_attestation(self):
        # The fix for the v12.7.0 false guarantee: --with-attestations must set
        # require_attestation on the contract so a hard gate CANNOT be satisfied
        # by the doer's own evidence — it stays REJECT (UNATTESTED) until an
        # independent evaluator attests. A mock test cannot catch this (it was
        # green while the gate vacuously passed); only the real round-trip can.
        #
        # prove records under an EXPLICIT doer actor ('garden-prove' — see
        # prove._prove_actor), so the recorded artifact's worker identity is
        # strong (created_by_source='explicit'). That is what lets an INDEPENDENT
        # reviewer (a DIFFERENT explicit actor) attest with no weak-identity flag
        # — while the vault still rejects a self-grade (evaluator == the doer).
        env = _peer_env()
        # doer-only run → REJECT / UNATTESTED
        proc = subprocess.run(
            [sys.executable, str(_PROVE_CLI), "tests-pass", "--by", "true",
             "--scope", "s", "--phase", "migrate", "--with-attestations",
             "--project-dir", str(self.proj)],
            capture_output=True, text=True, env=env, cwd=str(_REPO), timeout=120)
        out = json.loads(proc.stdout)
        self.assertFalse(out["satisfied"])
        self.assertEqual(out["overall"], "REJECT")
        self.assertEqual(out["claims"][0]["result"], "UNATTESTED")
        self.assertEqual(proc.returncode, 1)

        listing = subprocess.run([*_VAULT_ARGV, "list", "--scope", "s",
                                  "--phase", "migrate"], cwd=str(self.proj),
                                 capture_output=True, text=True, timeout=60)
        entry = json.loads(listing.stdout)[0]
        aid = entry["id"]
        # The doer's evidence carries a strong, explicit identity — the
        # precondition the independence check needs.
        self.assertEqual(entry["created_by"], "garden-prove")
        self.assertEqual(entry["created_by_source"], "explicit")

        # SELF-GRADE STILL REJECTED: the SAME actor that recorded ('garden-prove')
        # cannot attest its own artifact to PASS — the independence guarantee is
        # intact, not reopened by the explicit-actor fix.
        self_attest = subprocess.run(
            [*_VAULT_ARGV, "attest", aid, "--opinion", "pass",
             "--evaluator", "garden-prove", "--rationale", "self"],
            cwd=str(self.proj), capture_output=True, text=True, timeout=60)
        self.assertNotEqual(self_attest.returncode, 0,
                            "self-grade (evaluator == doer) must be refused")
        self.assertIn("independent", (self_attest.stdout + self_attest.stderr).lower())
        # The refused self-grade left no opinion, so the gate is still not PASS.
        gate_self = subprocess.run(
            [sys.executable, str(_REPO / "scripts" / "qe" / "vault_gate.py"),
             "gate", str(self.proj), "--scope", "s", "--phase", "migrate",
             "--with-attestations"],
            capture_output=True, text=True, env=env, cwd=str(_REPO), timeout=120)
        self.assertFalse(json.loads(gate_self.stdout)["satisfied"],
                         "gate must not pass on a refused self-attestation")

        # INDEPENDENT evaluator (a DIFFERENT explicit actor) attests PASS → gate
        # flips to PASS. No --allow-weak-worker-identity needed: the doer's
        # identity is explicit.
        attest = subprocess.run(
            [*_VAULT_ARGV, "attest", aid, "--opinion", "pass",
             "--evaluator", "independent-reviewer", "--rationale", "ok"],
            cwd=str(self.proj), capture_output=True, text=True, timeout=60)
        self.assertEqual(attest.returncode, 0,
                         f"independent attest should succeed: {attest.stdout}{attest.stderr}")
        gate = subprocess.run(
            [sys.executable, str(_REPO / "scripts" / "qe" / "vault_gate.py"),
             "gate", str(self.proj), "--scope", "s", "--phase", "migrate",
             "--with-attestations"],
            capture_output=True, text=True, env=env, cwd=str(_REPO), timeout=120)
        gate_out = json.loads(gate.stdout)
        self.assertTrue(gate_out["satisfied"])
        self.assertTrue(gate_out["re_derived"])

    # --- OUTPUT validation (not just exit codes): the capability the gate
    #     needs to be useful for produced artifacts, final or interim. ---
    def _prove_out(self, claim, command, verifier, phase):
        env = _peer_env()
        proc = subprocess.run(
            [sys.executable, str(_PROVE_CLI), claim, "--by", command,
             "--verifier", verifier, "--kind", "doc", "--scope", "s",
             "--phase", phase, "--project-dir", str(self.proj)],
            capture_output=True, text=True, env=env, cwd=str(_REPO), timeout=120)
        return json.loads(proc.stdout)["overall"]

    def test_regex_match_validates_output_content(self):
        (self.proj / "adr.md").write_text("## Decision\nUse PG.\n", encoding="utf-8")
        self.assertEqual(self._prove_out("has-decision", "cat adr.md",
                                         "regex_match:## Decision", "p1"), "PASS")
        self.assertEqual(self._prove_out("has-rollback", "cat adr.md",
                                         "regex_match:## Rollback", "p2"), "REJECT")

    def test_not_contains_validates_absence(self):
        (self.proj / "f.txt").write_text("clean line\n", encoding="utf-8")
        self.assertEqual(self._prove_out("no-todo", "cat f.txt",
                                         "not_contains:TODO", "p3"), "PASS")
        (self.proj / "g.txt").write_text("x  # TODO\n", encoding="utf-8")
        self.assertEqual(self._prove_out("no-todo2", "cat g.txt",
                                         "not_contains:TODO", "p4"), "REJECT")

    def test_jq_pred_validates_structured_output(self):
        (self.proj / "d.json").write_text('{"options":3}\n', encoding="utf-8")
        # natural expr (prove targets the command's JSON stdout automatically)
        self.assertEqual(self._prove_out("enough", "cat d.json",
                                         "jq_pred:.options >= 2", "p5"), "PASS")
        self.assertEqual(self._prove_out("too-few", "cat d.json",
                                         "jq_pred:.options >= 9", "p6"), "REJECT")


if __name__ == "__main__":
    unittest.main()
