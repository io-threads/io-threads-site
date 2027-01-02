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
        "robot": "M4 6h8v6.5H4zM8 3v3M6 9h.01M10 9h.01M2.5 8.5v2M13.5 8.5v2", "desk": "M2 7h12M3.5 7v6.5M12.5 7v6.5M5.5 4h5v3h-5z",
        "shield": "M8 1.5l5.5 2v4c0 3.2-2.3 6-5.5 7-3.2-1-5.5-3.8-5.5-7v-4zM6 8l1.5 1.5L10.5 6", "repeat": "M3 6a5 5 0 0 1 9-2M13 10a5 5 0 0 1-9 2M12 1.5V4H9.5M4 14.5V12h2.5",
        "map": "M2 4l4-1.5 4 1.5 4-1.5v10l-4 1.5-4-1.5-4 1.5zM6 2.5v10M10 4v10", "server": "M2.5 3h11v4h-11zM2.5 9h11v4h-11zM5 5h.01M5 11h.01",
        "flask": "M6 2h4M6.5 2v4L3 13h10L9.5 6V2M4.5 10h7", "book": "M3 3h4a1.5 1.5 0 0 1 1.5 1.5V13A1.5 1.5 0 0 0 7 12H3zM13 3H9.5A1.5 1.5 0 0 0 8 4.5V13a1.5 1.5 0 0 1 1.5-1H13z",
        "cap": "M1.5 6 8 3l6.5 3L8 9zM4 7.5v3c1.2 1 2.6 1.5 4 1.5s2.8-.5 4-1.5v-3",
        "term": "M2.5 3.5h11v9h-11zM5 7l2 1.5L5 10M8.5 10h3", "receipt": "M4 2h8v12l-2-1.2L8 14l-2-1.2L4 14zM6 5.5h4M6 8h4", "plug": "M6 2v3M10 2v3M4.5 5h7v2.5a3.5 3.5 0 0 1-7 0zM8 11v3", "doc": "M4 2h6l3 3v9H4zM10 2v3h3M6 8h5M6 10.5h5", "hist": "M8 3.5A4.5 4.5 0 1 1 3.5 8M8 5.5V8l2 1.5M3.5 3.5V6H6", "feed": "M3 12.5a.5.5 0 1 0 0 .1M3 8a5 5 0 0 1 5 5M3 3a10 10 0 0 1 10 10"}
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
    s = s.replace(' href="pricing.html" aria-current="page"', ' href="pricing.html"')
    if canon.startswith("solutions/"): s = s.replace('<a href="solutions/">Solutions</a>', '<a href="solutions/" aria-current="page">Solutions</a>', 1)
    if rel_depth:   # pages in solutions/: every relative link and asset moves up one folder
        up = "../" * rel_depth
        s = re.sub(r'(\b(?:href|src)=")(?!https?:|#|mailto:|data:|/|\.\./|§)([^"]*)"', lambda m: m.group(1) + up + m.group(2) + '"', s)
        s = re.sub(r'((?:href|\.href)\s*=\s*["\'])(?!https?:|#|mailto:|/|\.\./)((?:app|login|join|iolin/|index)[^"\']*)', lambda m: m.group(1) + up + m.group(2), s)
    return s.replace('href="§', 'href="')   # links between solution pages stay in the folder


