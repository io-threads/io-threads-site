#!/usr/bin/env python3
"""Launch release gates: a public claim can't publish before the code behind it is live in production.

    python .ci/launch_gates.py            # find claims on pages, run each probe; exit 1 on any FAIL
    python .ci/launch_gates.py --offline  # only list which claims appear on which pages (no network)

Claims live in .ci/claims.json. A probe is a public GET on the production iostem API (no key) that must
answer 200 and contain a string, or {"manual": "operator"}, which passes only when the claim's status is "live".
Status "pending-source-fix" WARNs until its warn_until date (UTC), then FAILs. A network error is a FAIL.
"""
import glob, json, re, sys, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / ".ci/claims.json").read_text())


def pages(globs):
    seen = []
    for g in globs:
        for p in sorted(glob.glob(str(ROOT / g))):
            if p not in seen:
                seen.append(p)
    return seen


def text(path):
    s = Path(path).read_text(errors="replace")
    s = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", " ", s, flags=re.S | re.I)
    return re.sub(r"<[^>]+>", " ", s)


def probe(req, cache={}):
    if "manual" in req:
        return None, "manual sign-off"
    url = CFG["base"] + req["get"]
    if url not in cache:
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "io-threads-site-ci/1 (launch gates)"})
            with urllib.request.urlopen(r, timeout=20) as resp:
                cache[url] = (resp.status, resp.read(400_000).decode("utf-8", "replace"))
        except Exception as e:
            cache[url] = (0, f"{e.__class__.__name__}: {e}"[:160])
    code, body = cache[url]
    if code != 200:
        return False, f"GET {req['get']} answered {code or 'no response'}" + (f" ({body})" if not code else "")
    return (req["contains"] in body), f"GET {req['get']} {'contains' if req['contains'] in body else 'lacks'} {req['contains']}"


def main(argv):
    offline = "--offline" in argv
    today = datetime.now(timezone.utc).date().isoformat()
    fails = warns = 0
    for c in CFG["claims"]:
        hits = [str(Path(p).relative_to(ROOT)) for p in pages(c["pages"]) if re.search(c["pattern"], text(p), re.I)]
        if not hits:
            print(f"ok   {c['id']}: not on any page")
            continue
        if offline:
            print(f"on   {c['id']}: {', '.join(hits)} (status {c['status']})")
            continue
        if c["status"] == "live":
            print(f"ok   {c['id']}: on {', '.join(hits)}; operator marked live")
            continue
        passed, why = probe(c["requires"])
        if passed:
            print(f"ok   {c['id']}: on {', '.join(hits)}; {why}")
            continue
        line = f"claim {c['id']} on {', '.join(hits)} isn't live yet: needs {c['backed_by']} ({why})"
        if c["status"] == "pending-source-fix" and today <= c.get("warn_until", ""):
            warns += 1
            print(f"WARN {line}; allowed until {c['warn_until']}. {c.get('note', '')}".rstrip())
        else:
            fails += 1
            print(f"FAIL {line}")
    print(f"launch gates: {fails} FAIL, {warns} WARN")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
