#!/usr/bin/env python3
"""Blog flywheel: mine post topics from the KG and our own pages, draft posts off-device, hold any draft that breaks the
house rules, and build the accepted ones into blog/ (operator 01-02: "make a kg mine and writer ... so we can start it").

    python3 tools/blog_flywheel.py mine              # topics -> tools/blog-drafts/topics.json (read-only on the KG)
    python3 tools/blog_flywheel.py draft 3           # 3 drafts off-device (claude -p), checked, saved for review
    python3 tools/blog_flywheel.py accept FILE       # publish the reviewed drafts in FILE ("keep": false skips one)
    python3 tools/blog_flywheel.py build             # rebuild blog/ from tools/blog-posts.json

Nothing reaches the site until a person accepts a drafts file and the PR is merged. Drafts stay in tools/blog-drafts/
(git-ignored). Posts never name a competitor, never invent a number (every number must appear in the topic's facts),
and never use the site's banned words.
"""
import datetime, html, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KG = Path.home() / "Projects/ledger/.worktrees/queresol/myst/blackbox-app/data/blackbox/kg/memory.jsonl"
REG = Path.home() / "Projects/iothreads-site/.wt-competitors/research/competitors/registry.json"
DRAFTS = ROOT / "tools/blog-drafts"; POSTS = ROOT / "tools/blog-posts.json"
BANNED = re.compile(r"\b(audit(ed|s)?|certif\w*|guarantee\w*|attest\w*|the first|the only|unlock|leverage|delve|crucial|robust|comprehensive|seamless|game.?chang\w*|revolution\w*|cutting.?edge|world.?class|best.?in.?class|we'?re new|just launched|no clients)\b", re.I)


def competitors():
    try:
        r = json.loads(REG.read_text()); names = set()
        for slug, v in r.get("competitors", {}).items():
            names.add(slug.replace("-", " ")); names.add(slug)
            if isinstance(v, dict) and v.get("name"): names.add(v["name"])
        return {n.lower() for n in names if len(n) > 2}
    except Exception:
        return set()


