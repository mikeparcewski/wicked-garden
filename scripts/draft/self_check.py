#!/usr/bin/env python3
"""self_check.py — the ONE command a document author runs before saying "done".

Runs the three floors of the `wicked-garden-draft` skill over a self-contained HTML deliverable
and prints one verdict:

  * contrast  — every text/background pair ≥ 4.5:1 (3:1 large text); print text ≥ 7pt
                (`contrast_check.py`);
  * pages     — the RENDERED page count meets the brief's budget (`page_count.py`); when neither a
                PDF nor a Chrome render is available the count is UNVERIFIED and the verdict says so;
  * claims    — no placeholders, every number/URL cited or visibly labelled illustrative, no
                dangling `data-source` paths, no URL the sources never mention (`claims_scan.py`);
  * leaks     — no process notes in the artifact: inbox/state paths, the run's id, a drafting check's
                verdict ("UNVERIFIED", "self-check: PASS"), bare `[S]` markers, first-person drafting
                narration (never the subject's own vocabulary), in visible text,
                speaker notes, attributes and comments (`leak_scan.py`);
  * notes     — with `--notes`, the run's `notes.json` exists and has its one shape (`notes_check.py`):
                what could not be confirmed is listed there, never in the document.

Exit: 0 = every floor met (and verified); 1 = a floor failed — fix the document and re-run;
3 = no floor failed but a check could not be verified — disclose it in notes.json;
2 = usage / unreadable input, or a file with no HTML markup at all (Markdown, plain text: nothing would
be checked, garden#1588); HTML with no text blocks the floors can read is UNVERIFIED (3). Stdlib only.

CLI:
    self_check.py <file.html> [--pdf <exported.pdf>] [--pages N [--exact]] [--render]
                  [--repo <dir> …] [--min-contrast 4.5] [--min-font-pt 7] [--mode print|screen|both]
                  [--no-pages] [--notes <notes.json>] [--run-id <id>] [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from draft import claims_scan, contrast_check, leak_scan, notes_check, page_count  # noqa: E402


def run(html: str, pdf: str | None = None, pages: int | None = None, exact: bool = False,
        render: bool = False, repos: list[str] | None = None, min_contrast: float = 4.5,
        min_font_pt: float = 7.0, mode: str = "print", check_pages: bool = True,
        notes: str | None = None, run_ids: list[str] | None = None) -> dict:
    checks: dict[str, dict] = {}
    checks["contrast"] = contrast_check.run(html, min_contrast, min_font_pt, mode)
    checks["claims"] = claims_scan.run(html, repos)
    checks["leaks"] = leak_scan.run(html, run_ids)
    contrast = checks["contrast"]
    claims = checks["claims"]
    if contrast["elements_checked"] == 0:
        contrast["verified"] = False
        contrast["empty"] = True
        contrast["summary"] = f"contrast: no text elements checked in {mode} mode — UNVERIFIED"
        if claims["stats"]["blocks"] == 0:
            if not _has_markup(html):
                raise ValueError(f"self_check reads HTML: {html} has no HTML markup (Markdown or plain text?), so no "
                                 "floor would check anything. Run it on the HTML deliverable")
            claims["verified"] = False
            claims["empty"] = True
    if notes is not None:
        checks["notes"] = notes_check.run(notes)
    if check_pages:
        checks["pages"] = page_count.run(html, pdf=pdf, budget=pages, exact=exact, render=render)
    failed = [name for name, rep in checks.items()
              if rep.get("ok") is False or (name == "pages" and rep.get("within_budget") is False)]
    # a check that could not evaluate everything (no renderer; an unsupported colour / image
    # background / transform) is UNVERIFIED — a third state, disclosed, never rounded to PASS
    unverified = [n for n, rep in checks.items() if rep.get("verified") is False]
    verdict = "FAIL" if failed else ("UNVERIFIED" if unverified else "PASS")
    lines = [rep["summary"] for rep in checks.values()]
    disclose: list[str] = []
    if verdict == "UNVERIFIED":
        if "pages" in unverified:
            est = checks["pages"].get("estimate", {}).get("estimate")
            disclose.append(f"pages: count UNVERIFIED (no PDF and no renderer on this seat) — structural "
                            f"estimate {est}; verify with `page_count.py --pdf <export>` on the product's export")
        if checks["claims"].get("empty"):
            disclose.append("claims and contrast: the HTML has no text blocks they can read (an image-only page, "
                            "or text inside images), so neither checked anything; check the text by hand")
        elif contrast.get("empty"):
            disclose.append("contrast: claims found text, but contrast checked no text elements — "
                            "verify the text contrast by hand")
        elif "contrast" in unverified:
            disclose.append(f"contrast: {contrast['unverified']} pair(s) UNVERIFIED — see the "
                            f"[unknown] findings; verify those pairs by hand or rewrite them in hex/rgb/hsl "
                            f"with an opaque background fallback")
    return {
        "check": "draft-self-check",
        "file": html,
        "verdict": verdict,
        "ok": verdict == "PASS",
        "failed": failed,
        "unverified": unverified,
        "disclose": disclose,
        "checks": checks,
        "summary": lines,
    }


def _has_markup(path: str) -> bool:
    """Whether the file holds any HTML element tag at all (a Markdown or plain-text file holds none)."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    return re.search(r"<(?:!doctype\s+html|[a-zA-Z][a-zA-Z0-9-]*)(?:\s|/?>)", text, re.IGNORECASE) is not None


