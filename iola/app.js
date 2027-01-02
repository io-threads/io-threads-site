{
const $ = s => document.querySelector(s), esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const P = window.PIECES, by = Object.fromEntries(P.map(p => [p.id, p])), G = window.GUIDES, LV = window.LIVE(window.DEMO), KIT = window.KIT_PREVIEWS, free = p => p.g === "Components";
const GROUPS = [["Components", "Free"], ["Diagrams", "Kit"], ["Screens", "Kit"], ["Charts", "Kit"], ["Keynotes", "Kit"], ["Atmosphere", "Kit"]], ORDER = [...G.map(g => g[0]), ...P.map(p => p.id)];
const say = t => { const e = $("#say"); e.textContent = t; e.hidden = false; clearTimeout(say.t); say.t = setTimeout(() => e.hidden = true, 1800); };
const copy = async t => { const b = document.activeElement?.tagName === "BUTTON" ? document.activeElement : null; try { await navigator.clipboard.writeText(t); if (b && !b.dataset.was) { b.dataset.was = b.textContent; b.textContent = "Copied ✓"; b.classList.add("done"); setTimeout(() => { b.textContent = b.dataset.was; delete b.dataset.was; b.classList.remove("done"); }, 1400); } else say("Copied"); } catch { say("Couldn’t copy. Select the text instead"); } };
const lum = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4).reduce((s, c, i) => s + c * [.2126, .7152, .0722][i], 0);
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };

// previews: free pieces run live, kit pieces show saved output
const states = p => p.live ? p.states : free(p) ? LV[p.id] : p.g === "Pages" ? [{ name: "Sample data" }] : KIT[p.id];
const make = (p, i, phone) => {
  const s = states(p)[i];
  if (p.g === "Pages") { const e = new Image(); e.src = `${p.id.slice(5)}-${phone ? "phone" : "desktop"}.jpg`; e.alt = `${p.n} filled with sample data`; return e; }
  if (p.g === "Diagrams") { const e = document.createElement("io-diagram"); e.setAttribute("type", p.id.slice(8)); e.data = s.data; return e; }
  if (free(p)) { const e = document.createElement(p.id); for (const [k, v] of Object.entries(s.attr || {})) e.setAttribute(k, v); if (s.data) e.data = s.data; return e; }
  const e = document.createElement("div"); e.attachShadow({ mode: "open" }).innerHTML = s.html; return e;
};
const card = id => { const p = by[id]; return `<a class="card ${p.g}" href="#${id}"><div class="v"><div class="z" data-p="${id}" inert></div></div><b>${p.n}</b><span>${p.s}</span></a>`; };
const fill = root => root.querySelectorAll("[data-p]").forEach(b => { const e = make(by[b.dataset.p], +(b.dataset.i ?? (b.dataset.p === "key-layouts" ? 4 : 0))); if (e.tagName === "IMG") e.alt = ""; b.append(e); });

