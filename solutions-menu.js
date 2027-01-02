/* Solutions menu in the site header (operator 01-02: "a solutions page with a drop down"). The nav has a plain
   <a href="…solutions/">Solutions</a> that works without this file; this turns it into a button that opens a two-column
   panel (by use case, by industry). Opens on click, and on hover with a fine pointer; Escape or a click outside closes it.
   MENU is written by tools/build_solutions.py from solutions-data.json. */
(function () {
  var MENU = {"use": [{"slug": "agents-at-work", "icon": "people", "menu": "Agents inside your company", "line": "See every agent your teams run"}, {"slug": "release-gates", "icon": "gate", "menu": "Release gates in CI", "line": "Ship a model or agent on checks you can show"}, {"slug": "claim-checks", "icon": "check", "menu": "Check a claim before a deal", "line": "Answer “who checked this?” with a written verdict"}], "industry": [{"slug": "technology-ai", "icon": "chip", "menu": "Technology and AI", "line": "AI products, agents, infrastructure and research"}, {"slug": "regulated-financial", "icon": "bank", "menu": "Regulated and financial", "line": "Wealth, fintech, health tech, insurance and energy"}, {"slug": "growth-media", "icon": "spark", "menu": "Growth, media and production", "line": "AI launches, studios, archives, creators and events"}, {"slug": "hardware-devices", "icon": "robot", "menu": "Hardware, robotics and devices", "line": "Robots, drones, medical and industrial devices"}, {"slug": "agents-in-the-business", "icon": "desk", "menu": "Companies running agents", "line": "Support, hiring, IT and back-office agents"}], "icons": {"people": "M8 2.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 13.5c.7-2.5 2.7-3.8 5-3.8s4.3 1.3 5 3.8", "gate": "M2.5 13.5V4M13.5 13.5V4M2.5 6h11M5 6v7.5M8 6v7.5M11 6v7.5", "check": "M4 8.5 7 11.5l5-7M8 1.5l5.5 2v4c0 3.2-2.3 6-5.5 7-3.2-1-5.5-3.8-5.5-7v-4z", "chip": "M4.5 4.5h7v7h-7zM6.5 2v2.5M9.5 2v2.5M6.5 11.5V14M9.5 11.5V14M2 6.5h2.5M2 9.5h2.5M11.5 6.5H14M11.5 9.5H14", "bank": "M2 6 8 2.5 14 6M3 6v6M6 6v6M10 6v6M13 6v6M2 13.5h12", "spark": "M8 2v3M8 11v3M2 8h3M11 8h3M4 4l2 2M10 10l2 2M12 4l-2 2M6 10l-2 2", "robot": "M4 6h8v6.5H4zM8 3v3M6 9h.01M10 9h.01M2.5 8.5v2M13.5 8.5v2", "desk": "M2 7h12M3.5 7v6.5M12.5 7v6.5M5.5 4h5v3h-5z"}}; // generated
  var P = MENU.icons || {};
  P.doc = P.doc || "M4 2h6l3 3v9H4zM10 2v3h3M6 8h5M6 10.5h5"; P.term = "M2.5 3.5h11v9h-11zM5 7l2 1.5L5 10M8.5 10h3"; P.plug = "M6 2v3M10 2v3M4.5 5h7v2.5a3.5 3.5 0 0 1-7 0zM8 11v3";
  P.stage1 = "M3 13V9M8 13V6M13 13V3"; P.receipt = "M4 2h8v12l-2-1.2L8 14l-2-1.2L4 14zM6 5.5h4M6 8h4"; P.thread = "M3 4h10M3 8h7M3 12h4";
  P.lib = "M3 3h4v4H3zM9 3h4v4H9zM3 9h4v4H3zM9 9h4v4H9z"; P.feed = "M3 12.5a.5.5 0 1 0 0 .1M3 8a5 5 0 0 1 5 5M3 3a10 10 0 0 1 10 10"; P.hist = "M8 3.5A4.5 4.5 0 1 1 3.5 8M8 5.5V8l2 1.5M3.5 3.5V6H6";
  var ico = function (k) { return P[k] ? '<svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true"><path d="' + P[k] + '" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>' : ""; };
  var css = false;
  function addCss() { if (css) return; css = true; var st = document.createElement("style"); st.id = "sm-css";
    st.textContent = ".sm{position:relative;display:inline-flex}.sm-b{all:unset;cursor:pointer;display:inline-flex;align-items:center;gap:5px;font:500 .95rem/1 var(--f-display,inherit);color:var(--muted);padding-block:6px}.sm-b:hover,.sm-b[aria-expanded=true],.sm-b[data-current]{color:var(--ink)}"
      + ".sm-b[data-current]{box-shadow:inset 0 -2px 0 var(--accent)}.sm-b svg{transition:transform .18s}.sm-b[aria-expanded=true] svg{transform:rotate(180deg)}.sm-b:focus-visible{outline:2px solid var(--ring,var(--accent));outline-offset:3px;border-radius:4px}"
      + ".sm-p{position:absolute;top:calc(100% + 12px);left:50%;translate:-50% 0;z-index:90;display:grid;box-sizing:border-box;gap:6px 18px;padding:16px;border:1px solid var(--rule);border-radius:14px;background:var(--paper);box-shadow:0 18px 44px -18px rgba(0,0,0,.45);font-family:var(--f-display,inherit);text-align:left}"
      + ".sm-p[hidden]{display:none}.sm-c{min-width:0}.sm-c+.sm-c{border-left:1px solid var(--rule);padding-left:18px}.sm-c p{margin:0 0 6px;padding:0 10px;font:600 12px/1.2 var(--f-display,inherit);letter-spacing:.04em;text-transform:uppercase;color:var(--muted)}"
      + ".sm-i{display:flex;gap:12px;align-items:flex-start;padding:10px;border-radius:9px;text-decoration:none;color:var(--ink)!important;box-shadow:none!important}.sm-i:hover,.sm-i:focus-visible{background:color-mix(in oklch,var(--ink) 7%,transparent)}.sm-i svg{flex:none;margin-top:2px;color:var(--accent)}"
      + ".sm-i b{display:block;font-weight:600;font-size:.95rem;line-height:1.3;white-space:normal}.sm-i small{display:block;color:var(--muted);font-size:.82rem;line-height:1.35;margin-top:2px}.sm-plain .sm-i{padding:8px 10px}.sm-plain .sm-i b{font-weight:500}"
      + ".sm-all{grid-column:1/-1;justify-self:end;font-size:.9rem;padding:6px 10px;color:var(--accent)!important;box-shadow:none!important}"
      + "@media(max-width:760px){.sm-p{position:fixed;left:16px;right:16px;top:64px;translate:none;width:auto!important;grid-template-columns:minmax(0,1fr)!important;max-height:calc(100dvh - 80px);overflow:auto}.sm-c+.sm-c{border-left:0;padding-left:0;border-top:1px solid var(--rule);padding-top:8px}}@media(prefers-reduced-motion:reduce){.sm-b svg{transition:none}}";
    document.head.appendChild(st); }
  // one header menu: the link stays as the no-JavaScript fallback and becomes a button over a panel of columns
  function menu(link, name, cols, all, width) {
    if (!link) return; addCss();
    var base = link.getAttribute("href").replace(/[^/]*$/, "").replace(/#.*$/, ""), up = (link.getAttribute("href").match(/^(\.\.\/)+/) || [""])[0];
    var href = function (h) { return /^https?:/.test(h) ? h : up + h; };
    var item = function (x) { return '<a class="sm-i" href="' + href(x.href) + '">' + ico(x.icon) + '<span><b>' + x.t + '</b>' + (x.line ? '<small>' + x.line + '</small>' : '') + '</span></a>'; };
    var wrap = document.createElement("span"); wrap.className = "sm";
    var btn = document.createElement("button"); btn.type = "button"; btn.className = "sm-b"; btn.setAttribute("aria-expanded", "false");
    btn.innerHTML = name + '<svg viewBox="0 0 10 10" width="9" height="9" aria-hidden="true"><path d="M2 3.5 5 6.5 8 3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    if (link.getAttribute("aria-current")) btn.setAttribute("data-current", "");
    var panel = document.createElement("div"); panel.className = "sm-p"; panel.hidden = true; panel.id = "sm-" + name.toLowerCase(); btn.setAttribute("aria-controls", panel.id);
    panel.style.width = "min(" + width + "px,calc(100vw - 32px))"; panel.style.gridTemplateColumns = "repeat(" + cols.length + ",minmax(0,1fr))";
    panel.innerHTML = cols.map(function (c) { return '<div class="sm-c' + (c.plain ? ' sm-plain' : '') + '"><p>' + c.title + '</p>' + c.items.map(item).join("") + '</div>'; }).join("") + (all ? '<a class="sm-all" href="' + href(all[0]) + '">' + all[1] + ' <span aria-hidden="true">→</span></a>' : "");
    wrap.appendChild(btn); wrap.appendChild(panel); link.replaceWith(wrap);
    var open = function (o) { if (o) document.querySelectorAll(".sm-p").forEach(function (q) { if (q !== panel && !q.hidden) { q.hidden = true; q.previousSibling.setAttribute("aria-expanded", "false"); } });
      panel.hidden = !o; btn.setAttribute("aria-expanded", String(o)); if (!o || innerWidth <= 760) return;
      panel.style.translate = ""; var r = panel.getBoundingClientRect(), dx = Math.min(0, innerWidth - 16 - r.right) + Math.max(0, 16 - r.left); if (dx) panel.style.translate = "calc(-50% + " + dx + "px) 0"; };
    btn.addEventListener("click", function (e) { e.stopPropagation(); open(panel.hidden); });
    document.addEventListener("click", function (e) { if (!wrap.contains(e.target)) open(false); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !panel.hidden) { open(false); btn.focus(); } });
    if (matchMedia("(hover:hover) and (pointer:fine)").matches) { var t; wrap.addEventListener("mouseenter", function () { clearTimeout(t); open(true); }); wrap.addEventListener("mouseleave", function () { t = setTimeout(function () { open(false); }, 180); }); }
  }
  var nav = document.querySelector("header.top nav.nav"); if (!nav) return;
  var sol = nav.querySelector('a[href$="solutions/"]');
  if (sol && MENU.use) { var sb = sol.getAttribute("href"), sup = sb.replace(/solutions\/$/, "");
    var map = function (x) { return { href: "solutions/" + x.slug + ".html", icon: x.icon, t: x.menu, line: x.line }; };
    menu(sol, "Solutions", [{ title: "By use case", items: MENU.use.map(map) }, { title: "By industry", items: MENU.industry.map(map) }], ["solutions/", "All solutions"], 620); }
  var res = [].filter.call(nav.querySelectorAll("a"), function (a) { return a.textContent.trim() === "Resources"; })[0];
  if (res) { var rh = res.getAttribute("href"); if (rh === "./") res.setAttribute("href", "../iola/");
    if (/\/iola\//.test(location.pathname)) res.setAttribute("aria-current", "page");
    menu(res, "Resources", [
      { title: "Products", items: [{ href: "iola/", icon: "lib", t: "iola", line: "The design library" }, { href: "iolin/", icon: "term", t: "iolin", line: "Run and check agents in the browser" }, { href: "verify/", icon: "receipt", t: "Check a receipt", line: "Verify a signed receipt yourself" }] },
      { title: "Learn", plain: true, items: [{ href: "api.html#h-versions", t: "Changelog" }, { href: "security.html", t: "Security and data" }, { href: "status.html", t: "Service status" }, { href: "sample-report.html", t: "Sample report" }] },
      { title: "Build", plain: true, items: [{ href: "iola/#key-layouts", t: "Slide templates" }, { href: "iola/#diagram-cycle", t: "Diagrams" }, { href: "iola/#slide-areas", t: "Slide areas" }, { href: "iola/#color", t: "Color and theming" }] },
      { title: "Company", plain: true, items: [{ href: "about.html", t: "About" }, { href: "contact.html", t: "Contact" }, { href: "pricing.html", t: "Pricing" }] }
    ], null, 900); }
  var dev = [].filter.call(nav.querySelectorAll("a"), function (a) { return a.textContent.trim() === "Developers"; })[0];
  if (dev) { var dh = dev.getAttribute("href"); if (dh.charAt(0) === "#") dev.setAttribute("href", (location.pathname.indexOf("/verify/") >= 0 ? "../" : "") + "sample-report.html");
    if (/(^|\/)(api|sample-report)\.html$/.test(location.pathname)) dev.setAttribute("aria-current", "page");
    menu(dev, "Developers", [
      { title: "Where to start", plain: true, items: [{ href: "api.html", t: "API docs" }, { href: "api.html#h-start", t: "Your first call" }, { href: "api.html#iolin-cli", t: "iolin command" }, { href: "api.html#mcp", t: "MCP feed" }, { href: "api.html#ci-gate", t: "Gate a release in CI" }] },
      { title: "Checks", items: [{ href: "api.html#pretrain", icon: "stage1", t: "Pre-train", line: "Leaked test items, data checks" }, { href: "api.html#intratrain", icon: "stage1", t: "Intra-train", line: "Scores by checkpoint" }, { href: "api.html#forwardtrain", icon: "stage1", t: "Forward-train", line: "Go/no-go against your gates" }, { href: "api.html#receipts-check", icon: "receipt", t: "Receipts check", line: "Check a signed receipt" }, { href: "api.html#threads", icon: "thread", t: "Threads", line: "Usage and model history" }] },
      { title: "Build", items: [{ href: "iola/", icon: "lib", t: "iola", line: "The design library" }, { href: "api.html#benchmarks", icon: "feed", t: "Benchmarks feed", line: "Leaderboards as data" }, { href: "sample-report.html", icon: "doc", t: "Checks by industry", line: "A sample report" }, { href: "api.html#h-versions", icon: "hist", t: "Versions and changes", line: "What changed, and when" }] }
    ], ["api.html", "Read the API docs"], 860); }
})();
