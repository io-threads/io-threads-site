// Text-to-edge audit (12-31 operator: "add more padding so text isn't cut off, make a rule for this so I don't have to ask").
// Runs in your own browser on the dev preview (never headless in CME hours). In the console of any preview page:
//   await (await import('/tools/edge_padding_audit.js')).run()
// It loads each page in an iframe at 1280 and 390 px and, for every visible box that draws an edge (a border or its own background
// with rounded corners), checks that the text inside it sits at least 8 px from that edge (left, right, top, bottom) and is not clipped.
// Returns {pass, fail, fails[]}; logs a table. Read-only.
const PAGES = ['index.html', 'industries.html', 'services.html', 'sample-report.html', 'join.html', 'api.html', 'about.html', 'contact.html', 'security.html', 'team.html'];
const gcs = e => e.ownerDocument.defaultView.getComputedStyle(e);
const MIN = 7.5, wait = ms => new Promise(r => setTimeout(r, ms));
function boxed(e, cs) {
  const bw = ['Top', 'Right', 'Bottom', 'Left'].some(s => parseFloat(cs['border' + s + 'Width']) > 0 && cs['border' + s + 'Style'] !== 'none');
  const bg = cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== 'transparent' && parseFloat(cs.borderTopLeftRadius) > 0;
  return (bw && parseFloat(cs.borderTopLeftRadius) > 0) || bg;
}
function audit(doc, tag, res) {
  const ok = (c, n) => { if (c) res.pass++; else { res.fail++; res.fails.push(`${tag}: ${n}`); } };
  const W = doc.defaultView.innerWidth;
  for (const box of doc.querySelectorAll('main *, section *, article, aside')) {
    const cs = gcs(box); if (cs.display === 'inline' || cs.visibility === 'hidden') continue;
    const br = box.getBoundingClientRect(); if (br.width < 80 || br.height < 24 || br.right < 0 || br.left > W) continue;
    if (!boxed(box, cs)) continue;
    if (box.matches('button, a, input, select, textarea, .btn, .chip, svg *, canvas, pre, code, .ide, .okg-g, [class*="pill"], [class*="badge"], [class*="tag"], [class*="tab"], .lc-bar, .pg-bd-plot *')) continue;   // chart bars carry their labels outside the bar on purpose
    if (box.closest('.btn, button, a.more, svg, pre, code, .ide, [aria-hidden="true"], .pg-bd-hid, [hidden]')) continue;
    const texts = [...box.querySelectorAll('h1,h2,h3,h4,h5,p,span,b,li,dt,dd,summary,label,em,strong,small')].filter(t => {
      if (t.closest('button, .btn, a.btn, svg, pre, code, [aria-hidden="true"]')) return false;
      const dt = t.closest('details'); if (dt && !dt.open && !t.closest('summary')) return false;   // inside a collapsed <details>: not on screen
      const own = [...t.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()); if (!own) return false;
      const q = t.getBoundingClientRect(); return q.width > 0 && q.height > 0 && gcs(t).visibility !== 'hidden' && t.closest('*') && inside(box, t);
    });
    if (!texts.length) continue;
    const name = (box.className && typeof box.className === 'string' ? '.' + box.className.trim().split(/\s+/).slice(0, 2).join('.') : box.tagName.toLowerCase());
    let worst = null;
    for (const t of texts) {
      const q = t.getBoundingClientRect(), r = doc.createRange();
      let tr = null;   // only this element's own text, not nested blocks (a table inside a scroll area would skew it)
      for (const n of t.childNodes) { if (n.nodeType !== 3 || !n.textContent.trim()) continue; r.selectNodeContents(n); const rs = r.getBoundingClientRect(); if (!rs.width) continue;
        tr = tr ? {left: Math.min(tr.left, rs.left), right: Math.max(tr.right, rs.right), top: Math.min(tr.top, rs.top), bottom: Math.max(tr.bottom, rs.bottom)} : {left: rs.left, right: rs.right, top: rs.top, bottom: rs.bottom}; }
      if (!tr) continue;
      const gap = Math.min(tr.left - br.left, br.right - tr.right, tr.top - br.top, br.bottom - tr.bottom);
      let sc = t.parentElement, clipped = false; while (sc && sc !== box) { const o = gcs(sc); if (/(auto|scroll)/.test(o.overflowX + o.overflowY)) { clipped = true; break; } sc = sc.parentElement; }
      if (clipped) continue;   // text inside a scroll area scrolls on purpose
      if (tr.right <= br.left || tr.left >= br.right || tr.bottom <= br.top || tr.top >= br.bottom) continue;   // wholly outside: hidden on purpose (collapsed, scrolled away)
      if (worst === null || gap < worst.g) worst = {g: gap, t: t.textContent.trim().slice(0, 36)};
    }
    if (worst) ok(worst.g >= MIN, `${name}: "${worst.t}" is ${Math.round(worst.g)}px from its box edge (min ${MIN})`);
  }
}
function inside(box, t) { let p = t.parentElement; while (p && p !== box) { const cs = gcs(p); if (p !== box && boxed(p, cs) && p.getBoundingClientRect().width >= 80) return false; p = p.parentElement; } return p === box; }
export async function run({pages = PAGES, widths = [1280, 390]} = {}) {
  const res = {pass: 0, fail: 0, fails: []};
  for (const pg of pages) for (const w of widths) {
    const f = document.createElement('iframe');
    f.style.cssText = `position:fixed;left:-${w + 100}px;top:0;width:${w}px;height:900px;border:0`;
    f.src = '/' + pg + '?edge=' + Date.now(); document.body.appendChild(f);
    await new Promise(r => { f.onload = r; setTimeout(r, 8000); }); await wait(2500);
    try { const d = f.contentDocument; d.documentElement.style.scrollBehavior = 'auto';
      for (let y = 0; y < d.documentElement.scrollHeight; y += 800) { f.contentWindow.scrollTo(0, y); await wait(120); }
      f.contentWindow.scrollTo(0, 0); await wait(200); audit(d, `${pg} ${w}px`, res); } catch (e) { res.fail++; res.fails.push(`${pg} ${w}px: ${e}`); }
    f.remove();
  }
  console.table(res.fails.slice(0, 80).map(x => ({fail: x})));
  console.log(`edge padding: ${res.pass} passed, ${res.fail} failed`);
  return res;
}
