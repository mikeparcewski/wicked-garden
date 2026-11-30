"""J6 v3 persistence and reuse (DES-j6-build G4; v1 §3.8), 0 real model calls.

The trees are copies of ``fixtures/v3`` (so a case can edit them), with the store loaded from ``<tree>.sql``
(``wicked-estate index`` 0.35.10) plus that version's ``annotations`` table, whose DDL below is copied from a store the
same binary made. Writes go through :func:`fake_write`, which applies a ``write-batch`` row as 0.35.10 does (one row
per node and key; ``replace`` overwrites it, measured: ``{"rows":1,"annotations":1,"replaced":1}``). When
``wicked-estate`` is on PATH, :func:`test_the_real_writer_round_trips_a_run` writes through the real binary instead.
"""
import json
import os
import re
import shutil
import sqlite3
import subprocess

import pytest

from domain import batches, followups, graph, lookup, model_calls, run, scope, store

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "v3")
PROG = "app/cbl/PAYCALC1.cbl"

# `wicked-estate index` 0.35.10's annotations table, as `sqlite_master.sql` shows it.
ANNOTATIONS_DDL = """CREATE TABLE annotations (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  node_sym          INTEGER NOT NULL,
  key               TEXT NOT NULL,
  value             TEXT NOT NULL,
  confidence        REAL    NOT NULL DEFAULT 1.0,
  provenance        TEXT    NOT NULL DEFAULT '',
  author            TEXT    NOT NULL DEFAULT '',
  ts                INTEGER NOT NULL DEFAULT (strftime('%s', 'now')),
  type              TEXT    NOT NULL DEFAULT 'note',
  source_type       TEXT    NOT NULL DEFAULT 'unspecified',
  extraction_method TEXT    NOT NULL DEFAULT 'manual',
  last_verified     INTEGER NOT NULL DEFAULT 0
)"""


def make_repo(tmp_path, name, tag="a"):
    tree = tmp_path / f"{name}-{tag}"
    if not tree.exists():
        shutil.copytree(os.path.join(FIX, name), tree)
    db = tmp_path / f"{name}.db"
    if not db.exists():
        con = sqlite3.connect(db)
        with open(os.path.join(FIX, f"{name}.sql")) as fh:
            con.executescript(fh.read())
        con.executescript(ANNOTATIONS_DDL)
        con.commit()
        con.close()
    return graph.Repo(str(tree), str(db))


def fake_write(db, rows):
    con = sqlite3.connect(db)
    sym = {json.loads(d)["symbol"]: s for s, d in con.execute("select symbol, data from nodes")}
    replaced = 0
    for r in rows:
        node = sym[r["symbol"]]  # write-batch refuses a symbol that is not a node
        if r.get("replace"):
            replaced += con.execute("delete from annotations where node_sym = ? and key = ?", (node, r["key"])).rowcount
        con.execute("insert into annotations (node_sym, key, value, type, author) values (?, ?, ?, ?, ?)",
                    (node, r["key"], r["value"], r.get("type", "note"), r.get("author", "")))
    con.commit()
    con.close()
    return dict(rows=len(rows), annotations=len(rows), replaced=replaced)


def edit(repo, f, fn):
    p = os.path.join(repo.root, f)
    with open(p, "rb") as fh:
        L = fh.read().split(b"\n")
    with open(p, "wb") as fh:
        fh.write(b"\n".join(fn(L)))


# ---------------- the six invalidation cases (v1 §10 step 10) ----------------
def cobol_statement():
    return dict(id="t#0", anchor=dict(file=PROG, lines=[20, 29]),
                claims=[dict(i=0, type="trigger", text="performed until `WS-EOF = 'Y'`", lines=[f"{PROG}:17"]),
                        dict(i=1, type="condition", text="`PAY-HOURS > 40`", lines=[f"{PROG}:24"]),
                        dict(i=2, type="effect", text="`PAY-AMOUNT` gets the overtime rate", when=[1], lines=[f"{PROG}:25-26"])])


