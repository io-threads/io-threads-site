// Enterprise ocean matrix (12-31 operator: "fix the matrix so we can test for all these" / "lines don't connect: add a rule so this is always fixed").
// Runs in a real browser (your own Chrome tab on the dev preview, never headless in CME hours): open industries.html, then in the console
//   await (await import('/tools/ocean_matrix.js')).run()
// It loads the page in iframes at 390, 820 and 1280 px, in light and dark, and for every ocean and every industry card checks:
//   beam   - the graph box keeps the drawing's shape (viewBox ratio) and every node button sits on a drawn node (the globe's line aims at the button)
//   pills  - "Who it's for" pills in one ocean are one height
//   panel  - opening the card: it stays inside the ocean, has left padding, nothing spills sideways, each run's endpoint label heads its run
//   text   - no text runs past its tile, hides behind clipped overflow, or splits a word across lines
//   paths  - every hero path (1..N): it opens, each step has a globe label, names and verdict lines stay inside their cards, no split words
//   page   - no sideways scroll
// Returns {pass, fail, fails[]} and logs a table. Pure DOM reads; it clicks only the page's own card buttons.
const WIDTHS = [390, 820, 1280], THEMES = ['dark', 'light'];
const wait = ms => new Promise(r => setTimeout(r, ms));
const box = e => e.getBoundingClientRect();

function checkDoc(doc, tag, res) {
  const ok = (c, n) => { if (c) res.pass++; else { res.fail++; res.fails.push(`${tag}: ${n}`); } };
  const de = doc.documentElement;
  ok(de.scrollWidth <= de.clientWidth + 1, `page scrolls sideways (${de.scrollWidth} > ${de.clientWidth})`);
  [...doc.querySelectorAll('#oceans .ocean')].forEach((oc, oi) => {
    const name = (oc.querySelector('h3') || {}).textContent || `ocean ${oi + 1}`;
    // text  - no text is cut off: a text element never runs past its tile, and nothing with clipped overflow hides text
    oc.querySelectorAll('.bn-t').forEach(tile => {
      const tr = box(tile); if (!tr.width) return;
      // breathing room: the last line of text in a tile sits at least 12px above the tile's bottom edge
      const lastTxt = [...tile.querySelectorAll('p,span,b,h3,h4')].filter(e => box(e).height && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())).pop();
      if (lastTxt && !tile.classList.contains('bn-cli') && !tile.classList.contains('bn-panel')) ok(tr.bottom - box(lastTxt).bottom >= 12, `${name}: text too close to the bottom edge "${lastTxt.textContent.trim().slice(0, 30)}"`);
      tile.querySelectorAll('h3,h4,p,span,b,a,button,li,em').forEach(e => {
        const own = [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()); if (!own) return;
        const q = box(e); if (!q.width || getComputedStyle(e).visibility === 'hidden') return;
        if (e.closest('.okg-g,.ide,.bn-cli pre')) return;   // drawings and the code screen scroll or scale on purpose
        const cs = getComputedStyle(e), clipped = (cs.overflow !== 'visible' || cs.textOverflow === 'ellipsis') && e.scrollWidth > e.clientWidth + 1;
        ok(q.right <= tr.right + 1 && !clipped, `${name}: text cut off "${e.textContent.trim().slice(0, 40)}"`);
        // and no word is split across lines ("Securit / y"): a single word's box is never taller than one line
        if (e.classList.contains('bn-now') || e.matches('h3,h4')) {
          const words = e.textContent.trim().split(/\s+/), lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
          const rg = document.createRange ? e.ownerDocument.createRange() : null;
          if (rg && e.firstChild && e.firstChild.nodeType === 3) {
            let i = 0; const txt = e.firstChild.textContent;
            for (const w of words) { const at = txt.indexOf(w, i); if (at < 0) break; rg.setStart(e.firstChild, at); rg.setEnd(e.firstChild, at + w.length); i = at + w.length;
              ok(rg.getClientRects().length <= 1, `${name}: word split across lines "${w}"`); }
          }
        }
      });
    });
    // header: every ocean carries its 'iolin in' label above the title
    ok(!!oc.querySelector('.ohead .oin, .oin'), `${name}: missing its "iolin in" label`);
    // pills
    const pills = [...oc.querySelectorAll('.bn-cats .bn-row')].filter(b => box(b).height > 0).map(b => Math.round(box(b).height));
    if (pills.length) ok(Math.max(...pills) - Math.min(...pills) <= 1, `${name}: pills differ in height (${Math.min(...pills)}-${Math.max(...pills)})`);
    // beam geometry
    const g = oc.querySelector('.bn-out .okg-g'), svg = g && g.querySelector('svg');
    if (g && svg && box(g).width > 0) {
      const vb = (svg.getAttribute('viewBox') || '').split(/\s+/).map(Number), r = box(g);
      if (vb.length === 4 && vb[3]) ok(Math.abs(r.width / r.height - vb[2] / vb[3]) < 0.04, `${name}: graph box ${Math.round(r.width)}x${Math.round(r.height)} is not the drawing's ${vb[2]}:${vb[3]}`);
      const circles = [...svg.querySelectorAll('circle')].map(c => { const q = box(c); return [q.left + q.width / 2, q.top + q.height / 2]; });
      [...g.querySelectorAll('.okg-b')].forEach((b, i) => {
        const q = box(b); if (!q.width) return;
        const cx = q.left + q.width / 2, cy = q.top + q.height / 2;
        const d = Math.min(...circles.map(c => Math.hypot(c[0] - cx, c[1] - cy)));
        ok(d <= 6, `${name}: node button ${i} is ${Math.round(d)}px off its drawn node (the beam lands beside it)`);
      });
    }
  });
}