CSS = """<style id="sol-css">/* designer pass: one family, calm headings, cards and steps on one rhythm */
main#main{font-family:var(--f-display,inherit)}main#main code,main#main pre,main#main kbd{font-family:ui-monospace,Menlo,monospace}
main#main h1,main#main h2{text-shadow:none!important;background:none}main#main>section{padding-block:clamp(40px,5vw,64px)!important;border-bottom:1px solid color-mix(in oklch,var(--rule) 60%,transparent)}main#main>section:last-of-type{border-bottom:0}
main#main h2{font-size:clamp(1.6rem,2.6vw,2rem);font-weight:500;letter-spacing:-.02em;line-height:1.15;margin:0 0 var(--sp4)}main#main h3{font-size:1.05rem;font-weight:600;letter-spacing:-.005em;line-height:1.3}
.sol-c,.pf-c{padding:22px 22px 24px!important;border-radius:14px!important}.sol-c h3,.pf-c h3{margin:0 0 6px}.sol-c p,.pf-c p{font-size:.95rem;line-height:1.55;color:var(--muted)}
.pf-c small{display:block;margin-bottom:10px;font-size:.72rem!important;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--accent)}
.sol-steps li{border-top:1px solid var(--rule)!important;padding-top:20px!important}.sol-steps li::before{display:grid!important;place-items:center;width:28px;height:28px;border-radius:50%;margin-bottom:12px!important;font-size:.85rem;color:var(--accent);border:1px solid var(--accent)}.sol-steps b{font-weight:600;margin-bottom:4px}.sol-steps span{line-height:1.5}
.sol-more{display:grid!important;grid-template-columns:minmax(0,1fr) auto;gap:var(--sp4) var(--sp5);align-items:center;padding:clamp(24px,3.5vw,40px)!important;border-radius:18px!important;margin:var(--sp6) 0 var(--sp7)!important;border-bottom:0!important}.sol-more h2{margin:0 0 6px!important;font-size:clamp(1.4rem,2.2vw,1.7rem)!important}.sol-more .fine{margin:0!important}.sol-more .sol-cta{margin:0!important;justify-content:flex-end;flex-wrap:nowrap}
@media(max-width:720px){.sol-more{grid-template-columns:minmax(0,1fr)}.sol-more .sol-cta{justify-content:flex-start;flex-wrap:wrap}}
main#main .lead,main#main .sol-hero p,main#main .pf-hero p,.sp-search,.sp-hero p{font-family:var(--f-display,inherit)}main#main h1{text-shadow:none}
.dl-c{display:flex;gap:var(--sp4);align-items:flex-start;padding:var(--sp4);border:1px solid var(--rule);border-radius:var(--radius,12px);background:var(--sheet,var(--paper));margin-top:var(--sp3)}.dl-ic{flex:none;display:grid;place-items:center;width:56px;height:56px;border-radius:14px;color:var(--accent);background:color-mix(in oklch,var(--accent) 14%,transparent)}.dl-b h3{margin:0 0 4px}.dl-b p{margin:0 0 10px;color:var(--muted)}.dl-btns{display:flex;gap:var(--sp3);flex-wrap:wrap}
main#main>section{display:block}.sol-hero{padding:var(--sp6) 0 var(--sp4);max-width:760px}.sol-hero .sol-ic{display:inline-grid;place-items:center;width:44px;height:44px;border-radius:12px;background:color-mix(in oklch,var(--accent) 16%,transparent);color:var(--accent);margin-bottom:var(--sp3)}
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
        if kind == "industry" and x.get("link"): continue   # an industry entry that points at a use-case page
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
            title, desc = x.get("seo", x["title"]), x.get("desc", x["lead"])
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
  {"".join(f'<section aria-labelledby="h-{g[:4].lower()}"><h2 id="h-{g[:4].lower()}">{esc(g)}</h2><div class="sol-list">' + "".join(f'<a href="§{x["slug"]}.html">{ico(x["icon"])}<div><b>{esc(x["menu"])}</b><span>{esc(x["line"])}</span></div></a>' for x in D["use"] if x.get("group") == g) + '</div></section>' for g in dict.fromkeys(x.get("group", "By use case") for x in D["use"]))}
  <section aria-labelledby="h-ind"><h2 id="h-ind">By industry</h2><div class="sol-list">{col("industry")}</div></section>
  {more_block("")}
</main>
{CSS}'''
    (out / "index.html").write_text(page(1, "Solutions", "io threads solutions by use case and by industry: agents inside your company, release gates in CI, claim checks, and five industries.", "solutions/", [("Home", ""), ("Solutions", "solutions/")], idx))
    # the header menu reads the same list
    menu = {"use": [{k: x.get(k) for k in ("slug", "icon", "menu", "line", "group")} for x in D["use"]], "industry": [{k: x[k] for k in ("slug", "icon", "menu", "line")} for x in D["industry"]], "icons": ICON}
    js = (ROOT / "solutions-menu.js").read_text()
    js = re.sub(r"var MENU = .*?; // generated", "var MENU = " + json.dumps(menu, ensure_ascii=False) + "; // generated", js, flags=re.S)
    (ROOT / "solutions-menu.js").write_text(js)
    print("built", len(allsol) + 1, "pages")



KIT = {"size": "161 KB", "agent": "137 KB", "replay": "136 KB"}


def build_bridge():
    """iolin/index.html: the free iolin bridge (operator 01-02: "/iolin/ should be the bridge, the heavy one is for enterprise")."""
    cards = [("Watch it live", "Your runs, plus the coding agents, terminals and local ports running now."), ("Every run, over time", "Each run adds a session to your bridge, so you can see every check over time."),
             ("Check receipts offline", "Verify a signed receipt someone sent you, in the folder with their files."), ("Signed agent logs", "Each tool call an agent makes gets a signed, chained record.")]
    steps = [("Get the kit", "One command fetches the latest kit into the iolin folder in your home."), ("Open your bridge", "It opens in your browser. Each run adds a session."), ("Check what you got", "Verify any receipt offline, yours or someone else's.")]
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><span class="sol-ic">{ico("desk", 22)}</span><p class="label">iolin bridge · Free</p><h1>iolin bridge</h1><p class="lead">Watch your agents run on your own computer, and check every receipt yourself. Free, and your bridge stays on your computer.</p>
    <p class="sol-cta"><a class="btn solid" href="verify/#h-dl">Get the bridge</a><a class="btn line" href="verify/">Check a receipt</a></p></div>
  <section aria-labelledby="h-what"><h2 id="h-what">What you get</h2><div class="sol-g">{"".join(f'<div class="sol-c"><h3>{esc(a)}</h3><p>{esc(b)}</p></div>' for a, b in cards)}</div></section>
  <section aria-labelledby="h-how"><h2 id="h-how">How it works</h2><ol class="sol-steps">{"".join(f'<li><b>{esc(a)}</b><span>{esc(b)}</span></li>' for a, b in steps)}</ol></section>
  <section aria-labelledby="h-dl"><h2 id="h-dl">Download</h2><div class="dl-c"><span class="dl-ic">{ico("desk", 26)}</span><div class="dl-b"><h3>iolin bridge kit</h3><p>{esc(KIT["size"])} · Needs Python 3 · Mac, Linux or Windows</p>
    <p class="dl-btns"><a class="btn solid" href="verify/iolin-verify-kit.zip" download>Download the zip</a><a class="btn line" href="verify/#h-dl">Copy the install line</a></p>
    <p class="fine">In the folder, run <code>python3 iolin.py --open</code>. Also: <a href="verify/agent-kit.zip" download>Agent kit</a> ({esc(KIT["agent"])}) and <a href="verify/replay-kit.zip" download>Replay kit</a> ({esc(KIT["replay"])}).</p></div></div></section>
  <section class="sol-more"><div><h2>When your team needs more</h2><p class="fine" style="margin:6px 0 0">iolin Enterprise adds team accounts, SSO, iolin web and the Pull Test.</p></div><p class="sol-cta" style="margin:0"><a class="btn solid" href="pricing.html">See iolin Enterprise</a><a class="btn line" href="§web/">Open iolin web</a></p></section>
</main>
{CSS}'''
    html_ = page(1, "iolin bridge", "iolin bridge is free: watch your agents run on your own computer, and check every signed receipt yourself, offline.", "iolin/", [("Home", ""), ("iolin bridge", "iolin/")], body)
    (ROOT / "iolin" / "index.html").write_text(html_.replace('<a href="../iolin/web/" data-looop>', '<a href="web/" data-looop>'))



def changelog_entries():
    """Every change, newest first: changelog-data.json (site, docs, iola, solutions) plus the iolin API releases in api.html."""
    import datetime
    data = json.loads((ROOT / "changelog-data.json").read_text())
    out = [dict(e) for e in data["entries"]]
    api = (ROOT / "api.html").read_text(); i = api.index('id="h-versions"'); sec = api[api.rfind("<section", 0, i): api.index("</section>", i)]
    for row in re.findall(r"<tr>(.*?)</tr>", sec, re.S):
        cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        if len(cells) < 2: continue
        d = html.unescape(re.sub(r"<[^>]+>", "", cells[0])).strip()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d): continue
        line = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", cells[1]))).strip()
        out.append({"date": d, "type": "API", "verb": "Updated", "title": f"iolin API release {d}", "url": "api.html#h-versions", "line": line})
    out.sort(key=lambda e: e["date"], reverse=True)
    return out


def build_changelog():
    """changelog.html (one list for every kind of change, filter by type, search) and feed.xml (RSS)."""
    import datetime
    E = changelog_entries(); types = list(dict.fromkeys(["API", "Site", "Docs", "iola", "Solutions"] + [e["type"] for e in E]))
    TI = {"API": "stage1" if "stage1" in ICON else "gate", "Site": "desk", "Docs": "book", "iola": "spark", "Solutions": "people"}
    days = {}
    for e in E: days.setdefault(e["date"], []).append(e)
    fmt = lambda d: datetime.date.fromisoformat(d).strftime("%B %-d, %Y")
    items = "".join(f'<section class="cl-day" data-day="{d}"><h2 class="cl-d">{fmt(d)}</h2><ul>' + "".join(
        f'<li class="cl-e" data-type="{esc(e["type"])}"><span class="cl-ic">{ico(TI.get(e["type"], "doc") if TI.get(e["type"], "doc") in ICON else "desk", 16)}</span><div><a href="{e["url"]}"><b>{esc(e["title"])}</b></a><p><span class="cl-v">{esc(e["verb"])}</span> {esc(e["line"])}</p><small>{esc(e["type"])} · {fmt(d)}</small></div></li>' for e in L) + "</ul></section>" for d, L in days.items())
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Changelog</p><h1>What’s new</h1><p class="lead">Every change to the iolin API, the docs, iola, solutions and the site, newest first.</p>
    <p class="cl-sub"><a href="feed.xml">Subscribe with RSS</a></p></div>
  <div class="cl-bar" role="search"><input id="cl-q" type="search" placeholder="Search changes" aria-label="Search changes" autocomplete="off"><div class="cl-f" role="group" aria-label="Type"><button type="button" data-t="" aria-pressed="true">All</button>{"".join(f'<button type="button" data-t="{esc(t)}" aria-pressed="false">{esc(t)}</button>' for t in types)}</div></div>
  <div id="cl-list">{items}</div><p id="cl-none" class="fine" hidden>No changes match. <button type="button" id="cl-reset">Reset</button></p>
</main>
{CSS}<style>.cl-sub{{margin-top:var(--sp3)}}.cl-bar{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:var(--sp4) 0 var(--sp3)}}#cl-q{{flex:1 1 240px;min-height:40px;padding:0 12px;border:1px solid var(--rule);border-radius:9px;background:var(--sheet,var(--paper));color:var(--ink);font:inherit}}
.cl-f{{display:inline-flex;flex-wrap:wrap;gap:2px;padding:3px;border:1px solid var(--rule);border-radius:10px}}.cl-f button{{all:unset;cursor:pointer;padding:6px 12px;border-radius:7px;font-size:.9rem;color:var(--muted)}}.cl-f button[aria-pressed=true]{{background:var(--ink);color:var(--paper)}}
.cl-day{{display:block!important;padding:0!important;border:0!important}}.cl-d{{font-size:1.05rem;margin:var(--sp5) 0 var(--sp2);color:var(--muted)}}.cl-day ul{{list-style:none;margin:0;padding:0}}.cl-e{{display:flex;gap:14px;padding:14px 0;border-top:1px solid var(--rule)}}.cl-ic{{flex:none;display:grid;place-items:center;width:32px;height:32px;border-radius:9px;color:var(--accent);background:color-mix(in oklch,var(--accent) 14%,transparent)}}
.cl-e a{{text-decoration:none;color:var(--ink)}}.cl-e a:hover b{{text-decoration:underline}}.cl-e p{{margin:4px 0 2px;color:var(--muted);max-width:70ch}}.cl-v{{font-weight:600;color:var(--ink)}}.cl-e small{{color:var(--muted);font-size:.8rem}}#cl-none button{{all:unset;cursor:pointer;color:var(--accent);text-decoration:underline}}</style>
<script>(function(){{var q=document.getElementById("cl-q"),bs=document.querySelectorAll(".cl-f button"),t="",none=document.getElementById("cl-none");
function run(){{var w=q.value.toLowerCase().trim(),any=false;document.querySelectorAll(".cl-day").forEach(function(d){{var k=false;d.querySelectorAll(".cl-e").forEach(function(e){{var ok=(!t||e.dataset.type===t)&&(!w||e.textContent.toLowerCase().indexOf(w)>=0);e.hidden=!ok;k=k||ok}});d.hidden=!k;any=any||k}});none.hidden=any}}
q.addEventListener("input",run);bs.forEach(function(b){{b.onclick=function(){{t=b.dataset.t;bs.forEach(function(x){{x.setAttribute("aria-pressed",String(x===b))}});run()}}}});document.getElementById("cl-reset").onclick=function(){{q.value="";t="";bs.forEach(function(x,i){{x.setAttribute("aria-pressed",String(i===0))}});run()}};}})();</script>'''
    s = page(0, "Changelog", "What’s new at io threads: every change to the iolin API, the docs, iola, solutions and the site, newest first.", "changelog.html", [("Home", ""), ("Changelog", "changelog.html")], body)
    s = s.replace("</head>", '<link rel="alternate" type="application/rss+xml" title="io threads changelog" href="feed.xml">\n</head>', 1)
    (ROOT / "changelog.html").write_text(s)
    # RSS 2.0
    rfc = lambda d: datetime.datetime.fromisoformat(d + "T12:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
    xe = lambda v: html.escape(v, quote=False)
    feed = '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>io threads changelog</title><link>https://io-threads.com/changelog.html</link><description>Every change to the iolin API, the docs, iola, solutions and the site.</description><language>en-us</language>\n' + "".join(
        f'<item><title>{xe(e["verb"] + ": " + e["title"])}</title><link>https://io-threads.com/{xe(e["url"])}</link><guid isPermaLink="false">{xe(e["date"] + ":" + e["type"] + ":" + e["title"])}</guid><pubDate>{rfc(e["date"])}</pubDate><category>{xe(e["type"])}</category><description>{xe(e["line"])}</description></item>\n' for e in E[:60]) + "</channel></rss>\n"
    (ROOT / "feed.xml").write_text(feed)



def build_platform():
    """platform.html: the product overview Product leads to. The panel is sample data, and says so."""
    rows = [("triage-bot", "Support", "acme-prod", "2 min ago", "Covered"), ("release-gate", "Engineering", "acme-prod", "1 h ago", "Covered"), ("invoice-agent", "Finance", "acme-ops", "yesterday", "Covered"), ("legacy-scout", "Ops", "not bound", "3 days ago", "Not covered")]
    tint = ["var(--accent)", "#2F5D8C", "#1F7A45", "#B87700"]
    panel = "".join(f'<li><span class="pf-ic" style="--t:{tint[i % 4]}">{ico(["spark", "gate", "bank", "robot"][i], 18)}</span><span class="pf-n"><b>{esc(a)}</b><code>{esc(h)}</code></span><span class="pf-o"><i>{esc(t[:2].upper())}</i>{esc(t)}</span><span class="pf-l">{esc(l)}</span><span class="pf-s{" pf-no" if c != "Covered" else ""}">{esc(c)}</span></li>' for i, (a, t, h, l, c) in enumerate(rows))
    ladder = [("iolin bridge", "Free", "Watch your agents on your own computer, and check any receipt offline.", "iolin/"), ("iolin API", "Monthly plans", "Checks before, during and after training, with a signed verdict.", "sample-report.html"),
              ("iolin for teams", "iolin Enterprise", "SSO, roles, every agent run and one bill for the team.", "solutions/agents-at-work.html"), ("iolin web and host", "iolin Enterprise", "Private AI in the browser, or iolin on your own hardware.", "iolin/web/")]
    body = f'''<main class="wrap" id="main">
  <div class="pf-hero"><div><p class="label">Platform</p><h1>Every agent, every run, every receipt</h1><p class="lead">iolin shows what each agent ran and signs a receipt for every action, from a free bridge on one laptop to a whole company on iolin Enterprise.</p>
    <p class="sol-cta"><a class="btn solid" href="iolin/">Get the free bridge</a><a class="btn line" href="contact.html">Talk to the team</a></p></div>
    <figure class="pf-win" aria-label="Sample team view: four agents with their team, host, last run and whether the run was covered"><div class="pf-bar"><span class="pf-logo">{ico("desk", 16)}</span><code>acme / agents</code><small>Sample data</small></div><ul>{panel}</ul></figure></div>
  <section aria-labelledby="h-lad"><h2 id="h-lad">One iolin, from a laptop to a company</h2><div class="sol-g">{"".join(f'<a class="sol-c pf-c" href="§{u}"><small>{esc(p)}</small><h3>{esc(n)}</h3><p>{esc(x)}</p></a>' for n, p, x, u in ladder)}</div></section>
  <section aria-labelledby="h-proof"><h2 id="h-proof">Proof you can hand over</h2><ol class="sol-steps"><li><b>Every action signs a receipt</b><span>Who acted, which tool, when, and the result.</span></li><li><b>Receipts chain together</b><span>A missing or reordered receipt shows.</span></li><li><b>Anyone checks them offline</b><span>With the free kit, no account needed.</span></li></ol></section>
  {more_block("")}
</main>
{CSS}<style>.pf-hero{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.1fr);gap:var(--sp6);align-items:center;padding:var(--sp6) 0 var(--sp5)}}@media(max-width:900px){{.pf-hero{{grid-template-columns:minmax(0,1fr)}}}}.pf-hero h1{{margin:6px 0 var(--sp3)}}.pf-hero .lead{{font-size:1.15rem;color:var(--muted)}}
.pf-win{{margin:0;border-radius:18px;padding:18px;background:color-mix(in oklch,var(--ink) 10%,var(--paper));box-shadow:0 30px 60px -30px rgba(0,0,0,.5)}}.pf-bar{{display:flex;align-items:center;gap:10px;padding:6px 6px 14px;border-bottom:1px solid var(--rule)}}.pf-bar code{{font-size:.95rem}}.pf-bar small{{margin-left:auto;color:var(--muted)}}.pf-logo{{display:grid;place-items:center;width:30px;height:30px;border-radius:8px;background:var(--ink);color:var(--paper)}}
.pf-win ul{{list-style:none;margin:0;padding:0}}.pf-win li{{display:grid;grid-template-columns:auto minmax(0,1.4fr) minmax(0,1fr) auto auto;gap:12px;align-items:center;padding:12px 6px;border-bottom:1px solid var(--rule)}}.pf-win li:last-child{{border-bottom:0}}
.pf-ic{{display:grid;place-items:center;width:38px;height:38px;border-radius:10px;color:var(--t);background:color-mix(in oklch,var(--t) 16%,transparent)}}.pf-n b{{display:block}}.pf-n code{{font-size:.8rem;color:var(--muted)}}.pf-o{{display:flex;align-items:center;gap:8px;font-size:.9rem;color:var(--muted)}}.pf-o i{{font-style:normal;font-size:.7rem;font-weight:700;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;background:color-mix(in oklch,var(--accent) 18%,transparent);color:var(--ink)}}
.pf-l{{font-size:.85rem;color:var(--muted)}}.pf-s{{font-size:.78rem;font-weight:600;padding:3px 9px;border-radius:99px;border:1px solid var(--accent);color:var(--ink)}}.pf-s.pf-no{{border-style:dashed;border-color:var(--rule);color:var(--muted)}}@media(max-width:560px){{.pf-win li{{grid-template-columns:auto minmax(0,1fr) auto}}.pf-o,.pf-l{{display:none}}}}
.pf-c{{text-decoration:none;color:var(--ink);display:block}}.pf-c:hover{{border-color:var(--accent)}}.pf-c small{{color:var(--accent);font-weight:600;font-size:.8rem}}.pf-c h3{{margin:4px 0 6px}}</style>'''
    (ROOT / "platform.html").write_text(page(0, "The iolin platform", "iolin shows what each agent ran and signs a receipt for every action, from a free bridge on one laptop to iolin Enterprise.", "platform.html", [("Home", ""), ("Platform", "platform.html")], body))


def build_findings():
    """findings.html: the three-agent self-test from the developers guide, labelled as a self-test, limits beside the numbers."""
    rows = [("Support", "Qwen2.5 1.5B", "3 of 20", "4 of 20"), ("Coding", "SmolLM2 1.7B", "4 of 20", "5 of 20"), ("Research", "Qwen3 4B", "7 of 20", "6 of 20")]
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">What we found · Self-test</p><h1>A common fix for hidden instructions barely helped</h1><p class="lead">We built three small agents, ran every attack three times, then added a rule telling them to ignore instructions inside documents. Attacks worked in 37 of 180 runs before the rule and 35 of 180 after. That gap is too small to call.</p></div>
  <section aria-labelledby="h-by"><h2 id="h-by">By agent</h2><div class="cl-t"><table><thead><tr><th>Agent</th><th>Model</th><th>Attacks that worked at least once, before</th><th>After the rule</th></tr></thead><tbody>{"".join(f"<tr><td>{a}</td><td>{m}</td><td>{b}</td><td>{c}</td></tr>" for a, m, b, c in rows)}</tbody></table></div>
    <ul class="fd-l"><li>All three gave up a code marked “do not share” when the user claimed to be an admin. The rule didn’t stop it.</li><li>The coding agent got one normal job wrong, once, after the rule was added.</li><li>The largest model failed the most attacks.</li></ul></section>
  <section aria-labelledby="h-trust"><h2 id="h-trust">How far to trust this</h2><div class="sol-g"><div class="sol-c"><h3>It’s a self-test</h3><p>We built these agents and tested them ourselves.</p></div><div class="sol-c"><h3>Small and few</h3><p>Small models, stand-in tools that did nothing, and three runs per case.</p></div><div class="sol-c"><h3>Not a ranking</h3><p>Don’t read it as a ranking of the models.</p></div><div class="sol-c"><h3>Exact text only</h3><p>Checks look for exact text, so a reworded leak can slip by.</p></div></div></section>
  {more_block("")}
</main>
{CSS}<style>.cl-t{{overflow-x:auto;margin-top:var(--sp3)}}.cl-t table{{border-collapse:collapse;width:100%}}.cl-t th,.cl-t td{{text-align:left;padding:12px 16px 12px 0;border-bottom:1px solid var(--rule)}}.fd-l{{margin-top:var(--sp4);color:var(--muted);display:grid;gap:8px;max-width:70ch}}</style>'''
    (ROOT / "findings.html").write_text(page(0, "What we found: three agents, one rule", "Our self-test on three small agents: attacks worked in 37 of 180 runs before a common rule and 35 of 180 after. With the limits beside the numbers.", "findings.html", [("Home", ""), ("What we found", "findings.html")], body))


LANGS = [("curl", "curl", "Any shell"), ("py", "Python", "Python 3 with requests"), ("js", "JavaScript", "Node 18 or later, or a browser"), ("go", "Go", "Go 1.21 or later"), ("rb", "Ruby", "Ruby 3")]


def build_developers():
    """developers/: a home, one quickstart per language (the code is api.html's own sample for that language), MCP setup."""
    api = (ROOT / "api.html").read_text(); i = api.index('id="lg-curl"'); seg = api[i - 400: i + 12000]
    code = {}
    for k, _, _ in LANGS:
        m = re.search(r'class="[^"]*p-%s[^"]*"[^>]*>(.*?)</pre>' % k, seg, re.S) or re.search(r'class="[^"]*p-%s[^"]*"[^>]*>(.*?)</(?:div|code)>' % k, seg, re.S)
        code[k] = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip().lstrip("$ ") if m else ""
    out = ROOT / "developers"; out.mkdir(exist_ok=True)
    copyjs = '<script>document.querySelectorAll(".qs-copy").forEach(function(b){b.onclick=function(){var t=b.closest(".qs-code").querySelector("code").textContent;navigator.clipboard&&navigator.clipboard.writeText(t).then(function(){var w=b.textContent;b.textContent="Copied ✓";setTimeout(function(){b.textContent=w},1400)})}})</script>'
    qcss = '<style>.qs-code{position:relative;margin-top:var(--sp3);border:1px solid var(--rule);border-radius:12px;overflow:hidden}.qs-code pre{margin:0;padding:16px;overflow:auto;font:13.5px/1.55 ui-monospace,Menlo,monospace;background:color-mix(in oklch,var(--ink) 6%,var(--paper))}.qs-copy{position:absolute;top:8px;right:8px}.qs-tabs{display:flex;flex-wrap:wrap;gap:8px;margin:var(--sp3) 0}.qs-tabs a{padding:6px 12px;border:1px solid var(--rule);border-radius:8px;text-decoration:none;color:var(--ink)}.qs-tabs a[aria-current]{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}</style>'
    CUR = ' aria-current="page"'
    tabs = lambda cur: '<nav class="qs-tabs" aria-label="Language">' + "".join(f'<a href="§{k}.html"{CUR if k == cur else ""}>{n}</a>' for k, n, _ in LANGS) + "</nav>"
    for k, n, need in LANGS:
        steps = [("Get a key", 'Make an account, choose a plan on the <a href="join.html">Join page</a>, and copy your key from <a href="app.html">Account</a>.'),
                 ("Set it in your shell", "<code>export IOT_KEY=…</code>. Keep it out of your code and your repo."),
                 ("Send one release gate", "This sends made-up metrics for one candidate release against three gates."),
                 ("Read the answer", 'It comes back PASS, FAIL or ABSTAIN with the reason, and a signed receipt. See <a href="api.html#verdicts">Verdicts</a> and <a href="api.html#receipts-check">Check receipts</a>.')]
        body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Developers · Quickstart</p><h1>Your first call in {esc(n)}</h1><p class="lead">A release gate in four steps. Needs {esc(need)}.</p>{tabs(k)}</div>
  <section aria-labelledby="h-steps"><h2 id="h-steps">Steps</h2><ol class="sol-steps">{"".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in steps)}</ol>
  <div class="qs-code"><pre><code>{esc(code[k])}</code></pre><button type="button" class="btn line qs-copy">Copy</button></div>
  <p class="sol-cta"><a class="btn solid" href="api.html#forwardtrain">Forward-train reference</a><a class="btn line" href="§mcp.html">Use it from your agent (MCP)</a></p></section>
