"""#1674: Crew's intent-only preview over real Estate writer graphs.

scope-intent-* fixtures came from Estate 0.39.0 and the unchanged Garden preview;
see fixtures/v3/scope-intent-provenance.md. No graph nodes are mocked.
"""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
from types import ModuleType, SimpleNamespace

import pytest

from domain import graph, scope

FIX = Path(__file__).parent / "fixtures" / "v3"
TYPED = "scope-intent-typed"
SCRIPTED = "scope-intent-scripted"
NAMES = "scope-intent-names"
BEFORE_SHA256 = "95c476e1c154fad7f7bd03b7cc4f1f81c60772ab44930d60a1fd1b86f282bc42"


@pytest.fixture
def repo_of(tmp_path):
    made = []

    def make(name):
        made.append(name)
        db = tmp_path / f"{name}-{len(made)}.db"
        root = tmp_path / f"{name}-{len(made)}"
        shutil.copytree(FIX / name, root)
        # These prepared text fixtures were indexed with LF bytes. Normalize only
        # temporary copies so checkout newline conversion cannot change scope_hash.
        for path in root.rglob("*"):
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
        with closing(sqlite3.connect(db)) as con:
            con.executescript((FIX / f"{name}.sql").read_text(encoding="utf-8"))
        return graph.Repo(str(root), str(db))

    return make


@pytest.fixture
def preview(tmp_path, monkeypatch):
    made = []

    def run(repo, request, implementation=scope):
        # Freeze only this implementation's clock, retaining actual main/serialization.
        monkeypatch.setattr(implementation, "time", SimpleNamespace(time=lambda: 0.0))
        made.append(request)
        request_file = tmp_path / f"request-{len(made)}.json"
        output = tmp_path / f"preview-{len(made)}.json"
        request_file.write_text(json.dumps(request), encoding="utf-8")
        assert implementation.main(["--root", repo.root, "--db", repo.db,
                                    "--scope", str(request_file), "--out", str(output)]) == 0
        return json.loads(output.read_text(encoding="utf-8")), output.read_bytes()

    return run


@pytest.fixture
def before_scope():
    oracle = FIX / "scope-intent-before-1674.py"
    # Universal newline decoding tolerates checkout CRLF; the LF source is immutable.
    source = oracle.read_text(encoding="utf-8").encode("utf-8")
    assert hashlib.sha256(source).hexdigest() == BEFORE_SHA256
    module = ModuleType("scope_before_1674")
    # The prior implementation must resolve the same unchanged scope_config.json.
    module.__file__ = scope.__file__
    saved_path = sys.path[:]
    try:
        exec(compile(source, str(oracle), "exec"), module.__dict__)
    finally:
        sys.path[:] = saved_path
    return module


def assert_indexed(repo, expected):
    actual = {(n["file"], n["name"]) for n in graph.load(repo).nodes.values()}
    assert set(expected) <= actual


def expected_preview_bytes(label):
    # graph.jdump writes through native text mode. Reproduce its newline bytes
    # while retaining every recorded field, value, scope hash, and final byte.
    saved = (FIX / f"scope-intent-{label}.json").read_bytes()
    lf = saved.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return lf.replace(b"\n", os.linesep.encode("ascii"))


def test_omitted_phrases_scope_both_conjoined_typescript_definitions(repo_of, preview):
    repo = repo_of(TYPED)
    assert_indexed(repo, [("tests/telemetry.test.ts", "startTelemetry"),
                          ("vendor/telemetry.ts", "startTelemetry")])
    sc, _ = preview(repo, {"intent": "start telemetry and export enabled"})
    assert set(sc["target_files"]) == {"src/telemetry.ts", "src/export.ts"}
    assert sc["matched_defs"] == {"src/telemetry.ts": ["startTelemetry"], "src/export.ts": ["exportEnabled"]}
    assert sc["n_targets"] > 0 and sc["model_calls"] == 0


@pytest.mark.parametrize("intent,name", [("sum", "sum"), ("clamp", "clamp"), ("the sum function", "sum")])
def test_omitted_phrases_scope_javascript_names_without_test_or_vendor_decoys(repo_of, preview, intent, name):
    repo = repo_of(SCRIPTED)
    assert_indexed(repo, [("tests/math.test.js", "sum"), ("vendor/math.js", "sum")])
    sc, _ = preview(repo, {"intent": intent})
    assert sc["target_files"] == ["src/math.js"]
    assert sc["matched_defs"] == {"src/math.js": [name]}
    assert sc["n_targets"] > 0