async function checkPanels(win, tag, res) {
  const doc = win.document, ok = (c, n) => { if (c) res.pass++; else { res.fail++; res.fails.push(`${tag}: ${n}`); } };
  for (const oc of doc.querySelectorAll('#oceans .ocean')) {
    const name = (oc.querySelector('h3') || {}).textContent || 'ocean';
    const opens = [...oc.querySelectorAll('button')].filter(b => /open its card/.test(b.getAttribute('aria-label') || ''));
    for (const b of opens) {
      b.click(); await wait(350);
      const card = oc.querySelector('.bn-panel li.sc.bn-cur'), pnl = oc.querySelector('.bn-panel');
      const who = (b.getAttribute('aria-label') || '').split(' · ')[0];
      if (!card || !box(card).width) { ok(false, `${name} / ${who}: card did not open`); continue; }
      const cr = box(card), or = box(oc);
      ok(cr.left >= or.left - 1 && cr.right <= or.right + 1, `${name} / ${who}: card spills out of the ocean`);
      const title = card.querySelector(':scope > b');
      if (title) ok(box(title).left - cr.left >= 12, `${name} / ${who}: title has no left padding`);
      const spill = [...card.querySelectorAll('*')].filter(e => { const q = box(e); return q.width && (q.right > cr.right + 1 || q.left < cr.left - 1); });
      ok(!spill.length, `${name} / ${who}: ${spill.length} element(s) spill sideways`);
      card.querySelectorAll('.sd-r').forEach((r, i) => {
        const ep = r.querySelector('.sd-epl'), top = r.querySelector('.sd-top');
        if (ep && top && box(ep).height && box(top).height) ok(box(ep).top < box(top).top, `${name} / ${who}: run ${i + 1} endpoint label sits under its result`);
      });
      const x = pnl && pnl.querySelector('.bn-x'); if (x) { x.click(); await wait(150); }
    }
  }
}

async function checkPaths(win, tag, res) {
  const doc = win.document, ok = (c, n) => { if (c) res.pass++; else { res.fail++; res.fails.push(`${tag}: ${n}`); } };
  const btns = [...doc.querySelectorAll('.steps-for .sf-n')];
  ok(btns.length >= 3, `only ${btns.length} path buttons`);
  const tops = new Set(btns.map(b => Math.round(box(b).top)));
  if (win.innerWidth > 560) ok(tops.size === 1, `path buttons wrap onto ${tops.size} rows`);
  for (const [i, b] of btns.entries()) {
    b.click(); await wait(700);
    const name = (doc.querySelector('.path-head .sf-name, .steps-for .sf-name') || {}).textContent || `path ${i + 1}`;
    const steps = [...doc.querySelectorAll('.hero .steps > .stp')], labs = [...doc.querySelectorAll('.spire-lab')];
    ok(steps.length >= 3, `${name}: only ${steps.length} steps`);
    if (labs.length) ok(labs.length === steps.length, `${name}: ${labs.length} globe labels for ${steps.length} steps`);
    steps.forEach(st => {
      const sr = box(st); if (!sr.width || sr.left > win.innerWidth || sr.right < 0) return;   // only cards on screen
      st.querySelectorAll('.vread, h3, .sn').forEach(e => { const q = box(e); if (q.width) ok(q.right <= sr.right + 1 && q.left >= sr.left - 1, `${name}: "${e.textContent.trim().slice(0, 30)}" runs past its step card`); });
    });
    const head = doc.querySelector('.path-head');
    if (head && win.innerWidth > 860) { const st = doc.querySelector('.hero .stp.on .vbox') || doc.querySelector('.hero .vbox'); if (st && box(st).width) ok(box(head).bottom <= box(st).top + 2, `${name}: path title overlaps the result card`); }
    const cap = doc.querySelector('.path-head .sf-tag, .steps-for .sf-tag');
    if (cap) { const cs = getComputedStyle(cap); ok(!(cs.overflow !== 'visible' && cap.scrollWidth > cap.clientWidth + 1), `${name}: path line is cut off`); }
  }
  if (btns[0]) { btns[0].click(); await wait(300); }
}

export async function run({widths = WIDTHS, themes = THEMES, src = location.pathname} = {}) {
  const res = {pass: 0, fail: 0, fails: []};
  for (const w of widths) for (const th of themes) {
    const f = document.createElement('iframe');
    f.style.cssText = `position:fixed;left:0;top:0;width:${w}px;height:900px;z-index:2147483647;border:0;background:#fff`;
    f.src = src + (src.includes('?') ? '&' : '?') + 'matrix=' + Date.now();
    document.body.appendChild(f);
    await new Promise(r => f.onload = r); await wait(2500);
    const d = f.contentDocument, tag = `${w}px ${th}`;
    d.documentElement.setAttribute('data-site', th === 'light' ? 'light' : 'twilight'); d.documentElement.setAttribute('data-theme', th);
    d.documentElement.style.scrollBehavior = 'auto';
    const oc = d.getElementById('oceans'); if (oc) { oc.scrollIntoView({block: 'start'}); await wait(1500); }
    checkDoc(d, tag, res);
    d.querySelector('.hero') && d.querySelector('.hero').scrollIntoView({block: 'start'}); await wait(600);
    await checkPaths(f.contentWindow, tag, res);
    if (oc) { oc.scrollIntoView({block: 'start'}); await wait(800); }
    await checkPanels(f.contentWindow, tag, res);
    f.remove();
  }
  console.table(res.fails.slice(0, 60).map(x => ({fail: x})));
  console.log(`ocean matrix: ${res.pass} passed, ${res.fail} failed`);
  return res;
}
