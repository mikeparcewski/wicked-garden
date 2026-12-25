# Claims discipline — the citation convention

The grounded floor of the `wicked-garden-draft` skill. Re-derived by `scripts/draft/claims_scan.py`
over the VISIBLE text of the deliverable.

## What is a claim

Any statement a reader could check against the repository: a version or requirement
(`Node ≥ 22`), a number (`within 2 s`, `94 %`, `3 active`), a URL or domain, a quote, a named
capability ("desktop notifications when a run needs you"), a licence, a supported platform.
The scan judges numbers and URLs mechanically; you judge the rest by the same rule.

## How to cite (any ONE of these makes a block "cited")

1. **`data-source` on the element or its block** — the primary form; invisible in print and
   safe under wicked-interactive's instrumentation (only `data-wid` is theirs):
   ```html
   <li data-source="README.md:23-24">Human gates: approve · steer · reject</li>
   <section class="page page-2" data-source=".product/REQ-001-application-overview.md:82 README.md:60">
   ```
   Several sources: separate with spaces or commas. `path[:line[-line]]`, repo-relative.
2. **An inline repo path in the same block** — `Requires Node ≥ 22 (package.json:72)`.
3. **A footnote marker (`[3]`, `†`) AND a visible Sources block** — a `Sources` / `References`
   heading (or an element with `data-sources`) followed by public repo paths.

## What a citation is verified against (the rule)

A `data-source="path:N"` asserts **the text of the element that carries it**, so the scan verifies
it against that element's own text — its inline children included, a sibling's text never:

| Where the citation sits | Verified against |
|---|---|
| the element with the text | that element's text |
| an inline wrapper (`<b>`, `<span>`) around it | the wrapper's text |
| the enclosing block (`<li>`, `<p>`) | the whole block's text |
| an ancestor above the block (`<section>`) | inherited: the line must exist; when the block has no citation of its own, each of its figures must be on one of the inherited lines, or in a file an ancestor cites whole (word overlap is not checked) |
| path-only, no `:N` | nothing — provenance, path existence only |

Two `<span>`s in one `<li>`, each with its own `data-source`, are therefore two separate claims:
the first one's text cannot satisfy the second one's citation. Put the citation on the element
whose text it proves.

**The figure is the claim.** Every number the cited text claims must be on the cited line(s),
with its unit when it has one: `80%` on the line never verifies `99%`, and `80 ms` never verifies
`80 s`, `-80%` never verifies `80%`, and `80 MB` (bytes) never verifies `80 Mb` (bits).
Spellings that mean the same pass (`94 percent` = `94%`, `1,200` = `1200`, `80.0` = `80`,
`80ms` = `80 ms` = `80 milliseconds`, `2 GB` = `2 gigabytes`). Units the scan knows: `%`, `x`,
ns/µs/ms/s/min/h/d/week in their usual spellings, `k`, million, billion, and kB…PB / KiB…PiB /
kb…Pb; a number with any other word after it is checked as a bare value. Dates, step numbers,
hidden text and footnote markers (`[3]`, `<sup>1</sup>`) are not figures; a bare year is. Cite the
line that states the figure, or write the figure the way the source states it.

A citation passes only when the cited text shares a **content** word with the claim — an overlap
of common words alone ("the", "is", "under") verifies nothing and is reported. A range
(`path:23-24`) is judged against the best span of its own width, so a wide range cannot tie its
way to a pass; cite the narrowest span that carries the text, and expect ranges to be counted
separately in the summary ("N by line range") because they assert less than a line does.

Give the reader a visible **Sources** strip. Only list paths suitable for publication.
For private conversation records use a descriptive label such as “Host instructions” and
keep the filename in `data-source` only.

## Calculated counts

For a whole count computed from stated inputs, show the work. Put one equation in its own
visible paragraph, with one citation to the record containing all operands.

~~~
<p data-source="stock.md:4-5" data-calculation="count">Books left: (3 − 1) × 8 = 16 books</p>
~~~

The cited lines could read “We have three crates of eight books each. One crate ships today.”
Pass the source folder with `--repo` for this check. Without a readable repo the standalone
scan cannot verify the operands or the arithmetic. The cited span must share a relevant word. It verifies each
operand against a separate occurrence on those lines and recomputes the answer from the
visible equation. The reviewer checks that the arithmetic models the request correctly.
If a summary also shows the result, cite a record line that states the count and check
that the summary agrees with the equation. A summary without that citation still fails.

Use a short label, a colon, a calculation in digits and an equals sign followed by the result
and optionally a single count noun. The equation can use addition, subtraction, multiplication
and parentheses. Inputs may be written as digits or English words from zero through nineteen
in the record. Thousands may use groups of three digits with commas. Prefer a number followed
by the thing counted, such as “12 places and 9 signups”. Start the phrase with a count or
use a clear cue such as “has” or “reserve”. Finish the noun phrase clearly. “Seat 4” names
a seat and “one book club” counts a club. Neither supplies the intended number of seats or
books. A matching recorded equation also works on its own line or in a Markdown table cell
with outer pipes. Keep the whole equation together, including the result. Write
counts between 1,900 and 2,099 with commas to distinguish them from years in prose.
The checker recognizes a limited set of English forms. For other wording, cite the result
directly. Keep the full equation visible on screen and in print.

All values, including intermediate results, must be whole numbers from zero
to 999,999,999. Keep the result in that one paragraph. Other blocks still need direct evidence
for their figures. For rates, measurements, money, rounding or more complex calculations,
cite a record stating the actual figure.

## URLs and domains

- Every `https://…` and every bare domain (`ws.wickedagile.com`) is a claim. With `--repo`,
  the scan requires the address to appear in some file of the snapshot (`unsourced-url`
  otherwise); without a repo it requires a `data-source` (`uncited-url`).
- Existence is not meaning. RAID.md documents `ws.wickedagile.com` as the **marketing /
  deep-dive site**; calling it "the live wicked-studio instance" is an invented claim the scan
  cannot see — read the source line and characterise the link the way the source does.

## Mocks, illustrations, sample data

A hero "command center" with `impl/auth-layer running · 3 active · 1 needs you` is fine ONLY
when the reader is told it is not real:

```html
<div class="hero-mockup" data-illustrative>
  <div class="mockup-caption">Illustrative — sample runs, not measured data</div>
  …
</div>
```

- `data-illustrative` (or `data-mock`) on the container, AND a visible label inside it
  containing "illustrative", "example", "mock", "sample" or "hypothetical".
- A label that lives only in an HTML comment is the F-RECON-009 defect: `mock-label-hidden`.
- A container with the attribute and no visible label: `mock-unlabelled`.

## Placeholders

Never in the deliverable. `[PLACEHOLDER: …]`, `TODO`, `TBD`, `FIXME`, `lorem ipsum`,
`{{variable}}`, `[INSERT …]`, `[Company name here]` are all `placeholder` findings when visible.
The gap goes in your reply/notes: *"No customer quote or third-party audit exists in the
repository — the validation section was omitted rather than filled with a placeholder."*

## What the scan deliberately ignores

- Section ordinals written with a leading zero (`01`, `02`), copyright years (`© 2026`).
- Numbers inside a cited path or URL (`server.ts:1097`, `/v2/docs`).
- Text in comments, `<script>`, `<style>`, `hidden` elements — a reader never sees it.
- Prose claims without numbers or URLs (the model's job: cite them the same way).