def record_for(repo, S, C, t, st):
    call = next(c for c in C["calls"] if t["id"] in c["targets"])
    return store.target_record(repo, t, call, [st], [], {}, store._unit_spans(repo), S["targets"])


@pytest.mark.parametrize("case, change, decision", [
    ("unchanged", None, "carry"),
    ("1 an edit to a cited line", lambda L: L[:23] + [L[23].replace(b"> 40", b"> 45")] + L[24:], "extract"),
    ("2 an IF added around an effect, inside the target, on no cited line",
     lambda L: L[:24] + [b"           IF WS-EOF = 'N'"] + L[24:26] + [b"           END-IF"] + L[26:], "extract"),
    ("3 a change in column 1 of a target line", lambda L: L[:20] + [b"9" + L[20][1:]] + L[21:], "extract"),
    ("5 the cited caller's trigger inverted, in another paragraph",
     lambda L: L[:16] + [L[16].replace(b"'Y'", b"'N'")] + L[17:], "extract"),
    ("6 a change in the same file outside every cited unit",
     lambda L: L[:13] + [b"       01  WS-COUNT                PIC 9 VALUE 0."] + L[13:], "revalidate"),
])
def test_an_invalidation_case_is_never_reused(tmp_path, case, change, decision):
    repo = make_repo(tmp_path, "mini-cobol")
    S = scope.build_scope(repo, "PAYCALC1")
    C = batches.plan_batches(repo, S, str(tmp_path / "b"))
    t = next(x for x in S["targets"] if x.get("name") == "READ-PARA")
    st = cobol_statement()
    rec = record_for(repo, S, C, t, st)
    if change:
        edit(repo, PROG, change)
    again = graph.Repo(repo.root, repo.db)
    d, moves = store.decide(again, rec)
    assert d == decision, case
    if d == "revalidate":
        moved = store.relocate(st, moves)
        assert moved["anchor"]["lines"] == [21, 30]
        assert [c["lines"] for c in moved["claims"]] == [[f"{PROG}:18"], [f"{PROG}:25"], [f"{PROG}:26-27"]]


def test_whitespace_inside_a_literal_of_a_cited_definition_is_never_reused(tmp_path):
    """Case 4 (the proof's was a trailing space in a JS template literal): exact bytes, no normalization."""
    repo = make_repo(tmp_path, "mini-ts")
    S = scope.build_scope(repo, "x", ["launch posture"])
    C = batches.plan_batches(repo, S, str(tmp_path / "b"))
    f = "src/core/launch-posture.ts"
    t = next(x for x in S["targets"] if x.get("name") == "launchPosture")
    st = dict(id="t#0", anchor=dict(file=f, lines=t["lines"]),
              claims=[dict(i=0, type="condition", text="`spec.power` and `WICKED_POWER` is `'1'`", lines=[f"{f}:4"]),
                      dict(i=1, type="value", text="otherwise `PHASED`", lines=[f"{f}:7"])],
              context=[dict(name="PHASED", at=f"{f}:1")])
    rec = record_for(repo, S, C, t, st)
    assert store.decide(graph.Repo(repo.root, repo.db), rec)[0] == "carry"
    edit(repo, f, lambda L: [L[0].replace(b"'phased'", b"'phased '")] + L[1:])
    assert store.decide(graph.Repo(repo.root, repo.db), rec)[0] == "extract"


# ---------------- a whole run, twice ----------------
# the paragraph of each program that decides pay, and its overtime limit (fixtures/v3 mini-cobol and two-cobol)
PAY_PARAS = {"READ-PARA": "40", "BONUS-PARA": "50"}


