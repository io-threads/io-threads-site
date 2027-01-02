// Makes a palette, or turns a list of hex codes, into the library's color variables, and applies them to every preview.
window.Palette = (() => {
  const START = { ink: "#141D2D", sheet: "#FEFEFC", "accent-1": "#7A3FE0", "accent-2": "#D6337F", "accent-3": "#B87700", paper: "#E9DCC3" };
  const NAMES = { ink: "Text", sheet: "Panels", "accent-1": "Accent, start", "accent-2": "Accent, middle", "accent-3": "Accent, end", paper: "Chart background" };
  const SAMPLES = [["Coast", "264653-2a9d8f-e9c46a-f4a261-e76f51"], ["Meadow", "386641-6a994e-a7c957-f2e8cf-bc4749"], ["Harbor", "1d3557-457b9d-a8dadc-f1faee-e63946"], ["Plum", "2d1e2f-7b2d5b-c9527a-f2a65a-fbf0e4"], ["Kraft", "3b2f2a-7a5c43-c49a6c-e9dcc3-b3206a"], ["Night sea", "0e1625-0e2547-2f5d8a-9cc3e6-ff7dc0"], ["Clay", "5c2a1e-a4452c-d98b5f-f2d0a9-2f4858"], ["Moss", "1f2a1c-3f5a35-7f9a63-d8dfc0-c4663f"], ["Signal", "141d2d-067132-b32322-945a00-fefefc"], ["Citrus", "2b2d42-ef8354-f7c548-86bbbd-f8f4e3"], ["Orchid", "2e1a47-6a3e9a-b87fd6-f3c4e6-f7f1ea"], ["Slate", "1c232b-3e4a57-7d8b99-c5ced6-e0a458"]];

  const lin = c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4, gam = c => c <= .0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - .055;
  const rgb = h => [1, 3, 5].map(i => lin(parseInt(h.slice(i, i + 2), 16) / 255));
  const lab = ([r, g, b]) => { const [l, m, s] = [.4122214708 * r + .5363325363 * g + .0514459929 * b, .2119034982 * r + .6806995451 * g + .1073969566 * b, .0883024619 * r + .2817188376 * g + .6299787005 * b].map(Math.cbrt); return [.2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s]; };
  const unlab = ([L, a, b]) => { const [l, m, s] = [L + .3963377774 * a + .2158037573 * b, L - .1055613458 * a - .0638541728 * b, L - .0894841775 * a - 1.291485548 * b].map(x => x * x * x); return [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s]; };
  const lch = h => { const [L, a, b] = lab(rgb(h)); return [L, Math.hypot(a, b), (Math.atan2(b, a) * 180 / Math.PI + 360) % 360]; };
  const hex = (L, C, H) => { let v; for (let c = C; ; c -= .004) { const t = H * Math.PI / 180; v = unlab([L, Math.max(c, 0) * Math.cos(t), Math.max(c, 0) * Math.sin(t)]); if (c <= 0 || v.every(x => x > -.0005 && x < 1.0005)) break; } return "#" + v.map(x => Math.round(255 * gam(Math.min(1, Math.max(0, x)))).toString(16).padStart(2, "0")).join("").toUpperCase(); };
  const lum = h => { const [r, g, b] = rgb(h); return .2126 * r + .7152 * g + .0722 * b; }, ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };
  const mix = (a, b, k) => { const x = lab(rgb(a)), y = lab(rgb(b)), v = unlab(x.map((n, i) => n * k + y[i] * (1 - k))); return "#" + v.map(n => Math.round(255 * gam(Math.min(1, Math.max(0, n)))).toString(16).padStart(2, "0")).join("").toUpperCase(); };
  const fit = (c, on, want) => { let [L, C, H] = lch(c); const step = lum(on) > .18 ? -.01 : .01; while (ratio(c, on) < want && L > 0 && L < 1) { L += step; c = hex(L, C, H); } return c; };
  const far = (a, b) => Math.min(Math.abs(a - b), 360 - Math.abs(a - b));
  // how far apart two colors look with the most common kind of color blindness (Machado 2009, deuteranopia)
  const blind = (a, b) => { const see = h => { const [r, g, c] = rgb(h); return lab([.367322 * r + .860646 * g - .227968 * c, .280085 * r + .672501 * g + .047413 * c, -.01182 * r + .04294 * g + .968881 * c].map(x => Math.max(0, x))); }, x = see(a), y = see(b); return Math.hypot(...x.map((n, i) => n - y[i])); };

  const read = text => {
    const t = String(text).trim(), link = null;
    const long = h => h.length === 3 ? [...h].map(c => c + c).join("") : h.slice(0, 6), marked = [...t.matchAll(/#([0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3})(?![0-9a-z])/gi)].map(m => long(m[1]));
    const plain = [...t.matchAll(/(?<![0-9a-z])[0-9a-f]{6}(?![0-9a-z])/gi)].map(m => m[0]), only = /^(?:[0-9a-f]{6}[\s,;-]*)+$/i.test(t);
    const found = link ? link[1].split("-") : marked.length ? [...marked, ...plain.filter(h => /\d/.test(h))] : plain.filter(h => only || /\d/.test(h));
    return [...new Set(found.map(h => "#" + h.toUpperCase()))].slice(0, 10);
  };

  let S = null; const past = [];
  const clone = o => o && JSON.parse(JSON.stringify(o));
  const auto = cs => {
    const L = cs.map(c => [c, ...lch(c)]), dark = [...L].sort((a, b) => a[1] - b[1]), vivid = [...L].filter(x => x[2] > .05).sort((a, b) => b[2] - a[2]), A = {}, left = new Set(cs);
    const [dl, dc, dh] = dark[0].slice(1), top = dark.at(-1);
    A.ink = dl <= .32 ? dark[0][0] : hex(.27, Math.min(dc, .05), dh);
    A.sheet = top[1] > .965 && top[2] < .025 ? top[0] : hex(.992, .004, top[3]);
    A.paper = top[1] > .84 ? hex(Math.min(.94, Math.max(.89, top[1])), Math.min(top[2], .055), top[3]) : hex(.91, .025, top[3]);
    const v = vivid.length ? vivid.slice(0, 3).sort((a, b) => a[1] - b[1]).map(x => x[0]) : [A.ink]; for (let i = 1; i < 4; i++) A["accent-" + i] = v[i - 1] || v.at(-1);
    return A;
  };
  const pick = role => { const o = S.to[role], A = auto(S.c); return o === "start" ? START[role] : /^\d+$/.test(o) ? S.c[+o] || A[role] || START[role] : /^#/.test(o || "") ? o : A[role] || START[role]; };
  const build = () => {
    const f = (c, on, w) => S.fit ? fit(c, on, w) : c, ink0 = pick("ink"), sheet = pick("sheet"), ink = f(ink0, sheet, 7), [, ic, ih] = lch(ink0);
    const dsheet = hex(.25, Math.min(ic, .045), ih), dink = hex(.95, .012, ih), two = (k, w) => { const b = pick(k), [l, c, h] = lch(b); return [f(b, sheet, w), fit(hex(Math.max(l, .74), c, h), dsheet, 4.5)]; };
    const V = { "--io-ink": [ink, dink], "--io-sheet": [sheet, dsheet], "--io-rule": [mix(ink, sheet, .15), mix(dink, dsheet, .17)], "--io-muted": [fit(mix(ink, sheet, .68), sheet, 4.5), mix(dink, dsheet, .72)] };
    for (let i = 1; i < 4; i++) { const b = pick("accent-" + i), [l, c, h] = lch(b); V["--io-accent-" + i] = [b, hex(Math.max(l, .66), c, h)]; }
    const paper = pick("paper"), pink = fit(hex(Math.min(lch(ink0)[0], .26), Math.min(ic, .04), ih), paper, 7), pale = hex(.985, .012, lch(paper)[2]);
    const rest = S.c.filter(c => ratio(c, paper) >= 1.35), pool = [...rest]; for (let i = 0; pool.length < 6; i++) { const [l, c, h] = lch(S.c[i % S.c.length]); pool.push(fit(hex(Math.max(.3, Math.min(.74, l + (i % 2 ? .14 : -.14))), c, h), paper, 1.5)); }
    const plates = [...pool.slice(0, 6), pink];
    const K = { "--io-plate-paper": paper, "--io-plate-ink": pink }; plates.forEach((c, i) => { K[`--io-plate-${i + 1}`] = c; K[`--io-plate-on-${i + 1}`] = ratio(c, pink) > ratio(c, pale) ? pink : pale; });
    return { V, K };
  };
  const css = nice => { const { V, K } = build(), e = Object.entries(V), row = ([k, [a, b]]) => `  ${k}: light-dark(${a}, ${b});`; return nice ? `:root {\n  color-scheme: light dark;\n${e.slice(0, 5).map(row).join("\n")}\n\n  /* Charts and screens */\n${e.slice(5).map(row).join("\n")}\n${Object.entries(K).map(([k, v]) => `  ${k}: ${v};`).join("\n")}\n}` : `:root{${e.map(row).join("")}${Object.entries(K).map(([k, v]) => `${k}:${v};`).join("")}}`; };
  // the same values as design tokens (the W3C draft format): light and dark for the page colors, one value for the charts
  const tokens = () => { const { V, K } = build(), out = { color: { light: {}, dark: {} }, chart: {} };
    for (const [k, [a, b]] of Object.entries(V)) { const n = k.replace(/^--io-/, ""); out.color.light[n] = { $type: "color", $value: a }; out.color.dark[n] = { $type: "color", $value: b }; }
    for (const [k, v] of Object.entries(K)) out.chart[k.replace(/^--io-plate-/, "")] = { $type: "color", $value: v };
    return JSON.stringify(out, null, 2); };
  const notes = () => {
    const { V } = build(), A = auto(S.c), out = [], list = a => a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a.at(-1);
    const moved = ["ink"].filter(k => V["--io-" + k][0] !== pick(k)), faint = ["ink", "accent-1"].filter(k => ratio(V["--io-" + k][0], V["--io-sheet"][0]) < 3);
    if (moved.length) out.push(`${list(moved.map(k => NAMES[k]))} ${moved.length > 1 ? "were" : "was"} made darker or lighter so the text is readable.`);
    if (faint.length) out.push(`${list(faint.map(k => NAMES[k]))} ${faint.length > 1 ? "are" : "is"} too faint to read on the panel.`);
    if (S.c.length > 1 && Math.min(...S.c.slice(1).map((c, i) => blind(c, S.c[i]))) < .04) out.push("Two neighboring colors look alike to some color-blind people. Keep a word or a mark beside each.");
    return out;
  };
  const tag = document.head.appendChild(document.createElement("style"));
  const save = () => { try { S ? localStorage.setItem("io-library-palette", JSON.stringify(S)) : localStorage.removeItem("io-library-palette"); } catch {} };
  const apply = () => { tag.textContent = S ? css() : ""; save(); window.dispatchEvent(new Event("palette")); };
  const set = (next, keep) => { if (next && document.documentElement.dataset.ioTheme) { delete document.documentElement.dataset.ioTheme; const t = document.querySelector("#th"); if (t) t.value = ""; try { localStorage.removeItem("io-library-theme"); } catch {} } if (!keep) { past.push(clone(S)); if (past.length > 40) past.shift(); } S = next; apply(); };
  const fresh = c => ({ c, lock: c.map(() => false), to: {}, fit: S?.fit ?? true });
  const shuffle = () => {
    const cur = S || fresh(SAMPLES[0][1].split("-").map(h => "#" + h.toUpperCase())), h0 = Math.random() * 360, plan = [[0, 20, 45, 180, 200], [0, 120, 240, 30, 150], [0, 150, 210, 20, 180], [0, 30, 60, 90, 180]][Math.floor(Math.random() * 4)], n = cur.c.length;
    const c = cur.c.map((old, i) => cur.lock[i] ? old : hex(.3 + .62 * (n > 1 ? i / (n - 1) : .5) + (Math.random() - .5) * .06, i === n - 1 ? .03 : .09 + Math.random() * .08, (h0 + plan[i % 5] + Math.random() * 14) % 360));
    set({ ...cur, c, to: {} });
  };
  try { const o = JSON.parse(localStorage.getItem("io-library-palette")); if (Array.isArray(o?.c) && o.c.length && o.c.length <= 10 && o.c.every(x => /^#[0-9A-F]{6}$/.test(x))) S = { c: o.c, lock: o.c.map((x, i) => !!o.lock?.[i]), to: Object.fromEntries(Object.entries(o.to || {}).filter(([k, v]) => k in START && /^(start|\d|#[0-9A-F]{6})$/.test(v))), fit: o.fit !== false }; } catch {}
  return { START, NAMES, SAMPLES, read, set, fresh, shuffle, apply, css, tokens, notes, pick, ratio, blind, get state() { return S; }, get undoable() { return past.length > 0; }, undo() { if (past.length) { S = past.pop(); apply(); } }, slug: () => S.c.map(c => c.slice(1).toLowerCase()).join("-") };
})();

// the tool on the Color page
window.PALETTE_UI = (copy, make) => {
  const P = window.Palette, $ = s => document.querySelector(s), on = c => P.ratio(c, "#141D2D") > P.ratio(c, "#FFFFFF") ? "#141D2D" : "#FFFFFF";
  const draw = focus => {
    const S = P.state;
    $("#strip").innerHTML = S ? S.c.map((c, i) => `<div style="background:${c};color:${on(c)}"><label>${c}<input type="color" id="pc${i}" value="${c.toLowerCase()}" aria-label="Change color ${i + 1}"></label><button data-k="${i}" aria-pressed="${S.lock[i]}" aria-label="Lock color ${i + 1}">${S.lock[i] ? "Locked" : "Lock"}</button>${S.c.length > 1 ? `<button data-x="${i}" aria-label="Remove color ${i + 1}">Remove</button>` : ""}</div>`).join("") : "";
    $("#strip").hidden = !S; $("#acts").hidden = false; ["#padd", "#plink", "#preset"].forEach(k => $(k).hidden = !S); $("#padd").disabled = S?.c.length >= 10; $("#pundo").disabled = !P.undoable;
    $("#roles").hidden = !S; $("#none").hidden = !!S;
    if (S) {
      $("#rows").innerHTML = Object.entries(P.NAMES).map(([k, n]) => { const t = S.to[k] ?? ""; return `<div class="ro"><label for="r-${k}">${n}</label><select id="r-${k}" data-r="${k}"><option value="">Choose for me</option>${S.c.map((c, i) => `<option value="${i}" ${t === String(i) ? "selected" : ""}>Color ${i + 1}, ${c}</option>`).join("")}<option value="start" ${t === "start" ? "selected" : ""}>Starting color</option>${/^#/.test(t) ? `<option value="${t}" selected>Your own, ${t}</option>` : ""}</select><input type="color" id="v-${k}" data-v="${k}" value="${P.pick(k).toLowerCase()}" aria-label="Pick your own color for ${n}"></div>`; }).join("");
      $("#pfit").checked = S.fit; $("#pnotes").innerHTML = P.notes().map(x => `<li>${x}</li>`).join(""); $("#pcss").textContent = P.css(true);
    }
    wire(); if (focus) $(focus)?.focus();
  };
  const wire = () => {
    const S = P.state; if (!S) return;
    S.c.forEach((c, i) => { const e = $("#pc" + i), box = e.closest("div"); e.oninput = () => { const v = e.value.toUpperCase(); box.style.background = v; box.style.color = on(v); e.previousSibling.textContent = v; }; e.onchange = () => { const n = [...S.c]; n[i] = e.value.toUpperCase(); P.set({ ...S, c: n }); draw("#pc" + i); }; });
    document.querySelectorAll("[data-k]").forEach(b => b.onclick = () => { const l = [...S.lock]; l[b.dataset.k] = !l[b.dataset.k]; P.set({ ...S, lock: l }); draw(`[data-k="${b.dataset.k}"]`); });
    document.querySelectorAll("[data-x]").forEach(b => b.onclick = () => { const i = +b.dataset.x; P.set({ ...S, c: S.c.filter((x, j) => j !== i), lock: S.lock.filter((x, j) => j !== i), to: Object.fromEntries(Object.entries(S.to).filter(([, v]) => v !== String(i)).map(([k, v]) => [k, /^\d$/.test(v) && +v > i ? String(v - 1) : v])) }); draw("#plinkin"); });
    document.querySelectorAll("[data-r]").forEach(e => e.onchange = () => { const to = { ...S.to }; e.value ? to[e.dataset.r] = e.value : delete to[e.dataset.r]; P.set({ ...S, to }); draw("#r-" + e.dataset.r); });
    document.querySelectorAll("[data-v]").forEach(e => e.onchange = () => { P.set({ ...S, to: { ...S.to, [e.dataset.v]: e.value.toUpperCase() } }); draw("#v-" + e.dataset.v); });
  };
  const use = t => { const c = P.read(t); if (!c.length) { $("#perr").textContent = "No colors found. Paste hex codes like #264653, #2A9D8F."; return; } $("#perr").textContent = ""; P.set(P.fresh(c)); draw(); };
  $("#pform").onsubmit = e => { e.preventDefault(); use($("#plinkin").value); };
  $("#plinkin").onpaste = () => setTimeout(() => P.read($("#plinkin").value).length && use($("#plinkin").value));
  document.querySelectorAll("[data-sam]").forEach(b => b.onclick = () => use(b.dataset.sam));
  $("#pshuf").onclick = () => { P.shuffle(); draw("#pshuf"); }; $("#pundo").onclick = () => { P.undo(); draw("#pshuf"); };
  $("#padd").onclick = () => { const S = P.state; P.set({ ...S, c: [...S.c, "#8A8F98"], lock: [...S.lock, false] }); draw("#pc" + S.c.length); };
  $("#preset").onclick = () => { P.set(null); $("#plinkin").value = ""; draw("#plinkin"); };
  $("#plink").onclick = () => copy("https://io-threads.com/iola/#palette-" + P.slug());
  $("#pfit").onchange = e => { P.set({ ...P.state, fit: e.target.checked }); draw("#pfit"); };
  $("#pcopy").onclick = () => copy(P.css(true));
  if ($("#ptok")) $("#ptok").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([P.tokens()], { type: "application/json" })); a.download = "tokens.json"; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); };
  const show = d => { $("#pv").style.colorScheme = d ? "dark" : "light"; document.querySelectorAll("[data-m]").forEach(b => b.setAttribute("aria-pressed", (b.dataset.m === "dark") === d)); };
  document.querySelectorAll("[data-m]").forEach(b => b.onclick = () => show(b.dataset.m === "dark")); show(false);
  window.PALETTE_DRAW = draw;   // palette-pro.js redraws the strip after its own edits
  for (const [id, i] of [["io-brief", 0], ["io-agents", 0], ["io-timeline", 0], ["io-reach", 0]]) $("#pva").append(make(id, i)); for (const [id, i] of [["chart-coil", 0], ["chart-fan", 0], ["chart-ribbon", 0]]) $("#pvb").append(make(id, i));
  draw();
};
