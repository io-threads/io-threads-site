// iola piece check: the four answers every new piece needs, plus the site's honesty rules, which .ci/check.py doesn't run on iola/.
//   node tools/iola_wave1_check.mjs            # checks the pieces wave1-pieces.js adds; exit 1 on any problem
//   node tools/iola_wave1_check.mjs --all      # every piece in the library (older pieces may not pass yet)
// The four answers: which decision it helps (s + use), how it could mislead (no), what data it needs (d), how it reads
// without sight (x). Honesty: the HONESTY and TERMS patterns from .ci/check.py, plus audit, prices and PASS/FAIL/ABSTAIN
// (verdicts belong to the iolin API, not the library). Read-only.
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path";
const root = path.join(path.dirname(new URL(import.meta.url).pathname), ".."), dir = path.join(root, "iola");
const ctx = {}; ctx.window = ctx; vm.createContext(ctx);
const run = f => vm.runInContext(fs.readFileSync(path.join(dir, f), "utf8"), ctx, { filename: f });
run("kit-previews.js"); run("demo.js"); run("content.js"); const before = new Set(ctx.PIECES.map(p => p.id)); run("wave1-pieces.js");
{ let s = fs.readFileSync(path.join(dir, "slide-areas.js"), "utf8"); vm.runInContext(s.slice(0, s.indexOf("(() => {")), ctx); }

// HONESTY and TERMS, read from .ci/check.py so the two never drift
const py = fs.readFileSync(path.join(root, ".ci/check.py"), "utf8");
const block = py.match(/HONESTY = re\.compile\(([\s\S]*?), re\.I\)/)[1], HONESTY = new RegExp([...block.matchAll(/r"((?:[^"\\]|\\.)*)"/g)].map(m => m[1]).join(""), "i");
const TERMS = [...py.matchAll(/\(re\.compile\(r"((?:[^"\\]|\\.)*)"(, re\.I)?\), "([^"]+)"\)/g)].map(m => [new RegExp(m[1], m[2] ? "i" : ""), m[3]]);
const EXTRA = [[/\baudit/i, "the word audit"], [/\$\s?\d/, "a price or $ value"], [/\b(PASS|FAIL|ABSTAIN)\b/, "a verdict word (verdicts stay in the iolin API)"]];
const TABS = ["ai", "train", "bio", "fin", "hw", "media", "people", "compliance", "sec"];   // index.html #oceans data-i

const LV = ctx.LIVE(ctx.DEMO), P = ctx.PIECES, ids = new Set(P.map(p => p.id)), areas = new Set(ctx.SLIDE_AREAS.map(a => a.w));
const mine = process.argv.includes("--all") ? P : P.filter(p => !before.has(p.id));
const text = h => String(h || "").replace(/<style>[\s\S]*?<\/style>/g, " ").replace(/<[^>]+>/g, " ").replace(/&#(\d+);/g, (_, n) => String.fromCharCode(n));
const bad = [];
for (const p of mine) {
  const need = (ok, what) => ok || bad.push(`${p.id}: ${what}`);
  need(p.s && p.use?.length, "which decision it helps (s, use)"); need(p.no?.length, "how it could mislead (no)");
  need(p.d?.length, "what data it needs (d)"); need(p.x, "how it reads without sight (x)");
  const S = p.live ? p.states : p.g === "Components" ? (LV[p.id] || []) : (ctx.KIT_PREVIEWS[p.id] || []);
  need(S.length >= 2, `at least 2 states (has ${S.length})`);
  for (const [i, s] of S.entries()) {
    if (s.area) need(areas.has(s.area), `state ${i} area "${s.area}" isn't in SLIDE_AREAS`);
    if (p.g !== "Components") need(s.html, `state ${i} has no html`);
  }
  for (const r of p.r || []) need(ids.has(r), `related id ${r} doesn't exist`);
  const words = [p.n, p.s, ...(p.use || []), ...(p.no || []), p.x, ...(p.d || []).flat(), ...S.flatMap(s => [s.name, s.say, text(s.html), JSON.stringify(s.data || "")])].filter(Boolean).join("\n");
  for (const line of words.split("\n")) {
    const m = line.match(HONESTY); if (m && !/(isn't|aren't|doesn't|not|no)\b[^.]{0,60}$/i.test(line.slice(0, m.index))) bad.push(`${p.id}: honesty word "${m[0]}"`);
    for (const [rx, fix] of TERMS) { const t = line.match(rx); if (t) bad.push(`${p.id}: "${t[0]}", use ${fix}`); }
    for (const [rx, what] of EXTRA) { const t = line.match(rx); if (t) bad.push(`${p.id}: ${what} ("${t[0]}")`); }
  }
}
const screens = P.filter(p => p.g === "Screens");
for (const t of TABS) if (!screens.some(p => p.tab === t)) bad.push(`home tab ${t}: no screen`);
const count = g => mine.filter(p => p.g === g).length;
console.log(`checked ${mine.length} pieces: ${["Components", "Screens", "Charts", "Keynotes"].map(g => `${count(g)} ${g.toLowerCase()}`).join(", ")}; ${TABS.length} home tabs`);
for (const b of [...new Set(bad)]) console.log("  FIX " + b);
console.log(bad.length ? `${new Set(bad).size} to fix` : "all pieces pass");
process.exit(bad.length ? 1 : 0);