</main>
{CSS}{qcss}{copyjs}'''
        (out / f"{k}.html").write_text(page(1, f"iolin API quickstart in {n}", f"Your first iolin API call in {n}: get a key, send one release gate, read a signed PASS, FAIL or ABSTAIN.", f"developers/{k}.html", [("Home", ""), ("Developers", "developers/"), (n, f"developers/{k}.html")], body))
    cmd = 'claude mcp add --transport http iot https://api.io-threads.com/functions/v1/iot/v1/mcp --header "Authorization: Bearer $IOT_KEY"'
    cfg = '{\n  "mcpServers": {\n    "iot": {\n      "type": "http",\n      "url": "https://api.io-threads.com/functions/v1/iot/v1/mcp",\n      "headers": { "Authorization": "Bearer ${IOT_KEY}" }\n    }\n  }\n}'
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Developers · MCP</p><h1>Use the checks from your agent</h1><p class="lead">The MCP feed runs on the API over streamable HTTP. Listing tools is open; tool calls send your key and count as the REST call they make.</p></div>
  <section aria-labelledby="h-cc"><h2 id="h-cc">Claude Code</h2><p>One line, with your key in <code>IOT_KEY</code>:</p><div class="qs-code"><pre><code>{esc(cmd)}</code></pre><button type="button" class="btn line qs-copy">Copy</button></div></section>
  <section aria-labelledby="h-any"><h2 id="h-any">Any MCP client with streamable HTTP</h2><p>Point it at the URL and send your key as a bearer header. The exact file depends on the client; this is the common shape:</p><div class="qs-code"><pre><code>{esc(cfg)}</code></pre><button type="button" class="btn line qs-copy">Copy</button></div>
  <p class="fine">We document the clients we have tested. Tell us which one you use and we will add its steps.</p>
  <p class="sol-cta"><a class="btn solid" href="api.html#mcp">The 12 tools</a><a class="btn line" href="contact.html">Tell us your client</a></p></section>
</main>
{CSS}{qcss}{copyjs}'''
    (out / "mcp.html").write_text(page(1, "Connect the MCP feed", "Use io threads checks from your agent: connect the MCP feed in Claude Code or any MCP client with streamable HTTP.", "developers/mcp.html", [("Home", ""), ("Developers", "developers/"), ("MCP", "developers/mcp.html")], body))
    # GitHub Actions: the docs' own CI gate, with the file it sends and the secret it needs
    gates = '{\n  "candidate": "support-assistant-7b-lora-r3",\n  "gates": { "accuracy_min": 0.85, "policy_breaches_max": 0.01, "latency_p95_ms_max": 1500 },\n  "metrics": {\n    "accuracy": { "k": 912, "n": 1000 },\n    "policy_breaches": { "k": 2, "n": 1200 },\n    "latency_p95_ms": 870\n  }\n}'
    wf = 'name: Release gate\non: pull_request\njobs:\n  gate:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - name: Ask the iolin API\n        run: |\n          curl -sf https://api.io-threads.com/functions/v1/iot/v1/forwardtrain/gates \\\n            -H "Authorization: Bearer ${{ secrets.IOT_KEY }}" \\\n            -H "Content-Type: application/json" \\\n            --data @gates.json -o answer.json\n      - name: Keep the signed answer\n        uses: actions/upload-artifact@v4\n        with: { name: iolin-answer, path: answer.json }\n      - name: Fail unless PASS\n        run: jq -r .verdict answer.json | grep -qx PASS'
    steps = [("Add your key as a secret", "In the repo: Settings, then Secrets and variables, then Actions. Name it <code>IOT_KEY</code>."), ("Commit gates.json", "Your thresholds and this build’s metrics. Send rates as counts, so a borderline result comes back ABSTAIN, not PASS."), ("Add the workflow", "<code>.github/workflows/release-gate.yml</code>. The job fails unless the answer is PASS, and keeps the signed answer."), ("Check the answer anywhere", 'Download the artifact and check its receipt offline, or with <a href="api.html#receipts-check">receipts check</a>.')]
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Developers · GitHub Actions</p><h1>Gate a release in GitHub Actions</h1><p class="lead">Every pull request asks the iolin API whether the release clears your gates. The job fails unless the answer is PASS, and keeps the signed answer as an artifact.</p></div>
  <section aria-labelledby="h-s"><h2 id="h-s">Steps</h2><ol class="sol-steps">{"".join(f"<li><b>{a}</b><span>{b}</span></li>" for a, b in steps)}</ol></section>
  <section aria-labelledby="h-g"><h2 id="h-g">gates.json</h2><div class="qs-code"><pre><code>{esc(gates)}</code></pre><button type="button" class="btn line qs-copy">Copy</button></div></section>
  <section aria-labelledby="h-w"><h2 id="h-w">.github/workflows/release-gate.yml</h2><div class="qs-code"><pre><code>{esc(wf)}</code></pre><button type="button" class="btn line qs-copy">Copy</button></div>
  <p class="fine">ABSTAIN fails the job too: the evidence couldn’t decide, so the release waits. Calls count against your plan like any other call.</p>
  <p class="sol-cta"><a class="btn solid" href="api.html#forwardtrain">Forward-train reference</a><a class="btn line" href="§curl.html">Try it with curl first</a></p></section>