@pytest.mark.parametrize("tree,intent,file", [
    (SCRIPTED, "math.js", "src/math.js"),
    (SCRIPTED, "src/math.js", "src/math.js"),
    (SCRIPTED, r"src\math.js", "src/math.js"),
    (SCRIPTED, "the math.js file", "src/math.js"),
    (SCRIPTED, "the src/math.js file", "src/math.js"),
    (SCRIPTED, r"the src\math.js file", "src/math.js"),
    (TYPED, "extract the src/telemetry.ts rules", "src/telemetry.ts"),
])
def test_file_name_and_path_intents_allow_leading_articles_and_trailing_roles(repo_of, preview, tree, intent, file):
    sc, _ = preview(repo_of(tree), {"intent": intent})
    assert sc["target_files"] == [file]
    assert sc["n_targets"] > 0 and not sc["questions"]


@pytest.mark.parametrize("intent", [
    "Please extract the business rules for start telemetry, export enabled",
    "map the function start telemetry; export enabled",
    "start telemetry or export enabled",
])
def test_request_boilerplate_and_clause_separators_preserve_both_named_definitions(repo_of, preview, intent):
    sc, _ = preview(repo_of(TYPED), {"intent": intent})
    assert set(sc["target_files"]) == {"src/telemetry.ts", "src/export.ts"}
    assert sc["matched_defs"] == {"src/telemetry.ts": ["startTelemetry"], "src/export.ts": ["exportEnabled"]}
    assert not sc["questions"]


@pytest.mark.parametrize("intent", ["map the function sum", "extract the sum function rules",
                                    "  Please   extract   the sum function rules  "])
def test_request_boilerplate_and_repeated_trailing_roles_resolve_the_named_function(repo_of, preview, intent):
    sc, _ = preview(repo_of(SCRIPTED), {"intent": intent})
    assert sc["target_files"] == ["src/math.js"]
    assert sc["matched_defs"] == {"src/math.js": ["sum"]}
    assert not sc["questions"]


@pytest.mark.parametrize("intent", ["src/a/missing.ts and src/b/missing.ts", "the missing function, missing"])
def test_unknown_clauses_that_normalize_to_one_name_produce_one_question(repo_of, preview, intent):
    sc, _ = preview(repo_of(TYPED), {"intent": intent})
    assert not sc["target_files"] and sc["n_targets"] == 0
    assert sc["unmatched_phrases"] == ["missing"]
    assert len(sc["questions"]) == 1 and "missing" in sc["questions"][0]


def test_guessed_cobol_token_in_javascript_tree_does_not_hide_a_named_function(repo_of, preview):
    sc, _ = preview(repo_of(SCRIPTED), {"intent": "SHA256 and sum"})
    assert sc["target_files"] == ["src/math.js"]
    assert sc["matched_defs"] == {"src/math.js": ["sum"]}
    assert sc["unmatched_phrases"] == ["SHA256"]
    assert len(sc["questions"]) == 1 and "SHA256" in sc["questions"][0]


@pytest.mark.parametrize("intent,file,name,decoy_file,decoy_name", [
    ("read file", "src/read-file.js", "readFile", "src/read-network.js", "readNetwork"),
    ("extract invoice", "src/extract-invoice.js", "extractInvoice", "src/review-invoice.js", "reviewInvoice"),
    ("map user", "src/map-user.js", "mapUser", "src/delete-user.js", "deleteUser"),
    ("validate rule", "src/validate-rule.js", "validateRule", "src/validate-invoice.js", "validateInvoice"),
    ("file loader", "src/file-loader.js", "fileLoader", "src/lazy-loader.js", "lazyLoader"),
])
def test_raw_code_names_are_not_widened_by_boilerplate_removal(repo_of, preview, intent, file, name, decoy_file, decoy_name):
    repo = repo_of(NAMES)
    assert_indexed(repo, [(file, name), (decoy_file, decoy_name)])
    sc, _ = preview(repo, {"intent": intent})
    assert sc["target_files"] == [file]
    assert sc["matched_defs"] == {file: [name]}
    assert {target["file"] for target in sc["targets"]} == {file}
    assert not sc["questions"]


