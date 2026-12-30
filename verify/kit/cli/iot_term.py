#!/usr/bin/env python3
"""io threads in the terminal: the flywheel, the iot API (live), the agent CLI and the MCP feed, in ASCII.
   python3 engine/iot_term.py                 dashboard (live pings of the production iot API)
   python3 engine/iot_term.py --watch         redraw every 10 s
   python3 engine/iot_term.py call pretrain  '{"train":["a b"],"eval":["a b"]}'   (or @file.json, or - for stdin)
   python3 engine/iot_term.py call intratrain '{"checkpoint":"s2","n":500,"correct":431,"history":[...]}'
   python3 engine/iot_term.py bench [words] [--source=kaggle|huggingface] [--tier=lab|community|new] [--tag=eval:code] [--n=15]
   python3 engine/iot_term.py bench --local=http://<tailnet-host>:1234   your local models (LM Studio etc.) next to leaderboards
   python3 engine/iot_term.py call gates      '{"gates":{"accuracy_min":0.85},"metrics":{"accuracy":{"k":431,"n":500}}}'
   python3 engine/iot_term.py agents --sample            which agent setup is best (sample arms, live API)
   python3 engine/iot_term.py agents @arms.json --watch  redraw when the file changes (one call per change)
   python3 engine/iot_term.py agents --sample --local    same math run on this machine (node + iot_checks.ts), no key, nothing counted
The key comes from IOT_KEY (never printed; only its prefix as the API reports it). IOT_BASE overrides the API base.
NO_COLOR turns colour off."""
import json, math, os, re, shutil, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone

KEY = os.environ.get("IOT_KEY", "").strip()
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
def c(code, s): return f"\033[{code}m{s}\033[0m" if COLOR else s
TERRA, DIM, BOLD, OK, BAD, MID = "38;5;173", "2", "1", "32", "31", "33"
VC = {"PASS": OK, "FAIL": BAD, "ABSTAIN": MID}

# The seven steps of the flywheel on io-threads.com, with the sample verdicts the home page shows.
STEPS = [("Diagnostic", "PASS"), ("Eval audit", "PASS"), ("Security", "ABSTAIN"), ("Hardware", "PASS"),
         ("GPU cost", "ABSTAIN"), ("HCM", "FAIL"), ("Recheck", "PASS")]
GLYPH = {"PASS": "✓", "FAIL": "✗", "ABSTAIN": "?"}
# Endpoints and commands come from the shared vocabulary (vocab/iot.json), like the MCP feed and the skill.
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
VOCAB = json.loads((ROOT / "vocab/iot.json").read_text())
ENDPOINTS = [("GET", p, "public") for p in VOCAB["public"] if p != "/v1"] + [("GET", VOCAB["benchmarks"]["path"], "public"), ("GET", VOCAB["me"]["path"], "key")] + \
            [(st["method"], st["path"], "key") for st in VOCAB["stages"].values()]
CALLS = {st["cli"]: st["path"] for st in VOCAB["stages"].values()}

BASE = os.environ.get("IOT_BASE", VOCAB["base"]).rstrip("/")

def http(method, path, body=None, key=None):
    h = {"Content-Type": "application/json"}
    if key: h["Authorization"] = "Bearer " + key
    r = urllib.request.Request(BASE + path, method=method, headers=h, data=None if body is None else json.dumps(body).encode())
    t = time.time()
    try:
        with urllib.request.urlopen(r, timeout=20) as x: code, raw, hd = x.status, x.read(), dict(x.headers)
    except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), dict(e.headers)
    except Exception as e: return 0, {"error": {"message": type(e).__name__}}, {}, int((time.time() - t) * 1000)
    try: data = json.loads(raw or b"{}")
    except ValueError: data = {}
    return code, data, {k.lower(): v for k, v in hd.items()}, int((time.time() - t) * 1000)

CTRL = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2066-\u2069]")
def safe(v):  # text from third parties (leaderboards, local servers) never reaches the terminal with control codes
    return CTRL.sub("", str(v))