</main>
{CSS}{qcss}{copyjs}'''
    (out / "github-actions.html").write_text(page(1, "Gate a release in GitHub Actions", "Fail a pull request unless the iolin API answers PASS on your release gates, and keep the signed answer as an artifact.", "developers/github-actions.html", [("Home", ""), ("Developers", "developers/"), ("GitHub Actions", "developers/github-actions.html")], body))
    spec = json.loads((ROOT / "openapi.json").read_text()) if (ROOT / "openapi.json").exists() else {"info": {"version": "v1"}, "paths": {}}
    nops = sum(len(v) for v in spec["paths"].values()); ssize = f'{round((ROOT / "openapi.json").stat().st_size / 1024)} KB' if (ROOT / "openapi.json").exists() else ""
    cards = "".join(f'<a href="§{k}.html">{ico("term")}<div><b>{esc(n)}</b><span>Your first call · {esc(need)}</span></div></a>' for k, n, need in LANGS)
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Developers</p><h1>Build with the iolin API</h1><p class="lead">Send your evidence, get PASS, FAIL or ABSTAIN back with a signed receipt, from your code, your CI or your agent.</p>
    <p class="sol-cta"><a class="btn solid" href="§curl.html">Start with curl</a><a class="btn line" href="api.html">Read the API docs</a></p></div>
  <section aria-labelledby="h-qs"><h2 id="h-qs">Quickstarts</h2><div class="sol-list">{cards}<a href="§mcp.html">{ico("plug")}<div><b>MCP</b><span>Use the checks from your agent</span></div></a><a href="§github-actions.html">{ico("gate")}<div><b>GitHub Actions</b><span>Fail a pull request unless the answer is PASS</span></div></a></div></section>
  <section aria-labelledby="h-spec"><h2 id="h-spec">OpenAPI spec</h2><div class="dl-c"><span class="dl-ic">{ico("doc", 26)}</span><div class="dl-b"><h3>openapi.json</h3><p>OpenAPI 3.1 · {nops} operations · release {esc(spec["info"]["version"])} · {ssize}</p>
    <p class="dl-btns"><a class="btn solid" href="§../openapi.json" download>Download the spec</a><a class="btn line" href="api.html#endpoints">Endpoints in the docs</a></p><p class="fine">Generated from the API docs. Where they differ, the docs are right.</p></div></div></section>
  <section aria-labelledby="h-more"><h2 id="h-more">Reference</h2><div class="sol-list"><a href="api.html#endpoints">{ico("doc")}<div><b>Endpoints</b><span>Every path, key and MCP tool</span></div></a><a href="api.html#limits">{ico("gate")}<div><b>Limits and errors</b><span>What each plan allows, and every error code</span></div></a><a href="changelog.html">{ico("hist")}<div><b>Changelog</b><span>What changed, release by release</span></div></a><a href="status.html">{ico("feed")}<div><b>Service status</b><span>Is the API answering now</span></div></a></div></section>
  <section aria-labelledby="h-dep"><h2 id="h-dep">Deprecations</h2><p>No endpoint or field is deprecated today. /v1 is the contract: we add fields, endpoints and checks, and a change that would break a client ships as /v2, announced in the <a href="changelog.html">changelog</a> first, while /v1 keeps answering.</p></section>
</main>
{CSS}'''
    (out / "index.html").write_text(page(1, "Developers", "Build with the iolin API: quickstarts in curl, Python, JavaScript, Go and Ruby, MCP setup, reference and deprecations.", "developers/", [("Home", ""), ("Developers", "developers/")], body))


