#!/usr/bin/env python3
"""Build solutions/index.html and one page per solution from solutions-data.json, using pricing.html as the page shell
(head, header, footer). Industry pages take their title, list and sample check from the Enterprise page's ocean sections,
so their copy stays in step with industries.html. Rerun after editing solutions-data.json or the oceans:
    python3 tools/build_solutions.py
"""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / "solutions-data.json").read_text())
SHELL = (ROOT / "pricing.html").read_text()
IND = (ROOT / "industries.html").read_text()
ICON = {"people": "M8 2.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 13.5c.7-2.5 2.7-3.8 5-3.8s4.3 1.3 5 3.8", "gate": "M2.5 13.5V4M13.5 13.5V4M2.5 6h11M5 6v7.5M8 6v7.5M11 6v7.5",
        "check": "M4 8.5 7 11.5l5-7M8 1.5l5.5 2v4c0 3.2-2.3 6-5.5 7-3.2-1-5.5-3.8-5.5-7v-4z", "chip": "M4.5 4.5h7v7h-7zM6.5 2v2.5M9.5 2v2.5M6.5 11.5V14M9.5 11.5V14M2 6.5h2.5M2 9.5h2.5M11.5 6.5H14M11.5 9.5H14",
        "bank": "M2 6 8 2.5 14 6M3 6v6M6 6v6M10 6v6M13 6v6M2 13.5h12", "spark": "M8 2v3M8 11v3M2 8h3M11 8h3M4 4l2 2M10 10l2 2M12 4l-2 2M6 10l-2 2",
        "robot": "M4 6h8v6.5H4zM8 3v3M6 9h.01M10 9h.01M2.5 8.5v2M13.5 8.5v2", "desk": "M2 7h12M3.5 7v6.5M12.5 7v6.5M5.5 4h5v3h-5z"}
ico = lambda k, s=20: f'<svg viewBox="0 0 16 16" width="{s}" height="{s}" aria-hidden="true"><path d="{ICON[k]}" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
esc = html.escape


def ocean(oid):
    m = re.search(r'<(\w+) class="ocean"[^>]*id="%s"' % oid, IND)
    nxt = IND.find('class="ocean"', m.end())
    seg = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", IND[m.start(): nxt if nxt > 0 else m.start() + 60000])
    txt = lambda x: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x))).strip()
    ps = [txt(x) for x in re.findall(r"<p[^>]*>(.*?)</p>", seg, re.S)]
    ps = [p for p in ps if p and not p.startswith("Ocean ") and p != "iolin in"]
    return {"title": txt(re.search(r"<h3[^>]*>(.*?)</h3>", seg, re.S).group(1)), "list": ps[0] if ps else "", "check": ps[1] if len(ps) > 1 else ""}