@pytest.mark.parametrize("intent,file,name", [("upper thing", "src/upper.JS", "upperThing"),
                                             ("upper typed", "src/typed.TS", "upperTyped")])
def test_uppercase_javascript_family_extensions_are_admitted(repo_of, preview, intent, file, name):
    repo = repo_of(NAMES)
    assert_indexed(repo, [(file, name)])
    sc, _ = preview(repo, {"intent": intent})
    assert sc["target_files"] == [file]
    assert sc["matched_defs"] == {file: [name]}
    assert sc["n_targets"] > 0 and not sc["questions"]


@pytest.mark.parametrize("scope_request", [
    {"intent": "approval limit"},
    {"intent": "unrelated words", "phrases": ["approval limit"]},
], ids=["intent-only", "explicit-phrase"])
def test_javascript_family_extensions_are_scoped_and_test_suffixes_excluded(repo_of, preview, scope_request):
    repo = repo_of(SCRIPTED)
    expected = {f"src/{ext}-limits.{ext}" for ext in ("js", "jsx", "mjs", "cjs")}
    assert_indexed(repo, [(f, "approvalLimit") for f in expected]
                   + [("src/limits.test.mjs", "approvalLimit"), ("src/limits.spec.cjs", "approvalLimit")])
    sc, _ = preview(repo, scope_request)
    assert set(sc["target_files"]) == expected
    assert sc["matched_defs"] == {f: ["approvalLimit"] for f in expected}
    assert {target["file"] for target in sc["targets"]} == expected


@pytest.mark.parametrize("label,scope_request", [
    ("ts-explicit", {"intent": "unrelated words", "phrases": ["start telemetry", "export enabled"]}),
    ("ts-unknown-explicit", {"intent": "start telemetry", "phrases": ["nonexistent selection"]}),
])
def test_explicit_phrases_keep_the_entire_existing_preview(repo_of, preview, label, scope_request):
    _, actual = preview(repo_of(TYPED), scope_request)
    assert actual == expected_preview_bytes(label)


@pytest.mark.parametrize("tree,intent", [
    (TYPED, "nonexistent selection"),
    (TYPED, "the of"),
    (SCRIPTED, "add two numbers"),
    (SCRIPTED, "sum nonexistent"),
    ("mini-ts", "launch nonexistent"),
])
def test_unknown_meaningful_words_and_stopwords_ask_without_selecting_the_tree(repo_of, preview, tree, intent):
    repo = repo_of(tree)
    if tree == "mini-ts":
        assert_indexed(repo, [("src/core/launch-posture.ts", "launchPosture")])
    sc, _ = preview(repo, {"intent": intent})
    assert sc["target_files"] == [] and sc["n_targets"] == 0
    assert sc["questions"]


def test_role_word_normalization_does_not_change_explicit_phrase_semantics(repo_of, preview):
    sc, _ = preview(repo_of(SCRIPTED), {"intent": "sum", "phrases": ["the sum function"]})
    assert sc["target_files"] == [] and sc["n_targets"] == 0
    assert sc["unmatched_phrases"] == ["the sum function"]
    assert sc["questions"]


