#!/usr/bin/env python3
"""J6 v3 ``domain-run`` (DES-j6-build §1-§2): the one host step that turns a scope into the domain model on the estate
nodes. Scope, batches, extract (Claude Code), the two-pass check with its fetch rounds, the COBOL gate and R, the
repair and re-check (Codex), business prose, the follow-up list, then one write to the store. Every model call goes
through ``wicked-core model-call`` (``model_calls.py``).

Before any call the run takes what the store already holds (``store.py``): a target whose batch is unchanged is
carried with zero calls, one whose code moved but whose cited text is unchanged is re-validated, anything else is
extracted again; the prose is reused when its input is unchanged. An unchanged re-run therefore makes no model call
and writes the same model. A target an earlier pipeline version stated, on unchanged code and with no ruling, is
stated again after the store (garden#1613, ``refresh``): the store takes all of them, in a second write, or none, and a
refused set is not stated again until the version moves.

Usage: run.py --db <estate.db> --repo-root <tree> --scope <scope.json> [--out <dir>]
``--out`` defaults to a new ``.wicked/domain/runs/<UTC time>-<random>`` per run (a re-run in the same directory reuses its
completed calls, so a retry of one run costs nothing; a new run never collides with an earlier run's evidence). A
new out dir after a failed attempt of the same scope still reuses that attempt's writer answers, byte-identical prompt
for byte-identical prompt: the failed attempt leaves them in ``<out>/../.carry/<scope hash>``, and a run that stores its
model deletes ``<out>/../.carry``.
``scope.json`` is ``{"intent": "...", "phrases": [...]?, "scope_hash": "..."?, "description": "..."?}``, checked by
``read_scope`` (anything else is refused, exit 3); the shipped step passes the file core wrote
(``WICKED_DOMAIN_SCOPE``). With a ``scope_hash`` (Start carries the preview's), a scope that no longer hashes the
same is refused (exit 3).
Progress goes to stdout one line at a time; the run's summary is ``<out>/summary.json``.
Exit: 0 done, 2 the store write failed, 3 refused before any call, 4 a writer call did not answer (nothing stored).
"""
import argparse
import json
import os
import re
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # scripts/ on path
from domain import batches, check, extract, followups, lookup, prose, scope, store  # noqa: E402
from domain import graph as lib  # noqa: E402
from domain import model_calls as calls  # noqa: E402
from domain.render import render  # noqa: E402

STALE_SCOPE = "the code changed since the preview; review the scope again"
EMPTY_SCOPE = "nothing in the code matches the scope: name a program, file or function"
RESET = ("check", "r", "status1", "repair", "sentence")


class Refused(Exception):
    pass


SCOPE_KEYS = {"intent", "phrases", "scope_hash", "description"}
SCOPE_MAX_BYTES = 64 * 1024