def page(rel_depth, title, desc, canon, crumb, main_html):
    s = SHELL
    s = re.sub(r"<title>[^<]*</title>", f"<title>{esc(title)} | io threads</title>", s, 1)
    s = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?title" content=")[^"]*"', lambda m: m.group(1) + esc(title) + ' | io threads"', s)
    s = re.sub(r'(<meta (?:name|property)="(?:og:|twitter:)?description" content=")[^"]*"', lambda m: m.group(1) + esc(desc) + '"', s)
    s = s.replace("https://io-threads.com/pricing.html", "https://io-threads.com/" + canon)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": "https://io-threads.com/" + u} for i, (n, u) in enumerate(crumb)]}
    s = re.sub(r'<script type="application/ld\+json">.*?</script>', lambda _: '<script type="application/ld+json">' + json.dumps(ld) + "</script>", s, 1, flags=re.S)
    a, b = s.index("<main"), s.index("</style>", s.index('<style id="pricing-css">')) + len("</style>")
    s = s[:a] + main_html + s[b:]
    s = s.replace(' href="pricing.html" aria-current="page"', ' href="pricing.html"').replace('<a href="solutions/">Solutions</a>', '<a href="solutions/" aria-current="page">Solutions</a>')
    if rel_depth:   # pages in solutions/: every relative link and asset moves up one folder
        up = "../" * rel_depth
        s = re.sub(r'(\b(?:href|src)=")(?!https?:|#|mailto:|data:|/|\.\./|§)([^"]*)"', lambda m: m.group(1) + up + m.group(2) + '"', s)
        s = re.sub(r'((?:href|\.href)\s*=\s*["\'])(?!https?:|#|mailto:|/|\.\./)((?:app|login|join|iolin/|index)[^"\']*)', lambda m: m.group(1) + up + m.group(2), s)
    return s.replace('href="§', 'href="')   # links between solution pages stay in the folder


CSS = """<style id="sol-css">main#main>section{display:block}.sol-hero{padding:var(--sp6) 0 var(--sp4);max-width:760px}.sol-hero .sol-ic{display:inline-grid;place-items:center;width:44px;height:44px;border-radius:12px;background:color-mix(in oklch,var(--accent) 16%,transparent);color:var(--accent);margin-bottom:var(--sp3)}
.sol-hero h1{margin:6px 0 var(--sp3)}.sol-hero p.lead{font-size:1.15rem;color:var(--muted);margin:0}.sol-tag{display:inline-block;font-size:.8rem;font-weight:600;color:var(--accent);margin-left:8px}
.sol-cta{display:flex;gap:var(--sp3);flex-wrap:wrap;margin-top:var(--sp4)}.sol-g{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:var(--sp3);margin-top:var(--sp3)}
.sol-c{padding:var(--sp4);border:1px solid var(--rule);border-radius:var(--radius,12px);background:var(--sheet,var(--paper))}.sol-c h3{margin:0 0 6px;font-size:1.02rem}.sol-c p{margin:0;color:var(--muted);font-size:.95rem}
.sol-steps{list-style:none;margin:var(--sp3) 0 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:var(--sp4);counter-reset:s}.sol-steps li{counter-increment:s;padding-top:var(--sp3);border-top:2px solid var(--accent)}
.sol-steps li::before{content:counter(s);display:block;font-weight:700;color:var(--accent);margin-bottom:4px}.sol-steps b{display:block}.sol-steps span{color:var(--muted);font-size:.95rem}
.sol-more{margin-top:var(--sp6);padding:var(--sp5);border-radius:var(--radius,12px);background:color-mix(in oklch,var(--paper) 90%,var(--ink) 5%);display:flex;justify-content:space-between;gap:var(--sp4);flex-wrap:wrap;align-items:center}.sol-more h2{margin:0}
.sol-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:var(--sp3);margin-top:var(--sp3)}.sol-list a{display:flex;gap:12px;align-items:flex-start;padding:var(--sp4);border:1px solid var(--rule);border-radius:var(--radius,12px);text-decoration:none;color:var(--ink)}
.sol-list a:hover{border-color:var(--accent)}.sol-list svg{flex:none;color:var(--accent)}.sol-list b{display:block}.sol-list span{color:var(--muted);font-size:.92rem}</style>"""


def more_block(prefix):
    return f'<section class="sol-more"><div><h2>Pick where to start</h2><p class="fine" style="margin:6px 0 0">Plans start free. Teams and tests get a quote.</p></div><p class="sol-cta" style="margin:0"><a class="btn solid" href="{prefix}contact.html">Talk to the team</a><a class="btn line" href="{prefix}pricing.html">See pricing</a></p></section>'


def build():
    out = ROOT / "solutions"; out.mkdir(exist_ok=True)
    allsol = [("use", x) for x in D["use"]] + [("industry", x) for x in D["industry"]]
    for kind, x in allsol:
        if kind == "use":
            tag = f'<span class="sol-tag">{esc(x["tag"])}</span>' if x.get("tag") else ""
            body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><span class="sol-ic">{ico(x["icon"], 22)}</span><p class="label">Solutions · {esc(x["label"])}{tag}</p><h1>{esc(x["title"])}</h1><p class="lead">{esc(x["lead"])}</p>
    <p class="sol-cta"><a class="btn solid" href="{x["cta"][0]}">{esc(x["cta"][1])}</a><a class="btn line" href="{x["more"][0]}">{esc(x["more"][1])}</a></p></div>
  <section aria-labelledby="h-what"><h2 id="h-what">What you get</h2><div class="sol-g">{"".join(f'<div class="sol-c"><h3>{esc(a)}</h3><p>{esc(b)}</p></div>' for a, b in x["cards"])}</div></section>
  <section aria-labelledby="h-how"><h2 id="h-how">How it works</h2><ol class="sol-steps">{"".join(f'<li><b>{esc(a)}</b><span>{esc(b)}</span></li>' for a, b in x["steps"])}</ol></section>
  {more_block("")}
</main>
{CSS}'''
            title, desc = x.get("seo", x["title"]), x["lead"]
        else:
            o = ocean(x["ocean"])
            body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><span class="sol-ic">{ico(x["icon"], 22)}</span><p class="label">Solutions · By industry</p><h1>{esc(o["title"])}</h1><p class="lead">{esc(o["list"])}</p>
    <p class="sol-cta"><a class="btn solid" href="industries.html#{x["ocean"]}">See the checks</a><a class="btn line" href="contact.html">Talk to the team</a></p></div>
  <section aria-labelledby="h-check"><h2 id="h-check">A check we run here</h2><div class="sol-c" style="margin-top:var(--sp3)"><p style="color:var(--ink);font-size:1.05rem">{esc(o["check"])}</p></div></section>
  <section aria-labelledby="h-ways"><h2 id="h-ways">Ways to start</h2><div class="sol-list">{"".join(f'<a href="§{u["slug"]}.html">{ico(u["icon"])}<div><b>{esc(u["menu"])}</b><span>{esc(u["line"])}</span></div></a>' for u in D["use"])}</div></section>
  {more_block("")}
</main>
{CSS}'''
            title, desc = x["menu"], x.get("desc") or (o["list"] if len(o["list"]) <= 160 else o["list"][:157].rsplit(" ", 1)[0] + "…")
        (out / f'{x["slug"]}.html').write_text(page(1, title, desc, f'solutions/{x["slug"]}.html', [("Home", ""), ("Solutions", "solutions/"), (title, f'solutions/{x["slug"]}.html')], body))
    col = lambda k: "".join(f'<a href="§{x["slug"]}.html">{ico(x["icon"])}<div><b>{esc(x["menu"])}</b><span>{esc(x["line"])}</span></div></a>' for x in D[k])
    idx = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Solutions</p><h1>Solutions</h1><p class="lead">Start from the job you need done, or from your industry.</p></div>
  <section aria-labelledby="h-use"><h2 id="h-use">By use case</h2><div class="sol-list">{col("use")}</div></section>
  <section aria-labelledby="h-ind"><h2 id="h-ind">By industry</h2><div class="sol-list">{col("industry")}</div></section>
  {more_block("")}
</main>
{CSS}'''
    (out / "index.html").write_text(page(1, "Solutions", "io threads solutions by use case and by industry: agents inside your company, release gates in CI, claim checks, and five industries.", "solutions/", [("Home", ""), ("Solutions", "solutions/")], idx))
    # the header menu reads the same list
    menu = {"use": [{k: x[k] for k in ("slug", "icon", "menu", "line")} for x in D["use"]], "industry": [{k: x[k] for k in ("slug", "icon", "menu", "line")} for x in D["industry"]], "icons": ICON}
    js = (ROOT / "solutions-menu.js").read_text()
    js = re.sub(r"var MENU = .*?; // generated", "var MENU = " + json.dumps(menu, ensure_ascii=False) + "; // generated", js, flags=re.S)
    (ROOT / "solutions-menu.js").write_text(js)
    print("built", len(allsol) + 1, "pages")


if __name__ == "__main__":
    build()