def append_real_graph(destination, source):
    """The verified schemas match; preserve rows and payloads, offset only integer IDs."""
    with closing(sqlite3.connect(destination)) as dest, closing(sqlite3.connect(source)) as src:
        offset = dest.execute("SELECT max(symbol) FROM nodes").fetchone()[0] + 1
        dest.executemany("INSERT INTO nodes VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                         ((row[0] + offset, *row[1:]) for row in src.execute("SELECT * FROM nodes")))
        dest.executemany("INSERT INTO edges VALUES (?,?,?,?,?,?,?)",
                         ((row[0] + offset, row[1] + offset, *row[2:]) for row in src.execute("SELECT * FROM edges")))
        dest.commit()


@pytest.fixture
def mixed_repo_of(repo_of, tmp_path):
    def make(ambiguous=False):
        repo = repo_of("mini-cobol")
        root = tmp_path / "mixed"
        shutil.copytree(repo.root, root)
        for name in (TYPED, SCRIPTED, NAMES):
            extra = repo_of(name)
            shutil.copytree(extra.root, root, dirs_exist_ok=True)
            append_real_graph(repo.db, extra.db)
        if ambiguous:
            # Ambiguity is determined from actual file inventory, not invented nodes.
            duplicate = root / "duplicate" / "PAYCALC1.cbl"
            duplicate.parent.mkdir()
            duplicate.write_bytes((root / "app" / "cbl" / "PAYCALC1.cbl").read_bytes())
        mixed = graph.Repo(str(root), repo.db)
        assert_indexed(mixed, [("src/telemetry.ts", "startTelemetry"), ("src/math.js", "sum"),
                               ("src/sha256-hash.js", "sha256Hash")])
        return mixed

    return make


@pytest.mark.parametrize("mixed", [False, True], ids=["javascript-only", "mixed-with-cobol"])
def test_named_hash_function_resolves_a_falsely_guessed_cobol_token(repo_of, mixed_repo_of, preview, mixed):
    repo = mixed_repo_of() if mixed else repo_of(NAMES)
    assert_indexed(repo, [("src/sha256-hash.js", "sha256Hash")])
    sc, _ = preview(repo, {"intent": "SHA256 hash"})
    assert sc["target_files"] == ["src/sha256-hash.js"]
    assert sc["matched_defs"] == {"src/sha256-hash.js": ["sha256Hash"]}
    assert sc["n_targets"] > 0
    assert sc["unmatched_phrases"] == [] and sc["questions"] == []


def test_resolving_a_hash_clause_preserves_the_separate_missing_program_question(mixed_repo_of, before_scope, preview):
    repo = mixed_repo_of()
    missing, _ = preview(repo, {"intent": "PAYCALC9"}, before_scope)
    sc, _ = preview(repo, {"intent": "PAYCALC9 and SHA256 hash"})
    assert sc["target_files"] == ["src/sha256-hash.js"]
    assert sc["matched_defs"] == {"src/sha256-hash.js": ["sha256Hash"]}
    assert sc["unmatched_phrases"] == missing["unmatched_phrases"] == ["PAYCALC9"]
    assert sc["questions"] == missing["questions"]
    assert len(sc["questions"]) == 1


@pytest.mark.parametrize("mixed", [False, True], ids=["cobol-only", "cobol-ts-js"])
@pytest.mark.parametrize("intent", [
    "PAYCALC1",
    "Extract the payroll calculation rules (PAYCALC1) and PAYCALC9.",
    "PAYCALC9",
], ids=["valid", "valid-and-missing", "missing"])
def test_cobol_preview_matches_pre_fix_bytes_in_pure_and_mixed_trees(repo_of, mixed_repo_of, before_scope, preview,
                                                                  mixed, intent):
    repo = mixed_repo_of() if mixed else repo_of("mini-cobol")
    _, expected = preview(repo, {"intent": intent}, before_scope)
    _, actual = preview(repo, {"intent": intent})
    assert actual == expected


@pytest.mark.parametrize("kind,program", [("valid", "PAYCALC1"), ("missing", "PAYCALC9"), ("ambiguous", "PAYCALC1")])
def test_mixed_named_intent_adds_javascript_and_preserves_cobol_facts(mixed_repo_of, before_scope, preview, kind, program):
    repo = mixed_repo_of(ambiguous=kind == "ambiguous")
    request = {"intent": f"{program} and start telemetry"}
    before, _ = preview(repo, request, before_scope)
    actual, _ = preview(repo, request)
    assert set(actual["target_files"]) == set(before["target_files"]) | {"src/telemetry.ts"}
    assert actual["matched_defs"] == {"src/telemetry.ts": ["startTelemetry"]}
    assert any(t["file"] == "src/telemetry.ts" for t in actual["targets"])
    for key in ("questions", "unmatched_phrases", "ambiguous_phrases", "context_files",
                "reached_from", "reached_files", "config_read"):
        assert actual[key] == before[key]
    for phrase, matched in before["phrases"].items():
        assert actual["phrases"][phrase] == matched
    for target in before["targets"]:
        assert target in actual["targets"]
    if kind == "valid":
        assert before["target_files"] and not before["questions"]
    else:
        assert not before["target_files"] and before["questions"]
        assert program in before["ambiguous_phrases" if kind == "ambiguous" else "unmatched_phrases"]