const attrs = o => Object.entries(o || {}).map(([k, v]) => ` ${k}="${v}"`).join("");
const FILES = { Diagrams: "iola-diagrams.js", Components: "iothreads-ui.js", Charts: "iothreads-plates.js", Screens: "iothreads-pro-ui.js", Bridge: "iothreads-bridge.js", Atmosphere: "iothreads-atmosphere.js" };
const tagOf = p => p.g === "Charts" ? "io-plate" : p.g === "Diagrams" ? "io-diagram" : p.id, file = p => FILES[p.g];
const react = (tag, x = "") => `import { useEffect, useRef } from "react";\nimport "./${tag === "io-plate" ? FILES.Charts : tag === "io-diagram" ? FILES.Diagrams : FILES[by[tag].g]}";\n\nexport function ${tag === "io-plate" ? "Plate" : tag === "io-diagram" ? "Diagram" : by[tag].n.replace(" check", "Check")}({ data }) {\n  const el = useRef(null);\n  useEffect(() => { el.current.data = data; }, [data]);\n  return <${tag}${x} ref={el} />;\n}`;
const samples = p => {
  const tag = tagOf(p), x = p.g === "Charts" ? ` type="${p.id.slice(6)}"` : p.g === "Diagrams" ? ` type="${p.id.slice(8)}"` : "";
  return { HTML: `${p.g === "Bridge" ? `<script src="iothreads-pro-ui.js"><\/script>\n` : ""}<script src="${file(p)}"><\/script>\n<${tag}${x} id="piece"></${tag}>\n<script>\n  document.getElementById("piece").data = data;   // the shape is below\n<\/script>`, React: react(tag, x), Vue: `<${tag}${x} :data.prop="data"></${tag}>` };
};
const code = t => `<div class="code"><pre tabindex="0"><code>${esc(t)}</code></pre><div style="margin-top:8px"><button data-copy>Copy</button></div></div>`;
const table = (h, rows, raw) => `<table class="stack"><thead><tr>${h.map(x => `<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td data-l="${h[i]}">${raw ? c : esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const dd = (a, b) => `<div class="two" style="margin-top:44px"><div class="do"><h2 style="margin-top:0">Do</h2><ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div><div class="dont"><h2 style="margin-top:0">Don’t</h2><ul>${b.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div></div>`;
const T = { code, table, dd, react, card, link: id => `<a href="#${id}">${by[id].n}</a>`, list: a => `<ul style="padding-left:20px">${a.map(x => `<li>${x}</li>`).join("")}</ul>`, sw: (c, on, k) => `<span class="sw" style="background:${c}"></span>${c}${/sheet|rule/.test(k) ? "" : `<br><small>${ratio(c, on).toFixed(1)} to 1</small>`}` };

// the sidebar: collapsible sections with a line icon per topic (the pattern of Apple's design guidelines site, drawn our own way)
const ICON = { all: "M3 3h4v4H3zM9 3h4v4H9zM3 9h4v4H3zM9 9h4v4H9z", developers: "M6 4 2 8l4 4M10 4l4 4-4 4", designers: "M3 13l2-5 6-6 3 3-6 6-5 2zM9 4l3 3", color: "M8 2s-5 5.5-5 8.5a5 5 0 0 0 10 0C13 7.5 8 2 8 2z", themes: "M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2zM8 2v12", type: "M2 13 5.5 3 9 13M3.3 9.5h4.4M11 13V8.5a2 2 0 0 1 3.5-1.3M11 10.5h3.5", writing: "M3 4h10M3 8h10M3 12h6", accessibility: "M8 2.5a1 1 0 1 0 0 .1M3 6h10M8 6v3l-2.5 5M8 9l2.5 5", "choosing-a-chart": "M3 13V8M8 13V3M13 13V6M2 13.5h12", "slide-areas": "M2 3h12v8H2zM6 14h4M8 11v3", icons: "M3 3h4v4H3zM9.5 5a2 2 0 1 0 .01 0M3 10l2-1.5L7 10v3H3zM9 9h4v4H9z", motion: "M2 8h7M6 4l4 4-4 4M12 4v8", layout: "M2.5 2.5h11v11h-11zM2.5 6h11M6 6v7.5", patterns: "M3 3h4v4H3zM9 3h4v4H9zM3 9h4v4H3zM11 9v4M9 11h4",
  Components: "M8 2 14 5v6l-6 3-6-3V5zM2 5l6 3 6-3M8 8v6", Screens: "M2 3h12v10H2zM2 6h12", Charts: "M3 13V8M8 13V3M13 13V6M2 13.5h12", Keynotes: "M2 3h12v8H2zM7 5.5l2.5 1.5L7 8.5z", Diagrams: "M8 2a6 6 0 1 0 6 6M8 2v6h6", Atmosphere: "M8 2a6 6 0 1 0 0 12A6 6 0 0 0 8 2zM2 8h12M8 2c2 2 2 10 0 12M8 2c-2 2-2 10 0 12" };
const ico = k => `<svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path d="${ICON[k] || ICON.all}" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const shut = (() => { try { return new Set(JSON.parse(localStorage.getItem("iola-nav-shut") || "[]")); } catch { return new Set(); } })();
const nav = (q = "") => {
  const hit = (...w) => w.join(" ").toLowerCase().includes(q.toLowerCase().trim()), here = location.hash.slice(1) || "all";
  const a = (id, n, k) => `<a href="#${id}" ${id === here ? 'aria-current="page"' : ""}>${ico(k)}<span>${n}</span></a>`;
  const secs = ["Get started", "Foundations", "Use it well"].map(s => [s, G.filter(g => g[2] === s && hit(g[1], g[3], s)).map(g => a(g[0], g[1], g[0]))]);
  const ps = GROUPS.map(([g]) => [g, P.filter(p => p.g === g && hit(p.n, p.s, p.id, g, ...p.use)).map(p => a(p.id, p.n, g))]);
  const all = hit("Browse everything") ? a("all", "Browse everything", "all") : "";
  const list = [...secs, ...ps].filter(s => s[1].length);
  $("#nav").innerHTML = (all ? `<div class="nv-top">${all}</div>` : "") + list.map(([h, l]) => { const open = q || !shut.has(h) || l.some(x => x.includes("aria-current")); return `<details class="nv"${open ? " open" : ""} data-h="${h}"><summary><svg class="cv" viewBox="0 0 10 10" width="10" height="10" aria-hidden="true"><path d="M3 2l4 3-4 3" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>${h}</summary><div>${l.join("")}</div></details>`; }).join("") || `<p class="m" style="padding:16px 10px">Nothing matches. Try “chart”, “color” or “slide”.</p>`;
  if (!q) document.querySelectorAll("#nav details.nv").forEach(d => d.addEventListener("toggle", () => { d.open ? shut.delete(d.dataset.h) : shut.add(d.dataset.h); try { localStorage.setItem("iola-nav-shut", JSON.stringify([...shut])); } catch {} }));
};

let only = "All", dark = null, phone = false;
const home = () => {
  const show = P.filter(p => only === "All" || p.g === only || (only === "Free" && free(p)));
  $("#main").innerHTML = `<div class="hero"><div data-p="io-ocean" data-i="1" aria-hidden="true"></div><div><h1>iola</h1><p class="lead" style="margin:0 0 6px">Charts, screens, slides and backgrounds, with the words and colors that go with them.</p><p>Components are free under Apache-2.0.</p></div></div>
  <div class="links"><a href="#color">Color</a><a href="#themes">Themes</a><a href="#choosing-a-chart">Choose a chart</a><a href="#slide-areas">Slide areas</a></div>
  <div class="bar" role="group" aria-label="Filter">${["All", "Free", ...GROUPS.map(g => g[0])].map(f => `<button data-f="${f}" aria-pressed="${f === only}">${f}</button>`).join("")}</div>
  ${["Diagrams", "Charts", "Keynotes", "Atmosphere", "Components", "Screens"].map(g => [g, show.filter(p => p.g === g)]).filter(x => x[1].length).map(([g, l]) => `<h2>${g}</h2><div class="grid">${l.map(p => card(p.id)).join("")}</div>`).join("")}
  <p class="m" style="margin-top:36px">The data in every example is made up.</p>`;
  document.querySelectorAll(".grid .card").forEach((c, i) => c.style.setProperty("--i", Math.min(i, 12))); fill($("#main")); document.querySelectorAll("[data-f]").forEach(b => b.onclick = () => { only = b.dataset.f; home(); $(`[data-f="${only}"]`).focus(); });
};

// slides that share an object: it travels from its old place to its new one
const snap = r => { const a = r?.querySelector(".sc"); return a && !matchMedia("(prefers-reduced-motion:reduce)").matches ? { box: a.getBoundingClientRect(), bg: getComputedStyle(a).backgroundColor, at: new Map([...a.querySelectorAll("[data-k]")].map(e => [e.dataset.k, [e.getBoundingClientRect(), getComputedStyle(e).backgroundColor]])) } : null; };
const move = (w, r) => { const b = r.querySelector(".sc"); if (!b) return; const o = b.getBoundingClientRect(), t = { duration: 750, easing: "cubic-bezier(.4,0,.1,1)" }; b.animate([{ backgroundColor: w.bg }, {}], t);
  for (const e of b.children) { const q = w.at.get(e.dataset.k); if (!q) { e.animate([{ opacity: 0 }, { opacity: 0, offset: .45 }, {}], { duration: 900 }); continue; } const n = e.getBoundingClientRect(), tx = e.classList.contains("tx"), f = (x, y) => tx || !y ? 1 : x / y || 1; e.animate([{ transformOrigin: "0 0", transform: `translate(${q[0].x - w.box.x - n.x + o.x}px,${q[0].y - w.box.y - n.y + o.y}px) scale(${f(q[0].width, n.width)},${f(q[0].height, n.height)})`, ...(tx ? {} : { backgroundColor: q[1] }) }, { transformOrigin: "0 0", transform: "none" }], t); } };
const piece = p => {
  const S = states(p), key = p.g === "Keynotes", C = p.g === "Pages" || key ? null : samples(p); let at = 0, lang = "HTML";
  $("#main").innerHTML = `<h1>${p.n}</h1><p class="lead">${p.s}</p>${free(p) ? `<span class="tag f">Free, Apache-2.0</span>` : ""}
  <div class="stage"><div class="tools"><div role="group" aria-label="State">${key && p.id !== "key-layouts" ? `<button data-go="-1">Back</button><button data-go="1">Next</button><small id="cnt" role="status" style="align-self:center;padding-left:6px"></small>` : S.length > 1 ? S.map((s, i) => `<button data-s="${i}">${s.name}</button>`).join("") : `<small style="align-self:center;padding-left:6px">${S[0].name}</small>`}</div><div role="group" aria-label="Preview">${p.g === "Charts" || p.g === "Pages" || key || themed() ? "" : `<button data-t="light">Light</button><button data-t="dark">Dark</button>`}<button data-w>Phone width</button></div></div><div class="view ${p.g === "Charts" ? "c" : p.g === "Pages" ? "pg" : key ? "pg kn" : ""}" id="view" tabindex="0" role="group" aria-label="Preview"></div></div>
  ${key ? `<p id="sayit" style="margin-top:12px"></p><p class="m">Comes as an editable PowerPoint file, which also opens in Keynote and Google Slides, and as web slides. The PowerPoint file uses Arial${p.id === "key-layouts" ? " and native charts" : ". Shared objects glide between slides with Morph in PowerPoint, and fade in apps without it"}.</p>` : free(p) ? "" : `<p class="m" style="margin-top:8px">${p.g === "Pages" ? "A picture of the page with sample data, in the starting colors." : p.g === "Charts" ? "Charts look the same in light and dark. They change with a site theme or your own palette." : p.g === "Atmosphere" && p.id === "io-globe" ? "A still picture here. On a page it turns." : p.g === "Bridge" ? "A design template with sample data. It isn’t connected to iolin bridge, and its buttons don’t respond here." : "A finished preview, so its buttons don’t respond here."}</p>`}
  ${free(p) || p.live ? `<details style="margin-top:14px"><summary style="cursor:pointer;min-height:44px;font-weight:600;padding-top:8px">Edit the data</summary><label for="ed" class="m">Change anything. The preview updates as you type.</label><textarea id="ed" spellcheck="false"></textarea><p id="err" role="status" style="color:var(--l-no);margin-top:6px"></p></details>` : ""}
  ${dd(p.use, p.no)}
  ${C ? `<h2>Code</h2><div class="code"><div class="tools"><div role="group" aria-label="Language">${Object.keys(C).map(k => `<button data-l="${k}">${k}</button>`).join("")}</div><button id="cp">Copy</button></div><pre tabindex="0"><code id="src"></code></pre></div>` : ""}
  ${p.d?.length ? `<h2>Data</h2>${p.g === "Charts" && p.d.some(r => r[1] === "list") ? "<p>A row is <code>[label, value, text, color]</code>. Text replaces the printed value, and color is a number from the <a href=\"#color\">palette</a>. Both are optional.</p>" : ""}${table(["Field", "Type", "Needed", "What it is"], p.d)}` : ""}
  ${S[0].data && !free(p) && !p.live ? `<details style="margin-top:12px"><summary style="cursor:pointer;min-height:44px;font-weight:600;padding-top:8px">See an example</summary>${code(JSON.stringify(S[0].data, null, 2))}</details>` : ""}
  ${p.a?.length ? `<h2>${p.a.some(a => a[1] === "event") ? "Events" : "Attributes and variables"}</h2>${table(["Name", "Kind", "What it does"], p.a)}` : ""}
  ${p.x ? `<h2>Accessibility</h2><p>${p.x}</p>` : ""}
  <h2>${p.g === "Pages" ? "Made from" : "Goes with"}</h2><div class="links">${p.r.map(T.link).join("")}</div>${turn(p.id)}`;
  const isDark = () => dark ?? (document.documentElement.dataset.theme ? document.documentElement.dataset.theme === "dark" : matchMedia("(prefers-color-scheme:dark)").matches);
  const draw = () => {
    const v = $("#view"), old = key && v.firstElementChild, was = old && snap(old.shadowRoot); v.replaceChildren(make(p, at, phone)); if (was) move(was, v.firstElementChild.shadowRoot); v.classList.toggle("ph", phone); v.style.colorScheme = p.g === "Charts" || p.g === "Pages" || key || themed() ? "" : isDark() ? "dark" : "light";
    document.querySelectorAll("[data-s]").forEach(b => b.setAttribute("aria-pressed", +b.dataset.s === at)); document.querySelectorAll("[data-t]").forEach(b => b.setAttribute("aria-pressed", (b.dataset.t === "dark") === isDark())); $("[data-w]").setAttribute("aria-pressed", phone);
    if ($("#sayit")) $("#sayit").innerHTML = S[at].say ? `<b>Say:</b> ${esc(S[at].say)}` : ""; if ($("#cnt")) { $("#cnt").textContent = `${at + 1} of ${S.length}`; $('[data-go="-1"]').disabled = !at; $('[data-go="1"]').disabled = at === S.length - 1; }
  };
  const text = () => { if ($("#ed")) { $("#ed").value = S[at].data ? JSON.stringify(S[at].data, null, 2) : ""; $("#ed").disabled = !S[at].data; $("#err").textContent = S[at].data ? "" : "This state has no data to edit."; } };
  document.querySelectorAll("[data-s]").forEach(b => b.onclick = () => { at = +b.dataset.s; draw(); text(); });
  document.querySelectorAll("[data-go]").forEach(b => b.onclick = () => { at += +b.dataset.go; draw(); });
  document.querySelectorAll("[data-t]").forEach(b => b.onclick = () => { dark = b.dataset.t === "dark"; draw(); });
  $("[data-w]").onclick = () => { phone = !phone; draw(); };
  if (C) { const show = () => { $("#src").textContent = C[lang]; document.querySelectorAll("[data-l][aria-pressed],button[data-l]").forEach(b => b.setAttribute("aria-pressed", b.dataset.l === lang)); }; document.querySelectorAll("button[data-l]").forEach(b => b.onclick = () => { lang = b.dataset.l; show(); }); $("#cp").onclick = () => copy(C[lang]); show(); }
  if ($("#ed")) $("#ed").oninput = async e => {
    const el = $("#view").firstElementChild, err = $("#err"); let d;
    try { d = JSON.parse(e.target.value); } catch (x) { err.textContent = "That isn’t valid JSON yet. The preview shows your last good version."; return; }
    try { el._d = d; await el.draw(d); err.textContent = ""; } catch { err.textContent = "Something the component needs is missing. Check the Data table below."; }
  };
  draw(); text();
};
const turn = id => { const i = ORDER.indexOf(id), n = x => by[x]?.n || G.find(g => g[0] === x)?.[1], a = ORDER[i - 1], b = ORDER[i + 1]; return `<div class="pn">${a ? `<a href="#${a}">← ${n(a)}</a>` : "<span></span>"}${b ? `<a href="#${b}">${n(b)} →</a>` : ""}</div>`; };
const bar = () => { const S = window.Palette.state, b = $("#pb"), r = document.documentElement; b.hidden = !S; if (!S) { try { if (!r.dataset.ioTheme) { r.dataset.ioTheme = siteTheme() || device(); $("#th").value = siteTheme(); } } catch {} return; } b.innerHTML = `<span aria-hidden="true">${S.c.map(c => `<i style="background:${c}"></i>`).join("")}</span>Previews use your palette<a href="#color">Change it</a><button>Reset</button>`; b.querySelector("button").onclick = () => { window.Palette.set(null); document.documentElement.dataset.ioTheme = siteTheme() || device(); route(true); }; };
const themed = () => document.documentElement.dataset.ioTheme;
const device = () => matchMedia("(prefers-color-scheme: dark)").matches ? "dusk" : "light";
const setTheme = t => { const r = document.documentElement; r.dataset.ioTheme = t || device(); siteApply(t || device()); try { t ? localStorage.setItem("iot-site-theme", t) : localStorage.removeItem("iot-site-theme"); localStorage.removeItem("io-library-theme"); } catch {} $("#th").value = t || ""; if (t && window.Palette.state) window.Palette.set(null); route(true); };
const close = () => { document.body.classList.remove("open"); $("#menu").setAttribute("aria-expanded", "false"); $("#menu").textContent = "Menu"; };
const route = first => {
  let id = location.hash.slice(1) || "all";
  if (id.startsWith("palette-")) { const c = window.Palette.read(id.slice(8)); if (c.length) window.Palette.set(window.Palette.fresh(c)); location.hash = "color"; if (first !== true) return; id = "color"; }
  const g = G.find(x => x[0] === id);
  close(); $("#q").value = ""; nav();
  if (by[id]) piece(by[id]); else if (g) { $("#main").innerHTML = `<h1>${g[1]}</h1><p class="lead">${g[3]}</p>${g[4](T)}${turn(id)}`; fill($("#main")); if (id === "themes") document.querySelectorAll("[data-th]").forEach(b => { b.setAttribute("aria-pressed", siteTheme() === b.dataset.th); b.onclick = () => { setTheme(b.dataset.th); $(`[data-th="${b.dataset.th}"]`)?.focus(); }; }); if (id === "color") window.PALETTE_UI(copy, (i, n) => make(by[i], n)); if (id === "slide-areas") window.AREAS_UI?.(); if (id === "motion" && $("#mo-replay")) $("#mo-replay").onclick = () => { const d = document.querySelector(".mo-demo"), c = d.cloneNode(true); d.replaceWith(c); }; if (id === "icons") document.querySelectorAll(".ic[data-svg]").forEach(b => b.onclick = () => copy(b.dataset.svg)); } else home();
  document.querySelectorAll("[data-copy]").forEach(b => b.onclick = () => copy(b.closest(".code").querySelector("code").textContent));
  if (first !== true) { scrollTo(0, 0); $("#main").focus({ preventScroll: true }); }
  const cur = $("#nav [aria-current]"), sd = $("#side"); if (cur && id !== "all") { const y = cur.offsetTop; if (y < sd.scrollTop + 150 || y > sd.scrollTop + sd.clientHeight - 60) sd.scrollTop = y - sd.clientHeight / 2; } else sd.scrollTop = 0;
};
$("#q").oninput = e => nav(e.target.value); $("#q").onkeydown = e => { if (e.key === "Enter") { const a = $("#nav a"); if (a) location.hash = a.getAttribute("href"); } };
$("#menu").onclick = () => { const o = document.body.classList.toggle("open"); $("#menu").setAttribute("aria-expanded", o); $("#menu").textContent = o ? "Close" : "Menu"; if (o) scrollTo(0, 0); };
addEventListener("keydown", e => { if (e.key === "/" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); if (getComputedStyle($("#side")).display === "none") $("#menu").click(); $("#q").focus(); } });
addEventListener("hashchange", route); addEventListener("palette", bar); window.Palette.apply();
$("#th").onchange = e => setTheme(e.target.value);
// the site header's theme control (theme.js) sets data-site / data-theme; iola follows it, and iola's own theme buttons set it the same way
const siteApply = t => { const r = document.documentElement; if (t === "dusk") { r.removeAttribute("data-site"); r.setAttribute("data-theme", "dark"); } else if (t) { r.setAttribute("data-site", t); r.setAttribute("data-theme", t === "twilight" ? "dark" : "light"); } document.querySelectorAll(".envtog.site .eopts button").forEach(b => b.setAttribute("aria-pressed", b.getAttribute("data-t") === t ? "true" : "false")); };
new MutationObserver(() => { const r = document.documentElement, t = r.hasAttribute("data-site") ? r.getAttribute("data-site") : r.getAttribute("data-theme") === "dark" ? "dusk" : "light"; if (!window.Palette.state && r.dataset.ioTheme !== t) { r.dataset.ioTheme = t; $("#th").value = siteTheme(); route(true); } }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-site", "data-theme"] });
// the theme is the visitor's io-threads.com choice (theme.js key "iot-site-theme"); Auto = no choice, and follows the device like the rest of the site
const siteTheme = () => { try { const t = localStorage.getItem("iot-site-theme") || localStorage.getItem("io-library-theme"); return window.THEMES.some(x => x[0] === t) ? t : ""; } catch { return ""; } };
{ const t = siteTheme(); if (!window.Palette.state) document.documentElement.dataset.ioTheme = t || device(); }
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (!siteTheme() && !window.Palette.state) { document.documentElement.dataset.ioTheme = device(); route(true); } });
addEventListener("storage", e => { if (e.key === "iot-site-theme") { const t = siteTheme(), r = document.documentElement; r.dataset.ioTheme = t || device(); $("#th").value = t; route(true); } }); $("#th").value = siteTheme(); route(true);
}
