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

`--check` clones the pinned tag again from wicked-pact (or the `--repo` mirror), requires it to be a
tag that still names the pinned commit, requires PIN.json to be exactly what this script writes for
it, and requires the vendored dir to hold exactly the pinned files, as regular files (no links), with
the tag's bytes. Never edit the vendored files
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
    """Clone `repo` at the TAG `tag` into `into`; return the commit it names. A branch is refused."""
    if not tag or tag.startswith("-") or repo.startswith("-"):
        raise SystemExit(f"sync_pact: refusing tag {tag!r} / repo {repo!r}")
    git("-c", "advice.detachedHead=false", "clone", "--quiet", "--depth", "1", f"--branch={tag}", "--", repo, str(into))
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}^{{commit}}"], cwd=into,
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"sync_pact: {tag} is not a tag of {repo}")
    commit = r.stdout.strip()
    # `clone --branch` prefers a branch of the same name; the files read must be the tag's.
    if git("rev-parse", "HEAD^{commit}", cwd=into) != commit:
        raise SystemExit(f"sync_pact: {repo} has a branch named {tag}; the checkout is not the tag's commit")
    return commit


def pin_bytes(tag: str, commit: str) -> bytes:
    """PIN.json exactly as `vendor` writes it."""
    pin = {"repo": DEFAULT_REPO, "tag": tag, "commit": commit, "files": FILES}
    return (json.dumps(pin, indent=2) + "\n").encode("utf-8")


def links(dest: Path) -> list[Path]:
    """`dest`, its ancestors inside this repo, and its entries that are symlinks (the copy must be self-contained)."""
    chain = [dest, *(a for a in dest.parents if a.is_relative_to(REPO) and a != REPO)]
    entries = list(dest.iterdir()) if dest.is_dir() and not dest.is_symlink() else []
    return [p for p in [*chain, *entries] if p.is_symlink()]


def vendor(source: str, tag: str, dest: Path) -> dict:
    """Copy FILES at `tag` from `source` (the repo, or a mirror of it) into `dest` and pin them."""
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "pact"
        commit = fetch(source, tag, src)
        if links(dest):
            raise SystemExit(f"sync_pact: refusing to write through symlinks: {[str(p) for p in links(dest)]}")
        dest.mkdir(parents=True, exist_ok=True)
        for old in dest.iterdir():
            if old.name not in FILES and old.name != PIN:
                raise SystemExit(f"sync_pact: {old} is not a wicked-pact file; remove it by hand")
        for name, rel in FILES.items():
            (dest / name).write_bytes((src / rel).read_bytes())
    (dest / PIN).write_bytes(pin_bytes(tag, commit))
    return json.loads(pin_bytes(tag, commit))


def check(dest: Path, source: str | None = None) -> list[str]:
    """Every way the vendored copy differs from its pinned tag; empty when it matches.

    The pin never chooses where to verify from: the clone source is `source` (a mirror) or DEFAULT_REPO.
    """
    linked = links(dest)
    if linked:
        return [f"{p} is a symlink; the vendored copy must be regular files" for p in linked]
    pin_path = dest / PIN
    try:
        pin = json.loads(pin_path.read_text(encoding="utf-8"))
        tag, commit_pinned = pin["tag"], pin["commit"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        return [f"{pin_path} is missing or unreadable: {err!r}"]
    problems = []
    if not isinstance(tag, str) or not isinstance(commit_pinned, str):
        return [f"{pin_path} tag and commit must be strings"]
    extra = sorted(p.name for p in dest.iterdir() if p.name not in FILES and p.name != PIN)
    problems += [f"{dest / name} is not a pinned wicked-pact file" for name in extra]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "pact"
        try:
            commit = fetch(source or DEFAULT_REPO, tag, src)
        except SystemExit as err:
            return [*problems, str(err)]
        if commit != commit_pinned:
            problems.append(f"tag {tag} names {commit}, PIN.json pins {commit_pinned}")
        if pin_path.read_bytes() != pin_bytes(tag, commit_pinned):
            problems.append(f"{pin_path} is not what sync_pact writes for {tag} (repo, keys, order or bytes changed)")
        for name, rel in FILES.items():
            have = dest / name
            if not have.is_file():
                problems.append(f"{have} is missing")
            elif have.read_bytes() != (src / rel).read_bytes():
                problems.append(f"{have} differs from {rel} at {tag}")
    return problems


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("tag", nargs="?", help="the wicked-pact tag to vendor (omit with --check)")
    p.add_argument("--check", action="store_true", help="verify the vendored copy against its pin")
    p.add_argument("--repo", default=None, help=f"clone from this mirror of {DEFAULT_REPO} (never recorded)")
    p.add_argument("--dest", type=Path, default=VENDOR, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.check == bool(a.tag):
        p.error("give a tag to vendor, or --check")
    if a.check:
        problems = check(a.dest, a.repo)
        for line in problems:
            print(f"sync_pact: {line}", file=sys.stderr)
        if problems:
            print("sync_pact: FAIL")
            return 1
        pin = json.loads((a.dest / PIN).read_text(encoding="utf-8"))
        print(f"sync_pact: OK {pin['tag']} {pin['commit']}")
        return 0
    pin = vendor(a.repo or DEFAULT_REPO, a.tag, a.dest)  # PIN.json always names DEFAULT_REPO
    print(f"sync_pact: vendored {pin['tag']} {pin['commit']} into {a.dest.relative_to(REPO) if a.dest.is_relative_to(REPO) else a.dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
