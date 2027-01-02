{
const $ = s => document.querySelector(s), esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const P = window.PIECES, by = Object.fromEntries(P.map(p => [p.id, p])), G = window.GUIDES, LV = window.LIVE(window.DEMO), KIT = window.KIT_PREVIEWS, free = p => p.g === "Components";
const GROUPS = [["Components", "Free"], ["Screens", "Kit"], ["Charts", "Kit"], ["Pages", "Kit"], ["Bridge", "Kit"], ["Keynotes", "Kit"], ["Atmosphere", "Kit"]], ORDER = [...G.map(g => g[0]), ...P.map(p => p.id)];
const say = t => { const e = $("#say"); e.textContent = t; e.hidden = false; clearTimeout(say.t); say.t = setTimeout(() => e.hidden = true, 1800); };
const copy = async t => { try { await navigator.clipboard.writeText(t); say("Copied"); } catch { say("Couldn’t copy. Select the text instead"); } };
const lum = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4).reduce((s, c, i) => s + c * [.2126, .7152, .0722][i], 0);
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };

// previews: free pieces run live, kit pieces show saved output
const states = p => free(p) ? LV[p.id] : p.g === "Pages" ? [{ name: "Sample data" }] : KIT[p.id];
const make = (p, i, phone) => {
  const s = states(p)[i];
  if (p.g === "Pages") { const e = new Image(); e.src = `${p.id.slice(5)}-${phone ? "phone" : "desktop"}.jpg`; e.alt = `${p.n} filled with sample data`; return e; }
  if (free(p)) { const e = document.createElement(p.id); for (const [k, v] of Object.entries(s.attr || {})) e.setAttribute(k, v); if (s.data) e.data = s.data; return e; }
  const e = document.createElement("div"); e.attachShadow({ mode: "open" }).innerHTML = s.html; return e;
};
const card = id => { const p = by[id]; return `<a class="card ${p.g}" href="#${id}"><div class="v"><div class="z" data-p="${id}" inert></div></div><b>${p.n}</b><span>${p.s}</span></a>`; };
const fill = root => root.querySelectorAll("[data-p]").forEach(b => { const e = make(by[b.dataset.p], +(b.dataset.i ?? (b.dataset.p === "key-layouts" ? 4 : 0))); if (e.tagName === "IMG") e.alt = ""; b.append(e); });