def read_scope(path):
    """The scope Start carries (core C1 writes it to the step's private channel directory and passes its path as
    ``WICKED_DOMAIN_SCOPE``), checked before anything runs: a JSON object of the known keys only, ``intent`` a non-empty
    string, ``phrases`` a list of non-empty strings, ``scope_hash`` and ``description`` strings. Anything else is
    refused by name (exit 3), never guessed at."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(SCOPE_MAX_BYTES + 1)
    except OSError as e:
        raise Refused(f"the scope could not be read: {e}")
    if len(raw) > SCOPE_MAX_BYTES:
        raise Refused(f"the scope is over {SCOPE_MAX_BYTES} bytes")
    def unique(pairs):
        keys = [k for k, _ in pairs]
        twice = sorted({k for k in keys if keys.count(k) > 1})
        if twice:
            raise ValueError(f"a key appears twice: {', '.join(twice)}")
        return dict(pairs)

    def no_constant(name):
        raise ValueError(f"{name} is not JSON")

    try:
        sc = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=no_constant)
        # a lone surrogate (an escaped "\ud800") decodes, then fails the first time it is written out
        json.dumps(sc, ensure_ascii=False).encode("utf-8")
    except (UnicodeDecodeError, UnicodeEncodeError, ValueError, RecursionError) as e:
        raise Refused(f"the scope is not JSON: {type(e).__name__}: {e}")
    if not isinstance(sc, dict):
        raise Refused("the scope is not a JSON object")
    extra = sorted(set(sc) - SCOPE_KEYS)
    if extra:
        raise Refused(f"the scope has unknown keys: {', '.join(extra)}")
    if not isinstance(sc.get("intent"), str) or not sc["intent"].strip():
        raise Refused("the scope has no intent (a non-empty string)")
    # a key that is present is checked whatever its value: `null` is not an absent key
    ph = sc.get("phrases")
    if "phrases" in sc and (not isinstance(ph, list) or not all(isinstance(p, str) and p.strip() for p in ph)):
        raise Refused("the scope's phrases are not a list of non-empty strings")
    for k in ("scope_hash", "description"):
        if k in sc and not isinstance(sc[k], str):
            raise Refused(f"the scope's {k} is not a string")
    return sc


def say(log, text):
    log(text)


def _settled(s):
    """A prior statement that can stand unchanged: Checked, or open on a verdict (flagged or UNVERIFIABLE). One open
    on a failed or incomplete check (``noresult``) is checked again; one that failed the M checks is extracted again."""
    return s.get("status") == "Checked" or s.get("status1") in ("flagged", "unverifiable")


def _move_not_rule(n, moves):
    r, ok = store._move_ref(n.get("lines") or "", moves)
    return dict(n, lines=r) if ok else None


def _held(prior, rec):
    """The rulings that applied to prior target ``rec`` as the last run left it: on its open statements, and on it."""
    th = rec.get("target_hash")
    out = [("statement", s.get("id"), store.live_ruling(prior, "statement", s.get("id"), th, s))
           for s in rec.get("_statements") or [] if s.get("status") == "open"]
    out.append(("target", rec.get("target"), store.live_ruling(prior, "target", rec.get("target"), th)))
    return [(k, i, r) for k, i, r in out if r]


def rulings(prior, rec, d, same_id):
    """What a person ruled on this prior target that still applies (DES-C2 §8), the way core applies it: only on
    unchanged code (``carry``) under the same target id (core finds a ruling by its subject's id), and a statement ruling
    only on the open statement it was made on (``store.live_ruling``). Returns the open statements they confirmed (each
    kept as it stands, never checked or stated again), the rejected ones with their text, key and note (the target is
    extracted again), and whether they confirmed an unaccounted target's lines."""
    if not rec or d != "carry" or not same_id:
        return set(), [], False
    sts = {s.get("id"): s for s in rec.get("_statements") or []}
    confirmed, rejected, target_confirmed = set(), [], False
    for kind, i, r in _held(prior, rec):
        if kind == "target":
            target_confirmed = r["action"] == "confirm" and bool((rec.get("state") or {}).get("unaccounted"))
        elif r["action"] == "confirm":
            confirmed.add(i)
        else:
            text = ((prior.get(store.RULE) or {}).get(i) or {}).get("statement")
            rejected.append(dict(statement=text, note=r.get("note") or "", key=store.statement_key(sts[i])))
    return confirmed, rejected, target_confirmed


def plan_reuse(repo, S, C, prior):
    """Per target of ``S``: carry / revalidate / extract (``store.decide``), what each brings, and what the person's
    rulings did (``ruled``: the confirmed statement ids, the confirmed targets, the rejected statements, and how many
    rulings no longer apply)."""
    by_prior = store.prior_targets(prior)
    call_of = {tid: c for c in C["calls"] for tid in c["targets"]}
    carried, pending, not_rules, states, decision, used = [], [], [], {}, {}, set()
    ruled = dict(confirmed={}, targets={}, rejected=[], live=0, earlier={}, refreshable=[], refused=set())
    ids = {t["id"] for t in S["targets"]}
    for t in S["targets"]:
        rec = store.match_prior(by_prior, t, store.window_sha(repo, t["file"], *t["lines"]), used, ids)
        d, moves = store.decide(repo, rec) if rec else ("extract", {})
        sts = rec["_statements"] if rec else []
        nrs = list(rec.get("not_rules") or []) if rec else []
        confirmed, rejected, target_confirmed = rulings(prior, rec, d, bool(rec) and rec["target"] == t["id"])
        ruled["confirmed"].update({i: rec["target_hash"] for i in confirmed})
        ruled["live"] += len(_held(prior, rec)) if rec and d == "carry" and rec["target"] == t["id"] else 0
        if target_confirmed:
            ruled["targets"][t["id"]] = rec["target_hash"]
        if any((s.get("m_fail") or s.get("status1") is None and s.get("status") == "open") and s.get("id") not in confirmed
               for s in sts):
            d = "extract"  # a statement that failed the M checks is never sent to the checker as it stood
        if rec and (rec.get("state") or {}).get("unaccounted") and not sts and not nrs and not target_confirmed:
            # the writer gave the target no answer at all: asked again. One it answered with a refused not-rule stands
            # on unchanged code (0 calls), with its follow-up for the user to settle; so does one a person confirmed.
            d = "extract"
        if rejected:
            d = "extract"  # a person said a statement is wrong: the writer states the lines again, with their note
            t["rejected"] = rejected
            ruled["rejected"] += [dict(r, target=t["id"]) for r in rejected]
        if d == "carry" and not all(_settled(s) or s.get("id") in confirmed for s in sts):
            d, moves = "revalidate", None  # same code: no move; the unsettled ones are checked again
        if d == "revalidate":
            moved = sts if moves is None else [store.relocate(s, moves) for s in sts]
            nmoved = nrs if moves is None else [_move_not_rule(n, moves) for n in nrs]
            if any(m is None for m in moved + nmoved):
                d = "extract"
            else:
                for s in moved:
                    if moves is None and (_settled(s) or s.get("id") in confirmed):
                        continue
                    for k in RESET:
                        s.pop(k, None)
                    s.update(status="pending", m_fail=[], revalidated=True)
                    # the program's copybooks may have changed outside the cited lines (a COPY line): its fields are
                    # resolved again, so its "Uses:" row names what the code reads now (garden#1604)
                    lookup.use_repo(repo)
                    extract.cite_copybooks(s)
                sts, nrs = moved, nmoved
        decision[t["id"]] = d
        if d != "extract" and rec.get("pipeline") != store.STATING:
            # stated by an earlier version of the stating pipeline (or before versions were kept): carried as it is,
            # its record keeps that version, and the run says so (garden#1601: a fresh store states it again)
            ruled["earlier"][t["id"]] = rec.get("pipeline")
            if rec.get("refresh_refused") == store.STATING:
                ruled["refused"].add(t["id"])  # garden#1613: refused at this version, so not stated again until it moves
            elif d == "carry" and not _held(prior, rec):
                ruled["refreshable"].append(t["id"])  # unchanged code and no ruling: stated again after the store
        if d == "extract":
            # what a person confirmed stands, as it is and under its id, beside what the writer states again; the
            # writer is told so (extract.person_section), and those lines count as stated (extract.check_target)
            keep = [dict(s, target=t["id"], call=call_of[t["id"]]["id"]) for s in sts if s.get("id") in confirmed]
            if keep:
                t["confirmed"] = [dict(id=s["id"], anchor=s.get("anchor"), statement=(
                    (prior.get(store.RULE) or {}).get(s["id"]) or {}).get("statement")) for s in keep]
                carried.extend(keep)
                used.add(rec["target"])
            continue
        used.add(rec["target"])
        if rec["target"] != t["id"]:
            # the same code under a new target id: its statements take ids of this target, so no id is shared with
            # one a target of this run extracts (no ruling applies here: core finds a ruling by the old id)
            sts = [dict(s, id=f"{t['id']}#{k}", was=s.get("id")) for k, s in enumerate(sts)]
            nrs = [dict(n, id=f"{t['id']}#nr{k}") for k, n in enumerate(nrs)]
        for s in sts:
            s.update(target=t["id"], call=call_of[t["id"]]["id"])
        carried.extend(s for s in sts if s.get("status") != "pending")
        pending.extend(s for s in sts if s.get("status") == "pending")
        not_rules.extend(dict(n, target=t["id"]) for n in nrs)
        states[t["id"]] = dict(rec.get("state") or {}, call=call_of[t["id"]]["id"])
    # the rulings that held on the last run over this scope's code (any prior target overlapping one of this scope's,
    # whatever its id or text now) and do not apply now: its code changed, or its target took a new id
    def overlaps(r):
        return any(r.get("file") == t["file"] and r["lines"][0] <= t["lines"][1] and t["lines"][0] <= r["lines"][1]
                   for t in S["targets"] if isinstance(r.get("lines"), list) and len(r["lines"]) == 2)
    ruled["stale"] = sum(len(_held(prior, r)) for r in by_prior["id"].values() if overlaps(r)) - ruled["live"]
    return decision, carried, pending, not_rules, states, ruled


def extract_some(repo, S, C, tids):
    """``extract.extract_all`` on the targets in ``tids`` only; calls with none of them are not made."""
    cs = [dict(c, targets=[x for x in c["targets"] if x in tids]) for c in C["calls"]]
    cs = [c for c in cs if c["targets"]]
    if not cs:
        return dict(statements=[], not_rules=[], targets={}, m_repair_calls=0)
    return extract.extract_all(repo, S, dict(C, calls=cs))


def prose_for(statements, desc, desc_key, prior):
    """The run's rule groups (DES §5): a stored group is reused, with 0 calls, while every statement it rests on reads
    the same and the run's description is the same (``desc_key``: the scope's own, never the checkout's folder name);
    the statements no reused group rests on are written again (``prose.prose_all``). Returns (groups, meta, reused
    whole, counts, uncited): ``meta`` is what the store keeps to decide the next run's reuse."""
    rows = prose.rows_of(statements)
    text_of = {r["id"]: store.sha(r["text"].encode()) for r in rows}
    # the prose pipeline's version: a group written now carries it, a reused group keeps its own (garden#1601)
    meta = dict(text_of=text_of, desc=desc_key, pipeline=store.PROSE, pipeline_of={})
    if not rows:
        return [], meta, False, {}, []
    reused, covered, left_out = [], set(), set()
    mine = [v for v in prior[store.GROUP].values() if isinstance(v, dict) and v.get("desc") == desc_key]
    ok = [bool(v.get("inputs")) and all(text_of.get(i) == h for i, h in v["inputs"].items()) for v in mine]
    # a group that shares a statement with a group written again is written again too (garden#1599: a business
    # group and the housekeeping group its details moved to rest on the same statement), so the writer sees every
    # statement of the rule it rewrites
    again = True
    while again:
        dirty = {i for v, k in zip(mine, ok) if not k for i in (v.get("inputs") or {}) if i in text_of}
        again = False
        for n, v in enumerate(mine):
            if ok[n] and dirty & set(v["inputs"]):
                ok[n], again = False, True
    for v, k in zip(mine, ok):
        if k:
            reused.append(v["group"])
            covered |= set(v["inputs"])
            meta["pipeline_of"][v["group"].get("g")] = v.get("pipeline")
        unc = v.get("uncited")
        left_out |= {i for i, h in (unc if isinstance(unc, dict) else {}).items() if text_of.get(i) == h}
    todo = {i for i in text_of if i not in covered and i not in left_out}
    reused.sort(key=lambda g: g.get("g") or 0)
    if not todo:
        return reused, meta, True, {}, sorted(left_out)
    # new groups are numbered after every reused group and after every group number a reused sentence id still
    # carries: a detail moved to a housekeeping group keeps its business group's id (garden#1599)
    nums = [g.get("g") or 0 for g in reused] + [
        int(m.group(1)) for g in reused for x in [g.get("rule")] + (g.get("details") or []) + (g.get("withheld") or [])
        if isinstance(x, dict) for m in [re.match(r"g(\d+)\.", str(x.get("id") or ""))] if m]
    res = prose.prose_all([s for s in statements if s.get("id") in todo], desc, start=max([0] + nums))
    sid = {r["sid"]: r["id"] for r in res["rows"]}
    for g in res["groups"]:
        for x in ([g["rule"]] if g.get("rule") else []) + g.get("details", []) + g.get("withheld", []):
            x["cites"] = [sid[c] for c in x.get("cites") or [] if c in sid]
    uncited = sorted(left_out | {sid[c] for c in res.get("uncited") or [] if c in sid})
    return sorted(reused + res["groups"], key=lambda g: g.get("g") or 0), meta, False, res.get("counts") or {}, uncited


def carried_calls(calls_dir):
    """The calls this attempt took from an earlier, failed attempt of the same scope (garden#1614)."""
    p = os.path.join(calls_dir, "ledger.jsonl")
    if not os.path.exists(p):
        return 0
    with open(p) as fh:
        return sum(1 for ln in fh if ln.strip() and json.loads(ln).get("note") == CARRIED)


def made_calls(calls_dir):
    """The calls this run sent to a seat (answered or not); a reused completed call is not one."""
    p = os.path.join(calls_dir, "ledger.jsonl")
    if not os.path.exists(p):
        return 0
    with open(p) as fh:
        return sum(1 for ln in fh if ln.strip() and not str(json.loads(ln).get("note") or "").startswith("cache hit"))


CARRIED = calls.CARRIED


def run(root, db, scope_in, out_dir, log=print, write=store.write):
    t0 = time.time()
    repo = lib.Repo(root, db)
    calls_dir = os.path.join(out_dir, "calls")
    calls.configure(calls_dir)
    calls.check_distinct()
    S = scope.build_scope(repo, scope_in["intent"], scope_in.get("phrases"))
    if scope_in.get("scope_hash") and scope_in["scope_hash"] != S["scope_hash"]:
        raise Refused(STALE_SCOPE)
    if not S["targets"]:
        raise Refused(EMPTY_SCOPE + "".join(f"; {q}" for q in S.get("questions") or []))
    # garden#1614: a retry of a failed attempt (a new out dir) reuses the writer answers that attempt already had
    calls.carry_from(os.path.join(os.path.dirname(os.path.abspath(out_dir)), ".carry", S["scope_hash"]))
    try:
        return _run(repo, S, scope_in, root, db, out_dir, calls_dir, t0, log, write)
    except BaseException:
        calls.publish_carry()
        raise


def _run(repo, S, scope_in, root, db, out_dir, calls_dir, t0, log, write):
    say(log, f"scope · {len(S['target_files'])} files · {len(S['targets'])} targets")
    C = batches.plan_batches(repo, S, os.path.join(out_dir, "batches"))
    prior = store.load_symbols(db, store.load(db))
    decision, carried, pending, nrs, states, ruled = plan_reuse(repo, S, C, prior)
    n = {d: sum(1 for v in decision.values() if v == d) for d in ("carry", "revalidate", "extract")}
    say(log, f"reuse · {n['carry']} carried · {n['revalidate']} re-validated · {n['extract']} to extract")
    if ruled["earlier"]:
        say(log, f"reuse · {len(ruled['earlier'])} targets were stated by an earlier pipeline version"
            + (f" · {len(ruled['refreshable'])} are stated again after the store" if ruled["refreshable"] else "")
            + (f" · {len(ruled['refused'])} were refused at this version and stay as stored" if ruled["refused"] else ""))
    if ruled["confirmed"] or ruled["targets"] or ruled["rejected"] or ruled["stale"]:
        say(log, f"rulings · {len(ruled['confirmed'])} statements and {len(ruled['targets'])} targets confirmed · "
                 f"{len(ruled['rejected'])} rejected, sent back to the writer · {ruled['stale']} no longer apply "
                 f"(the code or the statement changed)")
    A = extract_some(repo, S, C, {t for t, d in decision.items() if d == "extract"})
    calls.accept_answers()  # garden#1614: a stage's writer answers are carried only once the stage finished
    # a rejected statement the writer stated again, word for word: said, so a re-run is not paid for blind
    again = [r for r in ruled["rejected"] if any(s.get("target") == r["target"] and store.statement_key(s) == r["key"]
                                                  for s in A["statements"])]
    for r in again:
        say(log, f"the writer stated a rejected statement again ({r['target']}): {r['note']}")
    for c in C["calls"]:
        if any(decision[t] == "extract" for t in c["targets"]):
            say(log, f"{c['id']} · read ✓")
    A["statements"] = carried + pending + A["statements"]
    A["not_rules"] = nrs + A["not_rules"]
    A["targets"] = dict(states, **A["targets"])
    if any(s["status"] == "pending" for s in A["statements"]):
        R = check.check_all(repo, S, C, A, os.path.join(out_dir, "check"))
        calls.accept_answers()
    else:
        R = dict(statements=A["statements"], not_rules=A["not_rules"], targets=A["targets"])
    m = _assemble(repo, S, C, R, ruled, ruled["earlier"], prior, scope_in, root, out_dir, calls_dir, log)
    if m["lost"]:
        ruled["stale"] += m["lost"]
    report = write(db, m["rows"])
    calls.drop_carry()
    # garden#1613 (DES-1613): the targets an earlier pipeline version stated are stated again after the store, and the
    # store takes them only when none is worse
    fresh, adopted = refresh(repo, S, C, R, ruled, prior, m, scope_in, root, db, out_dir, log, write)
    if adopted:
        m, R, report = adopted
    live, groups, fu, unplaced = m["live"], m["groups"], m["fu"], m["unplaced"]
    confirmed, confirmed_t = m["confirmed"], m["confirmed_t"]
    withheld = sum(len(g.get("withheld") or []) for g in groups)
    is_open = lambda s: s["status"] == "open" and s.get("id") not in confirmed  # noqa: E731
    is_accounted = lambda t: not (R["targets"].get(t) or {}).get("unaccounted") or t in confirmed_t  # noqa: E731
    # a person's confirm settles what it names: the counts say so
    accounted = sum(1 for t in S["targets"] if is_accounted(t["id"]))
    summary = dict(targets=len(S["targets"]), accounted=accounted, checked=sum(s["status"] == "Checked" for s in live),
                   open=sum(is_open(s) for s in live), confirmed=len(confirmed), rulings_stale=ruled["stale"],
                   rejected_again=[r["target"] for r in again], groups=len(groups), withheld=withheld,
                   followups=len(fu), reuse=n, prose_reused=m["prose_reused"], prose_counts=m["pcounts"],
                   uncited=m["uncited"], earlier_pipeline=dict(targets=len(ruled["earlier"]) - fresh["adopted"], groups=sum(
                       1 for p in m["pmeta"].get("pipeline_of", {}).values() if p != store.PROSE)),
                   refresh={k: fresh[k] for k in ("eligible", "adopted", "refused", "reasons")},
                   model_calls=made_calls(calls_dir) + fresh["model_calls"], unplaced=unplaced, store=report,
                   scope_hash=S["scope_hash"], wall_s=round(time.time() - t0, 1))
    lib.jdump(summary, os.path.join(out_dir, "summary.json"))
    say(log, f"stored · {summary['checked']} checked statements · {len(fu)} follow-ups · {accounted} of "
             f"{len(S['targets'])} targets accounted · {summary['model_calls']} model calls"
        + (f" · {len(unplaced)} not stored (no estate node for their file)" if unplaced else ""))
    return summary, R, groups, fu


REFRESH_CODES = ("m_fail", "noresult", "refused_not_rule", "unaccounted", "fewer_answers", "fewer_checked",
                 "call_failed", "phase_failed", "write_failed")


SPAN_CAP = 10000  # the most lines one range counts for (a model range such as [1, 10**12] is cut, never expanded)


def _span(sts, nrs):
    """The (file, line) pairs an answer covers: each statement's anchor and each accepted not-rule (a refused one
    covers nothing), the way extract.check_target counts a target's accounted lines."""
    out = set()

    def add(f, a, b):
        out.update((f, i) for i in range(a, min(b, a + SPAN_CAP - 1) + 1))
    for s in sts:
        an = s.get("anchor") or {}
        ln = an.get("lines")
        if isinstance(ln, list) and len(ln) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in ln):
            add(an.get("file"), min(ln), max(ln))
    for x in nrs:
        p = lookup.pref(x.get("lines")) if x.get("status") == "accepted" else None
        if p:
            add(*p)
    return out