class FakeSeats:
    """Answers each step as a writer and a checker would, in their output shapes, and counts the calls."""

    def __init__(self, S):
        self.S, self.n = S, 0

    def claude(self, step, cid, prompt, timeout=1500, role=None, **kw):
        self.n += 1
        if step == "extract":
            out = []
            for t in self.S["targets"]:
                if f'"target": "{t["id"]}"' not in prompt:
                    continue
                if t.get("name") in PAY_PARAS:
                    f, limit = t["file"], PAY_PARAS[t["name"]]
                    out.append(dict(target=t["id"], not_rules=[], statements=[dict(anchor=dict(file=f, lines=t["lines"]), claims=[
                        dict(i=0, type="condition", text=f"`PAY-HOURS > {limit}`", lines=[f"{f}:24"]),
                        dict(i=1, type="effect", text="`PAY-AMOUNT` gets the overtime rate", when=[0], lines=[f"{f}:25-26"]),
                        dict(i=2, type="else", text="`PAY-AMOUNT` is `PAY-RATE * PAY-HOURS`", lines=[f"{f}:27-28"])])]))
                else:
                    a, b = t["lines"]
                    out.append(dict(target=t["id"], statements=[], not_rules=[dict(lines=f"{t['file']}:{a}-{b}", reason="control-only")]))
            return json.dumps(dict(targets=out)), 0
        if step == "prose":
            sids = sorted(set(re.findall(r"^\[(S\d+)\]$", prompt, re.M)), key=lambda s: int(s[1:]))
            return json.dumps(dict(groups=[dict(g=1, title="Overtime pay", area="PAYCALC1", kind="business",
                                                rule=dict(text="Hours over forty are paid at the overtime rate.", cites=sids),
                                                details=[])])), 0
        return "{}", 0

    def codex(self, step, cid, prompt, timeout=1500, role=None):
        self.n += 1
        if step.startswith("check") or step.startswith("recheck"):
            res = []
            for ln in prompt.splitlines():
                if ln.startswith('{"n":'):
                    it = json.loads(ln)
                    res.append(dict(n=it["n"], claims=[dict(i=c["i"], verdict="SUPPORTED") for c in it["claims"]]))
            return json.dumps(dict(results=res)), 0
        if step.startswith("prose"):
            ids = re.findall(r"^\[(g\d+\.\w+)\]", prompt, re.M)
            return json.dumps(dict(verdicts=[dict(id=i, verdict="SUPPORTED") for i in ids])), 0
        return "{}", 0


def stored(db):
    got = store.load(db)
    return {t: dict(sorted(v.items())) for t, v in got.items()}


def test_an_unchanged_rerun_makes_no_model_call_and_writes_the_same_model(tmp_path, monkeypatch):
    repo = make_repo(tmp_path, "mini-cobol")
    S = scope.build_scope(repo, "PAYCALC1")
    seats = FakeSeats(S)
    monkeypatch.setattr(model_calls, "claude", seats.claude)
    monkeypatch.setattr(model_calls, "codex", seats.codex)
    scope_in = dict(intent="PAYCALC1", scope_hash=S["scope_hash"], description="payroll")
    lines = []
    first, R1, groups1, _ = run.run(repo.root, repo.db, scope_in, str(tmp_path / "run1"), log=lines.append, write=fake_write)
    assert seats.n > 0 and first["checked"] >= 1, first
    assert first["reuse"]["carry"] == 0
    model1 = stored(repo.db)
    assert model1[store.RULE] and model1[store.TARGET] and model1[store.GROUP]
    seats.n = 0
    second, R2, groups2, _ = run.run(repo.root, repo.db, scope_in, str(tmp_path / "run2"), log=lines.append, write=fake_write)
    assert seats.n == 0 and second["model_calls"] == 0, second
    assert second["reuse"] == dict(carry=len(S["targets"]), revalidate=0, extract=0)
    assert second["prose_reused"] and groups2 == groups1
    assert stored(repo.db) == model1, "the re-run changed the stored model"
    assert any(x.startswith("reuse · ") for x in lines) and lines[-1].endswith("0 model calls")


def test_a_stale_scope_is_refused_before_any_call(tmp_path, monkeypatch):
    repo = make_repo(tmp_path, "mini-cobol")
    seats = FakeSeats(scope.build_scope(repo, "PAYCALC1"))
    monkeypatch.setattr(model_calls, "claude", seats.claude)
    monkeypatch.setattr(model_calls, "codex", seats.codex)
    with pytest.raises(run.Refused, match="code changed since the preview"):
        run.run(repo.root, repo.db, dict(intent="PAYCALC1", scope_hash="0" * 64), str(tmp_path / "r"), write=fake_write)
    assert seats.n == 0


