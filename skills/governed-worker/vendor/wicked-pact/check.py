#!/usr/bin/env python3
"""agreement check: advisory check for the working agreement. Works with any agent CLI,
because it only needs git and a command that can answer a prompt.

Usage: check.py --task <file> [--evidence <file>] [--base <commit>]
  --task      the original request or acceptance criteria, as given to the author
  --evidence  the author's draft evidence summary (default: commit messages since base)
  --base      commit to diff against (default: merge-base with the remote default branch)
Env:
  AGREEMENT_REVIEW_CMD  a command that reads a prompt on stdin and prints the answer,
                        i.e. your agent CLI's non-interactive mode.
Outcome (last line and exit code):
  PASSED      0  mechanical scan clean and the reviewer returned VERDICT: PASS
  FINDINGS    1  the scan or the reviewer found a rule broken
  INCOMPLETE  2  the check could not be completed (missing input, no reviewer, no verdict)
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SUPPRESSIONS = re.compile(
    r"eslint-disable|@ts-ignore|@ts-expect-error|#\[allow\(|#\[ignore\]|\.skip\(|\bxit\(|# noqa"
    r"|# type: ignore|//nolint|--no-verify"
)


def finish(outcome, code, why=""):
    if why:
        print(f"{outcome}: {why}")
    print(f"agreement-check: {outcome}")
    sys.exit(code)


def git(*args, env=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env)
    return r.returncode, r.stdout.decode("utf-8", "replace").strip()


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def main():
    p = argparse.ArgumentParser(usage="check.py --task <file> [--evidence <file>] [--base <commit>]")
    p.add_argument("--task", default="")
    p.add_argument("--evidence", default="")
    p.add_argument("--base", default="")
    a = p.parse_args()

    if git("rev-parse", "--is-inside-work-tree")[0] != 0:
        finish("INCOMPLETE", 2, "not a git repo")
    root = git("rev-parse", "--show-toplevel")[1]
    base = a.base
    if not base:
        up = git("symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")[1] or "origin/main"
        rc, base = git("merge-base", "HEAD", up)
        if rc != 0 or not base:
            finish("INCOMPLETE", 2, "cannot find a base commit, pass --base")
    if git("rev-parse", "-q", "--verify", base + "^{commit}")[0] != 0:
        finish("INCOMPLETE", 2, f"bad base commit {base}")

    # Full candidate change: committed, uncommitted and new files, with contents.
    # A throwaway index keeps the real staging area untouched.
    fd, tmp_index = tempfile.mkstemp()
    os.close(fd)
    try:
        real_index = git("rev-parse", "--git-path", "index")[1]
        if os.path.isfile(real_index):
            shutil.copyfile(real_index, tmp_index)
        else:
            os.remove(tmp_index)
        env = dict(os.environ, GIT_INDEX_FILE=tmp_index)
        if git("add", "-A", env=env)[0] != 0:
            finish("INCOMPLETE", 2, "could not stage the change for diffing")
        diff = git("diff", "--cached", base, env=env)[1]
    finally:
        if os.path.exists(tmp_index):
            os.remove(tmp_index)
    if not diff:
        print(f"No changes since {base}.")
        finish("PASSED", 0)

    findings = False
    pending = ""

    # 1. Mechanical: added lines that suppress or skip a check.
    added = [l for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
    hits = [l for l in added if SUPPRESSIONS.search(l)][:20]
    if hits:
        print("MECHANICAL: FINDINGS. Added lines suppress or skip a check (fix the code instead):")
        print("\n".join(hits))
        findings = True
    else:
        print("MECHANICAL: PASSED")

    # 2. Independent review. Needs the reviewer command, the original task and an agreement.
    agreement = ""
    for f in (os.path.join(HERE, "PACT.md"), os.path.join(root, "AGENTS.md"), os.path.join(root, "CLAUDE.md")):
        if os.path.isfile(f):
            agreement += f"\n--- {f} ---\n{read(f)}"
    cmd = os.environ.get("AGREEMENT_REVIEW_CMD", "")
    if not cmd:
        pending = "AGREEMENT_REVIEW_CMD is not set, no review ran"
    elif not a.task or not os.access(a.task, os.R_OK):
        pending = "no readable --task file, the reviewer cannot judge scope"
    elif a.evidence and not os.access(a.evidence, os.R_OK):
        pending = "--evidence file is not readable"
    elif not agreement:
        pending = "no PACT.md next to this script and no AGENTS.md or CLAUDE.md at the repo root"
    else:
        evidence = read(a.evidence) if a.evidence else git("log", "--format=%B", f"{base}..HEAD")[1]
        prompt = (
            read(os.path.join(HERE, "review.md"))
            + "\n## Original task\n" + read(a.task)
            + f"\n## Working agreement\n{agreement}\n"
            + "\n## Evidence summary\n" + evidence
            + f"\n## Base commit\n{base}\n\n## Diff (includes new files)\n{diff}\n"
        )
        r = subprocess.run(cmd, shell=True, input=prompt.encode("utf-8"), capture_output=True)
        out = r.stdout.decode("utf-8", "replace")
        if r.returncode != 0:
            pending = "review command failed"
        else:
            print(out)
            # Only the first line counts as the verdict.
            first = out.splitlines()[0].rstrip() if out.strip() else ""
            if first == "VERDICT: FAIL":
                findings = True
            elif first != "VERDICT: PASS":
                pending = "reviewer output did not start with VERDICT: PASS or VERDICT: FAIL"
    if pending:
        print(f"REVIEW: INCOMPLETE. {pending}")

    if findings:
        finish("FINDINGS", 1)
    if pending:
        finish("INCOMPLETE", 2)
    finish("PASSED", 0)


if __name__ == "__main__":
    main()