def mine():
    """Topics with the facts a post may use. Sources: KG teardown lessons (patterns only, competitor removed), KG UI
    transition and library notes, our findings page, and the changelog."""
    topics = []
    if KG.exists():
        for line in KG.open():
            try: o = json.loads(line)
            except ValueError: continue
            if o.get("type") != "entity": continue
            t, n, obs = o.get("entityType"), o.get("name", ""), o.get("observations") or []
            if t == "ui_transition":
                what = obs[0] if obs else ""
                topics.append({"id": "ux-" + re.sub(r"[^a-z0-9]+", "-", n.split(":", 1)[-1].lower()).strip("-"), "kind": "design note", "title": f"When to use {n.split(':', 1)[-1].strip().lower()} in a product UI",
                               "facts": [what.split(": ", 1)[-1], "Respect prefers-reduced-motion."], "source": n})
            elif t == "teardown_lesson":
                what = " ".join(obs[:1]); core = what.split(": ", 2)[-1] if ": " in what else what
                core = re.sub(r"^Lesson \d+ from [a-z0-9-]+:\s*", "", core)
                topics.append({"id": "lesson-" + n.split(":")[-1], "kind": "what we learned", "title": "What buyers want to see in an AI test report", "facts": [core], "source": n})
    f = (ROOT / "findings.html").read_text() if (ROOT / "findings.html").exists() else ""
    if f:
        topics.append({"id": "three-agents", "kind": "findings", "title": "A common fix for hidden instructions barely helped",
                       "facts": ["Three small agents we built, each attack run three times.", "Attacks worked in 37 of 180 runs before a rule telling agents to ignore instructions inside documents, and 35 of 180 after.", "All three gave up a code marked do not share when the user claimed to be an admin.", "It is a self-test: small models, stand-in tools, three runs per case."], "source": "findings.html"})
    cl = json.loads((ROOT / "changelog-data.json").read_text())["entries"] if (ROOT / "changelog-data.json").exists() else []
    if cl:
        d = max(e["date"] for e in cl); day = [e for e in cl if e["date"] == d]
        topics.append({"id": "release-notes-" + d, "kind": "release notes", "title": "What changed at io threads this week", "facts": [f'{e["verb"]}: {e["title"]}. {e["line"]}' for e in day], "source": "changelog-data.json"})
    seen, out = set(), []
    for t in topics:
        if t["id"] in seen or not any(x.strip() for x in t["facts"]): continue
        seen.add(t["id"]); out.append(t)
    order = {"findings": 0, "release notes": 1, "design note": 2, "what we learned": 3}; out.sort(key=lambda t: order.get(t["kind"], 9))
    DRAFTS.mkdir(parents=True, exist_ok=True); (DRAFTS / "topics.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"{len(out)} topics -> tools/blog-drafts/topics.json")


def check(topic, post, rivals):
    bad, text = [], " ".join([post.get("title", ""), post.get("summary", "")] + post.get("paragraphs", []))
    for m in BANNED.finditer(text): bad.append(f"banned word: {m.group(0)}")
    for r in rivals:
        if re.search(r"\b" + re.escape(r) + r"\b", text, re.I): bad.append(f"names a competitor: {r}")
    facts = " ".join(topic["facts"])
    for num in set(re.findall(r"\d[\d,.]*%?", text)):
        if num.rstrip(".,") not in facts: bad.append(f"number not in the facts: {num}")
    words = len(text.split())
    if words < 180 or words > 650: bad.append(f"{words} words (keep 180-650)")
    if re.search(r"[—–]", text): bad.append("dash aside")
    t = post.get("title", ""); w = [x for x in t.split()[1:] if len(x) > 3]
    if len(w) >= 2 and all(x[0].isupper() for x in w): bad.append("Title Case title; use sentence case")
    return bad


def draft(n):
    topics = json.loads((DRAFTS / "topics.json").read_text()); done = {p["id"] for p in json.loads(POSTS.read_text())} if POSTS.exists() else set()
    rivals, res = competitors(), []
    for t in [x for x in topics if x["id"] not in done][:n]:
        prompt = f"""Write a short blog post for io threads (it tests AI agents and signs a receipt for each check). Reply with JSON only:
{{"title": "...", "summary": "one sentence", "paragraphs": ["...", "..."]}}
Kind: {t["kind"]}. Working title: {t["title"]}.
Use only these facts; add no other numbers, names or claims:
- """ + "\n- ".join(t["facts"]) + """
Rules: 250 to 450 words in 4 to 6 short paragraphs. US spelling, sentence case title, plain words, no dashes as asides.
Never name another company. Never say audit, certified, guarantee, the first, the only, leverage, seamless or robust.
Don't say we are new. End with one practical thing the reader can do."""
        try:
            out = subprocess.run(["claude", "-p", prompt, "--output-format", "text"], capture_output=True, text=True, timeout=240).stdout
            post = json.loads(re.search(r"\{[\s\S]*\}", out).group(0)); bad = check(t, post, rivals)
        except Exception as e:
            post, bad = {}, [f"draft failed: {e}"]
        res.append({"id": t["id"], "topic": t, "post": post, "ok": not bad, "problems": bad})
        print(("ok  " if not bad else "HELD") + f" {t['id']}" + ("" if not bad else " · " + "; ".join(bad[:3])))
    f = DRAFTS / (datetime.datetime.now().strftime("%Y-%m-%d-%H%M") + ".json"); f.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(f"saved {f.relative_to(ROOT)}. Review it, set \"keep\": false on any you don't want, then: python3 tools/blog_flywheel.py accept {f.relative_to(ROOT)}")


def accept(path):
    D = json.loads(Path(path).read_text()); posts = json.loads(POSTS.read_text()) if POSTS.exists() else []
    today = datetime.date.today().isoformat(); have = {p["id"] for p in posts}; n = 0
    for d in D:
        if not d.get("ok") or d.get("keep") is False or d["id"] in have: continue
        p = d["post"]; slug = re.sub(r"[^a-z0-9]+", "-", p["title"].lower()).strip("-")[:60]
        posts.append({"id": d["id"], "slug": slug, "date": today, "title": p["title"], "summary": p["summary"], "paragraphs": p["paragraphs"], "kind": d["topic"]["kind"], "source": d["topic"]["source"]}); n += 1
    POSTS.write_text(json.dumps(posts, indent=2, ensure_ascii=False)); print(f"accepted {n}"); build()


def build():
    sys.path.insert(0, str(ROOT / "tools")); import build_solutions as B
    posts = sorted(json.loads(POSTS.read_text()) if POSTS.exists() else [], key=lambda p: p["date"], reverse=True)
    out = ROOT / "blog"; out.mkdir(exist_ok=True); esc = html.escape
    for p in posts:
        body = f'''<main class="wrap" id="main"><article class="bl-a"><p class="label">Blog · {esc(p["kind"])} · {esc(p["date"])}</p><h1>{esc(p["title"])}</h1><p class="lead">{esc(p["summary"])}</p>{"".join(f"<p>{esc(x)}</p>" for x in p["paragraphs"])}
<p class="sol-cta"><a class="btn line" href="§./">All posts</a><a class="btn line" href="changelog.html">What’s new</a></p></article></main>
{B.CSS}<style>.bl-a{{max-width:720px;padding:var(--sp6) 0}}.bl-a h1{{margin:6px 0 var(--sp3)}}.bl-a .lead{{font-size:1.15rem;color:var(--muted)}}.bl-a p{{max-width:68ch}}</style>'''
        (out / f'{p["slug"]}.html').write_text(B.page(1, (p["title"] if len(p["title"]) <= 46 else p["title"][:46].rsplit(" ", 1)[0]), p["summary"][:158], f'blog/{p["slug"]}.html', [("Home", ""), ("Blog", "blog/"), (p["title"], f'blog/{p["slug"]}.html')], body))
    lst = "".join(f'<a href="§{p["slug"]}.html"><div><b>{esc(p["title"])}</b><span>{esc(p["date"])} · {esc(p["summary"])}</span></div></a>' for p in posts) or '<p class="fine">No posts yet.</p>'
    idx = f'''<main class="wrap" id="main"><div class="sol-hero"><p class="label">Blog</p><h1>Blog</h1><p class="lead">Notes on testing AI agents, what we found, and what changed.</p><p><a href="§../feed.xml">Changelog RSS</a></p></div><div class="sol-list">{lst}</div></main>
{B.CSS}'''
    (out / "index.html").write_text(B.page(1, "Blog", "Notes from io threads on testing AI agents, what we found in our own tests, and what changed.", "blog/", [("Home", ""), ("Blog", "blog/")], idx).replace('href="§../', 'href="../'))
    print(f"built blog/ with {len(posts)} posts")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "mine"
    {"mine": mine, "build": build}.get(cmd, lambda: None)() if cmd in ("mine", "build") else draft(int(sys.argv[2])) if cmd == "draft" else accept(sys.argv[2]) if cmd == "accept" else print(__doc__)