def retired_keys(rows):
    return {r["key"] for r in rows if json.loads(r["value"]) == dict(status=store.RETIRED)}


def test_a_record_the_next_run_no_longer_has_is_retired(tmp_path):
    """A run retires a record it no longer has when it covered the record's code: a statement on READ-PARA; a concern
    row on the copybook line it cites, whose target's id the code edit moved; a group withheld whole, stored on the JCL
    (the scope's first target) but citing READ-PARA's statement. A run over only the JCL covers none of them and leaves
    them (J6 train 21)."""
    repo = make_repo(tmp_path, "mini-cobol")
    S = scope.build_scope(repo, "PAYCALC1")
    read = next(t for t in S["targets"] if t.get("name") == "READ-PARA")
    C = batches.plan_batches(repo, S, str(tmp_path / "b"))
    spans = store._unit_spans(repo)
    rec = {t.get("name") or t["id"]: store.target_record(repo, t, next(c for c in C["calls"] if t["id"] in c["targets"]),
                                                         [], [], {}, spans, S["targets"]) for t in S["targets"]}
    jcl = next(r for r in rec.values() if r["file"] == "app/jcl/PAYJOB.jcl")
    # the run before: READ-PARA was a line-range target (an id the edit moved), with a statement, a concern row on the
    # copybook line it names (followups.concern_rows' shape) and a group withheld whole (prose's withheld layer)
    old_id = f"{PROG}:L20-L30"
    before = dict(rec["READ-PARA"], target=old_id, anchor_symbol=read["anchor_symbol"], statements=[old_id + "#0"])
    st = dict(id=old_id + "#0", target=old_id, status="Checked", anchor=dict(file=PROG, lines=read["lines"]), claims=[],
              concerns=[dict(checked="SUPPORTED", text="PAY-AMOUNT can overflow", lines=["app/cpy/PAYREC.cpy:5"])])
    lookup.use_repo(repo)
    concern = followups.concern_rows([st])
    assert concern[0]["where"]["file"] == "app/cpy/PAYREC.cpy"
    group = dict(g=1, title="Overtime pay", area="PAYCALC1", kind="business", rule=None, details=[],
                 withheld=[dict(id="g1.r", layer="group", cites=[st["id"]], reason="unchecked shape")])
    first, _ = store.rows_for(repo, dict(statements=[st]), [jcl, before], [group], dict(desc="payroll"), concern, {},
                              lambda s: "a statement")
    # with that run's own record, as run._assemble writes it: it lists the targets the PAYCALC1 scope ran over
    fake_write(repo.db, first + [store.run_row(repo, [jcl, before], dict(intent="PAYCALC1"), "h", "r1", 1)])
    prior = store.load_symbols(repo.db, store.load(repo.db))
    assert prior["_files"][f"{store.GROUP}:{next(iter(prior[store.GROUP]))}"] == "app/jcl/PAYJOB.jcl"
    old = {f"{typ}:{n}" for typ in (store.RULE, store.FOLLOWUP, store.GROUP) for n in prior[typ]}
    old.add(f"{store.TARGET}:{old_id}")
    assert len(old) == 4
    # a run over only the JCL leaves all of them (it writes its JCL target again): they are not that run's code
    assert retired_keys(store.rows_for(repo, dict(statements=[]), [jcl], [], "h", [], prior, str,
                                       scope_in=dict(intent="PAYJOB"))[0]) == set()
    rows, _ = store.rows_for(repo, dict(statements=[]), [jcl, rec["READ-PARA"]], [], "h", [], prior, str)
    assert retired_keys(rows) == old
    fake_write(repo.db, rows)
    after = store.load(repo.db)
    assert not after[store.RULE] and not after[store.FOLLOWUP] and not after[store.GROUP]


