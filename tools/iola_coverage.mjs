// iola coverage map: slide areas (rows) x piece types (columns), counted from every sample tagged with an area.
//   node tools/iola_coverage.mjs [--json out.json] [--thin 12]
// Prints the grid and the thinnest cells first. Read-only: it never edits the library.
import fs from "node:fs"; import vm from "node:vm"; import path from "node:path";
const dir = path.join(path.dirname(new URL(import.meta.url).pathname), "..", "iola");
const ctx = { window: {}, globalThis: {} }; ctx.window.window = ctx.window; vm.createContext(ctx);
for (const f of ["content.js", "diagram-samples.js", "wave1-pieces.js", "slide-areas.js"]) {
  let src = fs.readFileSync(path.join(dir, f), "utf8");
  if (f === "slide-areas.js") src = src.slice(0, src.indexOf("(() => {"));   // data and tags only, not the page code
  vm.runInContext(src.replace(/^window\.SLIDE_AREAS\s*=/m, "window.SLIDE_AREAS ="), ctx);
}
const W = ctx.window, areas = W.SLIDE_AREAS.map(a => a.w), TYPES = ["Diagrams", "Charts", "Screens", "Components", "Keynotes"];
const cov = W.IOLA_COVERAGE(), grid = areas.map(a => ({ area: a, cells: Object.fromEntries(TYPES.map(t => [t, (cov[a] || []).filter(h => h.g === t).length])) }));
for (const r of grid) r.total = Object.values(r.cells).reduce((x, y) => x + y, 0);
const arg = k => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : null; }, nThin = +(arg("--thin") || 12);
const thin = grid.flatMap(r => TYPES.map(t => ({ area: r.area, type: t, n: r.cells[t], total: r.total }))).filter(c => c.type === "Diagrams" || c.type === "Charts").sort((a, b) => a.n - b.n || a.total - b.total).slice(0, nThin);
const pad = (s, n) => String(s).padEnd(n).slice(0, n);
console.log(pad("Area", 52) + TYPES.map(t => pad(t, 11)).join("") + "All");
for (const r of [...grid].sort((a, b) => a.total - b.total)) console.log(pad(r.area, 52) + TYPES.map(t => pad(r.cells[t] || "·", 11)).join("") + r.total);
console.log(`\nAreas with nothing: ${grid.filter(r => !r.total).length} of ${grid.length}. Thinnest cells next:`); thin.forEach(c => console.log(`  ${c.type.padEnd(10)} ${c.area} (${c.n})`));
if (arg("--json")) fs.writeFileSync(arg("--json"), JSON.stringify({ types: TYPES, grid, thin }, null, 2));