def safe_console() -> None:
    """M1 — never crash on a code-page console (Windows piped stdout is cp1252 on Python < 3.15)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(errors="replace")
            except (ValueError, OSError):
                pass


def main(argv: list[str] | None = None) -> int:
    safe_console()
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("html", help="the self-contained HTML deliverable")
    ap.add_argument("--pdf", help="an exported PDF of the deliverable (authoritative page count)")
    ap.add_argument("--pages", type=int, help="the page budget the brief asks for")
    ap.add_argument("--exact", action="store_true", help="the budget must be met exactly")
    ap.add_argument("--render", action="store_true", help="print with headless Chrome when no PDF is given")
    ap.add_argument("--repo", action="append", default=[], help="repository snapshot(s) claims must trace to")
    ap.add_argument("--min-contrast", type=float, default=4.5)
    ap.add_argument("--min-font-pt", type=float, default=7.0, help="0 disables the print size floor")
    ap.add_argument("--mode", choices=("print", "screen", "both"), default="print")
    ap.add_argument("--no-pages", action="store_true", help="skip the page check (web pages, prose docs)")
    ap.add_argument("--notes", help="the run's notes.json (required to exist and be valid when given)")
    ap.add_argument("--run-id", action="append", default=[], help="the drafting run's id (it must not appear in the document)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        report = run(args.html, pdf=args.pdf, pages=args.pages, exact=args.exact, render=args.render,
                     repos=args.repo, min_contrast=args.min_contrast, min_font_pt=args.min_font_pt,
                     mode=args.mode, check_pages=not args.no_pages, notes=args.notes, run_ids=args.run_id)
    except (OSError, ValueError) as exc:
        print(json.dumps({"check": "draft-self-check", "verdict": "ERROR", "error": str(exc)}))
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"draft self-check: {report['verdict']}")
        for line in report["summary"]:
            print(f"  {line}")
        for name, fmt in (("contrast", contrast_check.format_finding), ("claims", claims_scan.format_finding),
                          ("leaks", leak_scan.format_finding)):
            for f in report["checks"][name]["findings"][:40]:
                print("  " + fmt(f))
            extra = len(report["checks"][name]["findings"]) - 40
            if extra > 0:
                print(f"    ... {extra} more {name} findings (use --json for all)")
        for problem in report["checks"].get("notes", {}).get("findings", []):
            print(f"  [notes] {problem}")
        for note in report["checks"]["contrast"].get("notes", []):
            print(f"    note: {note}")
        for note in report["checks"].get("pages", {}).get("notes", []):
            print(f"    note: {note}")
        for line in report["disclose"]:
            print(f"  DISCLOSE in notes.json and your reply (never in the document) -> {line}")
    if report["verdict"] == "FAIL":
        return 1
    if report["verdict"] == "UNVERIFIED":
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