def worse(tid, old, new):
    """Why target ``tid`` as the refresh stated it (``new``, a checked result) is worse than as stored (``old``): one
    of :data:`REFRESH_CODES`, or ``None``. DES-1601's rule, line by line: nothing left failing the M checks or
    unchecked; no line the stored answer covered left uncovered (a refused not-rule covers none, ``refused_not_rule``
    when one stands there); no newly unaccounted target; no fewer answers; and no line a Checked statement covered
    left without one, nor fewer Checked statements."""
    def of(R):
        return ([s for s in R["statements"] if s.get("target") == tid and s.get("status") in ("Checked", "open")],
                [x for x in R["not_rules"] if x.get("target") == tid], (R.get("targets") or {}).get(tid) or {})
    (o, onr, ost), (n, nnr, nst) = of(old), of(new)
    if any(s.get("m_fail") for s in n):
        return "m_fail"
    if not all(_settled(s) for s in n):
        return "noresult"
    lost = bool(_span(o, onr) - _span(n, nnr))
    fewer = len(n) + sum(x.get("status") == "accepted" for x in nnr) < len(o) + sum(
        x.get("status") == "accepted" for x in onr)
    if (lost or fewer) and any(x.get("status") == "refused" for x in nnr):
        return "refused_not_rule"
    if lost or nst.get("unaccounted") and not ost.get("unaccounted"):
        return "unaccounted"
    if fewer:
        return "fewer_answers"
    checked = lambda sts: [s for s in sts if s["status"] == "Checked"]  # noqa: E731
    if _span(checked(o), []) - _span(checked(n), []) or len(checked(n)) < len(checked(o)):
        return "fewer_checked"
    return None