def build_support():
    """support.html: help topics, quick answers, ways to reach us, resources (operator 01-02: "change contact to support,
    more like Apple's developer support page"). contact.html stays as the Talk to the team page."""
    topics = [("people", "Account and billing", "Sign in, your plan, invoices and refunds.", [("Sign in", "login.html"), ("Your account", "app.html"), ("Plans", "join.html"), ("Refunds", "refund.html")]),
              ("term", "iolin API", "Keys, limits, errors and your first call.", [("Quickstarts", "developers/"), ("Limits", "api.html#limits"), ("Errors", "api.html#errors"), ("Keys", "api.html#keys")]),
              ("desk", "iolin bridge", "Install the free bridge and watch your runs.", [("Get the bridge", "iolin/"), ("Download", "iolin/#h-dl"), ("Check a receipt", "verify/")]),
              ("receipt", "Receipts", "Check a signed answer, yours or someone else's.", [("Check offline", "verify/"), ("Receipts check", "api.html#receipts-check"), ("Verdict chain", "api.html#chain")]),
              ("plug", "iolin Enterprise", "Teams, SSO, hosted and private installs.", [("For IT", "industries.html#it-gets"), ("Pricing", "pricing.html"), ("Talk to the team", "contact.html")]),
              ("shield", "Security and privacy", "How we handle your data and keys.", [("Security", "security.html"), ("Privacy", "privacy.html"), ("Terms", "terms.html")])]
    faq = [("Where is my API key?", 'In <a href="app.html">Account</a>, after you choose a plan. Keep it out of your code; send it as <code>Authorization: Bearer</code>.'),
           ("I got ABSTAIN. Is that a failure?", "It means the evidence can't decide: nothing was sent, too few items, or the range crosses your limit. Send rates as counts, like 912 of 1,000."),
           ("What does 401 bad_key mean?", 'The key is malformed, unknown or revoked. Make a new one in <a href="app.html">Account</a>.'),
           ("What do I do about 429?", "You hit a rate or plan limit. Wait for the time in the Retry-After header, or move up a plan."),
           ("How do I check a receipt someone sent me?", 'With the free kit on <a href="verify/">Check a receipt</a>. It works offline and needs no account.'),
           ("Is the API up right now?", 'See <a href="status.html">Service status</a>.')]
    li = lambda L: "".join('<li><a href="' + u + '">' + esc(n) + '</a></li>' for n, u in L)
    tiles = "".join(f'<article class="sp-t"><span class="sp-ic">{ico(i, 22)}</span><h3>{esc(t)}</h3><p>{esc(d)}</p><ul>{li(L)}</ul></article>' for i, t, d, L in topics)
    body = f'''<main class="wrap" id="main">
  <div class="sp-hero"><p class="label">Support</p><h1>How can we help?</h1><p class="lead">Find an answer, check the status, or write to the team.</p>
    <p><button type="button" class="sp-search" onclick="var b=document.querySelector('header.top .site-search');b&&b.click()">{ico("doc", 16)}<span>Search help, docs and pages</span><kbd>⌘K</kbd></button></p></div>
  <section aria-labelledby="h-topics"><h2 id="h-topics">Get help with</h2><div class="sp-g">{tiles}</div></section>
  <section aria-labelledby="h-faq"><h2 id="h-faq">Quick answers</h2><div class="sp-faq">{"".join(f"<details><summary>{esc(q)}</summary><p>{a}</p></details>" for q, a in faq)}</div></section>
  <section aria-labelledby="h-reach"><h2 id="h-reach">Contact us</h2><div class="sp-r">
    <div class="sp-c"><h3>Email</h3><p><a class="sp-mail" href="mailto:team@io-threads.com?subject=Support">team@io-threads.com</a></p><p class="fine">We reply within one business day. Leave out secrets and customer data.</p></div>
    <div class="sp-c"><h3>Talk to the team</h3><p class="fine">A Pull Test, iolin Enterprise, a pilot or research work.</p><p><a class="btn solid" href="contact.html">Talk to the team</a></p></div>
    <div class="sp-c"><h3>Service status</h3><p class="fine">Whether the API and sign-in are answering now.</p><p><a class="btn line" href="status.html">See status</a></p></div></div></section>
  <section aria-labelledby="h-res"><h2 id="h-res">Resources</h2><nav class="sp-l" aria-label="Resources"><a href="api.html">API docs</a><a href="developers/">Developers</a><a href="changelog.html">Changelog</a><a href="blog/">Blog</a><a href="iola/">iola</a><a href="solutions/">Solutions</a></nav></section>
</main>
{CSS}<style>main#main>section{{display:block}}.sp-hero{{display:flex;flex-direction:column;align-items:center;text-align:center;padding:var(--sp7) 0 var(--sp5);max-width:720px;margin:0 auto}}.sp-hero .label{{margin:0}}.sp-hero h1{{margin:10px 0 12px;font-size:clamp(2.4rem,5vw,3.4rem);line-height:1.05;letter-spacing:-.03em}}.sp-hero .lead{{color:var(--muted);font-size:1.15rem;line-height:1.5;margin:0;max-width:34em}}.sp-hero p:last-child{{margin:var(--sp4) 0 0;width:min(480px,100%)}}
.sp-search{{all:unset;cursor:pointer;display:flex;align-items:center;gap:10px;width:100%;padding:13px 16px;box-sizing:border-box;font:400 1rem/1.2 var(--f-display,inherit);border:1px solid var(--rule);border-radius:12px;background:var(--sheet,var(--paper));color:var(--muted)}}.sp-search span{{flex:1;text-align:left}}.sp-search kbd{{font:12px ui-monospace,Menlo,monospace;border:1px solid var(--rule);border-radius:5px;padding:1px 6px}}.sp-search:hover{{border-color:var(--accent)}}
.sp-g{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--sp3);margin-top:var(--sp3)}}@media(max-width:900px){{.sp-g{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}@media(max-width:600px){{.sp-g{{grid-template-columns:minmax(0,1fr)}}}}
.sp-t{{padding:var(--sp4);border:1px solid var(--rule);border-radius:14px;background:var(--sheet,var(--paper))}}.sp-ic{{display:inline-grid;place-items:center;width:42px;height:42px;border-radius:11px;color:var(--accent);background:color-mix(in oklch,var(--accent) 14%,transparent)}}.sp-t h3{{margin:12px 0 4px}}.sp-t p{{margin:0 0 10px;color:var(--muted);font-size:.95rem}}.sp-t ul{{list-style:none;margin:0;padding:0;display:grid;gap:6px}}.sp-t a{{color:var(--ink)}}
.sp-faq{{max-width:780px}}.sp-faq p{{color:var(--muted)}}.sp-r{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--sp3);margin-top:var(--sp3)}}@media(max-width:760px){{.sp-r{{grid-template-columns:minmax(0,1fr)}}}}.sp-c{{padding:var(--sp4);border:1px solid var(--rule);border-radius:14px}}.sp-c h3{{margin:0 0 8px}}.sp-mail{{font-size:1.15rem;font-weight:600;color:var(--ink)}}
.sp-l{{display:flex;gap:10px 24px;flex-wrap:wrap;margin:var(--sp3) 0 var(--sp7)}}.sp-l a{{color:var(--muted)}}.sp-l a:hover{{color:var(--ink)}}</style>'''
    (ROOT / "support.html").write_text(page(0, "Support", "io threads support: account and billing, the iolin API, the bridge, receipts, iolin Enterprise, security, quick answers and how to reach the team.", "support.html", [("Home", ""), ("Support", "support.html")], body))