const attrs = o => Object.entries(o || {}).map(([k, v]) => ` ${k}="${v}"`).join("");
const FILES = { Components: "iothreads-ui.js", Charts: "iothreads-plates.js", Screens: "iothreads-pro-ui.js", Bridge: "iothreads-bridge.js", Atmosphere: "iothreads-atmosphere.js" };
const tagOf = p => p.g === "Charts" ? "io-plate" : p.id, file = p => FILES[p.g];
const react = (tag, x = "") => `import { useEffect, useRef } from "react";\nimport "./${tag === "io-plate" ? FILES.Charts : FILES[by[tag].g]}";\n\nexport function ${tag === "io-plate" ? "Plate" : by[tag].n.replace(" check", "Check")}({ data }) {\n  const el = useRef(null);\n  useEffect(() => { el.current.data = data; }, [data]);\n  return <${tag}${x} ref={el} />;\n}`;
const samples = p => {
  const tag = tagOf(p), x = p.g === "Charts" ? ` type="${p.id.slice(6)}"` : "";
  if (p.id === "io-verdict") return { HTML: `<script src="iothreads-ui.js"><\/script>\n<io-verdict value="PASS"></io-verdict>`, React: `import "./iothreads-ui.js";\n\nexport const Verdict = ({ value }) => <io-verdict value={value} />;`, Vue: `<io-verdict :value="verdict"></io-verdict>` };
  return { HTML: `${p.g === "Bridge" ? `<script src="iothreads-pro-ui.js"><\/script>\n` : ""}<script src="${file(p)}"><\/script>\n<${tag}${x} id="piece"></${tag}>\n<script>\n  document.getElementById("piece").data = data;   // the shape is below\n<\/script>`, React: react(tag, x), Vue: `<${tag}${x} :data.prop="data"></${tag}>` };
};
const code = t => `<div class="code"><pre tabindex="0"><code>${esc(t)}</code></pre><div style="margin-top:8px"><button data-copy>Copy</button></div></div>`;
const table = (h, rows, raw) => `<table class="stack"><thead><tr>${h.map(x => `<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td data-l="${h[i]}">${raw ? c : esc(c)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const dd = (a, b) => `<div class="two" style="margin-top:44px"><div class="do"><h2 style="margin-top:0">Do</h2><ul>${a.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div><div class="dont"><h2 style="margin-top:0">Don’t</h2><ul>${b.map(x => `<li>${esc(x)}</li>`).join("")}</ul></div></div>`;
const T = { code, table, dd, react, card, link: id => `<a href="#${id}">${by[id].n}</a>`, list: a => `<ul style="padding-left:20px">${a.map(x => `<li>${x}</li>`).join("")}</ul>`, sw: (c, on, k) => `<span class="sw" style="background:${c}"></span>${c}${/sheet|rule/.test(k) ? "" : `<br><small>${ratio(c, on).toFixed(1)} to 1</small>`}` };

const nav = (q = "") => {
  const hit = (...w) => w.join(" ").toLowerCase().includes(q.toLowerCase().trim()), here = location.hash.slice(1) || "all";
  const a = (id, n) => `<a href="#${id}" ${id === here ? 'aria-current="page"' : ""}>${n}</a>`;
  const secs = ["Get started", "Foundations", "Use it well"].map(s => [s, G.filter(g => g[2] === s && hit(g[1], g[3], s)).map(g => a(g[0], g[1]))]);
  const ps = GROUPS.map(([g, k]) => [`${g}, ${k === "Free" ? "free" : "in the kit"}`, P.filter(p => p.g === g && hit(p.n, p.s, p.id, g, ...p.use)).map(p => a(p.id, p.n))]);
  const all = hit("Browse everything") ? a("all", "Browse everything") : "";
  $("#nav").innerHTML = (all ? `<div style="margin-top:12px">${all}</div>` : "") + [...secs.slice(0, 1), ...secs.slice(1), ...ps].filter(s => s[1].length).map(([h, l]) => `<h2>${h}</h2>${l.join("")}`).join("") || `<p class="m" style="padding:16px 10px">Nothing matches. Try “chart”, “signed” or “release”.</p>`;
};

let only = "All", dark = null, phone = false;
const home = () => {
  const show = P.filter(p => only === "All" || p.g === only || (only === "Free" && free(p)));
  $("#main").innerHTML = `<div class="hero"><div data-p="io-ocean" data-i="1" aria-hidden="true"></div><div><h1>iola</h1><p class="lead" style="margin:0 0 6px">The io threads design library</p><p class="lead">${P.length} pieces for showing whether an AI agent can be trusted. Ten are free.</p></div></div>
  <div class="links"><a href="#developers">For developers</a><a href="#designers">For designers</a><a href="#themes">Themes</a><a href="#choosing-a-chart">Choose a chart</a></div>
  <div class="bar" role="group" aria-label="Filter">${["All", "Free", ...GROUPS.map(g => g[0])].map(f => `<button data-f="${f}" aria-pressed="${f === only}">${f}</button>`).join("")}</div>
  ${["Charts", "Keynotes", "Atmosphere", "Bridge", "Components", "Screens", "Pages"].map(g => [g, show.filter(p => p.g === g)]).filter(x => x[1].length).map(([g, l]) => `<h2>${g} <small style="font-weight:400">${l.length}, ${g === "Components" ? "free" : "in the kit"}</small></h2><div class="grid">${l.map(p => card(p.id)).join("")}</div>`).join("")}
  <p class="m" style="margin-top:36px">Test results come from small agents io threads built and tested itself. Other data is made up.</p>`;
  fill($("#main")); document.querySelectorAll("[data-f]").forEach(b => b.onclick = () => { only = b.dataset.f; home(); $(`[data-f="${only}"]`).focus(); });
};

// slides that share an object: it travels from its old place to its new one
const snap = r => { const a = r?.querySelector(".sc"); return a && !matchMedia("(prefers-reduced-motion:reduce)").matches ? { box: a.getBoundingClientRect(), bg: getComputedStyle(a).backgroundColor, at: new Map([...a.querySelectorAll("[data-k]")].map(e => [e.dataset.k, [e.getBoundingClientRect(), getComputedStyle(e).backgroundColor]])) } : null; };
const move = (w, r) => { const b = r.querySelector(".sc"); if (!b) return; const o = b.getBoundingClientRect(), t = { duration: 750, easing: "cubic-bezier(.4,0,.1,1)" }; b.animate([{ backgroundColor: w.bg }, {}], t);
  for (const e of b.children) { const q = w.at.get(e.dataset.k); if (!q) { e.animate([{ opacity: 0 }, { opacity: 0, offset: .45 }, {}], { duration: 900 }); continue; } const n = e.getBoundingClientRect(), tx = e.classList.contains("tx"), f = (x, y) => tx || !y ? 1 : x / y || 1; e.animate([{ transformOrigin: "0 0", transform: `translate(${q[0].x - w.box.x - n.x + o.x}px,${q[0].y - w.box.y - n.y + o.y}px) scale(${f(q[0].width, n.width)},${f(q[0].height, n.height)})`, ...(tx ? {} : { backgroundColor: q[1] }) }, { transformOrigin: "0 0", transform: "none" }], t); } };
const piece = p => {
  const S = states(p), key = p.g === "Keynotes", C = p.g === "Pages" || key ? null : samples(p); let at = 0, lang = "HTML";
  $("#main").innerHTML = `<h1>${p.n}</h1><p class="lead">${p.s}</p><span class="tag ${free(p) ? "f" : "k"}">${free(p) ? "Free, Apache-2.0" : "In the kit, not on sale yet"}</span>
  <div class="stage"><div class="tools"><div role="group" aria-label="State">${key && p.id !== "key-layouts" ? `<button data-go="-1">Back</button><button data-go="1">Next</button><small id="cnt" role="status" style="align-self:center;padding-left:6px"></small>` : S.length > 1 ? S.map((s, i) => `<button data-s="${i}">${s.name}</button>`).join("") : `<small style="align-self:center;padding-left:6px">${S[0].name}</small>`}</div><div role="group" aria-label="Preview">${p.g === "Charts" || p.g === "Pages" || key || themed() ? "" : `<button data-t="light">Light</button><button data-t="dark">Dark</button>`}<button data-w>Phone width</button></div></div><div class="view ${p.g === "Charts" ? "c" : p.g === "Pages" ? "pg" : key ? "pg kn" : ""}" id="view" tabindex="0" role="group" aria-label="Preview"></div></div>
  ${key ? `<p id="sayit" style="margin-top:12px"></p><p class="m">Comes as an editable PowerPoint file, which also opens in Keynote and Google Slides, and as web slides. The PowerPoint file uses Arial${p.id === "key-layouts" ? " and native charts" : ". Shared objects glide between slides with Morph in PowerPoint, and fade in apps without it"}.</p>` : free(p) ? "" : `<p class="m" style="margin-top:8px">${p.g === "Pages" ? "A picture of the page with sample data, in the starting colors." : p.g === "Charts" ? "Charts look the same in light and dark. They change with a site theme or your own palette." : p.g === "Atmosphere" && p.id === "io-globe" ? "A still picture here. In the kit it turns." : p.g === "Bridge" ? "A design template with sample data. It isn’t connected to iolin bridge, and its buttons don’t respond here." : "This is the kit’s finished output, so its buttons don’t respond here."}</p>`}
  ${free(p) && p.id !== "io-verdict" ? `<details style="margin-top:14px"><summary style="cursor:pointer;min-height:44px;font-weight:600;padding-top:8px">Edit the data</summary><label for="ed" class="m">Change anything. The preview updates as you type.</label><textarea id="ed" spellcheck="false"></textarea><p id="err" role="status" style="color:var(--no);margin-top:6px"></p></details>` : ""}
  ${dd(p.use, p.no)}
  ${C ? `<h2>Code</h2><div class="code"><div class="tools"><div role="group" aria-label="Language">${Object.keys(C).map(k => `<button data-l="${k}">${k}</button>`).join("")}</div><button id="cp">Copy</button></div><pre tabindex="0"><code id="src"></code></pre></div>` : ""}
  ${p.d?.length ? `<h2>Data</h2>${p.g === "Charts" && p.d.some(r => r[1] === "list") ? "<p>A row is <code>[label, value, text, color]</code>. Text replaces the printed value, and color is a number from the <a href=\"#color\">palette</a>. Both are optional.</p>" : ""}${table(["Field", "Type", "Needed", "What it is"], p.d)}` : ""}
  ${S[0].data && !free(p) ? `<details style="margin-top:12px"><summary style="cursor:pointer;min-height:44px;font-weight:600;padding-top:8px">See an example</summary>${code(JSON.stringify(S[0].data, null, 2))}</details>` : ""}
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
const setTheme = t => { const r = document.documentElement; r.dataset.ioTheme = t || device(); try { t ? localStorage.setItem("iot-site-theme", t) : localStorage.removeItem("iot-site-theme"); localStorage.removeItem("io-library-theme"); } catch {} $("#th").value = t || ""; if (t && window.Palette.state) window.Palette.set(null); route(true); };
const close = () => { document.body.classList.remove("open"); $("#menu").setAttribute("aria-expanded", "false"); $("#menu").textContent = "Menu"; };
const route = first => {
  let id = location.hash.slice(1) || "all";
  if (id.startsWith("palette-")) { const c = window.Palette.read(id.slice(8)); if (c.length) window.Palette.set(window.Palette.fresh(c)); location.hash = "color"; if (first !== true) return; id = "color"; }
  const g = G.find(x => x[0] === id);
  close(); $("#q").value = ""; nav();
  if (by[id]) piece(by[id]); else if (g) { $("#main").innerHTML = `<h1>${g[1]}</h1><p class="lead">${g[3]}</p>${g[4](T)}${turn(id)}`; fill($("#main")); if (id === "themes") document.querySelectorAll("[data-th]").forEach(b => { b.setAttribute("aria-pressed", siteTheme() === b.dataset.th); b.onclick = () => { setTheme(b.dataset.th); $(`[data-th="${b.dataset.th}"]`)?.focus(); }; }); if (id === "color") window.PALETTE_UI(copy, (i, n) => make(by[i], n)); } else home();
  document.querySelectorAll("[data-copy]").forEach(b => b.onclick = () => copy(b.closest(".code").querySelector("code").textContent));
  if (first !== true) { scrollTo(0, 0); $("#main").focus({ preventScroll: true }); }
  const cur = $("#nav [aria-current]"), sd = $("#side"); if (cur && id !== "all") { const y = cur.offsetTop; if (y < sd.scrollTop + 150 || y > sd.scrollTop + sd.clientHeight - 60) sd.scrollTop = y - sd.clientHeight / 2; } else sd.scrollTop = 0;
};
$("#q").oninput = e => nav(e.target.value); $("#q").onkeydown = e => { if (e.key === "Enter") { const a = $("#nav a"); if (a) location.hash = a.getAttribute("href"); } };
$("#menu").onclick = () => { const o = document.body.classList.toggle("open"); $("#menu").setAttribute("aria-expanded", o); $("#menu").textContent = o ? "Close" : "Menu"; if (o) scrollTo(0, 0); };
addEventListener("keydown", e => { if (e.key === "/" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); if (getComputedStyle($("#side")).display === "none") $("#menu").click(); $("#q").focus(); } });
addEventListener("hashchange", route); addEventListener("palette", bar); window.Palette.apply();
$("#th").onchange = e => setTheme(e.target.value); // the theme is the visitor's io-threads.com choice (theme.js key "iot-site-theme"); Auto = no choice, and follows the device like the rest of the site
const siteTheme = () => { try { const t = localStorage.getItem("iot-site-theme") || localStorage.getItem("io-library-theme"); return window.THEMES.some(x => x[0] === t) ? t : ""; } catch { return ""; } };
{ const t = siteTheme(); if (!window.Palette.state) document.documentElement.dataset.ioTheme = t || device(); }
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (!siteTheme() && !window.Palette.state) { document.documentElement.dataset.ioTheme = device(); route(true); } });
addEventListener("storage", e => { if (e.key === "iot-site-theme") { const t = siteTheme(), r = document.documentElement; r.dataset.ioTheme = t || device(); $("#th").value = t; route(true); } }); $("#th").value = siteTheme(); route(true);
}
