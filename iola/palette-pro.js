// The palette studio on the Color page: harmony rules, space to make a new palette, redo, reorder and sort,
// per-color sliders, shades and tints, names and formats, colors from an image, contrast grid, color-blind views,
// exports (CSS, SCSS, Tailwind, JSON, SVG, PNG), gradients and saved palettes. Everything runs in the browser.
(() => {
  const P = window.Palette, $ = s => document.querySelector(s), esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const clone = o => o && JSON.parse(JSON.stringify(o));

  // ---------- color math (sRGB, OKLab/OKLCH, HSL) ----------
  const lin = c => c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4, gam = c => c <= .0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - .055;
  const to255 = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const fromLin = v => "#" + v.map(x => Math.round(255 * gam(Math.min(1, Math.max(0, x)))).toString(16).padStart(2, "0")).join("").toUpperCase();
  const lab = h => { const [r, g, b] = to255(h).map(x => lin(x / 255)); const [l, m, s] = [.4122214708 * r + .5363325363 * g + .0514459929 * b, .2119034982 * r + .6806995451 * g + .1073969566 * b, .0883024619 * r + .2817188376 * g + .6299787005 * b].map(Math.cbrt); return [.2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s]; };
  const unlab = ([L, a, b]) => { const [l, m, s] = [L + .3963377774 * a + .2158037573 * b, L - .1055613458 * a - .0638541728 * b, L - .0894841775 * a - 1.291485548 * b].map(x => x * x * x); return [4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s]; };
  const lch = h => { const [L, a, b] = lab(h); return [L, Math.hypot(a, b), (Math.atan2(b, a) * 180 / Math.PI + 360) % 360]; };
  const oklch = (L, C, H) => { let v; for (let c = C; ; c -= .004) { const t = H * Math.PI / 180; v = unlab([L, Math.max(c, 0) * Math.cos(t), Math.max(c, 0) * Math.sin(t)]); if (c <= 0 || v.every(x => x > -.0005 && x < 1.0005)) break; } return fromLin(v); };
  const hsl = h => { const [r, g, b] = to255(h).map(x => x / 255), mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, d = mx - mn; let H = 0, S = 0; if (d) { S = d / (1 - Math.abs(2 * l - 1)); H = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; H = (H * 60 + 360) % 360; } return [H, S * 100, l * 100]; };
  const fromHsl = (H, S, L) => { S /= 100; L /= 100; const k = n => (n + H / 30) % 12, a = S * Math.min(L, 1 - L), f = n => L - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1)); return "#" + [f(0), f(8), f(4)].map(x => Math.round(x * 255).toString(16).padStart(2, "0")).join("").toUpperCase(); };
  const lum = h => { const [r, g, b] = to255(h).map(x => lin(x / 255)); return .2126 * r + .7152 * g + .0722 * b; };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };
  const on = c => ratio(c, "#141D2D") > ratio(c, "#FFFFFF") ? "#141D2D" : "#FFFFFF";
  const cmyk = h => { const [r, g, b] = to255(h).map(x => x / 255), k = 1 - Math.max(r, g, b); return k === 1 ? [0, 0, 0, 100] : [r, g, b].map(x => Math.round((1 - x - k) / (1 - k) * 100)).concat(Math.round(k * 100)); };

  // names: the nearest of these, measured in OKLab
  const NAMED = "Black 000000,Charcoal 36454F,Ink 141D2D,Navy 1B2A4A,Midnight 191970,Indigo 4B0082,Royal blue 4169E1,Cobalt 0047AB,Blue 1E63D6,Steel blue 4682B4,Sky blue 87CEEB,Powder blue B0E0E6,Teal 008080,Dark teal 264653,Sea green 2E8B57,Jade 00A86B,Mint 98D8B0,Sage 9CAF88,Olive 6B7A2A,Moss 4A5D23,Forest green 228B22,Green 2A9D3F,Lime A7C957,Chartreuse 7FFF00,Yellow F7D300,Mustard E1AD01,Gold D4A017,Saffron F4C430,Amber FFBF00,Ochre CC7722,Orange F28C28,Tangerine F4A261,Coral FF7F50,Salmon FA8072,Terracotta E2725B,Rust B7410E,Brick B22222,Red D62828,Crimson B3203A,Maroon 800000,Burgundy 6D1A36,Wine 722F37,Raspberry C9527A,Rose E8A0B4,Pink F3C4E6,Hot pink D6337F,Magenta B3206A,Plum 7B2D5B,Aubergine 2D1E2F,Purple 6A3E9A,Violet 7A3FE0,Lavender B87FD6,Lilac D8C3E8,Brown 7A5C43,Chocolate 5C2A1E,Tan C49A6C,Sand E0C9A6,Kraft E9DCC3,Beige F2E8CF,Cream FBF0E4,Ivory FEFEFC,White FFFFFF,Silver C0C0C0,Gray 8A8F98,Slate 3E4A57,Pewter 7D8B99,Mist C5CED6".split(",").map(x => { const i = x.lastIndexOf(" "); return [x.slice(0, i), "#" + x.slice(i + 1)]; }).map(([n, h]) => [n, h, lab(h)]);
  const name = h => { const x = lab(h); let best = NAMED[0], d = 9; for (const n of NAMED) { const e = Math.hypot(x[0] - n[2][0], x[1] - n[2][1], x[2] - n[2][2]); if (e < d) { d = e; best = n; } } return (d < .02 ? "" : "Near ") + best[0]; };

  // color-blind simulation (Machado 2009, severity 1), in linear RGB
  const CB = { protanopia: [[.152286, 1.052583, -.204868], [.114503, .786281, .099216], [-.003882, -.048116, 1.051998]], deuteranopia: [[.367322, .860646, -.227968], [.280085, .672501, .047413], [-.01182, .04294, .968881]], tritanopia: [[1.255528, -.076749, -.178779], [-.078411, .930809, .147602], [.004733, .691367, .3039]] };
  const see = (h, k) => { const v = to255(h).map(x => lin(x / 255)); if (k === "achromatopsia") { const y = .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; return fromLin([y, y, y]); } const m = CB[k]; return m ? fromLin(m.map(r => r[0] * v[0] + r[1] * v[1] + r[2] * v[2])) : h; };

  // ---------- history: redo on top of the library's undo ----------
  const future = [], set0 = P.set.bind(P), undo0 = P.undo.bind(P);
  P.set = (n, keep) => { if (!keep) future.length = 0; set0(n, keep); };
  P.undo = () => { if (P.undoable) { future.push(clone(P.state)); undo0(); } };
  P.redo = () => { if (future.length) set0(future.pop()); };

  // ---------- harmony rules for "Make a new palette" ----------
  const RULES = [["auto", "Any harmony"], ["analogous", "Analogous"], ["mono", "One hue"], ["complement", "Complementary"], ["split", "Split complementary"], ["triad", "Triad"], ["square", "Square"], ["compound", "Compound"]];
  const OFF = { analogous: [0, 24, 48, -24, -48], mono: [0, 0, 0, 0, 0], complement: [0, 180, 0, 180, 12], split: [0, 150, 210, 0, 30], triad: [0, 120, 240, 0, 120], square: [0, 90, 180, 270, 45], compound: [0, 30, 180, 210, 60] };
  let rule = "auto";
  try { rule = localStorage.getItem("io-library-rule") || "auto"; } catch {}
  P.shuffle = () => {
    const S = P.state || P.fresh(P.SAMPLES[0][1].split("-").map(h => "#" + h.toUpperCase())), n = S.c.length, r = rule === "auto" ? RULES[1 + Math.floor(Math.random() * (RULES.length - 1))][0] : rule;
    const anchor = S.c.find((c, i) => S.lock[i] && lch(c)[1] > .04), h0 = anchor ? lch(anchor)[2] : Math.random() * 360, off = OFF[r];
    const c = S.c.map((old, i) => { if (S.lock[i]) return old; const L = .28 + .64 * (n > 1 ? i / (n - 1) : .5) + (Math.random() - .5) * .07, C = r === "mono" ? .04 + Math.random() * .1 : i === n - 1 ? .02 + Math.random() * .03 : .08 + Math.random() * .1; return oklch(Math.min(.97, L), C, (h0 + off[i % 5] + (Math.random() - .5) * 12 + 360) % 360); });
    P.set({ ...S, c, to: S.to || {} });
  };

  // ---------- edits that keep locks and role choices in step ----------
  const permute = order => { const S = P.state, back = Object.fromEntries(order.map((o, i) => [String(o), String(i)])); P.set({ ...S, c: order.map(i => S.c[i]), lock: order.map(i => S.lock[i]), to: Object.fromEntries(Object.entries(S.to).map(([k, v]) => [k, v in back ? back[v] : v])) }); };
  const put = (i, hex) => { const S = P.state, c = [...S.c]; c[i] = hex.toUpperCase(); P.set({ ...S, c }); };

  // ---------- exports ----------
  const EXPORTS = {
    CSS: c => `:root {\n${c.map((h, i) => `  --color-${i + 1}: ${h};   /* ${name(h)} */`).join("\n")}\n}`,
    SCSS: c => c.map((h, i) => `$color-${i + 1}: ${h};   // ${name(h)}`).join("\n"),
    Tailwind: c => `// tailwind.config.js\nexport default {\n  theme: {\n    extend: {\n      colors: {\n        palette: {\n${c.map((h, i) => `          ${i + 1}: "${h}",`).join("\n")}\n        },\n      },\n    },\n  },\n};`,
    JSON: c => JSON.stringify(c.map((h, i) => ({ name: name(h).replace(/^Near /, ""), hex: h, rgb: to255(h), hsl: hsl(h).map(x => Math.round(x)), oklch: lch(h).map((x, j) => +x.toFixed(j === 2 ? 1 : 3)) })), null, 2),
    Array: c => JSON.stringify(c),
    SVG: c => svg(c),
  };
  const svg = c => { const w = 200; return `<svg xmlns="http://www.w3.org/2000/svg" width="${w * c.length}" height="260" viewBox="0 0 ${w * c.length} 260">\n${c.map((h, i) => `  <rect x="${i * w}" y="0" width="${w}" height="200" fill="${h}"/>\n  <text x="${i * w + 16}" y="232" font-family="Helvetica, Arial, sans-serif" font-size="18" fill="#141D2D">${h}</text>\n  <text x="${i * w + 16}" y="252" font-family="Helvetica, Arial, sans-serif" font-size="13" fill="#535B69">${esc(name(h))}</text>`).join("\n")}\n</svg>`; };
  const download = (blob, file) => { const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = file; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); };
  const png = c => { const w = 240, cv = document.createElement("canvas"); cv.width = w * c.length; cv.height = 320; const x = cv.getContext("2d"); x.fillStyle = "#FFFFFF"; x.fillRect(0, 0, cv.width, cv.height); c.forEach((h, i) => { x.fillStyle = h; x.fillRect(i * w, 0, w, 240); x.fillStyle = "#141D2D"; x.font = "600 22px Helvetica, Arial, sans-serif"; x.fillText(h, i * w + 18, 276); x.fillStyle = "#535B69"; x.font = "16px Helvetica, Arial, sans-serif"; x.fillText(name(h), i * w + 18, 302); }); cv.toBlob(b => download(b, "palette.png")); };

  // ---------- colors from a picture (k-means in OKLab, nothing leaves the browser) ----------
  const fromImage = (file, k) => new Promise((ok, no) => {
    const img = new Image(), url = URL.createObjectURL(file);
    img.onerror = () => { URL.revokeObjectURL(url); no(); };
    img.onload = () => {
      const s = Math.min(1, 140 / Math.max(img.width, img.height)), cv = document.createElement("canvas"); cv.width = Math.max(1, Math.round(img.width * s)); cv.height = Math.max(1, Math.round(img.height * s));
      const x = cv.getContext("2d", { willReadFrequently: true }); x.drawImage(img, 0, 0, cv.width, cv.height); URL.revokeObjectURL(url);
      const d = x.getImageData(0, 0, cv.width, cv.height).data, pts = [];
      for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) pts.push(lab("#" + [d[i], d[i + 1], d[i + 2]].map(v => v.toString(16).padStart(2, "0")).join("")));
      if (!pts.length) return no();
      const dist = (a, b) => (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2, cen = [pts[Math.floor(pts.length / 2)]];
      while (cen.length < k) { let far = pts[0], fd = -1; for (const p of pts) { const m = Math.min(...cen.map(c => dist(p, c))); if (m > fd) { fd = m; far = p; } } cen.push(far); }
      for (let it = 0; it < 12; it++) { const sum = cen.map(() => [0, 0, 0, 0]); for (const p of pts) { let b = 0, bd = 9; cen.forEach((c, j) => { const e = dist(p, c); if (e < bd) { bd = e; b = j; } }); const s2 = sum[b]; s2[0] += p[0]; s2[1] += p[1]; s2[2] += p[2]; s2[3]++; } sum.forEach((s2, j) => { if (s2[3]) cen[j] = [s2[0] / s2[3], s2[1] / s2[3], s2[2] / s2[3]]; }); }
      ok(cen.sort((a, b) => a[0] - b[0]).map(c => fromLin(unlab(c))));
    };
    img.src = url;
  });

  // ---------- saved palettes (this browser only) ----------
  const SKEY = "io-library-saved", saved = () => { try { const a = JSON.parse(localStorage.getItem(SKEY)); return Array.isArray(a) ? a.filter(p => p && Array.isArray(p.c) && p.c.every(x => /^#[0-9A-F]{6}$/.test(x))).slice(0, 60) : []; } catch { return []; } };
  const keep = a => { try { localStorage.setItem(SKEY, JSON.stringify(a.slice(0, 60))); return true; } catch { return false; } };

  // ---------- the studio ----------
  let sel = 0, cbv = "", fmt = "CSS", grad = { kind: "linear", angle: 90 }, copy = t => navigator.clipboard?.writeText(t);
  const CSS = `#pstudio{display:grid;gap:20px;margin-top:8px}#pstudio h3{font-size:17px;margin:0 0 10px}#pstudio .box{border:1px solid var(--l-rule);border-radius:14px;padding:16px;background:var(--l-sheet)}
#pstudio .psw{display:flex;gap:6px;flex-wrap:wrap}#pstudio .psw button{width:52px;height:52px;min-height:0;padding:0;border-radius:10px;border:2px solid transparent}#pstudio .psw button[aria-pressed=true]{outline:3px solid var(--l-ink);outline-offset:2px}
#pstudio .ed{display:grid;grid-template-columns:minmax(0,160px) minmax(0,1fr);gap:18px;align-items:start}#pstudio .big{height:160px;border-radius:12px;display:flex;align-items:flex-end;padding:12px;font-weight:700}
#pstudio .sl{display:grid;grid-template-columns:7.5em minmax(0,1fr) 3.5em;gap:10px;align-items:center;min-height:44px}#pstudio input[type=range]{width:100%;accent-color:var(--l-ink);min-height:32px}
#pstudio .shade{display:flex;border-radius:10px;overflow:hidden;margin-top:6px}#pstudio .shade button{flex:1;min-height:44px;border:0;border-radius:0;padding:0;font-size:12px}
#pstudio .fm{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,240px),1fr));gap:6px}#pstudio .fm button{justify-content:space-between;display:flex;align-items:center;gap:10px;text-align:right;padding:8px 12px;overflow-wrap:anywhere;font:13px/1.2 ui-monospace,Menlo,monospace}#pstudio .fm b{font:600 13px/1 "Schibsted Grotesk",sans-serif;color:var(--l-mut)}
#pstudio .ct{overflow-x:auto}#pstudio .ct table{width:auto;min-width:100%}#pstudio .ct td,#pstudio .ct th{padding:0;border:1px solid var(--l-rule);text-align:center;min-width:64px}#pstudio .ct td div{padding:8px 4px;font-size:13px;line-height:1.2}#pstudio .ct th i{display:block;width:100%;height:28px}
#pstudio .strip2{display:flex;border-radius:10px;overflow:hidden;height:72px}#pstudio .strip2 div{flex:1;display:flex;align-items:flex-end;padding:6px;font:12px ui-monospace,Menlo,monospace}
#pstudio .gp{height:120px;border-radius:12px;border:1px solid var(--l-rule)}#pstudio .sv{display:grid;gap:8px}#pstudio .sv>div{display:flex;gap:10px;align-items:center;flex-wrap:wrap}#pstudio .sv span.s{display:flex;border-radius:6px;overflow:hidden;width:150px;height:32px}#pstudio .sv span.s i{flex:1}
#pstudio .drop{border:2px dashed var(--l-rule);border-radius:12px;padding:18px;text-align:center}#pstudio .drop.on{border-color:var(--l-ink)}#pstudio kbd{font:13px ui-monospace,Menlo,monospace;border:1px solid var(--l-rule);border-radius:5px;padding:1px 6px}
@media(max-width:640px){#pstudio .ed{grid-template-columns:minmax(0,1fr)}#pstudio .big{height:90px}}`;
  const ensureCss = () => { if (!$("#pstudio-css")) { const s = document.createElement("style"); s.id = "pstudio-css"; s.textContent = CSS; document.head.append(s); } };
  const say = t => { const e = $("#say"); if (!e) return; e.textContent = t; e.hidden = false; clearTimeout(say.t); say.t = setTimeout(() => e.hidden = true, 1600); };
  const cp = t => copy(t);

  const render = () => {
    const root = $("#pstudio"); if (!root) return; ensureCss();
    const S = P.state, c = S?.c || [];
    if (sel >= c.length) sel = Math.max(0, c.length - 1);
    const h = c[sel], [H, Sa, L] = h ? hsl(h) : [0, 0, 0], ok = h ? lch(h) : [0, 0, 0];
    const shades = h ? [.97, .9, .8, .7, .6, .5, .4, .3, .2].map(l => oklch(l, Math.min(ok[1], l > .9 || l < .25 ? ok[1] * .6 : ok[1]), ok[2])) : [];
    const lib = saved();
    root.innerHTML = `
    <div class="box"><h3>How new palettes are made</h3><div class="bar" style="margin:0;align-items:center"><label for="prule" class="m" style="display:flex;gap:10px;align-items:center">Harmony<select id="prule" style="width:auto">${RULES.map(([k, n]) => `<option value="${k}" ${k === rule ? "selected" : ""}>${n}</option>`).join("")}</select></label><button id="predo" ${future.length ? "" : "disabled"}>Redo</button></div>
    <p class="m" style="margin:10px 0 0">Press <kbd>Space</kbd> for a new palette, <kbd>⌘Z</kbd> or <kbd>Ctrl Z</kbd> to undo, and <kbd>⇧⌘Z</kbd> to redo. Locked colors stay, and the first locked color sets the hue.</p></div>
    ${S ? `
    <div class="box"><h3>Edit one color</h3><div class="psw" role="group" aria-label="Choose a color">${c.map((x, i) => `<button data-sel="${i}" style="background:${x}" aria-pressed="${i === sel}" aria-label="Color ${i + 1}, ${x}, ${esc(name(x))}"></button>`).join("")}</div>
      <div class="ed" style="margin-top:16px"><div><div class="big" style="background:${h};color:${on(h)}">${h}</div><p style="margin:8px 0 0;font-weight:600">${esc(name(h))}</p>
        <div class="bar" style="margin:10px 0 0"><button data-mv="-1" ${sel ? "" : "disabled"} aria-label="Move left">←</button><button data-mv="1" ${sel < c.length - 1 ? "" : "disabled"} aria-label="Move right">→</button><button id="pdup" ${c.length >= 10 ? "disabled" : ""}>Copy it</button></div></div>
      <div>${[["Hue", "ph", 0, 360, H, "°"], ["Saturation", "ps", 0, 100, Sa, "%"], ["Lightness", "pl", 0, 100, L, "%"]].map(([n, id, a, b, v, u]) => `<div class="sl"><label for="${id}">${n}</label><input type="range" id="${id}" min="${a}" max="${b}" step="1" value="${Math.round(v)}"><output for="${id}">${Math.round(v)}${u}</output></div>`).join("")}
        <p class="m" style="margin:12px 0 0">Shades and tints. Pick one to use it.</p><div class="shade" role="group" aria-label="Shades and tints">${shades.map(x => `<button data-sh="${x}" style="background:${x};color:${on(x)}" aria-label="Use ${x}">${x === h ? "●" : ""}</button>`).join("")}</div>
        <p class="m" style="margin:14px 0 6px">Formats. Select one to copy it.</p><div class="fm">${[["HEX", h], ["RGB", `rgb(${to255(h).join(", ")})`], ["HSL", `hsl(${Math.round(H)} ${Math.round(Sa)}% ${Math.round(L)}%)`], ["OKLCH", `oklch(${(ok[0] * 100).toFixed(1)}% ${ok[1].toFixed(3)} ${ok[2].toFixed(1)})`], ["CMYK", `cmyk(${cmyk(h).join("%, ")}%)`]].map(([k, v]) => `<button data-cp="${esc(v)}"><b>${k}</b>${esc(v)}</button>`).join("")}</div></div></div></div>
    <div class="box"><h3>Sort</h3><div class="bar" style="margin:0"><button data-sort="dark">Dark to light</button><button data-sort="light">Light to dark</button><button data-sort="hue">By hue</button><button data-sort="rev">Reverse</button></div></div>
    <div class="box"><h3>How it looks to people with color blindness</h3><div class="bar" role="group" aria-label="Vision" style="margin:0 0 12px">${[["", "Typical"], ["protanopia", "No red cones"], ["deuteranopia", "No green cones"], ["tritanopia", "No blue cones"], ["achromatopsia", "No color"]].map(([k, n]) => `<button data-cb="${k}" aria-pressed="${k === cbv}">${n}</button>`).join("")}</div>
      <div class="strip2" role="img" aria-label="The palette as it may look">${c.map(x => { const y = see(x, cbv); return `<div style="background:${y};color:${on(y)}">${y}</div>`; }).join("")}</div><p class="m" style="margin:8px 0 0">A simulation of full color blindness (Machado 2009). Milder forms are more common.</p></div>
    <div class="box"><h3>Contrast between every pair</h3><p class="m" style="margin:0 0 10px">Body text needs 4.5 to 1 (AA). Large text needs 3 to 1. AAA is 7 to 1.</p><div class="ct"><table><thead><tr><th><span class="m" style="font-size:12px">Text ↓ on →</span></th>${c.map(x => `<th><i style="background:${x}"></i></th>`).join("")}</tr></thead><tbody>${c.map(a => `<tr><th><i style="background:${a}"></i></th>${c.map(b => { const r = ratio(a, b), t = a === b ? "" : r >= 7 ? "AAA" : r >= 4.5 ? "AA" : r >= 3 ? "Large" : "No"; return `<td style="background:${b};color:${a}"><div>${a === b ? "–" : `<b>Aa</b><br>${r.toFixed(1)} ${t}`}</div></td>`; }).join("")}</tr>`).join("")}</tbody></table></div></div>
    <div class="box"><h3>Gradient</h3><div class="gp" style="background:${gcss(c)}"></div><div class="bar"><button data-gk="linear" aria-pressed="${grad.kind === "linear"}">Linear</button><button data-gk="radial" aria-pressed="${grad.kind === "radial"}">Radial</button><button data-gk="conic" aria-pressed="${grad.kind === "conic"}">Conic</button>${grad.kind !== "radial" ? `<label class="m" style="display:flex;gap:10px;align-items:center">Angle<input type="range" id="pga" min="0" max="360" value="${grad.angle}" style="width:140px"><output>${grad.angle}°</output></label>` : ""}</div><div class="code"><pre tabindex="0"><code id="pgc">background: ${esc(gcss(c))};</code></pre><div style="margin-top:8px"><button id="pgcopy">Copy CSS</button></div></div></div>
    <div class="box"><h3>Export</h3><div class="bar" role="group" aria-label="Format" style="margin:0 0 10px">${Object.keys(EXPORTS).map(k => `<button data-fmt="${k}" aria-pressed="${k === fmt}">${k}</button>`).join("")}</div><div class="code"><pre tabindex="0"><code id="pexp">${esc(EXPORTS[fmt](c))}</code></pre><div class="bar"><button id="pexpc">Copy</button><button id="ppng">Download PNG</button><button id="psvg">Download SVG</button></div></div></div>` : `<p class="m" style="margin:0">Make a palette, paste colors, pick a sample or use a picture to open the editor, contrast grid, color-blind views, gradient and exports.</p>`}
    <div class="box"><h3>Colors from a picture</h3><div class="drop" id="pdrop"><p style="margin:0 0 10px">Drop a picture here, or choose one. It stays on your computer.</p><label class="bt" style="cursor:pointer">Choose a picture<input type="file" id="pimg" accept="image/*" style="position:absolute;opacity:0;width:1px;height:1px"></label><label class="m" style="display:inline-flex;gap:8px;align-items:center;margin-left:12px">Colors<select id="pk" style="width:auto">${[3, 4, 5, 6, 7, 8].map(n => `<option ${n === (c.length || 5) ? "selected" : ""}>${n}</option>`).join("")}</select></label></div></div>
    <div class="box"><h3>Saved palettes <small class="m" style="font-weight:400">${lib.length} in this browser</small></h3>${S ? `<form id="psave" class="bar" style="margin:0 0 12px"><input id="pname" maxlength="40" placeholder="Name this palette" aria-label="Palette name" style="flex:1 1 200px;min-height:44px;padding:0 12px;border:1px solid var(--l-rule);border-radius:9px;background:var(--l-bg)"><button class="go">Save</button></form>` : ""}
      <div class="sv">${lib.length ? lib.map((p, i) => `<div><span class="s" aria-hidden="true">${p.c.map(x => `<i style="background:${x}"></i>`).join("")}</span><b>${esc(p.n)}</b><button data-ld="${i}">Use</button><button data-del="${i}" aria-label="Delete ${esc(p.n)}">Delete</button></div>`).join("") : `<p class="m" style="margin:0">Nothing saved yet. Saved palettes stay in this browser only.</p>`}</div></div>`;
    wire();
  };
  const gcss = c => { const s = c.join(", "); return !c.length ? "none" : grad.kind === "radial" ? `radial-gradient(circle, ${s})` : grad.kind === "conic" ? `conic-gradient(from ${grad.angle}deg, ${s}, ${c[0]})` : `linear-gradient(${grad.angle}deg, ${s})`; };
  const redraw = () => { window.PALETTE_DRAW?.(); render(); };

  const wire = () => {
    const S = P.state, q = (s, f) => document.querySelectorAll("#pstudio " + s).forEach(f);
    $("#prule").onchange = e => { rule = e.target.value; try { localStorage.setItem("io-library-rule", rule); } catch {} };
    $("#predo").onclick = () => { P.redo(); redraw(); };
    q("[data-sel]", b => b.onclick = () => { sel = +b.dataset.sel; render(); $(`#pstudio [data-sel="${sel}"]`)?.focus(); });
    q("[data-mv]", b => b.onclick = () => { const o = S.c.map((x, i) => i), j = sel + +b.dataset.mv; [o[sel], o[j]] = [o[j], o[sel]]; permute(o); sel = j; redraw(); $(`#pstudio [data-mv="${b.dataset.mv}"]`)?.focus(); });
    if ($("#pdup")) $("#pdup").onclick = () => { const n = [...S.c]; n.splice(sel + 1, 0, S.c[sel]); const l = [...S.lock]; l.splice(sel + 1, 0, false); P.set({ ...S, c: n, lock: l, to: Object.fromEntries(Object.entries(S.to).map(([k, v]) => [k, /^\d+$/.test(v) && +v > sel ? String(+v + 1) : v])) }); sel++; redraw(); };
    const slide = () => { const v = ["ph", "ps", "pl"].map(id => +$("#" + id).value), x = fromHsl(...v); return x; };
    ["ph", "ps", "pl"].forEach((id, k) => { const e = $("#" + id); if (!e) return; e.oninput = () => { const x = slide(); e.nextElementSibling.textContent = e.value + (k ? "%" : "°"); const big = $("#pstudio .big"); big.style.background = x; big.style.color = on(x); big.textContent = x; }; e.onchange = () => { put(sel, slide()); redraw(); $("#" + id)?.focus(); }; });
    q("[data-sh]", b => b.onclick = () => { put(sel, b.dataset.sh); redraw(); });
    q("[data-cp]", b => b.onclick = () => cp(b.dataset.cp));
    q("[data-sort]", b => b.onclick = () => { const o = S.c.map((x, i) => i), k = b.dataset.sort; if (k === "rev") o.reverse(); else o.sort((a, z) => k === "hue" ? lch(S.c[a])[2] - lch(S.c[z])[2] : (k === "dark" ? 1 : -1) * (lch(S.c[a])[0] - lch(S.c[z])[0])); permute(o); redraw(); $(`#pstudio [data-sort="${k}"]`)?.focus(); });
    q("[data-cb]", b => b.onclick = () => { cbv = b.dataset.cb; render(); $(`#pstudio [data-cb="${cbv}"]`)?.focus(); });
    q("[data-gk]", b => b.onclick = () => { grad.kind = b.dataset.gk; render(); $(`#pstudio [data-gk="${grad.kind}"]`)?.focus(); });
    if ($("#pga")) $("#pga").oninput = e => { grad.angle = +e.target.value; e.target.nextElementSibling.textContent = grad.angle + "°"; $("#pstudio .gp").style.background = gcss(S.c); $("#pgc").textContent = `background: ${gcss(S.c)};`; };
    if ($("#pgcopy")) $("#pgcopy").onclick = () => cp(`background: ${gcss(S.c)};`);
    q("[data-fmt]", b => b.onclick = () => { fmt = b.dataset.fmt; render(); $(`#pstudio [data-fmt="${fmt}"]`)?.focus(); });
    if ($("#pexpc")) { $("#pexpc").onclick = () => cp(EXPORTS[fmt](S.c)); $("#ppng").onclick = () => png(S.c); $("#psvg").onclick = () => download(new Blob([svg(S.c)], { type: "image/svg+xml" }), "palette.svg"); }
    const take = async f => { if (!f || !/^image\//.test(f.type)) { say("That isn’t a picture"); return; } try { const c = await fromImage(f, +$("#pk").value); P.set(P.fresh(c)); sel = 0; redraw(); say("Colors taken from the picture"); } catch { say("Couldn’t read that picture"); } };
    $("#pimg").onchange = e => take(e.target.files[0]);
    const d = $("#pdrop"); d.ondragover = e => { e.preventDefault(); d.classList.add("on"); }; d.ondragleave = () => d.classList.remove("on"); d.ondrop = e => { e.preventDefault(); d.classList.remove("on"); take(e.dataTransfer.files[0]); };
    if ($("#psave")) $("#psave").onsubmit = e => { e.preventDefault(); const n = $("#pname").value.trim() || `Palette ${saved().length + 1}`; say(keep([{ n, c: S.c }, ...saved()]) ? "Saved" : "Couldn’t save in this browser"); render(); };
    q("[data-ld]", b => b.onclick = () => { const p = saved()[+b.dataset.ld]; if (p) { P.set(P.fresh(p.c)); sel = 0; redraw(); } });
    q("[data-del]", b => b.onclick = () => { const a = saved(); a.splice(+b.dataset.del, 1); keep(a); render(); });
  };

  // the strip: selecting a swatch opens it in the editor
  document.addEventListener("click", e => { const box = e.target.closest?.("#strip > div"); if (!box || e.target.closest("button,input,label")) return; sel = [...box.parentNode.children].indexOf(box); render(); $("#pstudio .ed")?.scrollIntoView({ block: "nearest", behavior: "smooth" }); });
  addEventListener("palette", () => { if ($("#pstudio")) render(); });
  addEventListener("keydown", e => {
    if (!$("#pstudio") || /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName) || document.activeElement?.isContentEditable) return;
    const z = (e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z";
    if (e.code === "Space" && !e.metaKey && !e.ctrlKey && !e.altKey && document.activeElement?.tagName !== "BUTTON") { e.preventDefault(); P.shuffle(); redraw(); }
    else if (z && e.shiftKey) { e.preventDefault(); P.redo(); redraw(); }
    else if (z) { e.preventDefault(); P.undo(); redraw(); }
  });

  const ui0 = window.PALETTE_UI;
  window.PALETTE_UI = (cpy, make) => { if (cpy) copy = cpy; ui0(cpy, make); const h2 = $("#pv")?.closest(".stage")?.previousElementSibling; if (h2 && !$("#pstudio")) h2.insertAdjacentHTML("beforebegin", `<h2>Palette studio</h2><div id="pstudio"></div>`); render(); };
})();
