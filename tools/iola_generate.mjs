// iola generator: fills the thinnest buckets with new diagram samples, in the house style.
//   node tools/iola_generate.mjs                 # specs only: what it would make next (no model call)
//   node tools/iola_generate.mjs --draft 5       # draft 5 samples off-device (claude -p, or IOLA_LLM_URL if set), check them, save for review
//   node tools/iola_generate.mjs --accept FILE   # add a reviewed drafts file to iola/diagram-samples.js
// Nothing reaches the site until a person accepts a drafts file and the PR is merged.
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path"; import { execFileSync } from "node:child_process";
const root = path.join(path.dirname(new URL(import.meta.url).pathname), ".."), dir = path.join(root, "iola"), out = path.join(root, "tools", "iola-drafts");
const load = () => { const ctx = { window: {}, globalThis: {} }; ctx.window.window = ctx.window; vm.createContext(ctx);
  for (const f of ["content.js", "diagram-samples.js", "slide-areas.js"]) { let s = fs.readFileSync(path.join(dir, f), "utf8"); if (f === "slide-areas.js") s = s.slice(0, s.indexOf("(() => {")); vm.runInContext(s, ctx); } return ctx.window; };
const W = load(), arg = k => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; };

// the layouts each area uses, mapped to the diagram shapes iola can draw
const SHAPE = { "Circle or cycle": "cycle", "Stairs": "steps", "Pyramid or triangle": "pyramid", "Venn": "venn", "Fishbone": "fishbone", "Timeline": "timeline", "Roadmap": "roadmap", "Puzzle": "puzzle", "Hexagon": "hexagon", "Flow or process": "flow", "Table or grid": "matrix", "Comparison": "compare", "Tree or org chart": "tree", "Cards or list": "cards", "Pie or donut": "donut", "Board or calendar": "board" };
const specs = () => { const cov = W.IOLA_COVERAGE(), have = new Set(W.IOLA_DIAGRAMS.flatMap(D => D.states.map(s => D.type + "|" + s.area)));
  return W.SLIDE_AREAS.map(a => { const w = {}; for (const [l, parts, c] of a.p) for (const x of l) if (SHAPE[x]) { const k = SHAPE[x]; w[k] = w[k] || { c: 0, parts: {} }; w[k].c += c; if (parts) w[k].parts[parts] = (w[k].parts[parts] || 0) + c; }
      const next = Object.entries(w).sort((x, y) => y[1].c - x[1].c).find(([k]) => !have.has(k + "|" + a.w)); if (!next) return null;
      const parts = +(Object.entries(next[1].parts).sort((x, y) => y[1] - x[1])[0] || [5])[0];
      return { area: a.w, category: a.b, type: next[0], parts: Math.min(Math.max(parts, 2), next[0] === "venn" ? 3 : 8), have: (cov[a.w] || []).length }; })
    .filter(Boolean).sort((x, y) => x.have - y.have); };

// house rules: the same ones the site and iola's Writing page hold drafts to
const BANNED = /\b(audit(ed|s)?|certif\w*|guarantee\w*|attest\w*|first|only|PASS|FAIL|ABSTAIN|verdict|leverage|delve|crucial|robust|comprehensive|seamless|unlock|empower|synergy|cutting-edge|world-class|best-in-class)\b/i;
const SPELLED = /\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty)\b/i;
const check = (spec, d) => { const bad = [], txt = [d.title, d.note, d.center, d.head, d.left, d.right, ...(d.items || []).flatMap(i => [i.t, i.n, i.a, i.b, ...(i.kids || [])])].filter(Boolean);
  if (!d.title) bad.push("no title"); if (!Array.isArray(d.items) || d.items.length < 2) bad.push("fewer than 2 parts");
  if (d.items?.length > 8) bad.push("more than 8 parts"); for (const t of txt) { if (BANNED.test(t)) bad.push(`banned word in “${t}”`); if (SPELLED.test(t)) bad.push(`spelled-out number in “${t}”`); if (/[—–]/.test(t)) bad.push(`dash aside in “${t}”`); }
  for (const i of d.items || []) { if (!i.t) bad.push("a part has no label"); else if (i.t.split(/\s+/).length > 5) bad.push(`label too long: “${i.t}”`); if (i.n && i.n.split(/\s+/).length > 9) bad.push(`note too long: “${i.n}”`); }
  if (/(?:[A-Z][a-z]+ ){0,2}(Inc|LLC|Ltd|Corp)\b/.test(txt.join(" "))) bad.push("names a company");
  for (const t of [d.title, ...(d.items || []).map(i => i.t)].filter(Boolean)) { const w = t.split(/\s+/).slice(1).filter(x => /^[a-z]/i.test(x) && x.length > 3); if (w.length >= 2 && w.every(x => /^[A-Z]/.test(x))) bad.push(`Title Case, use sentence case: “${t}”`); }
  return bad; };