def test_a_removed_routines_records_shown_elsewhere_are_retired_by_the_next_run_over_its_file(tmp_path):
    """READ-PARA's concern row sits on the copybook line it cites, and its group withheld whole sits on the JCL. When a
    re-index drops READ-PARA's node (the routine was renamed or removed), its own target and statement rows are orphans
    that no reader reads, but the next run over PAYCALC1.cbl still owns those two and retires them; a run over only
    the JCL does not (J6 train 21, review round 2)."""
    repo = make_repo(tmp_path, "mini-cobol")
    S = scope.build_scope(repo, "PAYCALC1")
    read = next(t for t in S["targets"] if t.get("name") == "READ-PARA")
    C = batches.plan_batches(repo, S, str(tmp_path / "b"))
    spans = store._unit_spans(repo)
    rec = {t.get("name") or t["id"]: store.target_record(repo, t, next(c for c in C["calls"] if t["id"] in c["targets"]),
                                                         [], [], {}, spans, S["targets"]) for t in S["targets"]}
    jcl = next(r for r in rec.values() if r["file"] == "app/jcl/PAYJOB.jcl")
    st = dict(id=read["id"] + "#0", target=read["id"], status="Checked", claims=[],
              anchor=dict(file=PROG, lines=read["lines"], symbol_id=read["anchor_symbol"]), concerns=[dict(checked="SUPPORTED", text="PAY-AMOUNT can overflow", lines=["app/cpy/PAYREC.cpy:5"])])
    lookup.use_repo(repo)
    group = dict(g=1, title="Overtime pay", area="PAYCALC1", kind="business", rule=None, details=[],
                 withheld=[dict(id="g1.r", layer="group", cites=[st["id"]], reason="unchecked shape")])
    first, _ = store.rows_for(repo, dict(statements=[st]), [jcl, dict(rec["READ-PARA"], statements=[st["id"]], anchor_symbol=read["anchor_symbol"])], [group],
                              dict(desc="payroll"), followups.concern_rows([st]), {}, lambda s: "a statement")
    fake_write(repo.db, first + [store.run_row(repo, [jcl, rec["READ-PARA"]], dict(intent="PAYCALC1"), "h", "r1", 1)])
    con = sqlite3.connect(repo.db)
    con.execute("delete from nodes where json_extract(data, '$.symbol') = ?", (read["anchor_symbol"],))
    con.commit()
    con.close()
    prior = store.load_symbols(repo.db, store.load(repo.db))
    assert not prior[store.RULE] and not prior[store.TARGET].get(read["id"])
    shown = {f"{typ}:{n}" for typ in (store.FOLLOWUP, store.GROUP) for n in prior[typ]}
    assert len(shown) == 2
    assert retired_keys(store.rows_for(repo, dict(statements=[]), [jcl], [], "h", [], prior, str,
                                       scope_in=dict(intent="PAYJOB"))[0]) == set()
    assert retired_keys(store.rows_for(repo, dict(statements=[]), [jcl, rec["MAIN-PARA"]], [], "h", [], prior, str)[0]) == shown


