#!/usr/bin/env python3
"""Site consistency check (operator 12-19 "YES DO THE 1-4"; replay_mine repeat_asks on 12-18: "the theme is breaking
clicking between api and home ... we have done this before", "the sample api shouldn't have a whole new header",
"give the API docs page the same sidebar as sample-report", "dev should sync to latest production push").

Read-only. Exit 1 on any FAIL, so it can sit in a pre-merge step or a loop.
  theme     the inline theme bootstrap (<script> reading localStorage "iot-site-theme") is byte-identical on every page
  header    the <header> block (active-link markup stripped) is identical on every page
  sidebar   the API sidebar (#apinav-css + #apinav-js) is identical on api.html and sample-report.html
  devsync   origin/main (latest production) is contained in this branch: dev is never behind production
            (a WARN, not a FAIL, when origin/main can't be read)

    python3 tools/site_consistency.py            # table
    python3 tools/site_consistency.py --json
"""
import glob, json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# pages with their own chrome on purpose (archived design copy, separate app)
OWN_CHROME = {"sample-report.dc.html", "looop.html"}
SIDEBAR_PAGES = ("api.html", "sample-report.html")


def _read(f):
    with open(os.path.join(ROOT, f), errors="ignore") as fh:
        return fh.read()


def theme_script(s):
    m = re.search(r"<script[^>]*>[^<]*iot-site-theme[^<]*</script>", s)
    return m.group(0) if m else None


def header(s):
    m = re.search(r"<header\b.*?</header>", s, re.S)
    if not m:
        return None
    h = re.sub(r'\s+(aria-current="[^"]*"|class="[^"]*\bactive\b[^"]*")', "", m.group(0))
    return re.sub(r"\s+", " ", h)


def block(s, tag, ident):
    m = re.search(rf'<{tag}[^>]*id="{ident}"[^>]*>.*?</{tag}>', s, re.S)
    return m.group(0) if m else None


def _groups(pages, fn):
    g = {}
    for f in pages:
        g.setdefault(fn(_read(f)), []).append(f)
    return g


def check():
    pages = sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "*.html")))
    pages = [p for p in pages if p not in OWN_CHROME]
    out = []
    for name, fn in (("theme", theme_script), ("header", header)):
        g = _groups(pages, fn)
        missing = g.pop(None, [])
        if missing:
            out.append({"check": name, "level": "FAIL", "msg": f"no {name} block on: {', '.join(missing)}"})
        if len(g) > 1:
            major = max(g.values(), key=len)
            odd = sorted(p for v in g.values() if v is not major for p in v)
            out.append({"check": name, "level": "FAIL",
                        "msg": f"{name} differs from the {len(major)}-page majority on: {', '.join(odd)}"})
        elif g and not missing:
            out.append({"check": name, "level": "OK", "msg": f"identical on {len(pages)} pages"})
    a, b = (_read(p) for p in SIDEBAR_PAGES)
    for tag, ident in (("style", "apinav-css"), ("script", "apinav-js")):
        x, y = block(a, tag, ident), block(b, tag, ident)
        lvl = "OK" if x and x == y else "FAIL"
        out.append({"check": "sidebar", "level": lvl, "msg": f"#{ident} " + ("identical on " if lvl == "OK" else
                    "missing or different on ") + " + ".join(SIDEBAR_PAGES)})
    # patch-equivalence (git cherry), not commit ids: dev carries production changes re-applied by hand
    r = subprocess.run(["git", "-C", ROOT, "cherry", "-v", "HEAD", "origin/main"], capture_output=True, text=True)
    if r.returncode != 0:
        out.append({"check": "devsync", "level": "WARN", "msg": "origin/main not readable (git fetch first)"})
    else:
        miss = [ln[43:110] for ln in r.stdout.splitlines() if ln.startswith("+")]
        out.append({"check": "devsync", "level": "FAIL" if miss else "OK",
                    "msg": (f"{len(miss)} production change(s) on origin/main with no identical patch here (may be "
                            f"re-done by hand; check): " + " | ".join(miss[:4])) if miss else "has every origin/main patch",
                    "missing": miss})
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    res = check()
    if "--json" in argv:
        print(json.dumps(res, indent=1))
    else:
        for r in res:
            print(f"{r['level']:5} {r['check']:8} {r['msg']}")
    return 1 if any(r["level"] == "FAIL" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
