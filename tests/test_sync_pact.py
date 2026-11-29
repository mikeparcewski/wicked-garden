"""The vendored wicked-pact copy matches its pinned tag byte for byte (scripts/ci/sync_pact.py).

Offline: each test builds a local wicked-pact-shaped repo with a tag and drives the real script
against it. CI also runs `sync_pact.py --check` against GitHub (validate.yml).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "ci"))

import sync_pact  # noqa: E402

GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false"]


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *GIT_ID, *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _commit(src: Path, tag: str, pact: str) -> str:
    (src / "agreement").mkdir(parents=True, exist_ok=True)
    (src / "agreement" / "PACT.md").write_text(pact, encoding="utf-8")
    (src / "agreement" / "review.md").write_text("# review\n", encoding="utf-8")
    (src / "agreement" / "check.py").write_text("print('check')\n", encoding="utf-8")
    (src / "VERSION").write_text(tag.lstrip("v") + "\n", encoding="utf-8")
    (src / "LICENSE").write_text("MIT\n", encoding="utf-8")
    _git(src, "add", "-A")
    _git(src, "commit", "-q", "-m", tag)
    _git(src, "tag", "-f", tag)
    return _git(src, "rev-parse", "HEAD")


@pytest.fixture
def upstream(tmp_path: Path) -> tuple[str, str, Path]:
    src = tmp_path / "wicked-pact"
    src.mkdir()
    _git(src, "init", "-q")
    commit = _commit(src, "v9.9.9", "# Working agreement\n")
    return src.as_uri(), commit, tmp_path / "vendor"


def _run(*args: str) -> int:
    return sync_pact.main(list(args))


def test_sync_then_check_passes_and_pins_the_tag(upstream):
    source, commit, dest = upstream
    assert _run("v9.9.9", "--repo", source, "--dest", str(dest)) == 0
    pin = json.loads((dest / "PIN.json").read_text(encoding="utf-8"))
    assert pin == {"repo": sync_pact.DEFAULT_REPO, "tag": "v9.9.9", "commit": commit, "files": sync_pact.FILES}
    assert (dest / "PACT.md").read_text(encoding="utf-8") == "# Working agreement\n"
    assert _run("--check", "--repo", source, "--dest", str(dest)) == 0


def test_a_hand_edit_fails_the_check(upstream):
    source, _, dest = upstream
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    (dest / "PACT.md").write_bytes(b"# Working agreement\r\n")  # one byte: a line-ending rewrite
    assert sync_pact.check(dest, source) == [f"{dest / 'PACT.md'} differs from agreement/PACT.md at v9.9.9"]
    assert _run("--check", "--repo", source, "--dest", str(dest)) == 1


def test_an_extra_or_missing_file_fails_the_check(upstream):
    source, _, dest = upstream
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    (dest / "NOTES.md").write_text("local\n", encoding="utf-8")
    (dest / "review.md").unlink()
    assert sorted(sync_pact.check(dest, source)) == sorted(
        [f"{dest / 'NOTES.md'} is not a pinned wicked-pact file", f"{dest / 'review.md'} is missing"]
    )


def test_a_moved_tag_fails_the_check(upstream, tmp_path):
    source, commit, dest = upstream
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    moved = _commit(tmp_path / "wicked-pact", "v9.9.9", "# Working agreement\n\nNew rule.\n")
    problems = sync_pact.check(dest, source)
    assert f"tag v9.9.9 names {moved}, PIN.json pins {commit}" in problems
    assert f"{dest / 'PACT.md'} differs from agreement/PACT.md at v9.9.9" in problems


def test_the_shipped_copy_is_pinned_and_complete():
    """The committed copy holds exactly the pinned files (bytes are compared against the tag in CI)."""
    pin = json.loads((sync_pact.VENDOR / "PIN.json").read_text(encoding="utf-8"))
    assert pin["repo"] == sync_pact.DEFAULT_REPO and pin["files"] == sync_pact.FILES
    assert pin["tag"] == "v" + (sync_pact.VENDOR / "VERSION").read_text(encoding="utf-8").strip()
    assert sorted(p.name for p in sync_pact.VENDOR.iterdir()) == sorted([*sync_pact.FILES, "PIN.json"])