def stored_after(prior, rows):
    """The store as a run's write left it, built from the rows it wrote (DES-1613: never read back): the prior records
    with the rows applied. ``store.rows_for`` retires the prior records on the files this run covered that it does not
    write, so those hold the rows it wrote; another scope's records stay as they were. A row this run wrote loses its
    prior node file, so the refresh's write may retire it (``store.rows_for``)."""
    after = dict(prior, **{t: dict(prior.get(t) or {}) for t in store.TYPES}, _symbols=dict(prior.get("_symbols") or {}),
                 _files=dict(prior.get("_files") or {}))
    for r in rows:
        if r.get("type") not in store.TYPES:
            continue
        v = json.loads(r["value"])
        name = r["key"].split(":", 1)[1]
        after["_symbols"][r["key"]] = r["symbol"]
        after["_files"].pop(r["key"], None)
        if isinstance(v, dict) and v.get("status") == store.RETIRED:
            after[r["type"]].pop(name, None)
        else:
            after[r["type"]][name] = v
    return after


def unanswered(calls_dir):
    """The calls of ``calls_dir`` whose latest send did not answer (its calls ledger; an unreadable ledger is one). A
    stage may go on past such a call (a checker chunk, a repair, a prose check), so the refresh asks the ledger."""
    try:
        with open(os.path.join(calls_dir, "ledger.jsonl")) as fh:
            last = {(r.get("step"), r.get("id")): r.get("ok") for r in (json.loads(ln) for ln in fh if ln.strip())}
    except FileNotFoundError:
        return 0
    except (OSError, ValueError):
        return 1
    return sum(1 for ok in last.values() if not ok)


