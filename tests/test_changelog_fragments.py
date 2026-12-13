"""Per-PR changelog fragments (scripts/changelog-fragments.mjs): a PR adds changelog.d/<slug>.md and never
edits CHANGELOG.md. Runs the real script (node) in a throwaway git repo, as CI does."""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "changelog-fragments.mjs"
BASE_LOG = (
    "# Changelog\n\n## [Unreleased]\n\n- old line\n\n## [1.0.0] — 2026-01-01\n\n### Fixed\n\n- ancient\n"
)


@pytest.fixture
def repo(tmp_path):
    assert shutil.which("node"), "node is required (the test job installs it)"
    git(tmp_path, "init", "-q", "-b", "main")
    write(tmp_path, "CHANGELOG.md", BASE_LOG)
    write(tmp_path, "src/a.py", "a")
    commit(tmp_path, "base")
    return tmp_path


def git(d, *a):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
        cwd=d, capture_output=True, text=True, check=True,
    ).stdout


def write(d, p, t):
    f = Path(d) / p
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(t, encoding="utf-8", newline="")


def commit(d, m):
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", m)


def run(d, *args, env=None, script=SCRIPT):
    import os
    e = {"PATH": os.environ["PATH"], **(env or {})}
    r = subprocess.run(["node", str(script), *args], cwd=d, capture_output=True, text=True, env=e)
    return r.returncode, r.stdout + r.stderr


def test_validate_names_every_problem(repo):
    write(repo, "changelog.d/Bad Name.md", "category: nope\n")
    write(repo, "changelog.d/empty.md", "category: fixed\n")
    write(repo, "changelog.d/nocat.md", "just text\n")
    code, out = run(repo, "validate")
    assert code == 1
    for want in ('Bad Name.md: file name must match', 'unknown category "nope"',
                 "empty.md: no text after the category line", 'nocat.md: first line must be "category:'):
        assert want in out


def test_check_pr_fails_without_fragment_passes_with_one(repo):
    write(repo, "src/a.py", "b")
    commit(repo, "code")
    assert run(repo, "check-pr", env={"BASE": "HEAD^1"})[0] == 1
    write(repo, "changelog.d/pr-1-thing.md", "category: fixed\nThe thing works.\n")
    commit(repo, "frag")
    code, out = run(repo, "check-pr", env={"BASE": "HEAD~2"})
    assert code == 0 and "adds pr-1-thing.md" in out


def test_check_pr_exemptions(repo):
    write(repo, "docs/x.md", "d")
    commit(repo, "docs")
    assert "exempt (docs-only)" in run(repo, "check-pr", env={"BASE": "HEAD^1"})[1]
    write(repo, "skills/x/SKILL.md", "a skill is product, not docs")
    commit(repo, "skill")
    assert run(repo, "check-pr", env={"BASE": "HEAD^1"})[0] == 1
    for env in ({"PR_AUTHOR": "renovate[bot]"}, {"PR_HEAD_REF": "release/1.2.3"}, {"PR_LABELS": "a, changelog-exempt"}):
        assert run(repo, "check-pr", env={"BASE": "HEAD^1", **env})[0] == 0
    write(repo, "changelog.d/pr-2-refactor.md", "category: none\nInternal rename.\n")
    commit(repo, "none")
    assert run(repo, "check-pr", env={"BASE": "HEAD~2"})[0] == 0


def test_assemble_into_dated_section_keeps_legacy_and_deletes_fragments(repo):
    write(repo, "changelog.d/b.md", "category: fixed\nFixed B.\nSecond line.\n")
    write(repo, "changelog.d/a.md", "category: added\n- Added A.\n")
    write(repo, "changelog.d/k.md", "category: known-limits\nA limit.\n")
    write(repo, "changelog.d/README.md", "how to\n")
    assert run(repo, "assemble", "v1.1.0", "--date", "2026-02-03")[0] == 0
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == (
        "# Changelog\n\n## [Unreleased]\n\n## [1.1.0] — 2026-02-03\n\n- old line\n\n"
        "### Added\n\n- Added A.\n\n### Fixed\n\n- Fixed B.\n  Second line.\n\n### Known limits\n\n- A limit.\n\n"
        "## [1.0.0] — 2026-01-01\n\n### Fixed\n\n- ancient\n"
    )
    assert not (repo / "changelog.d/a.md").exists() and (repo / "changelog.d/README.md").exists()
    assert "already has a section" in run(repo, "assemble", "1.1.0")[1]
    assert run(repo, "assemble", "1.2.3-rc.1")[0] == 1


def test_assemble_merges_into_legacy_subsections(repo):
    write(repo, "CHANGELOG.md",
          "# Changelog\n\n## [Unreleased]\n\n### Fixed\n\n- one\n\n### Known limits\n\n- lim\n\n## [1.0.0] — 2026-01-01\n")
    write(repo, "changelog.d/f.md", "category: fixed\nNew fix.\n")
    assert run(repo, "assemble", "1.1.0", "--date", "2026-02-03")[0] == 0
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == (
        "# Changelog\n\n## [Unreleased]\n\n## [1.1.0] — 2026-02-03\n\n### Fixed\n\n- one\n\n- New fix.\n\n"
        "### Known limits\n\n- lim\n\n## [1.0.0] — 2026-01-01\n"
    )