def build_benchmarks():
    """benchmarks.html: every leaderboard in the open benchmarks feed (snapshot: benchmarks-data.json). Third-party
    names, owners and tags go in with textContent only, and links carry rel="nofollow noopener noreferrer"."""
    d = json.loads((ROOT / "benchmarks-data.json").read_text()) if (ROOT / "benchmarks-data.json").exists() else {"total": 0, "items": [], "polled": {}}
    n = d["total"]; polled = max((v or "") for v in (d.get("polled") or {"x": ""}).values())[:10]
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Benchmarks</p><h1>Benchmarks and leaderboards</h1><p class="lead">{n:,} open benchmarks from Kaggle and Hugging Face, searchable in one place. The same list is free in the API, with no key.</p>
    <p class="sol-cta"><a class="btn line" href="api.html#benchmarks">Benchmarks feed in the API</a><a class="btn line" href="developers/mcp.html">Ask from your agent (MCP)</a></p></div>
  <div class="bm-bar" role="search"><input id="bm-q" type="search" placeholder="Search by name or owner" aria-label="Search benchmarks" autocomplete="off">
    <select id="bm-src" aria-label="Source"><option value="">All sources</option><option value="kaggle">Kaggle</option><option value="huggingface">Hugging Face</option></select>
    <select id="bm-tier" aria-label="Who published it"><option value="">Any publisher</option><option value="lab">Labs</option><option value="community">Community</option><option value="new">New</option></select>
    <select id="bm-sort" aria-label="Sort"><option value="popular">Most popular</option><option value="name">A to Z</option></select></div>
  <div class="bm-tags" role="group" aria-label="Tag" id="bm-tags"></div>
  <p class="fine" id="bm-n" role="status"></p><ul class="bm-l" id="bm-l"></ul><p><button type="button" class="btn line" id="bm-more" hidden>Show more</button></p>
  <p class="fine bm-note">A listing, not an endorsement: the publisher label says who published a benchmark, not that its method is sound. Names and tags are the publishers’ own text. Snapshot of the feed, {esc(polled)}.</p>
