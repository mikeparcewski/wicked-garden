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


def test_ci_mode_checks_against_the_default_repo_and_the_pin_cannot_redirect_it(upstream, monkeypatch, tmp_path):
    source, _, dest = upstream
    monkeypatch.setattr(sync_pact, "DEFAULT_REPO", source)  # CI's path: no --repo, so DEFAULT_REPO is the source
    _run("v9.9.9", "--dest", str(dest))
    assert _run("--check", "--dest", str(dest)) == 0
    # A fork with its own matching tag, commit and files: the pin names it, the check still clones DEFAULT_REPO.
    fork = tmp_path / "fork"
    subprocess.run(["git", "clone", "-q", source, str(fork)], check=True, capture_output=True)
    fork_commit = _commit(fork, "v9.9.9", "# Forked agreement\n")
    pin = json.loads((dest / "PIN.json").read_text(encoding="utf-8"))
    pin.update(repo=fork.as_uri(), commit=fork_commit)
    (dest / "PIN.json").write_text(json.dumps(pin, indent=2) + "\n", encoding="utf-8")
    (dest / "PACT.md").write_text("# Forked agreement\n", encoding="utf-8")
    problems = sync_pact.check(dest)
    assert any("PIN.json pins " + fork_commit in p for p in problems), problems
    assert any("is not what sync_pact writes" in p for p in problems), problems
    assert _run("--check", "--dest", str(dest)) == 1
    assert _run("--check", "--repo", source, "--dest", str(dest)) == 1  # a mirror does not lift it either


@pytest.mark.parametrize("edit", ["extra key", "reordered", "crlf"])
def test_any_change_to_pin_json_fails_the_check(upstream, edit):
    source, _, dest = upstream
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    pin_path = dest / "PIN.json"
    pin = json.loads(pin_path.read_text(encoding="utf-8"))
    if edit == "extra key":
        pin_path.write_text(json.dumps({**pin, "note": "x"}, indent=2) + "\n", encoding="utf-8")
    elif edit == "reordered":
        pin_path.write_text(json.dumps(dict(reversed(list(pin.items()))), indent=2) + "\n", encoding="utf-8")
    else:
        pin_path.write_bytes(pin_path.read_bytes().replace(b"\n", b"\r\n"))
    assert any("is not what sync_pact writes" in p for p in sync_pact.check(dest, source))


def test_a_malformed_pin_is_a_finding_not_a_crash(upstream):
    source, _, dest = upstream
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    (dest / "PIN.json").write_text("{not json", encoding="utf-8")
    assert sync_pact.check(dest, source)[0].startswith(f"{dest / 'PIN.json'} is missing or unreadable")
    assert _run("--check", "--repo", source, "--dest", str(dest)) == 1


def test_a_branch_is_not_a_tag(upstream, tmp_path):
    source, _, dest = upstream
    _git(tmp_path / "wicked-pact", "branch", "v9.9.10")
    with pytest.raises(SystemExit, match="v9.9.10 is not a tag"):
        _run("v9.9.10", "--repo", source, "--dest", str(dest))
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    pin = json.loads((dest / "PIN.json").read_text(encoding="utf-8"))
    (dest / "PIN.json").write_bytes(sync_pact.pin_bytes("v9.9.10", pin["commit"]))
    assert "v9.9.10 is not a tag" in " ".join(sync_pact.check(dest, source))


def test_a_branch_sharing_the_tags_name_is_refused(upstream, tmp_path):
    """`clone --branch` picks the branch; a plain-path mirror keeps the tag too, so the two can disagree."""
    _, _, dest = upstream
    src = tmp_path / "wicked-pact"
    _git(src, "checkout", "-q", "-b", "v9.9.9")  # a branch named like the tag, moved past it
    (src / "agreement" / "PACT.md").write_text("# Branch content\n", encoding="utf-8")
    _git(src, "commit", "-q", "-am", "branch only")
    with pytest.raises(SystemExit, match="has a branch named v9.9.9"):
        _run("v9.9.9", "--repo", str(src), "--dest", str(dest))
    assert not (dest / "PACT.md").exists()


def test_a_symlinked_file_fails_the_check_and_is_never_written_through(upstream, tmp_path):
    source, _, dest = upstream
    _run("v9.9.9", "--repo", source, "--dest", str(dest))
    outside = tmp_path / "outside.md"
    outside.write_bytes((dest / "PACT.md").read_bytes())  # identical bytes, but not inside the copy
    (dest / "PACT.md").unlink()
    (dest / "PACT.md").symlink_to(outside)
    assert sync_pact.check(dest, source) == [f"{dest / 'PACT.md'} is a symlink; the vendored copy must be regular files"]
    with pytest.raises(SystemExit, match="refusing to write through symlinks"):
        _run("v9.9.9", "--repo", source, "--dest", str(dest))
    assert outside.read_bytes() == b"# Working agreement\n"


def test_the_shipped_copy_is_pinned_and_complete():
    """The committed copy holds exactly the pinned files (bytes are compared against the tag in CI)."""
    pin = json.loads((sync_pact.VENDOR / "PIN.json").read_text(encoding="utf-8"))
    assert pin["repo"] == sync_pact.DEFAULT_REPO and pin["files"] == sync_pact.FILES
    assert pin["tag"] == "v" + (sync_pact.VENDOR / "VERSION").read_text(encoding="utf-8").strip()
    assert sorted(p.name for p in sync_pact.VENDOR.iterdir()) == sorted([*sync_pact.FILES, "PIN.json"])