const SHAPES_HELP = { cycle: "items are the steps in the loop; optional center", steps: "items climb from start to goal; n is a short note", pyramid: "items from peak (first) to base; n is a short note", venn: "2 or 3 items that overlap; center names the overlap", fishbone: "head is the problem; items are cause groups; n is the specific cause", timeline: "items in order; n is the date or period", roadmap: "items in order; n is the quarter or month", puzzle: "items are pieces of one whole", hexagon: "items are equal parts", flow: "items are steps in order; n is who or how", matrix: "items are cells; n is what belongs in each", compare: "left and right name the two options; items have t (what), a (left) and b (right)", tree: "head is the top; items are groups, each with kids (2-3 short lines)", cards: "items each with a short n", donut: "items each with v (a number); unit such as %", board: "items are columns; each has kids (2-3 cards)" };
const prompt = s => `Write sample content for one slide diagram in a design library. Reply with JSON only, no prose.
Job of the slide: "${s.area}". Shape: ${s.type} (${SHAPES_HELP[s.type]}). Parts: ${s.parts}.
Shape of the JSON: {"title": "...", "items": [{"t": "...", "n": "..."}], "note": "Sample data."} plus the keys the shape needs.
Rules: a small made-up business (a caterer, a bike shop, a software team, a clinic or a school), never a real company or person.
Sentence case everywhere (capitalize only the first word and names). Labels of 1 to 4 words. Notes of at most 8 words. Plain, concrete words. Write numbers as digits. No dashes. US spelling.
Never use: first, only, audit, certified, guarantee, leverage, seamless, robust, crucial, PASS, FAIL.`;
const draft = s => { const p = prompt(s); let t;
  if (process.env.IOLA_LLM_URL) { t = execFileSync("curl", ["-s", "-m", "90", process.env.IOLA_LLM_URL.replace(/\/$/, "") + "/v1/chat/completions", "-H", "Content-Type: application/json", "-d", JSON.stringify({ model: process.env.IOLA_LLM_MODEL || "default", messages: [{ role: "user", content: p }], temperature: .7 })], { encoding: "utf8" }); t = JSON.parse(t).choices[0].message.content; }
  else t = execFileSync("claude", ["-p", p, "--output-format", "text"], { encoding: "utf8", timeout: 180000 });
  const m = t.match(/\{[\s\S]*\}/); if (!m) throw new Error("no JSON in the reply"); return JSON.parse(m[0]); };

if (arg("--accept")) {
  const D = JSON.parse(fs.readFileSync(arg("--accept"), "utf8")).filter(x => x.ok && x.keep !== false), f = path.join(dir, "diagram-samples.js"); let src = fs.readFileSync(f, "utf8"), n = 0;
  for (const x of D) { const at = src.indexOf(`{ type: "${x.type}",`); if (at < 0) continue; const st = src.indexOf("states: [", at) + "states: [".length;
    src = src.slice(0, st) + `\n    { area: ${JSON.stringify(x.area)}, data: ${JSON.stringify({ ...x.data, note: x.data.note || "Sample data." })} },` + src.slice(st); n++; }
  fs.writeFileSync(f, src); console.log(`added ${n} samples to iola/diagram-samples.js`); process.exit(0);
}
const S = specs(), want = +(arg("--draft") || 0);
if (!want) { console.log(`Next ${Math.min(12, S.length)} of ${S.length} specs (thinnest areas first):`); S.slice(0, 12).forEach(s => console.log(`  ${s.type.padEnd(9)} ${String(s.parts).padStart(2)} parts  ${s.area}  (has ${s.have})`)); process.exit(0); }
fs.mkdirSync(out, { recursive: true }); const res = [];
for (const s of S.slice(0, want)) { try { const d = draft(s), bad = check(s, d); res.push({ ...s, data: d, ok: !bad.length, problems: bad }); console.log(`${bad.length ? "HELD" : "ok  "} ${s.type} · ${s.area}${bad.length ? " · " + bad.join("; ") : ""}`); } catch (e) { res.push({ ...s, ok: false, problems: [String(e.message || e)] }); console.log(`fail ${s.type} · ${s.area} · ${e.message}`); } }
const file = path.join(out, new Date().toISOString().slice(0, 16).replace(/[:T]/g, "-") + ".json"); fs.writeFileSync(file, JSON.stringify(res, null, 2)); console.log(`\nsaved ${file}. Review it, set "keep": false on any you don't want, then: node tools/iola_generate.mjs --accept ${path.relative(root, file)}`);