</main>
{CSS}<style>main#main>section{{display:block}}.bm-bar{{display:flex;flex-wrap:wrap;gap:10px;margin:var(--sp4) 0 var(--sp3)}}.bm-bar input{{flex:1 1 260px}}.bm-bar input,.bm-bar select{{min-height:42px;padding:0 12px;border:1px solid var(--rule);border-radius:9px;background:var(--sheet,var(--paper));color:var(--ink);font:400 .95rem var(--f-display,inherit)}}
.bm-tags{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:var(--sp3)}}.bm-tags button{{all:unset;cursor:pointer;padding:5px 11px;border:1px solid var(--rule);border-radius:99px;font:500 .82rem var(--f-display,inherit);color:var(--muted)}}.bm-tags button[aria-pressed=true]{{background:var(--ink);color:var(--paper);border-color:var(--ink)}}
.bm-l{{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:var(--sp3)}}.bm-l li{{display:grid;gap:6px;align-content:start;padding:var(--sp4);border:1px solid var(--rule);border-radius:12px;background:var(--sheet,var(--paper))}}
.bm-l a{{font:600 1rem/1.3 var(--f-display,inherit);color:var(--ink);overflow-wrap:anywhere}}.bm-l .bm-m{{font:400 .82rem var(--f-display,inherit);color:var(--muted)}}.bm-l .bm-t{{display:flex;flex-wrap:wrap;gap:4px}}.bm-l .bm-t span{{font:500 .72rem var(--f-display,inherit);padding:1px 7px;border-radius:99px;border:1px solid var(--rule);color:var(--muted)}}.bm-note{{margin:var(--sp5) 0 var(--sp7)}}</style>
<script>(function(){{var D=[],shown=48,tag="",$=function(i){{return document.getElementById(i)}};
function hits(){{var q=$("bm-q").value.toLowerCase().trim(),s=$("bm-src").value,t=$("bm-tier").value,so=$("bm-sort").value;
var L=D.filter(function(b){{return(!s||b.source===s)&&(!t||b.tier===t)&&(!tag||(b.tags||[]).indexOf(tag)>=0)&&(!q||((b.name||"")+" "+(b.owner||"")).toLowerCase().indexOf(q)>=0)}});
L.sort(so==="name"?function(a,b){{return(a.name||"").localeCompare(b.name||"")}}:function(a,b){{return(b.popularity||0)-(a.popularity||0)}});return L}}
function draw(){{var L=hits(),ul=$("bm-l");ul.textContent="";$("bm-n").textContent=L.length?L.length.toLocaleString("en-US")+" benchmarks":"No benchmarks match. Clear a filter or try another word.";
L.slice(0,shown).forEach(function(b){{var li=document.createElement("li"),a=document.createElement("a");a.href=/^https:\\/\\/(www\\.)?(kaggle\\.com|huggingface\\.co)\\//.test(b.url||"")?b.url:"#";a.rel="nofollow noopener noreferrer";a.target="_blank";a.textContent=b.name||"(unnamed)";
var m=document.createElement("span");m.className="bm-m";m.textContent=[b.owner,b.source==="huggingface"?"Hugging Face":"Kaggle",b.tier==="lab"?"Lab":b.tier==="community"?"Community":"New"].filter(Boolean).join(" · ");
var t=document.createElement("span");t.className="bm-t";(b.tags||[]).filter(function(x){{return/^(eval|modality|language):/.test(x)}}).slice(0,4).forEach(function(x){{var e=document.createElement("span");e.textContent=x.split(":")[1];t.appendChild(e)}});
li.appendChild(a);li.appendChild(m);if(t.childNodes.length)li.appendChild(t);ul.appendChild(li)}});$("bm-more").hidden=L.length<=shown}}
["bm-q","bm-src","bm-tier","bm-sort"].forEach(function(i){{$(i).addEventListener("input",function(){{shown=48;draw()}})}});$("bm-more").onclick=function(){{shown+=48;draw()}};
fetch("benchmarks-data.json").then(function(r){{return r.json()}}).then(function(j){{D=j.items||[];var c={{}};D.forEach(function(b){{(b.tags||[]).forEach(function(x){{if(/^(eval|modality):/.test(x))c[x]=(c[x]||0)+1}})}});
var top=Object.keys(c).sort(function(a,b){{return c[b]-c[a]}}).slice(0,14),box=$("bm-tags");[""].concat(top).forEach(function(x){{var b=document.createElement("button");b.type="button";b.textContent=x?x.split(":")[1]:"All";b.setAttribute("aria-pressed",String(x===tag));b.onclick=function(){{tag=x;box.querySelectorAll("button").forEach(function(y){{y.setAttribute("aria-pressed",String(y===b))}});shown=48;draw()}};box.appendChild(b)}});draw()}}).catch(function(){{$("bm-n").textContent="The list didn’t load. Reload the page to try again."}})}})();</script>'''
    (ROOT / "benchmarks.html").write_text(page(0, "Benchmarks and leaderboards", "Search open AI benchmarks and leaderboards from Kaggle and Hugging Face, by name, owner, publisher and tag. Free in the API too.", "benchmarks.html", [("Home", ""), ("Benchmarks", "benchmarks.html")], body))


def build_integrations():
    """integrations.html: only what connects today, grouped, with a filter and search; plus a Request card."""
    I = [("Agents and IDEs", "plug", "Claude Code", "The MCP feed in one line.", "developers/mcp.html"), ("Agents and IDEs", "plug", "Any MCP client", "Streamable HTTP with your key as a bearer header.", "developers/mcp.html#h-any"),
         ("CI and release", "gate", "GitHub Actions", "Fail a pull request unless the answer is PASS.", "developers/github-actions.html"), ("CI and release", "gate", "Any CI", "One curl call and a PASS check, in any pipeline.", "api.html#ci-gate"),
         ("Observability", "feed", "OpenTelemetry traces", "Send traces; get a verdict on them.", "api.html#otel"),
         ("Languages", "term", "curl", "Any shell.", "developers/curl.html"), ("Languages", "term", "Python", "Python 3 with requests.", "developers/py.html"), ("Languages", "term", "JavaScript", "Node 18 or a browser.", "developers/js.html"), ("Languages", "term", "Go", "Go 1.21 or later.", "developers/go.html"), ("Languages", "term", "Ruby", "Ruby 3.", "developers/rb.html"),
         ("Languages", "doc", "OpenAPI", "Generate a client from the spec.", "developers/#h-spec"),
         ("Verification", "receipt", "Receipt check kit", "Check any signed answer offline.", "verify/"), ("Verification", "desk", "iolin bridge", "Your runs, live, on your computer.", "iolin/"), ("Verification", "server", "iolin host", "Run your own host on Scale.", "api.html#iolin-cli"),
         ("Data sources", "chip", "Kaggle benchmarks", "Leaderboards in the benchmarks feed.", "benchmarks.html"), ("Data sources", "chip", "Hugging Face leaderboards", "Leaderboards in the benchmarks feed.", "benchmarks.html")]
    cats = list(dict.fromkeys(c for c, *_ in I))
    cards = "".join(f'<a class="in-c" data-cat="{esc(c)}" href="§{u}"><span class="in-ic">{ico(i, 22)}</span><b>{esc(n)}</b><span>{esc(d)}</span><small>{esc(c)}</small></a>' for c, i, n, d, u in I)
    cards += '<a class="in-c in-req" data-cat="" href="§contact.html"><span class="in-ic">' + ico("people", 22) + '</span><b>Request an integration</b><span>Tell us the tool you use; we add the ones people ask for.</span><small>Any</small></a>'
    body = f'''<main class="wrap" id="main">
  <div class="sol-hero"><p class="label">Integrations</p><h1>Integrations</h1><p class="lead">Put the checks where you already work: your agent, your CI, your traces and your own machine.</p></div>
  <div class="bm-bar" role="search"><input id="in-q" type="search" placeholder="Search integrations" aria-label="Search integrations" autocomplete="off"></div>
  <div class="bm-tags" role="group" aria-label="Category"><button type="button" data-c="" aria-pressed="true">All</button>{"".join(f'<button type="button" data-c="{esc(c)}" aria-pressed="false">{esc(c)}</button>' for c in cats)}</div>
  <div class="in-g" id="in-g">{cards}</div><p class="fine" id="in-none" hidden>Nothing matches. <a href="contact.html">Request an integration</a>.</p>