def test_a_run_over_another_scope_keeps_the_first_scopes_records(tmp_path, monkeypatch):
    """J6 train 21: a run retires only the records of the code it covered. A run over BONCALC1 leaves the records a run
    over PAYCALC1 wrote live (it used to retire every prior record it did not write, so the repo's model held only the
    last scope), and a re-run over PAYCALC1 still retires what that scope no longer has."""
    repo = make_repo(tmp_path, "two-cobol")
    A, B = scope.build_scope(repo, "PAYCALC1"), scope.build_scope(repo, "BONCALC1")
    assert A["target_files"] and B["target_files"] and not set(A["target_files"]) & set(B["target_files"])
    seats = FakeSeats(dict(targets=A["targets"] + B["targets"]))
    monkeypatch.setattr(model_calls, "claude", seats.claude)
    monkeypatch.setattr(model_calls, "codex", seats.codex)
    scope_a, scope_b = dict(intent="PAYCALC1", description="payroll"), dict(intent="BONCALC1", description="bonus")
    run.run(repo.root, repo.db, scope_a, str(tmp_path / "a1"), log=lambda s: None, write=fake_write)
    model_a = stored(repo.db)
    assert model_a[store.RULE] and model_a[store.TARGET] and model_a[store.GROUP]
    run.run(repo.root, repo.db, scope_b, str(tmp_path / "b1"), log=lambda s: None, write=fake_write)
    both = stored(repo.db)
    for typ in store.TYPES:
        assert {k: both[typ].get(k) for k in model_a[typ]} == model_a[typ], f"run B retired run A's {typ} records"
    assert {r["target"] for r in both[store.TARGET].values()} == {t["id"] for t in A["targets"] + B["targets"]}
    files = {f: sum(r["file"] == f for r in both[store.TARGET].values()) for f in A["target_files"] + B["target_files"]}
    assert all(files.values()), files
    model_b = {t: {k: v for k, v in both[t].items() if k not in model_a[t]} for t in store.TYPES}
    # a record PAYCALC1's code no longer has (here: a statement the writer no longer states) goes on the next run over it
    sym = next(t["anchor_symbol"] for t in A["targets"] if t.get("name") == "READ-PARA")
    fake_write(repo.db, [dict(op="annotate", symbol=sym, key="business_rule:gone#0", value=json.dumps(dict(status="Checked")),
                              type=store.RULE, replace=True)])
    seats.n = 0
    again, _, _, _ = run.run(repo.root, repo.db, scope_a, str(tmp_path / "a2"), log=lambda s: None, write=fake_write)
    assert seats.n == 0 and again["model_calls"] == 0, again
    after = stored(repo.db)
    assert "gone#0" not in after[store.RULE]
    for typ in store.TYPES:
        assert {k: after[typ].get(k) for k in model_a[typ]} == model_a[typ], f"the re-run over PAYCALC1 changed its {typ}"
        assert {k: after[typ].get(k) for k in model_b[typ]} == model_b[typ], f"the re-run over PAYCALC1 retired run B's {typ}"