def refresh(repo, S, C, R, ruled, prior, first, scope_in, root, db, out_dir, log, write):
    """garden#1613 (DES-1613): after the run stored its model (``first``, from ``R``), the targets an earlier pipeline
    version stated, on unchanged code and with no ruling (``ruled["refreshable"]``), are stated and checked again in
    ``<out>/refresh`` (their own call cache; no carry). The store takes them all, with the prose rewritten where its
    statements moved, in a second write, or none: then their records are stamped ``refresh_refused`` with this version
    and the next runs make no refresh call until it moves. A call that did not answer (:func:`unanswered`), or a step or
    write that fails, leaves the first write as it is, unstamped (the next run tries again). Returns (what it did, (model, R, store report) when adopted, else None)."""
    elig = list(ruled["refreshable"])
    out = dict(eligible=len(elig), adopted=0, refused=0, reasons=[], model_calls=0)
    if not elig:
        return out, None
    mine = set(elig)
    say(log, f"refresh · {len(elig)} targets stated by an earlier pipeline version are stated again with this one; the "
             f"store takes them only if none is worse")
    rdir = os.path.join(out_dir, "refresh")
    rcalls = os.path.join(rdir, "calls")

    def count():
        try:
            out["model_calls"] = made_calls(rcalls)
        except (OSError, ValueError):
            pass  # the count is a report; the store already holds the run's model

    def failed(code):
        out["reasons"] = [dict(target=None, code=code)]
        count()
        say(log, f"refresh · not adopted ({code}): the store keeps this run's model, and the next run tries again")
        return out, None
    m = R2 = None
    try:
        calls.configure(rcalls)
        A = extract_some(repo, S, C, mine)
        if any(s["status"] == "pending" for s in A["statements"]):
            A = check.check_all(repo, S, C, A, os.path.join(rdir, "check"))
        reasons = [dict(target=t, code=c) for t in elig for c in [worse(t, R, A)] if c]
        if not reasons:
            keep = lambda x: x.get("target") not in mine  # noqa: E731
            R2 = dict(statements=[s for s in R["statements"] if keep(s)] + A["statements"],
                      not_rules=[x for x in R["not_rules"] if keep(x)] + A["not_rules"],
                      targets=dict({t: v for t, v in R["targets"].items() if t not in mine},
                                   **{t: v for t, v in (A.get("targets") or {}).items() if t in mine}))
            m = _assemble(repo, S, C, R2, ruled, {t: v for t, v in ruled["earlier"].items() if t not in mine},
                          stored_after(prior, first["rows"]), scope_in, root, out_dir, os.path.join(rdir, "calls"),
                          lambda _: None)
            # prose reused whole means reused from the store before this run: a group the first write made is not
            m.update(prose_reused=first["prose_reused"] and m["prose_reused"],
                     pcounts=first["pcounts"] if m["prose_reused"] else m["pcounts"])
    except calls.CallFailed:
        return failed("call_failed")
    except Exception:  # noqa: BLE001 - the first write stands whatever stopped the phase; the code says what
        return failed("phase_failed")
    if unanswered(rcalls):
        return failed("call_failed")
    count()
    if reasons:
        codes = sorted({r["code"] for r in reasons})
        stamp = [dict(r, value=json.dumps(dict(json.loads(r["value"]), refresh_refused=store.STATING), sort_keys=True))
                 for r in first["rows"] if r.get("type") == store.TARGET and r["key"].split(":", 1)[1] in mine]
        try:
            write(db, stamp)
            then = "not stated again until the pipeline version moves"
        except Exception:  # noqa: BLE001 - an unstamped record only means the next run tries again
            then = "the refusal was not stored, so the next run tries again"
        out.update(refused=len(elig), reasons=reasons)
        say(log, f"refresh · not adopted: {len(reasons)} of {len(elig)} targets would be worse ({', '.join(codes)}); "
                 f"kept as stored, and {then}")
        return out, None
    try:
        report = write(db, m["rows"])
    except Exception:  # noqa: BLE001 - the first write stands
        return failed("write_failed")
    out["adopted"] = len(elig)
    say(log, f"refresh · adopted: {len(elig)} targets are stated with this pipeline version")
    return out, (m, R2, report)


