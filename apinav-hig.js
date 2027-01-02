/* iolin API sidebar, in the same style as the iola sidebar (operator 01-02: "change the iolin api sidebar so it has the same style"):
   collapsible sections with a chevron, a line icon per link, tighter rows, a tinted current link that follows the section in view.
   Runs right after nav.apinav-src, before the phone contents dialog copies it, so both get the same look. */
(function () {
  var here0 = function () { return location.pathname.split("/").pop() || "index.html"; };
  var nav = document.querySelector("nav.apinav-src"); if (!nav || nav.hasAttribute("data-hig")) return; nav.setAttribute("data-hig", "");
  var P = { grid: "M3 3h4v4H3zM9 3h4v4H9zM3 9h4v4H3zM9 9h4v4H9z", play: "M5 3.5v9l7-4.5z", up: "M4 12 12 4M6 4h6v6", key: "M10.5 2.5a3 3 0 1 1-2.6 4.5L3 12v1.5h1.5v-1.5H6V11l1.9-1.9", tag: "M2.5 8.5V3h5.5l5.5 5.5-5.5 5.5z", book: "M3 3h4a1.5 1.5 0 0 1 1.5 1.5V13A1.5 1.5 0 0 0 7 12H3zM13 3H9.5A1.5 1.5 0 0 0 8 4.5V13a1.5 1.5 0 0 1 1.5-1H13z", host: "M2.5 3h11v4h-11zM2.5 9h11v4h-11zM5 5h.01M5 11h.01" };
  var pick = function (a) { var t = a.textContent.toLowerCase(), h = a.getAttribute("href") || "";
    if (/industr/.test(t)) return "grid"; if (/first call/.test(t)) return "play"; if (/ship/.test(t)) return "up"; if (/key|base url/.test(t)) return "key"; if (/plan/.test(t)) return "tag"; if (/host/.test(t) || /cli/.test(h)) return "host"; return "book"; };
  var ico = function (k) { return '<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><path d="' + P[k] + '" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'; };
  var shut = []; try { shut = JSON.parse(localStorage.getItem("apinav-shut2") || "[]"); } catch (e) {}
  [].forEach.call(nav.children, function (g) {
    var head = g.querySelector(":scope > span"); if (!head) return;
    var d = document.createElement("details"), s = document.createElement("summary"), name = head.textContent.trim();
    d.className = "ah-g"; if (shut.indexOf(name) < 0) d.open = true;
    s.innerHTML = '<svg class="ah-cv" viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M3 2l4 3-4 3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    s.appendChild(document.createTextNode(name)); d.appendChild(s);
    var box = document.createElement("div"); box.className = "ah-l";
    [].slice.call(g.querySelectorAll(":scope > a")).forEach(function (a) { a.removeAttribute("style"); var m = a.querySelector("span:not([aria-hidden])");
      if (m && /^(GET|POST|PUT|DELETE)$/.test(m.textContent.trim())) { m.removeAttribute("style"); m.className = "ah-m"; }
      else a.insertAdjacentHTML("afterbegin", ico(pick(a)));
      box.appendChild(a); });
    d.appendChild(box); g.replaceWith(d);
    // remember only what the visitor clicks (the page itself opens and closes details for its phone menu)
    s.addEventListener("click", function () { setTimeout(function () { var i = shut.indexOf(name); if (d.open && i >= 0) shut.splice(i, 1); else if (!d.open && i < 0) shut.push(name); try { localStorage.setItem("apinav-shut2", JSON.stringify(shut)); } catch (e) {} }, 0); });
  });
  var top = document.createElement("div"); top.className = "ah-hd";
  top.innerHTML = '<a class="ah-br" href="' + (here0() === "api.html" ? "sample-report.html" : "#top") + '">iolin API</a><small class="ah-sub">Checks, docs and the host</small>'
    + '<div class="ah-srch"><svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><circle cx="7" cy="7" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="m10.5 10.5 3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg><input type="search" placeholder="Search" aria-label="Search the API pages" autocomplete="off"><kbd aria-hidden="true">/</kbd></div>';
  nav.insertBefore(top, nav.firstChild);
  // live status under the title: the production health check answers io-threads.com; anywhere else it's a plain link
  var stl = document.createElement("a"); stl.className = "ah-st"; stl.href = "status.html"; stl.innerHTML = '<i aria-hidden="true"></i><span>Service status</span>'; top.insertBefore(stl, top.querySelector(".ah-srch"));
  fetch("https://tckvatqkjfrvavleunzk.supabase.co/functions/v1/health", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (j) { stl.classList.add(j && j.ok ? "ok" : "bad"); stl.querySelector("span").textContent = j && j.ok ? "API answering now" : "API has a problem: see status"; }).catch(function () {});
  var q = top.querySelector("input");
  q.addEventListener("input", function () { var w = q.value.toLowerCase().trim(); [].forEach.call(nav.querySelectorAll(".ah-g"), function (g) { var any = false; [].forEach.call(g.querySelectorAll(".ah-l a"), function (a) { var hit = !w || a.textContent.toLowerCase().indexOf(w) >= 0 || g.querySelector("summary").textContent.toLowerCase().indexOf(w) >= 0; a.hidden = !hit; any = any || hit; }); g.hidden = !any; if (w && any) g.open = true; }); });
  addEventListener("keydown", function (e) { if (e.key === "/" && !/INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "") && q.offsetParent) { e.preventDefault(); q.focus(); } });
  var css = document.createElement("style"); css.id = "apinav-hig-css";
  css.textContent = "nav.apinav-src{position:sticky!important;top:var(--ah-top,64px);align-self:flex-start!important;height:calc(100dvh - var(--ah-top,64px));overflow-y:auto;overscroll-behavior:contain;scrollbar-width:thin}"
    + ".ah-g{border:0!important;padding:0!important;margin:0!important}.ah-g>summary::after{content:none!important;display:none!important}.ah-g>summary{justify-content:flex-start!important;text-align:left!important;border:0!important;margin:0!important}"
    + "nav.apinav-src{gap:6px!important;padding:22px 12px!important;background:color-mix(in oklch,var(--paper) 94%,var(--ink) 6%)}"
    + "nav.apinav-src,nav.apinav-src .ah-l a,.apinav-dlg .ah-l a{font-family:'Schibsted Grotesk','Helvetica Neue',Arial,sans-serif!important}"
    + ".ah-hd{display:grid;gap:2px;padding:0 0 10px}.ah-br{font:700 20px/1.2 'Schibsted Grotesk','Helvetica Neue',Arial,sans-serif;letter-spacing:-.01em;color:var(--ink);text-decoration:none;padding:4px 10px 0}.ah-sub{font:400 13px/1.4 'Schibsted Grotesk',sans-serif;color:var(--muted);padding:0 10px 12px}"
    + ".ah-st{display:flex;align-items:center;gap:8px;padding:0 10px 12px;font-size:12.5px;color:var(--muted);text-decoration:none}.ah-st i{width:8px;height:8px;border-radius:50%;background:var(--rule)}.ah-st.ok i{background:#3FB27F}.ah-st.bad i{background:#E5484D}.ah-st:hover span{text-decoration:underline}"
    + ".ah-srch{position:relative;display:flex;align-items:center}.ah-srch svg{position:absolute;left:10px;color:var(--muted);pointer-events:none}.ah-srch kbd{position:absolute;right:8px;font:12px ui-monospace,Menlo,monospace;color:var(--muted);border:1px solid var(--rule);border-radius:5px;padding:0 6px;line-height:18px}"
    + ".ah-srch input{width:100%;min-height:36px;padding:0 30px 0 32px;border:1px solid var(--rule);border-radius:8px;background:color-mix(in oklch,var(--paper) 80%,var(--ink) 4%);color:var(--ink);font:400 15px/1 'Schibsted Grotesk',sans-serif}.ah-srch input:focus-visible{outline:2px solid var(--accent);outline-offset:1px}"
    + ".ah-g>summary{list-style:none;display:flex;align-items:center;gap:6px;min-height:30px;padding:2px 8px;border-radius:6px;font:600 12px/1.2 'Schibsted Grotesk','Helvetica Neue',Arial,sans-serif;letter-spacing:.04em;text-transform:uppercase;color:var(--muted);cursor:pointer;user-select:none}"
    + ".ah-g>summary::-webkit-details-marker{display:none}.ah-g>summary:hover{color:var(--ink)}.ah-cv{transition:transform .18s ease}.ah-g[open]>summary .ah-cv{transform:rotate(90deg)}"
    + ".ah-l{display:grid;gap:1px;margin:2px 0 10px}.ah-l a{display:flex;align-items:center;gap:10px;min-height:32px;padding:4px 10px 4px 24px;border-radius:7px;font-size:14.5px;font-weight:400;line-height:1.3;color:var(--ink);text-decoration:none}"
    + ".ah-l a svg{flex:none;color:var(--muted)}.ah-l a:hover{background:color-mix(in oklch,var(--ink) 7%,transparent)}"
    + ".ah-l a[aria-current]{background:color-mix(in oklch,var(--accent) 16%,transparent);font-weight:600}.ah-l a[aria-current] svg{color:var(--accent)}"
    + ".ah-m{flex:none;min-width:38px;text-align:center;font:600 10px/1 'IBM Plex Mono',ui-monospace,monospace;letter-spacing:.04em;padding:3px 5px;border-radius:5px;border:1px solid var(--rule);color:var(--muted)}"
    + ".ah-l a[aria-current] .ah-m{border-color:var(--accent);color:var(--ink)}@media(pointer:coarse){.ah-l a{min-height:44px}.ah-g>summary{min-height:40px}}"
    + "@media(prefers-reduced-motion:reduce){.ah-cv{transition:none}}";
  document.head.appendChild(css);
  var hdr = document.querySelector("header.top"), setTop = function () { document.documentElement.style.setProperty("--ah-top", ((hdr && hdr.offsetHeight) || 64) + "px"); };
  setTop(); if (hdr && "ResizeObserver" in window) new ResizeObserver(setTop).observe(hdr);
  // the section holding the page you're on is always open
  var openCur = function () { var a = nav.querySelector(".ah-l a[aria-current]"), g = a && a.closest(".ah-g"); if (g && !g.open) g.open = true; if (a) { var r = a.getBoundingClientRect(), n = nav.getBoundingClientRect(); if (r.top < n.top + 120 || r.bottom > n.bottom - 20) nav.scrollTop += r.top - n.top - 160; } };
  new MutationObserver(openCur).observe(nav, { subtree: true, attributes: true, attributeFilter: ["aria-current"] });
  // the current link follows the section in view (links to this page's sections only)
  var here = location.pathname.split("/").pop() || "index.html", links = [].slice.call(document.querySelectorAll(".ah-l a")).filter(function (a) { var h = a.getAttribute("href") || ""; return h.charAt(0) === "#" || h.split("#")[0] === here; });
  var mark = function (id) { [].forEach.call(document.querySelectorAll(".ah-l a"), function (a) { var h = (a.getAttribute("href") || "").split("#"); var on = (h[0] === "" || h[0] === here) && h[1] === id; if (on) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current"); }); };
  var ids = links.map(function (a) { return (a.getAttribute("href") || "").split("#")[1]; }).filter(Boolean), seen = {};
  if ("IntersectionObserver" in window && ids.length) { var io = new IntersectionObserver(function (es) { es.forEach(function (e) { seen[e.target.id] = e.isIntersecting ? e.boundingClientRect.top : undefined; }); var best = ids.filter(function (i) { return seen[i] !== undefined; })[0]; if (best) mark(best); }, { rootMargin: "-20% 0px -70% 0px" });
    ids.forEach(function (i) { var el = document.getElementById(i); if (el) io.observe(el); }); }
  if (location.hash) mark(location.hash.slice(1)); else if (ids[0]) mark(ids[0]);
})();