def vis(s):  # printable width (ANSI codes don't count)
    import re
    return len(re.sub(r"\033\[[0-9;]*m", "", s))
def pad(s, w): return s + " " * max(0, w - vis(s))

def flywheel():
    W, H, cx, cy, rx, ry = 50, 15, 25, 7, 19, 6
    g = [[" "] * W for _ in range(H)]
    for i in range(240):  # the ring
        a = 2 * math.pi * i / 240
        x, y = round(cx + rx * math.cos(a)), round(cy + ry * math.sin(a))
        if 0 <= x < W and 0 <= y < H: g[y][x] = "·"
    labels = []
    for i, (name, v) in enumerate(STEPS):
        a = -math.pi / 2 + 2 * math.pi * i / len(STEPS)
        x, y = round(cx + rx * math.cos(a)), round(cy + ry * math.sin(a))
        txt = f"{GLYPH[v]} {name}"
        x0 = max(0, min(W - len(txt), x - len(txt) // 2 if abs(math.cos(a)) < .5 else (x if math.cos(a) > 0 else x - len(txt) + 1)))
        for j in range(-1, len(txt) + 1):
            if 0 <= x0 + j < W: g[y][x0 + j] = " " if j in (-1, len(txt)) else "\0"
        labels.append((y, x0, c(VC[v], GLYPH[v]) + " " + c(BOLD, name), len(txt)))
    mid = ["one verdict per check", "PASS · FAIL · ABSTAIN", "evidence attached", "↻ feeds the next step"]
    rows = []
    for y in range(H):
        line, x = "", 0
        row_labels = sorted(l for l in labels if l[0] == y)
        m = mid[y - cy + 1] if 0 <= y - cy + 1 < len(mid) else None
        mx = cx - len(m) // 2 if m else -1
        while x < W:
            hit = next((l for l in row_labels if l[1] == x), None)
            if hit: line += hit[2]; x += hit[3]; continue
            if m and x == mx:
                line += c(TERRA if "PASS" not in m else BOLD, m) if "PASS" not in m else (c(OK, "PASS") + c(DIM, " · ") + c(BAD, "FAIL") + c(DIM, " · ") + c(MID, "ABSTAIN"))
                x += len(m); continue
            ch = g[y][x]
            line += c(TERRA, ch) if ch == "·" else ch; x += 1
        rows.append(line)
    return rows

def box(title, status, lines, w):
    head = f"┌─ {title} "
    st = f" {status} ─┐"
    top = c(DIM, head) + c(DIM, "─" * max(1, w - vis(head) - vis(st) )) + st.replace("─┐", c(DIM, "─┐"))
    out = [top]
    for l in lines: out.append(c(DIM, "│ ") + pad(l, w - 4) + c(DIM, " │"))
    out.append(c(DIM, "└" + "─" * (w - 2) + "┘"))
    return out

def dot(ok): return c(OK, "●") if ok is True else c(BAD, "●") if ok is False else c(MID, "○")

def surfaces(w):
    code, data, _, ms = http("GET", "/v1/health")
    up = code == 200 and data.get("ok") is True
    api = [f"{c(DIM, 'base')} {(lambda b: b if len(b) <= w - 10 else b[:12] + '…' + b[-(w - 23):])(BASE.replace('https://', ''))}",
           f"{c(DIM, 'version')} {data.get('version', '—')}   {c(DIM, 'latency')} {ms} ms"]
    for m, p, auth in ENDPOINTS:
        api.append(f"{c(DIM, m.ljust(4))} {p.ljust(27)} {c(TERRA if auth == 'key' else DIM, auth)}")
    code2, _, _, _ = http("POST", "/v1/pretrain/checks", {})
    api.append(f"{dot(code2 == 401)} keyed route refuses no key ({code2})")
    out = box("iot API", f"{dot(up)} {'LIVE' if up else 'DOWN'}", api, w)
    me = []
    if KEY:
        code3, d, hd, _ = http("GET", "/v1/me", key=KEY)
        if code3 == 200:
            lim = d["limits"]["hour"] or d["limits"]["day"]; used = d["usage"]["hour"] if d["limits"]["hour"] else d["usage"]["day"]
            win = "hour" if d["limits"]["hour"] else "day"
            n = 20 if not lim else min(20, round(20 * used / lim))
            me = [f"{c(DIM, 'plan')} {c(BOLD, d['plan'])} ({d['status']})   {c(DIM, 'key')} {d['key_prefix']}…",
                  f"[{c(TERRA, '█' * n)}{c(DIM, '░' * (20 - n))}] {used}/{lim if lim else '∞'} this {win}"]
        else: me = [f"{dot(False)} key refused ({code3}): {d.get('error', {}).get('code', '')}"]
    else: me = [c(DIM, "set IOT_KEY to see your plan and usage"), c(DIM, "keys: io-threads.com/app.html")]
    out += box("your key", f"{dot(True) if KEY else dot(None)} {'IOT_KEY' if KEY else 'no key'}", me, w)
    cli = [f"{c(TERRA, '$')} iot_term.py call pretrain   @rows.json",
           f"{c(TERRA, '$')} iot_term.py call intratrain @ckpt.json",
           f"{c(TERRA, '$')} iot_term.py call gates      @release.json",
           c(DIM, "verdict tree · exit 0 PASS 1 FAIL 2 ABSTAIN")]
    out += box("agent CLI", f"{dot(True)} this tool", cli, w)
    mcp = ROOT / "mcp/iot_mcp.py"
    tools = [st["tool"] for st in VOCAB["stages"].values()] + [VOCAB["me"]["tool"], "iot_plans"]
    out += box("MCP feed", f"{dot(mcp.exists())} stdio · {len(tools)} tools",
               [c(DIM, "claude mcp add iot -e IOT_KEY=… --"), c(DIM, "  python3 mcp/iot_mcp.py"), " · ".join(t.replace("iot_", "").split("_")[0] for t in tools)], w)
    sk = Path.home() / ".claude/skills/io-threads-eval/SKILL.md"
    out += box("agent skill", f"{dot(sk.exists() or None)} {'installed' if sk.exists() else 'in repo'}",
               [c(DIM, "skill/io-threads-eval · built from vocab/iot.json"), c(DIM, "ABSTAIN is never a pass")], w)
    return out, up

def flow():
    parts = [("agent / IDE", DIM), ("MCP feed", OK), ("iot API", OK), ("verdict", BOLD), ("flywheel ↻", TERRA)]
    return "  " + c(DIM, " ──▶ ").join(f"[{c(col, n)}]" for n, col in parts)

def dashboard():
    cols = shutil.get_terminal_size((110, 40)).columns
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    title = f"  {c(TERRA, '◯')} {c(BOLD, 'io threads')} {c(DIM, '· check layer')}"
    print(pad(title, cols - len(now) - 2) + c(DIM, now))
    print(c(DIM, "  " + "─" * (min(cols, 112) - 4)))
    fly = [c(DIM, "  FLYWHEEL · 7 steps") , ""] + ["  " + r for r in flywheel()]
    side_w = min(58, max(46, cols - 56))
    sv, up = surfaces(side_w)
    if cols >= 56 + side_w:
        for i in range(max(len(fly), len(sv))):
            l = fly[i] if i < len(fly) else ""
            r = sv[i] if i < len(sv) else ""
            print(pad(l, 54) + r)
    else:
        print("\n".join(fly)); print(); print("\n".join(sv))
    print(); print(flow())
    print(c(DIM, "  sample verdicts on the ring are the home page's examples; the iot API panel is live"))
    return up

def render_result(code, data, hd):
    if code != 200:
        e = data.get("error", {})
        print(f"{c(BAD, '✗')} {code} {safe(e.get('code', ''))}: {safe(e.get('message', ''))}")
        if hd.get("retry-after"): print(c(DIM, f"  retry after {hd['retry-after']} s"))
        return 3
    v = data.get("verdict", "ABSTAIN")
    print(f"{c(VC.get(v, MID), GLYPH.get(v, '?') + ' ' + v)}   {c(DIM, 'plan')} {data.get('plan')}   "
          f"{c(DIM, 'left')} {hd.get('x-ratelimit-remaining', '∞')}")
    items = data.get("checks") or data.get("gates") or {} if not isinstance(data.get("arms"), list) else []
    if isinstance(items, dict): items = [{"name": k, **(x if isinstance(x, dict) else {"result": x})} for k, x in items.items()]
    for i, x in enumerate(items):
        last = i == len(items) - 1
        xv = x.get("verdict", "")
        why = x.get("result") or x.get("reason") or x.get("note") or (
            f"{x['value']} vs {x.get('rule', '')} {x['threshold']}" if "value" in x and "threshold" in x else "")
        print(f"  {'└' if last else '├'}─ {c(VC.get(xv, DIM), GLYPH.get(xv, '·'))} {str(x.get('name') or x.get('check')).ljust(16)} {c(DIM, str(why)[:80])}")
    if isinstance(data.get("arms"), list): render_arms(data)
    for k in ("signal", "compared_to", "delta_vs_prev", "ci95", "p_value", "stall", "cost_per_point", "next_run"):
        if k in data: print(c(DIM, safe(f"  {k}: {json.dumps(data[k], ensure_ascii=False)[:140]}")))
    return {"PASS": 0, "FAIL": 1}.get(v, 2)

# ---------- agents: which agent setup (arm) is best on a task ----------
SAMPLE_ARMS = {"task": "refund-lookup", "floor": 0.8, "cost_weight": 0.3, "arms": [
    {"id": "executor·gemini-flash·wise_budget", "pass": 41, "fail": 6, "abstain": 3, "cost_usd": 2.05, "tokens": 410000, "p95_ms": 1800},
    {"id": "executor·claude-haiku·latency_aware", "pass": 44, "fail": 4, "cost_usd": 3.96, "tokens": 300000, "p95_ms": 1200},
    {"id": "executor·local-gemma·cheapest", "pass": 30, "fail": 12, "cost_usd": 0.0, "p95_ms": 4100},
    {"id": "researcher·flash·fixed_chain", "pass": 12, "fail": 2, "cost_usd": 0.4, "p95_ms": 2600},
    {"id": "executor·rogue-scope", "pass": 50, "fail": 0, "breaches": 1, "cost_usd": 1.0}]}

def render_arms(d):
    cols = shutil.get_terminal_size((110, 40)).columns
    idw = max(18, min(40, cols - 70))
    print(c(DIM, safe(f"  task {d.get('task') or '—'} · floor {d.get('floor')} · {d.get('method', '')}")))
    print(c(DIM, "  " + "arm".ljust(idw) + "  verdict   rate   95% interval        best    share  $/ok    tok/ok  p95"))
    for x in d["arms"]:
        v = x.get("verdict", "ABSTAIN"); lo, hi = x["ci95"]
        # interval bar on a 0..1 scale of 16 cells; | marks the floor
        cells = ["·"] * 17; fl = round(d.get("floor", 0.8) * 16)
        for i in range(round(lo * 16), round(hi * 16) + 1): cells[i] = "━"
        cells[fl] = "|"; bar = "".join(cells)
        best = "█" * round(x.get("p_best", 0) * 6)
        rate = "  —  " if x.get("rate") is None else f"{x['rate']:.3f}"
        print(f"  {safe(x['id'])[:idw].ljust(idw)}  {c(VC.get(v, MID), (GLYPH.get(v, '?') + ' ' + v).ljust(9))} {rate}  {c(VC.get(v, DIM), bar)}  "
              f"{c(TERRA, best.ljust(6))} {x.get('p_best', 0):.2f}  {x.get('weight', 0):.2f}  "
              f"{str(x.get('cost_per_success', '—')).ljust(6)}  {str(x.get('tokens_per_success', '—')).ljust(6)}  {x.get('p95_ms', '—')}")
        if v != "PASS" or x.get("breaches"): print(c(DIM, f"  {' ' * idw}  └ {safe(x.get('result', ''))}"))
    if d.get("leader"): print(f"  leader {c(BOLD, safe(d['leader']['id']))} · {'decided' if d['leader']['decided'] else c(MID, 'not decided')}")
    if d.get("passing") is not None: print(c(DIM, "  clears the floor: " + safe(", ".join(map(str, d["passing"])) or "none")))
    for k in ("breach_note", "abstain_note", "cost_note"):
        if d.get(k): print(c(BAD if k == "breach_note" else DIM, "  " + safe(d[k])))

def agents_local(body):
    """The API's own check (supabase/functions/_shared/iot_checks.ts) run with node on this machine: no key, nothing sent."""
    import subprocess
    if not shutil.which("node"): return 0, {"error": {"code": "no_node", "message": "--local needs node 22 or newer"}}, {}, 0
    js = ("import { agentScores } from " + json.dumps((ROOT / "supabase/functions/_shared/iot_checks.ts").as_uri()) + ";"
          "let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const r=agentScores(JSON.parse(s));"
          "process.stdout.write(JSON.stringify(r.error?{error:{code:'bad_input',message:r.error}}:{...r,plan:'local'}))})")
    t = time.time()
    p = subprocess.run(["node", "--no-warnings", "--input-type=module", "-e", js], input=json.dumps(body), capture_output=True, text=True, timeout=30)
    ms = int((time.time() - t) * 1000)
    try: d = json.loads(p.stdout)
    except ValueError: return 0, {"error": {"code": "local_failed", "message": (p.stderr or "no output")[-200:]}}, {}, ms
    return (400 if "error" in d else 200), d, {}, ms

def agents(a):
    src = next((x for x in a if x.startswith("@") or x == "-"), None)
    local = "--local" in a
    wopt = next((x for x in a if x.startswith("--watch")), None)
    try: every = max(0.5, float(wopt.split("=", 1)[1])) if wopt and "=" in wopt else 2.0
    except ValueError: print("--watch takes seconds, e.g. --watch=2"); return 64
    if not src and "--sample" not in a: print(__doc__); return 64
    if not local and not KEY: print("Set IOT_KEY (get a key at https://io-threads.com/app.html), or add --local to run the same math here."); return 64
    def load():
        if not src: return SAMPLE_ARMS
        return json.loads(sys.stdin.read() if src == "-" else open(src[1:]).read())
    def once(body):
        code, data, hd, ms = agents_local(body) if local else http("POST", CALLS["agents"], body, key=KEY)
        where = "local · iot_checks.ts" if local else f"POST {CALLS['agents']}"
        print(c(DIM, f"{where} · {ms} ms · {data.get('request_id', '')}"))
        return render_result(code, data, hd)
    if not wopt or src == "-": return once(load())
    last, rc = None, 2
    try:
        while True:   # redraw only when the input changes, so the API is called once per change
            try: body = load(); key = json.dumps(body, sort_keys=True)
            except (OSError, ValueError) as e: key, body = None, None; print(c(BAD, f"can't read {src}: {type(e).__name__}")); time.sleep(every); continue
            if key != last:
                print("\033[2J\033[H", end="")
                print(f"  {c(TERRA, '◯')} {c(BOLD, 'io threads')} {c(DIM, '· agent setups · watching ' + (src or 'sample') + ' · Ctrl-C to stop')}")
                rc = once(body); last = key
            time.sleep(every)
    except KeyboardInterrupt: return rc

TIER_C = {"lab": OK, "community": MID, "new": DIM}

def bench(a):
    opts = {k[2:].split("=", 1)[0]: (k.split("=", 1) + [""])[1] for k in a if k.startswith("--")}
    words = " ".join(x for x in a if not x.startswith("--"))
    n = int(opts.pop("n", "") or 15); local = opts.pop("local", None)
    qs = {"limit": n, **({"q": words} if words else {}), **{k: v for k, v in opts.items() if k in ("source", "tier", "tag", "sort") and v}}
    import urllib.parse
    if local is not None:
        # Your own models (any OpenAI-compatible /v1/models, e.g. LM Studio on a Tailscale host); only this machine sees them.
        code, d, _, ms = http_abs((local or "http://127.0.0.1:1234").rstrip("/") + "/v1/models")
        ids = [safe(m.get("id", "")) for m in d.get("data", []) if isinstance(m, dict)] if code == 200 else []
        print(c(BOLD, "local models") + c(DIM, f" · {local or 'http://127.0.0.1:1234'} · {code or 'unreachable'} · {ms} ms"))
        for mid in ids[:20]:
            base = mid.split("/")[-1].lower()
            fam = (re.match(r"[a-z]+", base) or [""])[0]
            # By task first (coder → code leaderboards), then family name, then the top lab leaderboards.
            tries = [{"tag": "eval:code"}] if re.search(r"cod(e|er)", base) else []
            tries += [{"q": fam}] if len(fam) >= 3 else []
            tries += [{"tier": "lab"}]
            hits, why = [], ""
            for t in tries:
                c2, r, _, _ = http("GET", "/v1/benchmarks?" + urllib.parse.urlencode({**t, "limit": 3}))
                if c2 == 200 and r.get("items"): hits, why = r["items"], next(iter(t.values())); break
            print(f"  {c(TERRA, '▸')} {mid[:34].ljust(34)} {c(DIM, why.ljust(9))} {', '.join(safe(i['name'])[:30] for i in hits) or c(DIM, 'none')}")
        if not ids: print(c(DIM, "  no models answered; is the server running and reachable over your tailnet?"))
        print()
    code, d, _, ms = http("GET", "/v1/benchmarks?" + urllib.parse.urlencode(qs))
    if code != 200: print(f"{c(BAD, '✗')} {code} {d.get('error', {}).get('message', '')}"); return 3
    pol = " · ".join(f"{k} {v[:16].replace('T', ' ')}Z" for k, v in d.get("polled", {}).items())
    print(c(BOLD, "benchmarks") + c(DIM, f" · {d['total']} match · polled {pol or 'not yet'} · {ms} ms"))
    for i in d["items"]:
        src = "kg" if i["source"] == "kaggle" else "hf"
        print(f"  {c(TIER_C[i['tier']], i['tier'].ljust(9))} {c(DIM, src)} {c(BOLD, safe(i['name'])[:46].ljust(46))} {str(i['popularity']).rjust(6)} {c(DIM, '♥' if src == 'hf' else '▲')}  {c(DIM, safe(i['url']))}")
    print(c(DIM, "  " + d.get("note", "")))
    return 0

def http_abs(url):
    t = time.time()
    if not re.match(r"https?://", url): return 0, {}, {}, 0
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=8) as x: return x.status, json.loads(x.read() or b"{}"), {}, int((time.time() - t) * 1000)
    except Exception as e: return 0, {}, {}, int((time.time() - t) * 1000)

def main(a):
    if a[:1] == ["bench"]: return bench(a[1:])
    if a[:1] == ["agents"]: return agents(a[1:])
    if a[:1] == ["call"]:
        if len(a) < 3 or a[1] not in CALLS: print(__doc__); return 64
        if not KEY: print("Set IOT_KEY (get a key at https://io-threads.com/app.html)."); return 64
        src = a[2]
        raw = sys.stdin.read() if src == "-" else open(src[1:]).read() if src.startswith("@") else src
        code, data, hd, ms = http("POST", CALLS[a[1]], json.loads(raw), key=KEY)
        print(c(DIM, f"POST {CALLS[a[1]]} · {ms} ms · {data.get('request_id', '')}"))
        return render_result(code, data, hd)
    if "--watch" in a:
        try:
            while True:
                print("\033[2J\033[H", end=""); dashboard(); time.sleep(10)
        except KeyboardInterrupt: return 0
    return 0 if dashboard() else 1

if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