def test_release_vehicle_must_leave_no_fragment(repo):
    write(repo, "changelog.d/pending.md", "category: fixed\nPending.\n")
    commit(repo, "pending on main")
    write(repo, "src/a.py", "v")
    commit(repo, "bump")
    assert "unassembled fragment" in run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "release/1.1.0"})[1]
    write(repo, "changelog.d/own.md", "category: none\nhousekeeping\n")  # an own fragment must not hide the pending one
    assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "release/1.1.0"})[0] == 1
    (repo / "changelog.d/own.md").unlink()
    assert run(repo, "assemble", "1.1.0", "--date", "2026-02-03")[0] == 0
    commit(repo, "release")
    code, out = run(repo, "check-pr", env={"BASE": "HEAD^1"})
    assert code == 0 and "release vehicle" in out


def test_runs_from_a_symlinked_hash_path(repo, tmp_path_factory):
    odd = tmp_path_factory.mktemp("real") / "garden#1"
    odd.mkdir()
    shutil.copy(SCRIPT, odd / "c.mjs")
    link = tmp_path_factory.mktemp("lnk") / "ln"
    link.symlink_to(odd)
    write(repo, "changelog.d/bad.md", "category: nope\nx\n")
    assert run(repo, "validate", script=link / "c.mjs")[0] == 1


def test_fork_release_branch_gets_no_exemption_and_late_fragment_refreshes(repo):
    write(repo, "src/a.py", "f")
    commit(repo, "code only")
    assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "release/1.1.0", "PR_FORK": "true"})[0] == 1
    assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "release/1.1.0"})[0] == 0
    assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "release-notes-fix"})[0] == 1
    write(repo, "changelog.d/a.md", "category: added\nA.\n")
    assert run(repo, "assemble", "1.1.0", "--date", "2026-02-03")[0] == 0
    commit(repo, "assembled")
    write(repo, "changelog.d/late.md", "category: fixed\nLate.\n")
    assert "--refresh" in run(repo, "assemble", "1.1.0")[1]
    assert run(repo, "assemble", "1.1.0", "--refresh", "--date", "2030-01-01")[0] == 0
    cl = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [1.1.0] — 2026-02-03\n\n- old line\n\n### Added\n\n- A.\n\n### Fixed\n\n- Late.\n\n## [1.0.0]" in cl


def test_refresh_takes_late_handwritten_unreleased_text(repo):
    write(repo, "changelog.d/a.md", "category: added\nA.\n")
    assert run(repo, "assemble", "1.1.0", "--date", "2026-02-03")[0] == 0
    commit(repo, "assembled")
    cl = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    write(repo, "CHANGELOG.md", cl.replace("## [Unreleased]\n", "## [Unreleased]\n\n- late line\n"))
    write(repo, "changelog.d/late.md", "category: fixed\nLate fix.\n")
    assert run(repo, "assemble", "1.1.0", "--refresh")[0] == 0
    cl = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert cl.startswith("# Changelog\n\n## [Unreleased]\n\n## [1.1.0] — 2026-02-03\n\n- late line\n\n- old line")
    assert "### Fixed\n\n- Late fix." in cl


def test_digit_prefixed_nonversion_branches_get_no_exemption(repo):
    write(repo, "src/a.py", "g")
    commit(repo, "code")
    for ref in ("version/2fa", "release/1-fix-login", "rc/3d-view"):
        assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": ref})[0] == 1
    assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "rc/1.2.3-rc.1"})[0] == 0


def test_flush_puts_bullets_at_the_top_of_unreleased(repo):
    write(repo, "changelog.d/a.md", "category: fixed\nFlushed **A**.\n")
    write(repo, "changelog.d/n.md", "category: none\nnothing\n")
    assert run(repo, "flush")[0] == 0
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8").startswith(
        "# Changelog\n\n## [Unreleased]\n\n- Flushed **A**.\n- old line\n")
    assert not (repo / "changelog.d/a.md").exists()


def test_refresh_acts_only_on_the_newest_section_and_keeps_compare_links(repo):
    real = ("# Changelog\n\n## [Unreleased]\n\n## [12.74.1] — 2026-12-08\n\n### Fixed\n\n- newer\n\n"
            "[12.74.1]: https://example.com/compare/a...b\n\n## [12.74.0] — 2026-12-06\n\n### Fixed\n\n- older\n")
    write(repo, "CHANGELOG.md", real)
    write(repo, "changelog.d/late.md", "category: fixed\nLate.\n")
    code, out = run(repo, "assemble", "12.74.0", "--refresh")
    assert code == 2 and "only refreshes the newest section" in out and "re-cut the release PR from current main" in out
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == real
    assert (repo / "changelog.d/late.md").exists()
    assert run(repo, "assemble", "12.74.1", "--refresh")[0] == 0
    assert (repo / "CHANGELOG.md").read_text(encoding="utf-8") == (
        "# Changelog\n\n## [Unreleased]\n\n## [12.74.1] — 2026-12-08\n\n### Fixed\n\n- newer\n\n- Late.\n\n"
        "[12.74.1]: https://example.com/compare/a...b\n\n## [12.74.0] — 2026-12-06\n\n### Fixed\n\n- older\n")


def test_release_branch_needs_a_full_version(repo):
    write(repo, "src/a.py", "h")
    commit(repo, "code")
    for ref in ("release/1.2.3x", "release/1.2.3-fix", "version/2fa"):
        assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": ref})[0] == 1
    assert run(repo, "check-pr", env={"BASE": "HEAD^1", "PR_HEAD_REF": "release/1.2.3-rc.2"})[0] == 0