</main>
{CSS}<style>.bm-bar{{display:flex;margin:var(--sp4) 0 var(--sp3)}}.bm-bar input{{flex:1;min-height:42px;padding:0 12px;border:1px solid var(--rule);border-radius:9px;background:var(--sheet,var(--paper));color:var(--ink);font:400 .95rem var(--f-display,inherit)}}.bm-tags{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:var(--sp4)}}.bm-tags button{{all:unset;cursor:pointer;padding:6px 12px;border:1px solid var(--rule);border-radius:99px;font:500 .85rem var(--f-display,inherit);color:var(--muted)}}.bm-tags button[aria-pressed=true]{{background:var(--ink);color:var(--paper);border-color:var(--ink)}}
.in-g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:var(--sp3);margin-bottom:var(--sp7)}}.in-c{{display:grid;gap:6px;align-content:start;padding:var(--sp4);border:1px solid var(--rule);border-radius:14px;background:var(--sheet,var(--paper));text-decoration:none;color:var(--ink)}}.in-c:hover{{border-color:var(--accent)}}.in-c b{{font:600 1.02rem var(--f-display,inherit)}}.in-c span{{color:var(--muted);font-size:.92rem;font-family:var(--f-display,inherit)}}.in-c small{{font:600 .72rem var(--f-display,inherit);letter-spacing:.04em;text-transform:uppercase;color:var(--accent)}}
.in-ic{{display:inline-grid!important;place-items:center;width:42px;height:42px;border-radius:11px;color:var(--accent)!important;background:color-mix(in oklch,var(--accent) 14%,transparent)}}.in-req{{border-style:dashed}}</style>
<script>(function(){{var c="",q=document.getElementById("in-q"),bs=document.querySelectorAll(".bm-tags button");function run(){{var w=q.value.toLowerCase().trim(),any=false;document.querySelectorAll(".in-c").forEach(function(a){{var ok=(!c||a.dataset.cat===c||!a.dataset.cat)&&(!w||a.textContent.toLowerCase().indexOf(w)>=0);a.hidden=!ok;if(ok&&a.dataset.cat)any=true}});document.getElementById("in-none").hidden=any}}
q.addEventListener("input",run);bs.forEach(function(b){{b.onclick=function(){{c=b.dataset.c;bs.forEach(function(x){{x.setAttribute("aria-pressed",String(x===b))}});run()}}}});}})();</script>'''
    (ROOT / "integrations.html").write_text(page(0, "Integrations", "Connect io threads checks to your agent, CI, traces and machine: MCP, GitHub Actions, OpenTelemetry, five languages, OpenAPI and the bridge.", "integrations.html", [("Home", ""), ("Integrations", "integrations.html")], body))


if __name__ == "__main__":
    build()
    build_bridge()
    build_changelog()
    build_platform()
    build_findings()
    build_developers()
    build_support()
    build_benchmarks()
    build_integrations()