def _assemble(repo, S, C, R, ruled, earlier, prior, scope_in, root, out_dir, calls_dir, log):
    """The model a run stores from its checked result ``R``: the target records (``earlier``: the targets that keep the
    version an earlier pipeline stated them with), the prose, the follow-ups and the rows of one write over ``prior``
    (the store the write replaces). ``lost``: the confirms that no longer apply."""
    live = [s for s in R["statements"] if s.get("status") in ("Checked", "open")]
    spans = store._unit_spans(repo)
    call_of = {tid: c for c in C["calls"] for tid in c["targets"]}
    records = []
    for t in S["targets"]:
        sts = [s for s in live if s.get("target") == t["id"]]
        tn = [x for x in R["not_rules"] if x.get("target") == t["id"]]
        rec = store.target_record(repo, t, call_of[t["id"]], sts, tn, R["targets"].get(t["id"]) or {}, spans, S["targets"])
        rec["anchor_symbol"] = t.get("anchor_symbol")
        if t["id"] in earlier:
            rec["pipeline"] = earlier[t["id"]]
        if t["id"] in ruled["refused"]:
            rec["refresh_refused"] = store.STATING
        records.append(rec)
    # a confirm applies (in core) while its target's hash is the one it was made on; a target that went back to the
    # writer for a sibling can come back with other pieces, and then the confirm it kept no longer applies: said
    th_of = {r["target"]: r["target_hash"] for r in records}
    tgt_of = {s.get("id"): s.get("target") for s in live}
    confirmed = {i for i, h in ruled["confirmed"].items() if th_of.get(tgt_of.get(i)) == h}
    confirmed_t = {i for i, h in ruled["targets"].items() if th_of.get(i) == h}
    lost = len(ruled["confirmed"]) - len(confirmed) + len(ruled["targets"]) - len(confirmed_t)
    if lost:
        say(log, f"rulings · {lost} confirmed no longer apply: the writer's new statements changed what their target cites")
    is_open = lambda s: s["status"] == "open" and s.get("id") not in confirmed  # noqa: E731
    is_accounted = lambda t: not (R["targets"].get(t) or {}).get("unaccounted") or t in confirmed_t  # noqa: E731
    for c in C["calls"]:
        mine = [s for s in live if s.get("target") in c["targets"]]
        ok = sum(1 for t in c["targets"] if is_accounted(t))
        say(log, f"{c['id']} · checked {sum(s['status'] == 'Checked' for s in mine)}/{len(mine)} · "
                 f"{sum(is_open(s) for s in mine)} open · {ok}/{len(c['targets'])} targets accounted")
    desc = scope_in.get("description") or os.path.basename(os.path.abspath(root))
    # the text shows a copybook line only while the code still resolves the field there (extract.shown, garden#1604)
    lookup.use_repo(repo)
    groups, pmeta, prose_reused, pcounts, uncited = prose_for([extract.shown(s) for s in live], desc,
                                                              scope_in.get("description") or "", prior)
    calls.accept_answers()
    withheld = sum(len(g.get("withheld") or []) for g in groups)
    n_carried = carried_calls(calls_dir)
    if n_carried:
        say(log, f"reuse · {n_carried} writer answers from the failed attempt")
    say(log, f"prose · {len(groups)} groups · {withheld} withheld" + (f" · {len(uncited)} statements in no group" if uncited else "")
        + (" · reused" if prose_reused else ""))
    fu = followups.followups(repo, S, R)
    rows, unplaced = store.rows_for(repo, dict(statements=live), records, groups, pmeta, fu, prior,
                                    lambda s: render(extract.shown(s), s.get("name")), uncited=uncited, scope_in=scope_in)
    run_id = os.environ.get("WICKED_RUN_ID") or os.path.basename(os.path.normpath(out_dir))
    own = store.run_row(repo, records, scope_in, S["scope_hash"], run_id, int(time.time()))
    if own is None:
        say(log, "the run's own record was not stored: no target of the scope has an estate node")
    return dict(live=live, records=records, confirmed=confirmed, confirmed_t=confirmed_t, lost=lost, groups=groups,
                pmeta=pmeta, prose_reused=prose_reused, pcounts=pcounts, uncited=uncited, fu=fu, unplaced=unplaced,
                rows=rows + ([own] if own else []))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--db", required=True)
    ap.add_argument("--repo-root", required=True)
    ap.add_argument("--scope", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    if a.out is None:
        a.out = os.path.join(".wicked", "domain", "runs",
                             time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + uuid.uuid4().hex[:8])
    log = lambda s: print(s, flush=True)  # noqa: E731
    try:
        scope_in = read_scope(a.scope)
        run(a.repo_root, a.db, scope_in, a.out, log=log)
    except (Refused, lib.TeamGraphUnsupported) as e:
        print(f"domain-run: refused: {e}", file=sys.stderr)
        return 3
    except calls.CallFailed as e:
        print(f"domain-run: {e}", file=sys.stderr)
        return 4
    except RuntimeError as e:
        if "write-batch" in str(e):
            print(f"domain-run: {e}", file=sys.stderr)
            return 2
        raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
