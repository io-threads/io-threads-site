/* Site search (operator 01-02): the magnifier in the header, or ⌘K / Ctrl K, opens a dialog over search-index.json
   (built by tools/build_search_index.py). Pages, API docs pages, solutions and iola pieces; arrow keys and Enter to open. */
(function () {
  var btn = document.querySelector("header.top .site-search"); if (!btn) return;
  btn.hidden = false;
  var base = (document.querySelector('header.top nav.nav a[href$="pricing.html"]') || {}).getAttribute ? document.querySelector('header.top nav.nav a[href$="pricing.html"]').getAttribute("href").replace(/pricing\.html$/, "") : "";
  var idx = null, dlg = null, sel = 0, hits = [];
  var esc = function (v) { return String(v).replace(/[&<>"']/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); };
  var st = document.createElement("style"); st.id = "site-search-css";
  st.textContent = ".site-search{all:unset;cursor:pointer;display:inline-grid;place-items:center;width:34px;height:34px;border-radius:9px;color:var(--muted)}.site-search:hover{color:var(--ink);background:color-mix(in oklch,var(--ink) 7%,transparent)}.site-search:focus-visible{outline:2px solid var(--ring,var(--accent));outline-offset:2px}"
    + ".ss-d{padding:0;border:1px solid var(--rule);border-radius:16px;background:var(--paper);color:var(--ink);width:min(640px,calc(100vw - 32px));max-height:min(620px,calc(100dvh - 80px));margin:10vh auto auto;box-shadow:0 30px 70px -30px rgba(0,0,0,.55);font-family:var(--f-display,inherit)}.ss-d::backdrop{background:rgba(0,0,0,.35)}"
    + ".ss-h{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--rule)}.ss-h input{all:unset;flex:1;font-size:1.05rem}.ss-h kbd{font:12px ui-monospace,Menlo,monospace;color:var(--muted);border:1px solid var(--rule);border-radius:5px;padding:1px 6px}"
    + ".ss-l{list-style:none;margin:0;padding:8px;overflow:auto;max-height:calc(min(620px,100dvh - 80px) - 60px)}.ss-l a{display:grid;gap:2px;padding:10px 12px;border-radius:10px;text-decoration:none;color:var(--ink)}.ss-l a[aria-selected=true],.ss-l a:hover{background:color-mix(in oklch,var(--accent) 14%,transparent)}"
    + ".ss-l b{font-weight:600}.ss-l small{color:var(--muted);font-size:.82rem}.ss-l .ss-s{font-size:.72rem;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--accent)}.ss-e{padding:22px 16px;color:var(--muted)}";
  document.head.appendChild(st);
  var load = function () { if (idx) return Promise.resolve(idx); return fetch(base + "search-index.json").then(function (r) { return r.json(); }).then(function (j) { idx = j; return j; }).catch(function () { idx = []; return idx; }); };
  var score = function (e, q) { var t = e.t.toLowerCase(), d = (e.d + " " + e.s).toLowerCase(), s = 0; for (var i = 0; i < q.length; i++) { var w = q[i]; if (t.indexOf(w) === 0) s += 6; else if (t.indexOf(w) >= 0) s += 4; else if (d.indexOf(w) >= 0) s += 1; else return 0; } return s; };
  var draw = function () {
    var q = dlg.querySelector("input").value.toLowerCase().trim().split(/\s+/).filter(Boolean), list = dlg.querySelector(".ss-l");
    hits = q.length ? idx.map(function (e) { return [score(e, q), e]; }).filter(function (x) { return x[0]; }).sort(function (a, b) { return b[0] - a[0]; }).slice(0, 12).map(function (x) { return x[1]; }) : idx.filter(function (e) { return e.s === "Pages"; }).slice(0, 8);
    sel = 0;
    list.innerHTML = hits.length ? hits.map(function (e, i) { return '<li><a href="' + base + e.u + '" aria-selected="' + (i === sel) + '"><span class="ss-s">' + esc(e.s) + '</span><b>' + esc(e.t) + '</b>' + (e.d ? '<small>' + esc(e.d.slice(0, 120)) + '</small>' : '') + '</a></li>'; }).join("") : '<li class="ss-e">Nothing matches. Try “receipts”, “pricing” or “diagram”.</li>';
  };
  var mark = function () { dlg.querySelectorAll(".ss-l a").forEach(function (a, i) { a.setAttribute("aria-selected", String(i === sel)); if (i === sel) a.scrollIntoView({ block: "nearest" }); }); };
  var open = function () {
    if (!dlg) { dlg = document.createElement("dialog"); dlg.className = "ss-d"; dlg.setAttribute("aria-label", "Search the site");
      dlg.innerHTML = '<div class="ss-h"><svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="m10.5 10.5 3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg><input type="search" placeholder="Search pages, docs and iola" aria-label="Search the site" autocomplete="off"><kbd>esc</kbd></div><ul class="ss-l" role="listbox"></ul>';
      document.body.appendChild(dlg);
      var inp = dlg.querySelector("input"); inp.addEventListener("input", draw);
      inp.addEventListener("keydown", function (e) { if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(sel + 1, hits.length - 1); mark(); } else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(sel - 1, 0); mark(); } else if (e.key === "Enter" && hits[sel]) { e.preventDefault(); location.href = base + hits[sel].u; dlg.close(); } });
      dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
    }
    load().then(function () { dlg.showModal(); dlg.querySelector("input").value = ""; draw(); dlg.querySelector("input").focus(); });
  };
  btn.addEventListener("click", open);
  addEventListener("keydown", function (e) { if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); open(); } });
})();
