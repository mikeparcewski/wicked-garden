#!/usr/bin/env python3
"""sync_pact.py: vendor a pinned wicked-pact release into the governed-worker skill.

wicked-pact (the shared working agreement) is a garden dependency carried as files, not fetched at
install time: crew ships garden to seats by snapshotting the plugin's `skills/**` (among a few other
dirs), and Codex / Pi / OpenCode / Antigravity get a skills-only copy, so only a copy inside a skill
dir reaches every agent. The copy lives at

  skills/governed-worker/vendor/wicked-pact/
    PACT.md review.md check.py   <- agreement/ at the tag
    VERSION LICENSE              <- the repo root at the tag
    PIN.json                     <- repo, tag, commit, and the file map above

which is the layout wicked-pact's install.py gives `~/.wicked-pact`, so `check.py` finds `PACT.md`
and `review.md` beside itself.

Usage:
  python3 scripts/ci/sync_pact.py v0.2.0     # re-vendor from that tag and rewrite PIN.json
  python3 scripts/ci/sync_pact.py --check    # exit 1 unless the copy matches the pinned tag byte for byte

`--check` clones the pinned tag again, requires the tag to still name the pinned commit, and requires
the vendored dir to hold exactly the pinned files with the tag's bytes. Never edit the vendored files
by hand: change wicked-pact, release it, then run this with the new tag.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VENDOR = REPO / "skills" / "governed-worker" / "vendor" / "wicked-pact"
PIN = "PIN.json"
DEFAULT_REPO = "https://github.com/mikeparcewski/wicked-pact"
# vendored name -> path in the wicked-pact repo
FILES = {
    "PACT.md": "agreement/PACT.md",
    "review.md": "agreement/review.md",
    "check.py": "agreement/check.py",
    "VERSION": "VERSION",
    "LICENSE": "LICENSE",
}


def git(*args: str, cwd: Path | None = None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"sync_pact: git {' '.join(args)} failed ({r.returncode}): {r.stderr.strip()}")
    return r.stdout.strip()


def fetch(repo: str, tag: str, into: Path) -> str:
    """Clone `repo` at `tag` into `into`; return the commit the tag names."""
    git("-c", "advice.detachedHead=false", "clone", "--quiet", "--depth", "1", "--branch", tag, repo, str(into))
    return git("rev-parse", "HEAD^{commit}", cwd=into)


def vendor(source: str, tag: str, dest: Path) -> dict:
    """Copy FILES at `tag` from `source` (the repo, or a mirror of it) into `dest` and pin them."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "pact"
        commit = fetch(source, tag, src)
        dest.mkdir(parents=True, exist_ok=True)
        for old in dest.iterdir():
            if old.name not in FILES and old.name != PIN:
                raise SystemExit(f"sync_pact: {old} is not a wicked-pact file; remove it by hand")
        for name, rel in FILES.items():
            (dest / name).write_bytes((src / rel).read_bytes())
    pin = {"repo": DEFAULT_REPO, "tag": tag, "commit": commit, "files": FILES}
    (dest / PIN).write_text(json.dumps(pin, indent=2) + "\n", encoding="utf-8", newline="\n")
    return pin


def check(dest: Path, source: str | None = None) -> list[str]:
    """Every way the vendored copy differs from its pinned tag; empty when it matches."""
    pin_path = dest / PIN
    if not pin_path.is_file():
        return [f"{pin_path} is missing"]
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    problems = []
    if pin.get("files") != FILES:
        problems.append(f"PIN.json files {pin.get('files')} differ from sync_pact.FILES {FILES}")
    extra = sorted(p.name for p in dest.iterdir() if p.name not in FILES and p.name != PIN)
    problems += [f"{dest / name} is not a pinned wicked-pact file" for name in extra]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "pact"
        commit = fetch(source or pin["repo"], pin["tag"], src)
        if commit != pin["commit"]:
            problems.append(f"tag {pin['tag']} names {commit}, PIN.json pins {pin['commit']}")
        for name, rel in FILES.items():
            have = dest / name
            if not have.is_file():
                problems.append(f"{have} is missing")
            elif have.read_bytes() != (src / rel).read_bytes():
                problems.append(f"{have} differs from {rel} at {pin['tag']}")
    return problems


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("tag", nargs="?", help="the wicked-pact tag to vendor (omit with --check)")
    p.add_argument("--check", action="store_true", help="verify the vendored copy against its pin")
    p.add_argument("--repo", default=None, help=f"clone from this mirror instead of {DEFAULT_REPO} (never recorded)")
    p.add_argument("--dest", type=Path, default=VENDOR, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.check == bool(a.tag):
        p.error("give a tag to vendor, or --check")
    if a.check:
        problems = check(a.dest, a.repo)
        for line in problems:
            print(f"sync_pact: {line}", file=sys.stderr)
        pin = json.loads((a.dest / PIN).read_text(encoding="utf-8")) if (a.dest / PIN).is_file() else {}
        print(f"sync_pact: {'FAIL' if problems else 'OK'} {pin.get('tag', '?')} {pin.get('commit', '?')}")
        return 1 if problems else 0
    pin = vendor(a.repo or DEFAULT_REPO, a.tag, a.dest)  # PIN.json always names DEFAULT_REPO
    print(f"sync_pact: vendored {pin['tag']} {pin['commit']} into {a.dest.relative_to(REPO) if a.dest.is_relative_to(REPO) else a.dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
