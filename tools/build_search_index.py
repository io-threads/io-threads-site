#!/usr/bin/env python3
"""search-index.json for the site search (operator 01-02: "add search"): every public page, every API docs page
(each h2 with an id in api.html), and every iola piece and guide. Rerun after adding pages:
    python3 tools/build_search_index.py
"""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {"404.html", "app.html", "ops.html", "looop.html", "team.html", "login.html", "iolin/web/index.html"}
txt = lambda x: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x))).strip()
out = []
pages = sorted(p for p in ROOT.glob("*.html")) + sorted(ROOT.glob("solutions/*.html")) + sorted(ROOT.glob("blog/*.html")) + sorted(ROOT.glob("developers/*.html")) + [ROOT / "iolin/index.html", ROOT / "verify/index.html"]
for p in pages:
    rel = str(p.relative_to(ROOT))
    if rel in SKIP or not p.exists(): continue
    s = p.read_text()
    if 'name="robots" content="noindex' in s: continue
    t = re.search(r"<title>(.*?)</title>", s, re.S); d = re.search(r'<meta name="description" content="([^"]*)"', s)
    url = rel[:-10] if rel.endswith("index.html") else rel
    sec = "Solutions" if rel.startswith("solutions/") else "Blog" if rel.startswith("blog/") else "Developers" if rel.startswith("developers/") else "Pages"
    out.append({"t": txt(t.group(1)).replace(" | io threads", "").replace(" · io threads", "") if t else rel, "u": url, "d": html.unescape(d.group(1)) if d else "", "s": sec})
api = (ROOT / "api.html").read_text()
for m in re.finditer(r'<h2[^>]*id="([^"]+)"[^>]*>(.*?)</h2>', api, re.S):
    nxt = api[m.end(): m.end() + 1500]; p1 = re.search(r"<p[^>]*>(.*?)</p>", nxt, re.S)
    out.append({"t": txt(m.group(2)), "u": "api.html#" + m.group(1), "d": txt(p1.group(1))[:150] if p1 else "", "s": "API docs"})
content = (ROOT / "iola/content.js").read_text() + (ROOT / "iola/diagram-samples.js").read_text()
for m in re.finditer(r'\{ id: "([^"]+)", n: "([^"]+)", g: "([^"]+)", s: "([^"]+)"', content):
    out.append({"t": m.group(2), "u": "iola/#" + m.group(1), "d": m.group(4), "s": "iola · " + m.group(3)})
for m in re.finditer(r'\{ type: "([^"]+)", n: "([^"]+)", s: "([^"]+)"', content):
    out.append({"t": m.group(2) + " diagram", "u": "iola/#diagram-" + m.group(1), "d": m.group(3), "s": "iola · Diagrams"})
guides = (ROOT / "iola/guides.js").read_text() + (ROOT / "iola/slide-areas.js").read_text()
for m in re.finditer(r'\["([a-z-]+)", "([^"]+)", "(Get started|Foundations|Use it well)", "([^"]+)"', guides):
    out.append({"t": m.group(2), "u": "iola/#" + m.group(1), "d": m.group(4), "s": "iola · " + m.group(3)})
(ROOT / "search-index.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print(len(out), "entries")