def test_a_rerun_retires_the_records_of_a_file_its_scope_no_longer_reaches(tmp_path, monkeypatch):
    """R-B on garden#1646: PAYJOB.jcl stops running PAYCALC1, so the PAYCALC1 scope no longer reaches it. The re-run of
    that scope retires the records it left on PAYJOB.jcl: the JCL rule seeded through rows_for (as the review's repro
    did, with no run record) and one on a target its own last run listed. Once BONCALC1's scope writes PAYJOB.jcl, that
    scope owns it, and a later PAYCALC1 re-run leaves it live."""
    repo = make_repo(tmp_path, "two-cobol")
    job = "app/jcl/PAYJOB.jcl"
    seats = FakeSeats(dict(targets=[]))
    monkeypatch.setattr(model_calls, "claude", seats.claude)
    monkeypatch.setattr(model_calls, "codex", seats.codex)
    scope_a, scope_b = dict(intent="PAYCALC1", description="payroll"), dict(intent="BONCALC1", description="bonus")

    def go(scope_in, out):
        seats.S = scope.build_scope(graph.Repo(repo.root, repo.db), scope_in["intent"])
        return run.run(repo.root, repo.db, scope_in, str(tmp_path / out), log=lambda s: None, write=fake_write)[0]

    A = scope.build_scope(repo, "PAYCALC1")
    step = next(t for t in A["targets"] if t["file"] == job and t.get("name") == "STEP1")
    C = batches.plan_batches(repo, A, str(tmp_path / "b"))

    def jcl_rule(sid):
        st = dict(id=sid, target=step["id"], status="Checked",
                  anchor=dict(file=job, lines=step["lines"], symbol_id=step["anchor_symbol"]),
                  claims=[dict(i=0, type="condition", text="a previous return code is greater than four", lines=[f"{job}:2"]),
                          dict(i=1, type="effect", text="skip the payroll step", when=[0], lines=[f"{job}:2"])])
        rec = store.target_record(repo, step, next(c for c in C["calls"] if step["id"] in c["targets"]), [st], [], {},
                                  store._unit_spans(repo), A["targets"])
        return store.rows_for(repo, dict(statements=[st]), [dict(rec, anchor_symbol=step["anchor_symbol"])], [], {}, [], {},
                              lambda s: "Skip the payroll step if a previous return code exceeds four.")[0]

    # the review's repro: a JCL rule written through rows_for alone, then the program the step runs changes
    fake_write(repo.db, [r for r in jcl_rule(step["id"] + "#0") if r["type"] == store.RULE])
    edit(repo, job, lambda L: [x.replace(b"PGM=PAYCALC1", b"PGM=BONCALC1") for x in L])
    assert job not in scope.build_scope(graph.Repo(repo.root, repo.db), "PAYCALC1")["target_files"]
    go(scope_a, "a1")
    assert step["id"] + "#0" not in store.load(repo.db)[store.RULE], "the re-run kept a rule on code its scope left"
    # the same through the product route: the scope's run lists PAYJOB.jcl's targets, a rule sits on one of them
    edit(repo, job, lambda L: [x.replace(b"PGM=BONCALC1", b"PGM=PAYCALC1") for x in L])
    go(scope_a, "a2")
    assert step["id"] in store.load(repo.db)[store.TARGET]
    fake_write(repo.db, [r for r in jcl_rule(step["id"] + "#1") if r["type"] == store.RULE])
    edit(repo, job, lambda L: [x.replace(b"PGM=PAYCALC1", b"PGM=BONCALC1") for x in L])
    go(scope_a, "a3")
    live = store.load(repo.db)
    assert step["id"] + "#1" not in live[store.RULE] and step["id"] not in live[store.TARGET]
    assert {r["file"] for r in live[store.TARGET].values()} == {PROG}
    # BONCALC1's scope now reaches PAYJOB.jcl and writes it: it owns it, so a PAYCALC1 re-run leaves it
    go(scope_b, "b1")
    owned = {k: v for k, v in store.load(repo.db)[store.TARGET].items() if v["file"] == job}
    assert owned
    go(scope_a, "a4")
    assert {k: v for k, v in store.load(repo.db)[store.TARGET].items() if v["file"] == job} == owned


@pytest.mark.skipif(shutil.which("wicked-estate") is None, reason="wicked-estate is not installed")
def test_the_real_writer_round_trips_a_run(tmp_path, monkeypatch):
    """The real route: a store `wicked-estate index` made, a run written by `wicked-estate write-batch`, read back."""
    tree = tmp_path / "mini-cobol"
    shutil.copytree(os.path.join(FIX, "mini-cobol"), tree)
    db = str(tmp_path / "real.db")
    env = dict(os.environ, HOME=str(tmp_path / "home"), WICKED_HOME=str(tmp_path / "wh"))
    subprocess.run(["wicked-estate", "index", str(tree), "--db", db], check=True, capture_output=True, env=env)
    for k in ("HOME", "WICKED_HOME"):
        monkeypatch.setenv(k, env[k])
    repo = graph.Repo(str(tree), db)
    S = scope.build_scope(repo, "PAYCALC1")
    seats = FakeSeats(S)
    monkeypatch.setattr(model_calls, "claude", seats.claude)
    monkeypatch.setattr(model_calls, "codex", seats.codex)
    scope_in = dict(intent="PAYCALC1", description="payroll")
    first, _, _, _ = run.run(str(tree), db, scope_in, str(tmp_path / "run1"), log=lambda s: None)
    assert first["store"]["rows"] > 0 and first["unplaced"] == [], first
    model1 = stored(db)
    seats.n = 0
    second, _, _, _ = run.run(str(tree), db, scope_in, str(tmp_path / "run2"), log=lambda s: None)
    # every row is replaced but the run's own record, which is new per run (domain_run:<run id>)
    assert seats.n == 0 and second["store"]["replaced"] == second["store"]["rows"] - 1
    assert stored(db) == model1
