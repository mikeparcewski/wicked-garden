// The files a scratch recording may attach (R-B F4). Crew copied and hashed them at launch and wrote the list into
// launch.json (`target.scratch.consent.fixtures`, which the engine hands over verbatim); the storyline names one by NAME.
// The bytes are read ONCE here (no symlink, regular file, size as recorded), hashed, compared, and those same bytes are what
// the page is given: there is no path handed on to the browser, so nothing can change between the check and the use.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

export const FIXTURE_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;
export const FIXTURE_MAX_BYTES = 1024 * 1024;
const SHA_RE = /^[0-9a-f]{64}$/;

/** The checked shape of the fixture list in the consent (anything odd is dropped: an unlisted name then has nothing to match). */
export function checkedFixtures(list) {
  if (!Array.isArray(list)) return [];
  const out = [];
  for (const f of list.slice(0, 5)) {
    if (f && typeof f === "object" && FIXTURE_NAME_RE.test(String(f.name)) && SHA_RE.test(String(f.sha256)) && Number.isInteger(f.bytes) && f.bytes >= 0 && f.bytes <= FIXTURE_MAX_BYTES
      && !out.some((o) => o.name === f.name)) out.push({ name: String(f.name), sha256: String(f.sha256), bytes: f.bytes });
  }
  return out;
}

/** Whether a storyline may name this fixture (lint time: the list crew wrote; nothing is read). */
export const fixtureListed = (fixtures, name) => checkedFixtures(fixtures).some((f) => f.name === name);

/** Read one listed fixture from `<root>/fixtures`, proving its bytes against launch.json. Throws `fixture_changed` / `fixture_unlisted`. */
export function readFixture(root, fixtures, name) {
  const entry = checkedFixtures(fixtures).find((f) => f.name === name);
  if (!entry) throw Object.assign(new Error(`fixture ${JSON.stringify(String(name).slice(0, 64))} is not on the approved list`), { code: "fixture_unlisted" });
  const file = path.join(root, "fixtures", entry.name); // entry.name matched FIXTURE_NAME_RE: one plain segment
  let fd;
  try { fd = fs.openSync(file, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW); } catch { throw Object.assign(new Error(`fixture ${entry.name} cannot be opened`), { code: "fixture_changed" }); }
  try {
    const st = fs.fstatSync(fd);
    if (!st.isFile() || st.size !== entry.bytes) throw Object.assign(new Error(`fixture ${entry.name} is not the file crew copied`), { code: "fixture_changed" });
    const buf = Buffer.alloc(st.size);
    let got = 0;
    while (got < buf.length) { const n = fs.readSync(fd, buf, got, buf.length - got, got); if (n === 0) break; got += n; }
    if (got !== st.size || crypto.createHash("sha256").update(buf).digest("hex") !== entry.sha256) throw Object.assign(new Error(`fixture ${entry.name} differs from what was approved`), { code: "fixture_changed" });
    return { name: entry.name, sha256: entry.sha256, buffer: buf };
  } finally { fs.closeSync(fd); }
}

const MIME = { csv: "text/csv", sqlite: "application/vnd.sqlite3", txt: "text/plain", md: "text/markdown", pdf: "application/pdf", pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation" };
export const mimeOf = (name) => MIME[String(name).split(".").pop().toLowerCase()] ?? "application/octet-stream";
