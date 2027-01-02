// iola wave 1: the design tokens as files a designer can import (W3C design-tokens JSON, and CSS variables).
// Built from window.TOKENS and window.PLATE_COLORS, so the files always match the library. Links are data: URLs, so nothing is fetched.
(() => {
  const T = window.TOKENS || [], C = window.PLATE_COLORS || [], esc = v => String(v ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const slug = s => s.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  const json = { io: { light: {}, dark: {}, plate: {} } };
  for (const [v, what, light, dark] of T) { const k = v.replace(/^--io-/, ""); json.io.light[k] = { $type: "color", $value: light, $description: what }; json.io.dark[k] = { $type: "color", $value: dark, $description: what }; }
  C.forEach(([name, hex], i) => json.io.plate[slug(name)] = { $type: "color", $value: hex, $description: `Chart and slide color ${i + 1}` });
  const css = `/* iola design tokens. Apache-2.0. */\n:root{${T.map(([v, , l, d]) => `${v}:light-dark(${l},${d})`).join(";")};${C.map(([, h], i) => `--io-plate-${i + 1}:${h}`).join(";")}}\n`
    + `/* common names, if your project already uses them */\n:root{--background:var(--io-sheet);--foreground:var(--io-ink);--muted-foreground:var(--io-muted);--border:var(--io-rule);--ring:var(--io-accent-1);${C.slice(0, 5).map((_, i) => `--chart-${i + 1}:var(--io-plate-${i + 1})`).join(";")}}\n`;
  const href = (type, s) => `data:${type};charset=utf-8,${encodeURIComponent(s)}`;
  window.GUIDES.push(["tokens", "Design tokens", "Get started", "The library's colors as files you can import into a design tool or a stylesheet.", t => `
<h2>Download</h2><p><a class="btn" download="iola-tokens.json" href="${href("application/json", JSON.stringify(json, null, 2))}">iola-tokens.json</a> <a class="btn" download="iola-tokens.css" href="${href("text/css", css)}">iola-tokens.css</a></p>
<p>The JSON follows the W3C design-tokens format, which Figma variable importers and Style Dictionary read. The CSS sets each variable for light and dark with <code>light-dark()</code>. Both are free under Apache-2.0.</p>
<h2>What's in them</h2>${t.table(["Token", "Used for", "Light", "Dark"], T.map(([v, what, l, d]) => [`<code>${esc(v)}</code>`, esc(what), `<code>${l}</code>`, `<code>${d}</code>`]), true)}
<h2>Chart and slide colors</h2>${t.table(["Token", "Name", "Value"], C.map(([n, h], i) => [`<code>--io-plate-${i + 1}</code>`, esc(n), `<code>${h}</code>`]), true)}
<p>If your project already uses names like <code>--background</code> or <code>--chart-1</code>, the CSS file maps them to these at the end.</p>`]);
})();
