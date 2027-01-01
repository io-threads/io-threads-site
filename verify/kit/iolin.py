#!/usr/bin/env python3
"""iolin: the io threads CLI. Checks run offline; with an account, live calls to the iolin API too.

    python3 iolin.py                    check every signed sample in this kit, offline (no account)
    python3 iolin.py verify --tamper    also change one signed count: that copy should fail
    python3 iolin.py verify --open      also open the bridge: every session so far, in your browser
    python3 iolin.py bridge              open the live bridge (127.0.0.1 only): agents, terminals and ports right now
    python3 iolin.py bridge --static     write the bridge file and open it, without the live watcher
    python3 iolin.py export [DIR]       one zip: history, saved live answers and the verifiers, re-checkable without us
    python3 iolin.py verify FILE [--request REQ]   check a receipt you were sent, offline
    python3 iolin.py receipt|agent|replay   check only that sample

  With an account (keys at https://io-threads.com/app.html):
    iolin login                         once: checks your key and keeps it in your Keychain (or ~/iolin/.key)
    iolin logout                        removes the saved key from this computer
    python3 iolin.py status [--watch]   the live API, your plan and usage
    python3 iolin.py call <check> --example        a real live call on the kit's made-up example (pretrain, intratrain, gates, otel; gates --example per-provider)
    python3 iolin.py call gates @release.json      run a check; the answer is saved to ~/iolin/answers and its
                                                   receipt checked offline at once
    python3 iolin.py call pretrain|intratrain|agents|otel|iolin @body.json
    python3 iolin.py bench [words] | agents --sample     the rest of the terminal CLI (cli/iot_term.py)

Python 3.9 or newer, standard library only. The offline checks send nothing anywhere; status, call, bench
and agents talk to the API. The key comes from IOT_KEY and is never printed or saved.
Exit 0 when every check passed, 1 when one failed. NO_COLOR turns colour off.
"""
import copy, html, importlib.util, json, os, re, shlex, shutil, subprocess, sys, tempfile, time, webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
def c(code, s): return f"\033[{code}m{s}\033[0m" if COLOR else s
TERRA, DIM, BOLD, OK, BAD, MID = "38;5;173", "2", "1", "32", "31", "33"
VC = {"PASS": OK, "FAIL": BAD, "ABSTAIN": MID}
GLYPH = {"PASS": "✓", "FAIL": "✗", "ABSTAIN": "?"}

# (folder, title, what it is, argv after the verifier)
CHECKS = [
    ("receipt", "Signed receipt", "an iolin API answer, signed by our production key",
     ["verify_receipt.py", "sample-answer.json", "--request", "sample-request.json", "--gatefile", "sample-gatefile.json"]),
    ("agent", "Agent log", "four chained receipts from a demo agent session",
     ["verify_agent_receipts.py", "receipts.jsonl", "--key", "signer.pub.json"]),
    ("replay", "Replay bundle", "a signed record of a made-up demo day",
     ["verify_replay_bundle.py", "bundle", "--key", "replay.pub.json"]),
]


def vis(s): return len(re.sub(r"\033\[[0-9;]*m", "", s))
def pad(s, w): return s + " " * max(0, w - vis(s))


def box(title, status, lines, w):
    head, st = f"┌─ {title} ", f" {status} ─┐"
    out = [c(DIM, head) + c(DIM, "─" * max(1, w - vis(head) - vis(st))) + st.replace("─┐", c(DIM, "─┐"))]
    for l in lines: out.append(c(DIM, "│ ") + pad(l, w - 4) + c(DIM, " │"))
    out.append(c(DIM, "└" + "─" * (w - 2) + "┘"))
    return out


def run(folder, argv):
    p = subprocess.run([sys.executable, "-I", *argv], cwd=folder, capture_output=True, text=True)
    return p.returncode, [l.rstrip() for l in (p.stdout + p.stderr).splitlines() if l.strip()]


def item(line):
    """(verdict or None, text) for one verifier line; None, None for a line not worth showing."""
    t = line.strip().lstrip("-").strip()
    if t.startswith("Signed by the "): return None, None        # the receipt's own limits text: the page explains it
    m = re.match(r"^(line \d+: |chain: |RESULT: )?(PASS|FAIL|ABSTAIN)\b\s*(.*)$", t)
    if m:
        pre = m.group(1) or ""
        if pre == "RESULT: ": return None, None                 # the box header already says it
        return m.group(2), (pre.rstrip(": ") + " " if pre.startswith("line") else "") + m.group(3)
    if t in ("VALID", "NOT VALID"): return ("PASS" if t == "VALID" else "FAIL"), t.lower()
    return None, t


def tampered(folder):
    """A copy of the receipt kit with one signed count changed: the verifier must refuse it."""
    tmp = Path(tempfile.mkdtemp(prefix="iolin-tamper-"))
    for f in folder.iterdir():
        if f.is_file(): shutil.copy(f, tmp / f.name)
    a = json.loads((tmp / "sample-answer.json").read_text())
    g = a["receipt"]["summary"]["gates"]["accuracy_min"]; g["k"] += 1
    (tmp / "sample-answer.json").write_text(json.dumps(a, indent=1))
    return tmp, f"accuracy count changed {g['k'] - 1} → {g['k']}"


def results(tamper, only=None):
    out = []
    for name, title, what, argv in CHECKS:
        if only and name != only: continue
        d = HERE / name
        if not (d / argv[0]).exists(): continue
        code, lines = run(d, argv)
        out.append({"title": title, "what": what, "ok": code == 0, "code": code, "lines": lines, "cmd": "python3 " + " ".join(argv)})
        if tamper and name == "receipt":
            tmp, note = tampered(d)
            code, lines = run(tmp, argv[:4])
            shutil.rmtree(tmp, ignore_errors=True)
            # the test passes when the verifier refuses the edited receipt
            out.append({"title": "Tamper test", "what": note + ": the signature must break", "ok": code != 0, "code": code,
                        "lines": lines, "cmd": "python3 " + " ".join(argv[:4]), "tamper": True})
    return out


def terminal(rs, banner=True):
    w = max(60, min(96, shutil.get_terminal_size((88, 20)).columns))
    if banner:
        print(c(TERRA, "  ◯") + c(BOLD, " iolin") + c(DIM, " · io threads · checked on your machine"))
        print()
    for r in rs:
        st = c(OK, "✓ PASS") if r["ok"] else c(BAD, "✗ FAIL")
        lines = [c(DIM, r["what"])]
        for l in r["lines"]:
            v, t = item(l)
            if t is None: continue
            if r.get("tamper") and v == "FAIL": v = "PASS"   # a refused edit is the right answer here
            t = t if vis(t) <= w - 10 else t[: w - 11] + "…"
            lines.append((c(VC[v], GLYPH[v]) + " " if v else c(DIM, "· ")) + (t if v else c(DIM, t)))
        cmd = "$ " + r["cmd"]
        lines.append(c(DIM, cmd if len(cmd) <= w - 4 else cmd[: w - 5] + "…"))
        print("\n".join(box(r["title"], st, lines, w)))
    n = sum(r["ok"] for r in rs)
    print(f"\n  {c(OK if n == len(rs) else BAD, f'{n} of {len(rs)} checks passed')}" + (c(DIM, "  ·  checked offline, nothing sent") if banner else ""))


# ---- the bridge: every run is appended to ~/iolin/history.jsonl and drawn as a session on one freeform canvas ----
BOARD_HOME = Path(os.environ.get("IOLIN_HOME") or Path.home() / "iolin")
HISTORY = BOARD_HOME / "history.jsonl"
BOARD = BOARD_HOME / "board.html"


def _short(p):
    p = str(p); h = str(Path.home())
    if "/var/folders/" in p or p.startswith(("/private/tmp", "/tmp")): return "a temporary folder"
    return "~" + p[len(h):] if p.startswith(h) else p


def reads_for(rs, files=None, endpoint=None):
    """What a run read, for the line on its report: the kit's samples, the files you passed (with their folder), or the API route."""
    if endpoint: return {"where": "iolin API", "what": [endpoint]}
    if files: return {"where": _short(Path(files[0]).resolve().parent), "what": [Path(f).name for f in files]}
    return {"where": "kit samples", "what": sorted({{"Signed receipt": "receipt/sample-answer.json", "Agent log": "agent/receipts.jsonl",
             "Replay bundle": "replay/bundle", "Tamper test": "receipt/sample-answer.json (one count changed)"}.get(r["title"], r["title"]) for r in rs}),
            "kit": _short(HERE)}


def record(rs, cmd, kind="offline", extra=None):
    """Append one session. Only what the verifiers printed is kept: no key, no request bodies."""
    rows = []
    for r in rs:
        lines = []
        for l in r["lines"]:
            v, t = item(l)
            if t is None: continue
            if r.get("tamper") and v == "FAIL": v = "PASS"
            lines.append([v or "", t[:200]])
        rows.append({"title": r["title"], "what": r["what"], "ok": r["ok"], "tamper": bool(r.get("tamper")), "lines": lines[:16]})
    t = time.time()   # milliseconds: two runs in the same second must stay two sessions on the bridge
    s = {"at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + ".%03dZ" % int(t % 1 * 1000), "cmd": cmd, "kind": kind, "checks": rows, **(extra or {})}
    try:
        BOARD_HOME.mkdir(parents=True, exist_ok=True)
        with open(HISTORY, "a", encoding="utf-8") as f: f.write(json.dumps(s, ensure_ascii=False) + "\n")
    except OSError: pass
    return s


LIVE = BOARD_HOME / "live.json"


def _alive(pid):
    try: os.kill(int(pid), 0); return True
    except (OSError, ValueError): return False


def live_list():
    """Runs that are still working (their process is alive); dead entries are dropped."""
    try: d = json.loads(LIVE.read_text())
    except (OSError, ValueError): d = {}
    return [dict(v, pid=int(k)) for k, v in d.items() if _alive(k)]


def live_set(on, cmd=""):
    try: d = json.loads(LIVE.read_text())
    except (OSError, ValueError): d = {}
    d = {k: v for k, v in d.items() if _alive(k)}
    if on: d[str(os.getpid())] = {"cmd": cmd, "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    else: d.pop(str(os.getpid()), None)
    try: BOARD_HOME.mkdir(parents=True, exist_ok=True); LIVE.write_text(json.dumps(d))
    except OSError: pass


_HISTC = {"k": None, "rows": []}


def history(limit=60):
    """Runs from ~/iolin/history.jsonl, newest last. A damaged or odd line is skipped, never the whole history.
    Parsed once per change of the file (size + mtime); callers get copies, so they can't change the cache."""
    try: st = HISTORY.stat(); k = (st.st_size, st.st_mtime_ns)
    except OSError: return []
    if _HISTC["k"] == k: return copy.deepcopy(_HISTC["rows"][-limit:])
    try: text = HISTORY.read_text(encoding="utf-8", errors="replace")
    except OSError: return []
    rows = []
    for l in text.splitlines():
        try: r = json.loads(l) if l.strip() else None
        except ValueError: continue
        if isinstance(r, dict) and isinstance(r.get("checks"), list) and isinstance(r.get("at"), str):
            r["checks"] = [c for c in r["checks"] if isinstance(c, dict) and "title" in c]
            for c in r["checks"]: c.setdefault("lines", []); c.setdefault("what", ""); c.setdefault("ok", False)
            rows.append(r)
    _HISTC["k"], _HISTC["rows"] = k, rows
    return copy.deepcopy(rows[-limit:])


def hist_v():
    """Changes when a run is added or a checked agent session moves on: the open bridge window redraws (at most every 20 s)."""
    try: st = HISTORY.stat(); v = f"{st.st_size}:{int(st.st_mtime)}"
    except OSError: v = "0"
    # day files change every few seconds while agents work; they move the version at most every 10 minutes (the live poll updates the counts in place)
    try: v += ":" + str(max((int(f.stat().st_mtime) // (600 if f.name.startswith("day-") else 1) for f in CHECKED.glob("*.json")), default=0))
    except OSError: pass
    return v


SERVE = BOARD_HOME / "serve.json"   # the one open bridge window: port, token, pid, last time its page asked for news


def board_window():
    """The running bridge server, if any: {"url", "seen"} (seen = seconds since its page last polled)."""
    try: d = json.loads(SERVE.read_text())
    except (OSError, ValueError): return None
    if not _alive(d.get("pid", 0)): return None
    import urllib.request
    try:
        r = urllib.request.Request(f"http://127.0.0.1:{d['port']}/api/ping", headers={"X-Iolin-Token": d["tok"]})
        seen = json.loads(urllib.request.urlopen(r, timeout=2).read()).get("seen", 1e9)
    except Exception: return None
    return {"url": f"http://127.0.0.1:{d['port']}/?t={d['tok']}", "seen": seen}


def open_board():
    """One window for every run: reuse the open bridge (it redraws itself), else start the bridge in the background and open it once."""
    if os.environ.get("IOLIN_NO_BOARD"): return   # tests and scripts
    w = board_window()
    if w and w["seen"] < 15:
        print(c(DIM, "  bridge: updated in your open iolin window")); return
    if w: webbrowser.open(w["url"]); print(c(DIM, f"  bridge: {w['url']}")); return
    try:
        subprocess.Popen([sys.executable, str(HERE / "iolin.py"), "board", "--bg"], cwd=str(HERE), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError: p = report(fetch=True); webbrowser.open(p.as_uri()); print(c(DIM, f"  bridge: {p}")); return
    for _ in range(30):
        time.sleep(.1); w = board_window()
        if w: print(c(DIM, f"  bridge: {w['url']} (one window; later runs update it)")); return
    p = report(fetch=True); webbrowser.open(p.as_uri()); print(c(DIM, f"  bridge: {p}"))


BOARD_PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<script>try{var t=localStorage.getItem('iolin-theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}</script><title>iolin | io threads</title><style>
:root{color-scheme:light dark;--paper:#F6F2EA;--sheet:#FEFEFC;--ink:#141D2D;--muted:#5A6170;--rule:#DED8CE;--dot:#D6CFC3;--ring:#B5502E;--pass:#067132;--fail:#B32322;--abstain:#945A00;--live:#2C5BA8}
@media (prefers-color-scheme:dark){:root:not([data-theme]){color-scheme:dark;--paper:#2A1416;--sheet:#341A1C;--ink:#F4E9E3;--muted:#CDB0A6;--rule:#4C2C2D;--dot:#4A2B2C;--ring:#E07A52;--pass:#7BD88F;--fail:#F08A7E;--abstain:#E6B95C;--live:#9DBBFF}}
:root[data-theme="light"]{color-scheme:light;--paper:#F6F5F2;--sheet:#FFFFFF;--ink:#17181C;--muted:#5B606B;--rule:#D8DAE0;--dot:#D3D5DB;--ring:#B5502E;--pass:#067132;--fail:#B32322;--abstain:#945A00;--live:#2C5BA8}
:root[data-theme="dawn"]{color-scheme:light;--paper:#D9C7A7;--sheet:#E6D8BF;--ink:#2B2118;--muted:#5A4835;--rule:#BFA983;--dot:#C7B28F;--ring:#8A4A26;--pass:#1F5E2E;--fail:#9A2A1E;--abstain:#7A4A00;--live:#2C4F8A}
:root[data-theme="twilight"]{color-scheme:dark;--paper:oklch(17% .014 262);--sheet:oklch(21% .016 262);--ink:oklch(94% .008 85);--muted:oklch(74% .018 262);--rule:oklch(31% .018 262);--dot:oklch(28% .016 262);--ring:#9DBBFF;--pass:#7BD88F;--fail:#F08A7E;--abstain:#E6B95C;--live:#9DBBFF}
:root[data-theme="dusk"]{color-scheme:dark;--paper:#2A1416;--sheet:#341A1C;--ink:#F4E9E3;--muted:#CDB0A6;--rule:#4C2C2D;--dot:#4A2B2C;--ring:#E07A52;--pass:#7BD88F;--fail:#F08A7E;--abstain:#E6B95C;--live:#9DBBFF}
.thm{all:unset;position:fixed;left:16px;bottom:16px;z-index:20;display:flex;align-items:center;gap:8px;cursor:pointer;background:var(--sheet);border:1px solid var(--rule);border-radius:12px;padding:9px 12px;font:600 13px/1 "Helvetica Neue",Arial,sans-serif;color:var(--ink)}
.thm:hover{border-color:var(--ink)}.thm:focus-visible{outline:2px solid var(--ring)}.thm i{width:14px;height:14px;border-radius:50%;background:linear-gradient(135deg,var(--paper) 50%,var(--ring) 50%);box-shadow:0 0 0 1px var(--rule)}
*{box-sizing:border-box}html,body{margin:0;height:100%;overflow:hidden;background:var(--paper);color:var(--ink);font:400 15px/1.5 "Source Serif 4",Georgia,serif}
#view{position:fixed;inset:0;cursor:grab;touch-action:none;background-image:radial-gradient(var(--dot) 1.2px,transparent 1.3px);background-size:24px 24px}
#view.panning{cursor:grabbing}
#surface{position:absolute;left:0;top:0;transform-origin:0 0;will-change:transform}
#surface.snap{transition:transform .55s cubic-bezier(.22,.61,.36,1)}
@media (prefers-reduced-motion:reduce){#surface.snap{transition:none}}
.days{display:flex;gap:4px;overflow-x:auto;min-width:0;flex:0 1 auto;scrollbar-width:none}
.days button{all:unset;cursor:pointer;flex:none;padding:7px 10px;border-radius:9px;font:600 12.5px/1.15 "Helvetica Neue",Arial,sans-serif;color:var(--ink);text-align:center;border:1px solid transparent}
.days button small{display:block;font-weight:400;color:var(--muted);font-size:11px}
.days button:hover{border-color:var(--rule)}.days button[aria-current="true"]{background:var(--ink);color:var(--paper)}.days button[aria-current="true"] small{color:inherit;opacity:.75}
.days button.none{opacity:.45;cursor:default}.days button:focus-visible{outline:2px solid var(--ring)}
.day.cur{color:var(--ring)}
@media (max-width:640px){.hint{display:none}.hud{left:8px;right:8px;top:8px}}
.hud{position:fixed;left:16px;top:16px;z-index:20;display:flex;align-items:center;gap:14px;background:var(--sheet);border:1px solid var(--rule);border-radius:14px;padding:10px 14px;box-shadow:0 10px 30px -18px rgba(0,0,0,.45);max-width:calc(100vw - 32px);flex-wrap:nowrap}
.hud .mk{display:flex;align-items:center;gap:8px;font:800 16px/1 "Helvetica Neue",Arial,sans-serif}.hud svg{width:20px;height:20px}
.hud .mk{flex:none;white-space:nowrap}
.zoom{position:fixed;right:84px;bottom:20px;z-index:20;display:flex;gap:4px;background:var(--sheet);border:1px solid var(--rule);border-radius:12px;padding:4px}
.zoom button{all:unset;cursor:pointer;min-width:34px;height:34px;display:grid;place-items:center;border-radius:8px;font:600 15px/1 "Helvetica Neue",Arial,sans-serif;color:var(--ink)}
.zoom button:hover{background:color-mix(in srgb,var(--ink) 8%,transparent)}.zoom button:focus-visible{outline:2px solid var(--ring)}
.hint{position:fixed;left:16px;bottom:66px;z-index:20;font:400 13px/1.4 "Helvetica Neue",Arial,sans-serif;color:var(--muted);background:color-mix(in srgb,var(--paper) 85%,transparent);padding:6px 10px;border-radius:8px}
.lane{position:absolute;height:2px;background:var(--rule)}
.day{position:absolute;white-space:nowrap;font:700 13px/1 "Helvetica Neue",Arial,sans-serif;letter-spacing:.04em;color:var(--ink)}
.day span{display:block;font-weight:400;color:var(--muted);margin-top:4px;letter-spacing:0}
.day.none{color:var(--muted)}
.dar{all:unset;cursor:pointer;display:inline-grid;place-items:center;width:22px;height:22px;margin:-4px 6px 0 -4px;vertical-align:middle;border-radius:6px;color:var(--ink)}
.dar svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;transform:rotate(-90deg)}
.dar[aria-expanded="true"] svg{transform:none}.dar:hover{background:color-mix(in srgb,var(--ink) 9%,transparent)}.dar:focus-visible{outline:2px solid var(--ring)}
@media (prefers-reduced-motion:no-preference){.dar svg{transition:transform .18s cubic-bezier(.2,0,.2,1)}}
.dcol{all:unset;cursor:pointer;display:inline-block;margin-top:6px;font:500 11px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.dcol:hover{color:var(--ink)}
.dsum{all:unset;--g:var(--pass);position:absolute;width:300px;box-sizing:border-box;cursor:pointer;user-select:none;-webkit-user-select:none;display:grid;gap:6px;padding:14px 16px;border-radius:16px;background:color-mix(in srgb,var(--g) 13%,var(--sheet));border:1px solid color-mix(in srgb,var(--g) 55%,transparent);box-shadow:0 0 0 1px color-mix(in srgb,var(--g) 18%,transparent),0 0 28px -6px color-mix(in srgb,var(--g) 55%,transparent),0 16px 36px -24px rgba(0,0,0,.5)}
.dsum.bad{--g:var(--fail)}.dsum.agonly{--g:var(--ring)}.dsum:hover{box-shadow:0 0 0 1px color-mix(in srgb,var(--g) 30%,transparent),0 0 40px -4px color-mix(in srgb,var(--g) 70%,transparent),0 16px 36px -24px rgba(0,0,0,.5)}
@media (prefers-reduced-motion:no-preference){.dsum{transition:box-shadow .2s ease}}.dsum:focus-visible{outline:2px solid var(--ring)}
.dsum b{font:500 17px/1.2 "Hanken Grotesk","Helvetica Neue",Arial,sans-serif}.dsum>span{font-size:13px;color:var(--muted)}
.dsum ul{list-style:none;margin:4px 0 0;padding:0;display:grid;gap:4px;font:400 12px/1.35 "IBM Plex Mono",ui-monospace,monospace;color:var(--muted)}
.dsum li{display:flex;gap:7px;align-items:center}.dsum li i{flex:none;width:7px;height:7px;border-radius:50%;background:var(--pass)}.dsum li.f i{background:var(--fail)}.dsum li.more{padding-left:14px}
.agc{all:unset;position:absolute;width:290px;box-sizing:border-box;cursor:pointer;display:grid;gap:6px;padding:14px 16px;background:color-mix(in srgb,var(--live) 7%,var(--sheet));border:1px solid color-mix(in srgb,var(--live) 35%,var(--rule));border-radius:12px}
.agc:hover{border-color:var(--live)}.agc:focus-visible{outline:2px solid var(--ring)}
.agc .agk{margin:0;display:flex;align-items:center;gap:7px;font:500 11px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--live)}.agc .agk .dotm{background:var(--live)}
.agc b{font:500 17px/1.2 "Hanken Grotesk","Helvetica Neue",Arial,sans-serif}.agc .ags{font-size:13px;color:var(--muted)}
.agc ul{list-style:none;margin:2px 0 0;padding:0;display:grid;gap:3px;font:400 12px/1.35 "IBM Plex Mono",ui-monospace,monospace;color:var(--muted)}.agc li{display:flex;justify-content:space-between;gap:8px}.agc li span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.agc li i{font-style:normal;color:var(--ink)}
.agc .agm{display:flex;flex-wrap:wrap;gap:4px}.agc .agm span{font:500 10.5px/1.2 "IBM Plex Mono",ui-monospace,monospace;padding:3px 6px;border-radius:5px;border:1px solid var(--rule);color:var(--muted)}.agc .agm .hot{color:var(--fail);border-color:color-mix(in srgb,var(--fail) 45%,var(--rule))}
.hrs{display:grid;grid-template-columns:repeat(24,1fr);gap:2px;align-items:end;height:34px;margin:2px 0 3px}.hrs i{display:block;border-radius:2px 2px 0 0;background:var(--live);opacity:.85;min-height:0}
.hrl{display:grid;grid-template-columns:repeat(4,1fr) 0;font:400 10px/1 ui-monospace,Menlo,monospace;color:var(--muted);margin-bottom:10px}
.agkv{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;margin:0 0 10px;font:400 12.5px/1.35 ui-monospace,Menlo,monospace}.agkv dt{color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.agkv dd{margin:0;text-align:right;color:var(--ink);font-variant-numeric:tabular-nums}
.agused{display:flex;align-items:baseline;gap:8px;margin:2px 0 4px;padding-top:8px;border-top:1px solid var(--rule)}.agused .agk2{font:500 10.5px/1 ui-monospace,Menlo,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}.agused b{font:600 14px/1.2 "Helvetica Neue",Arial,sans-serif}
.agwarn{margin:8px 0 0!important;font-size:12.5px!important;color:var(--muted)}.agnote{margin:8px 0 0!important;font-size:12px!important}
.card.agcard{transition:opacity .25s ease}
.agx{position:absolute;width:300px;display:grid;gap:8px;pointer-events:auto}
.agx>div{box-sizing:border-box;background:var(--sheet);border:1px solid var(--rule);border-radius:16px;box-shadow:0 16px 36px -24px rgba(0,0,0,.5);padding:12px 14px;opacity:0;transform:translate(-10px,-8px)}
.agx.in>div{opacity:1;transform:none}
@media (prefers-reduced-motion:no-preference){.agx>div{transition:opacity .22s ease,transform .28s cubic-bezier(.2,.7,.2,1);transition-delay:calc(var(--i,0)*35ms)}}
.agx .agp{}.agx .agk{margin:0 0 4px;font:500 10.5px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.12em;text-transform:uppercase;color:var(--live)}
.agx .agp>b{display:block;font:600 15px/1.3 "Helvetica Neue",Arial,sans-serif;margin-bottom:6px}
.agbar{display:grid;grid-template-columns:96px 1fr 44px;gap:8px;align-items:center;font:400 11.5px/1.3 "IBM Plex Mono",ui-monospace,monospace;color:var(--muted);margin-top:3px}
.agbar span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.agbar em{display:block;height:6px;border-radius:9px;background:color-mix(in srgb,var(--ink) 8%,transparent);overflow:hidden}.agbar em i{display:block;height:100%;background:var(--live)}.agbar small{text-align:right;color:var(--ink)}
.agx .agt{display:block;margin-top:6px;font:400 11.5px/1.35 "IBM Plex Mono",ui-monospace,monospace;color:var(--muted)}
.agi p{margin:0 0 5px;font-size:13px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.agi p b{color:var(--ink);font-weight:600}
.agi .agm{display:flex;flex-wrap:wrap;gap:4px}.agi .agm span{font:500 10.5px/1.2 "IBM Plex Mono",ui-monospace,monospace;padding:3px 6px;border-radius:5px;border:1px solid var(--rule);color:var(--muted)}.agi .agm .hot{color:var(--fail);border-color:color-mix(in srgb,var(--fail) 45%,var(--rule))}
.agx .agfull{background:none;border:0;box-shadow:none;padding:0}
.agh{padding:2px 2px 8px;font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}.agh .agtm{display:block;font-size:12px}
.agh b{display:block;margin-top:2px;font:300 20px/1.15 "Hanken Grotesk","Helvetica Neue",Arial,sans-serif;letter-spacing:-.01em;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.agh code{display:block;margin-top:4px;font:400 12px/1.4 ui-monospace,Menlo,monospace;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card.agmini{position:relative;width:auto;transform:none}
.agf{display:flex;flex-direction:column;gap:6px;font-size:12.5px;color:var(--muted)}.agf button{all:unset;cursor:pointer;font:500 11px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--live)}.agf button:hover{text-decoration:underline}
.agc[aria-expanded="true"]{border-color:var(--live)}
.agc em{font:500 11px/1 "IBM Plex Mono",ui-monospace,monospace;font-style:normal;letter-spacing:.06em;text-transform:uppercase;color:var(--live);margin-top:2px}
.dsum em{font:500 11px/1 "IBM Plex Mono",ui-monospace,monospace;font-style:normal;letter-spacing:.06em;text-transform:uppercase;color:var(--ring);margin-top:4px}
.tickm{position:absolute;width:2px;height:12px;background:var(--rule)}
.sess{position:absolute;width:300px;font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}
.sess b{display:block;font:300 22px/1.15 "Hanken Grotesk","Helvetica Neue",Arial,sans-serif;letter-spacing:-.02em;color:var(--ink);margin-top:4px}
.sess .dotm{position:absolute;left:-7px;top:-30px;width:14px;height:14px;border-radius:50%;background:var(--pass);border:3px solid var(--paper)}
.sess.bad .dotm{background:var(--fail)}.sess.live .dotm{background:var(--live)}
.card{position:absolute;left:0;top:0;width:300px;will-change:transform;background:var(--sheet);border:1px solid var(--rule);border-radius:16px;box-shadow:0 16px 36px -24px rgba(0,0,0,.5);overflow:hidden}
.card.flow{transition:transform .22s cubic-bezier(.2,0,.2,1)}
@media (prefers-reduced-motion:reduce){.card.flow{transition:none}}
.card.moving{z-index:9;box-shadow:0 28px 56px -20px rgba(0,0,0,.6)}
.bar{height:34px;touch-action:none;cursor:grab;user-select:none;display:flex;align-items:center;gap:10px;padding:0 12px;border-bottom:1px solid color-mix(in srgb,currentColor 25%,transparent);font:700 11px/1 ui-monospace,Menlo,monospace;letter-spacing:.06em;background:color-mix(in srgb,var(--pass) 16%,transparent);color:var(--pass)}
.card.bad .bar{background:color-mix(in srgb,var(--fail) 16%,transparent);color:var(--fail)}
.card.tamper .bar{background:color-mix(in srgb,var(--ring) 18%,transparent);color:var(--ring)}
.ib{all:unset;cursor:pointer;width:26px;height:26px;display:grid;place-items:center;border-radius:7px;color:inherit;flex:none}
.ib:hover{background:color-mix(in srgb,currentColor 16%,transparent)}.ib:focus-visible{outline:2px solid var(--ring)}
.ib svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.ib.mv{cursor:grab}.card.moving .ib.mv{cursor:grabbing}
.bar .st{flex:1}.bar .tag{opacity:.85;margin-right:2px}
.livecol{position:absolute;width:620px}
.lgrid{display:grid;grid-template-columns:300px 300px;gap:20px;align-items:start}.lgrid.haskg{grid-template-columns:300px 300px 300px}.kcol[hidden]{display:none}
.kgg{position:relative;width:100%;aspect-ratio:300/250;border-radius:16px;overflow:hidden;cursor:grab;touch-action:pan-y;-webkit-user-select:none;user-select:none;margin:0 0 8px;
  background:radial-gradient(120% 90% at 50% 0%,rgba(224,122,82,.16),transparent 60%),linear-gradient(180deg,rgba(255,255,255,.03),rgba(0,0,0,.28)),var(--sheet);border:1px solid var(--rule);box-shadow:0 16px 36px -24px rgba(0,0,0,.5)}
.kgg.drag{cursor:grabbing}.kgg>svg{position:absolute;inset:0;width:100%;height:100%;display:block;overflow:visible;pointer-events:none}
.kgg-e{stroke:#E07A52;stroke-width:1;vector-effect:non-scaling-stroke}.kgg-e.x{stroke:rgba(232,238,248,.6);stroke-dasharray:2 3}
.kgg-dot{stroke:rgba(10,14,24,.6);stroke-width:1;filter:drop-shadow(0 0 4px var(--c))}.kgg-ring{fill:none;stroke-width:1.6;filter:drop-shadow(0 0 5px var(--c))}.kgg-bub{fill:none;stroke:rgba(232,238,248,.4);stroke-width:.8}
.kgg-b{all:unset;position:absolute;box-sizing:border-box;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;cursor:pointer;-webkit-tap-highlight-color:transparent}
.kgg-b:focus-visible{outline:2px solid #E07A52;outline-offset:-3px}
.kgg-tip{position:absolute;z-index:6;box-sizing:border-box;width:max-content;max-width:calc(100% - 16px);padding:6px 9px;border-radius:8px;color:#F4EFE6;border:1px solid transparent;background:linear-gradient(rgba(14,16,24,.93),rgba(14,16,24,.93)) padding-box,linear-gradient(140deg,color-mix(in srgb,var(--c,#E07A52) 60%,transparent),rgba(255,255,255,.12) 42%,rgba(255,255,255,.05)) border-box;-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);box-shadow:0 6px 18px rgba(0,0,0,.35);font:500 12px/1.35 "IBM Plex Mono",ui-monospace,Menlo,monospace;overflow-wrap:anywhere;pointer-events:none}
.kgg-tip[hidden]{display:none}.kgg-tip i{display:block;font:400 12px/1.35 "Helvetica Neue",Arial,sans-serif;font-style:normal;color:rgba(232,238,248,.75)}
.kgg-cap{position:absolute;left:12px;top:10px;right:12px;margin:0;display:flex;justify-content:space-between;gap:8px;font:500 11.5px/1.3 "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--muted);pointer-events:none}
.kgg-cap b{color:var(--ink,inherit);font:600 15px/1.1 "Helvetica Neue",Arial,sans-serif;font-variant-numeric:tabular-nums}
.kgg-key{display:flex;flex-wrap:wrap;gap:4px 12px;margin:0 2px 10px;font:500 11.5px/1.3 "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--muted)}
.kgg-key span::before{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px;background:var(--c)}
.lgrid .gcol>h4{margin:0 0 10px;font:600 11px/1.2 ui-monospace,Menlo,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.card.glive{position:relative;transform:none!important;width:100%}
.ryw{margin:8px 0 4px;padding:8px 10px;border:1px solid var(--rule);border-radius:10px}.rywh{display:flex;justify-content:space-between;font:600 11.5px/1.2 "Helvetica Neue",Arial,sans-serif;color:var(--muted);margin-bottom:6px}.rywh b{color:var(--ink)}.rywr{display:grid;grid-template-columns:minmax(0,1fr) repeat(7,16px);gap:3px;align-items:center;margin-top:3px}.rywl{font:500 11px/1.2 "Helvetica Neue",Arial,sans-serif;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.rywr i{display:block;height:12px;border-radius:3px;background:color-mix(in srgb,var(--muted) 14%,transparent)}.rywr i.p{background:var(--pass)}.rywr i.f{background:var(--ring,#e5674f)}.rywr i.td{outline:1.5px solid color-mix(in srgb,var(--ink) 45%,transparent);outline-offset:1px}.rywd span{font:500 9.5px/1 "Helvetica Neue",Arial,sans-serif;color:var(--muted);text-align:center}.ryb:hover{border-color:var(--ink);background:color-mix(in srgb,var(--ink) 8%,transparent)}.ryb:active{transform:scale(.96)}.ryb:focus-visible{outline:2px solid var(--ring);outline-offset:2px}.ryb{transition:background-color .15s,border-color .15s,transform .08s}.ryb.sending{border-color:color-mix(in srgb,var(--pass) 60%,var(--rule));color:var(--pass)}.ryb[disabled]{opacity:.8;cursor:default}
.why{margin-top:8px;padding:7px 9px;border-radius:8px;border:1px solid var(--rule);font:400 12px/1.45 "Helvetica Neue",Arial,sans-serif}.why h5{margin:0 0 4px;font:600 11px/1.2 "Helvetica Neue",Arial,sans-serif;letter-spacing:.02em;color:var(--muted)}.why ul,.why ol{margin:0;padding-left:16px}.why ul{list-style:none;padding-left:0}.why ul li{display:flex;gap:6px}.why.cul{border-color:color-mix(in srgb,var(--ring,#e5674f) 55%,var(--rule));background:color-mix(in srgb,var(--ring,#e5674f) 7%,transparent)}.why.nxt ol li{margin:2px 0}.why dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:2px 8px;margin:0}.why dt{color:var(--muted)}.why dd{margin:0;font:400 11.5px/1.4 ui-monospace,Menlo,monospace;overflow-wrap:anywhere;cursor:copy}
.rcul{display:grid;grid-template-columns:auto minmax(0,1fr);gap:3px 8px;margin:8px 0 2px;padding:7px 9px;border-radius:8px;border:1px solid color-mix(in srgb,var(--ring,#e5674f) 34%,transparent);box-shadow:inset 0 1px 0 rgba(255,255,255,.04);background:color-mix(in srgb,var(--ring,#e5674f) 8%,transparent);font:400 12px/1.4 "Helvetica Neue",Arial,sans-serif}.rcul b{font-weight:600;color:var(--ink)}
.ryc{margin:0 0 18px}.ryc .eh{display:flex;justify-content:space-between;align-items:baseline;font:600 12.5px/1.2 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}.ryc .eh b{color:var(--ink);font-size:12.5px}
.ryr{display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-rows:auto auto;align-items:center;column-gap:10px;row-gap:3px;margin-top:6px;padding:8px 10px;border:1px solid var(--rule);border-radius:10px;transition:border-color .3s,background-color .3s,box-shadow .3s}.ryr.ran{border-color:color-mix(in srgb,var(--pass) 60%,var(--rule));background:color-mix(in srgb,var(--pass) 9%,transparent)}.ryr.flash{box-shadow:0 0 0 3px color-mix(in srgb,var(--pass) 35%,transparent);animation:ryf 1.2s ease-out 3}@keyframes ryf{50%{box-shadow:0 0 0 7px color-mix(in srgb,var(--pass) 18%,transparent)}}
.ryr{padding-top:0!important;overflow:hidden}.ryh{grid-column:1/-1;grid-row:1;display:flex;align-items:center;gap:10px;height:34px;margin:0 -10px 6px;padding:0 12px;border-bottom:1px solid color-mix(in srgb,currentColor 25%,transparent);font:700 11px/1 ui-monospace,Menlo,monospace;letter-spacing:.06em;background:color-mix(in srgb,var(--muted) 12%,transparent);color:var(--muted)}
.ryh .st{flex:1}.ryh .tm{font-weight:500;letter-spacing:.02em;opacity:.85}
.ryr.v-pass .ryh{background:color-mix(in srgb,var(--pass) 16%,transparent);color:var(--pass)}.ryr.v-fail .ryh{background:color-mix(in srgb,var(--fail) 16%,transparent);color:var(--fail)}.ryr.v-abst .ryh{background:color-mix(in srgb,var(--abstain) 16%,transparent);color:var(--abstain)}
.ryr.v-fail.ran{border-color:color-mix(in srgb,var(--fail) 55%,var(--rule))!important}.ryr.v-abst.ran{border-color:color-mix(in srgb,var(--abstain) 55%,var(--rule))!important}
.ryr.ran.v-fail .rys{color:var(--fail)!important}.ryr.ran.v-abst .rys{color:var(--abstain)!important}
.ryt{grid-row:2!important}.rys{grid-row:3!important}.ryb{grid-row:2/4!important}
.kgh{display:flex;justify-content:space-between;align-items:baseline;margin:4px 0 2px;font:600 11px/1.2 "Helvetica Neue",Arial,sans-serif;letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.kgh+.kgh{margin-top:10px}
.kgn{font:600 11px/1.2 "Helvetica Neue",Arial,sans-serif;letter-spacing:0;text-transform:none;color:var(--pass)}.kgn.bad{color:var(--abstain)}
.kgr,.kgp{display:grid;align-items:center;gap:9px;padding:7px 8px;margin:0 -8px;border-radius:10px;transition:background-color .2s,box-shadow .2s;animation:kgIn .4s cubic-bezier(.2,.8,.2,1) both;animation-delay:var(--d,0ms)}
.kgr{grid-template-columns:8px minmax(0,1fr) auto}.kgp{grid-template-columns:auto minmax(0,1fr) auto;border-top:0!important;text-decoration:none!important;color:inherit;padding-top:7px!important;margin-top:0!important}
.kgr:hover,.kgp:hover{background:color-mix(in srgb,var(--ink) 6%,transparent);box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--ink) 14%,transparent),0 0 18px -6px color-mix(in srgb,#E07A52 60%,transparent)}   /* edge glow */
.kgd{width:8px;height:8px;border-radius:50%;background:var(--abstain);box-shadow:0 0 8px var(--abstain)}.kgr.s-broken .kgd{background:var(--fail);box-shadow:0 0 8px var(--fail)}.kgr.s-skip .kgd{background:var(--muted);box-shadow:none}
.kgrt{font:500 13.5px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.kgpill{font:600 11px/1 "IBM Plex Mono",ui-monospace,Menlo,monospace;padding:4px 7px;border-radius:999px;background:color-mix(in srgb,var(--abstain) 16%,transparent);color:var(--abstain);white-space:nowrap}.kgr.s-broken .kgpill{background:color-mix(in srgb,var(--fail) 16%,transparent);color:var(--fail)}.kgr.s-skip .kgpill{background:color-mix(in srgb,var(--muted) 14%,transparent);color:var(--muted)}
.kgc{font:600 10.5px/1 "Helvetica Neue",Arial,sans-serif;letter-spacing:.04em;text-transform:uppercase;padding:4px 7px;border-radius:6px;color:var(--c);background:color-mix(in srgb,var(--c) 15%,transparent);border:1px solid color-mix(in srgb,var(--c) 35%,transparent)}
.kgpt{font:500 13px/1.35 "Helvetica Neue",Arial,sans-serif;color:var(--ink);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;overflow-wrap:anywhere}
.kga{font:500 12px/1 "Helvetica Neue",Arial,sans-serif;color:var(--muted);transition:transform .2s,color .2s}.kgp:hover .kga{color:var(--ink);transform:translate(2px,-2px)}
.kgi{margin:0;font:400 12px/1.45 "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--muted);overflow-wrap:anywhere}
@keyframes kgIn{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.ryw{padding:12px 12px 10px!important;border-radius:14px!important;background:linear-gradient(180deg,color-mix(in srgb,var(--ink) 4%,transparent),transparent)}
.rywh{font-size:12.5px!important;margin-bottom:8px!important}.rywh b{font-variant-numeric:tabular-nums}.rywf{color:var(--fail)}
.rywr{grid-template-columns:minmax(0,1fr) repeat(7,18px)!important;gap:4px!important;margin-top:4px!important;border-radius:6px;transition:background-color .2s}.rywr:not(.rywd):hover{background:color-mix(in srgb,var(--ink) 5%,transparent)}.rywr:not(.rywd):hover .rywl{color:var(--ink)}
.rywl{font-size:12px!important;padding-left:2px}
.rywr i{height:16px!important;border-radius:5px!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.08);transition:transform .15s;animation:kgIn .35s ease both;animation-delay:var(--d,0ms)}.rywr i:hover{transform:scale(1.18)}
.rywr i.p{background:color-mix(in srgb,var(--pass) var(--a,100%),transparent)!important}
.rywr i.f{background:color-mix(in srgb,var(--fail) var(--a,100%),transparent)!important}
.rywr i.m{background:linear-gradient(135deg,var(--fail) 0 var(--fr,50%),var(--pass) var(--fr,50%) 100%)!important;opacity:.9}
.rywr i.td{outline:0!important;box-shadow:0 0 0 1.5px color-mix(in srgb,var(--ink) 55%,transparent),0 0 10px -2px color-mix(in srgb,var(--ink) 40%,transparent)}
.rywd span{font-size:10px!important}.rywd span:last-child{color:var(--ink);font-weight:600}
@media (prefers-reduced-motion:reduce){.kgr,.kgp,.rywr i{animation:none}}
.ehrs{height:76px!important;gap:2px!important;margin-top:12px!important}.ehrs i{gap:1px;border-radius:4px;background:color-mix(in srgb,var(--ink) 4%,transparent)}.ehrs i.now{background:color-mix(in srgb,var(--ink) 10%,transparent);box-shadow:0 0 0 1px color-mix(in srgb,var(--ink) 22%,transparent)}
.ehrs i s{border-radius:1.5px!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.12);animation:edUp .5s cubic-bezier(.2,.8,.2,1) both;transform-origin:bottom}.ehrs i s.top{border-radius:4px 4px 1.5px 1.5px!important}
@keyframes edUp{from{transform:scaleY(.2);opacity:0}to{transform:none;opacity:1}}
.edc .hrl{display:grid!important;grid-template-columns:repeat(24,1fr);gap:2px;font:500 10.5px/1 "Helvetica Neue",Arial,sans-serif!important}.edc .hrl span{white-space:nowrap;overflow:visible}.edc .hrl span.now{color:var(--ink);font-weight:600}
.elg2{display:grid!important;grid-template-columns:1fr 1fr;gap:6px 16px!important;margin-top:12px!important}
.elg2 span{display:grid!important;grid-template-columns:8px minmax(0,1fr) auto;grid-template-rows:auto 3px;column-gap:7px;row-gap:3px;align-items:center;padding:0!important;border:0!important;border-radius:0!important;font:500 12px/1.2 "Helvetica Neue",Arial,sans-serif!important}
.elg2 span i{grid-row:1}.elg2 em{font-style:normal;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.elg2 b{font:600 11px/1 "IBM Plex Mono",ui-monospace,Menlo,monospace;color:var(--muted)}
.elg2 u{grid-column:2/4;grid-row:2;display:block;height:3px;border-radius:2px;background:color-mix(in srgb,var(--ink) 7%,transparent);position:relative;overflow:hidden;text-decoration:none}.elg2 u::after{content:"";position:absolute;inset:0 auto 0 0;width:var(--w);background:var(--c);border-radius:2px;opacity:.85}
@media (prefers-reduced-motion:reduce){.ehrs i s{animation:none}}
.kgact{display:flex;align-items:center;gap:6px}.kgbtn{all:unset;cursor:pointer;font:600 11.5px/1 "Helvetica Neue",Arial,sans-serif;padding:6px 10px;border-radius:999px;border:1px solid color-mix(in srgb,#E07A52 60%,var(--rule));color:var(--ink);background:color-mix(in srgb,#E07A52 14%,transparent);transition:background-color .2s,transform .1s}
.kgbtn:hover{background:color-mix(in srgb,#E07A52 26%,transparent)}.kgbtn:active{transform:scale(.96)}.kgbtn:disabled{opacity:.7;cursor:default}.kgbtn:focus-visible{outline:2px solid var(--ring);outline-offset:2px}
.kgdesk{font:500 11.5px/1 "Helvetica Neue",Arial,sans-serif;color:var(--muted);text-decoration:none;padding:6px 4px}.kgdesk:hover{color:var(--ink);text-decoration:underline}
.btip{position:fixed;z-index:9999;max-width:300px;padding:8px 11px;border-radius:10px;color:#F4EFE6;border:1px solid transparent;background:linear-gradient(rgba(22,16,18,.94),rgba(22,16,18,.94)) padding-box,linear-gradient(140deg,color-mix(in srgb,#E07A52 60%,transparent),rgba(255,255,255,.12) 42%,rgba(255,255,255,.05)) border-box;-webkit-backdrop-filter:blur(10px);backdrop-filter:blur(10px);font-weight:500;letter-spacing:.005em;box-shadow:0 10px 28px rgba(0,0,0,.45);pointer-events:none;animation:kgIn .15s ease both}
.btip[hidden]{display:none}.btip b{display:block;font:600 12.5px/1.35 "Helvetica Neue",Arial,sans-serif}.btip i{display:block;font:400 12px/1.4 "Helvetica Neue",Arial,sans-serif;font-style:normal;color:rgba(244,239,230,.78);margin-top:2px;overflow-wrap:anywhere}
.ryt{min-width:0}.ryt b{display:block;font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--ink)}.ryt code{display:block;font:400 11.5px/1.3 ui-monospace,Menlo,monospace;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rys{grid-column:1;grid-row:2;font:500 11.5px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--muted);text-align:left}.ryt{grid-column:1;grid-row:1}.ryb{grid-column:2;grid-row:1/3;align-self:center}.ryr.ran .rys{color:var(--pass)}.ryb{all:unset;cursor:pointer;font:600 11.5px/1 "Helvetica Neue",Arial,sans-serif;padding:6px 9px;border-radius:999px;border:1px solid var(--rule);color:var(--ink)}.ryn{margin-top:6px;font:400 11.5px/1.4 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}
.hsv{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:5px}.hsv li{display:grid;grid-template-columns:10px auto 1fr;align-items:baseline;gap:7px;font:400 12.5px/1.35 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}.hsv li b{color:var(--ink);font-weight:600}.hsv li span{min-width:0;overflow-wrap:anywhere}
.hd{width:8px;height:8px;border-radius:50%;background:var(--abstain)}.hd.ok{background:var(--pass)}.hd.bad{background:var(--fail)}
.hpv{display:flex;align-items:center;gap:8px;margin-top:8px;font:400 12.5px/1.35 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}.hpill{font:650 11px/1 "Helvetica Neue",Arial,sans-serif;letter-spacing:.04em;padding:5px 8px;border-radius:5px;background:color-mix(in srgb,var(--abstain) 18%,transparent);color:var(--abstain)}.hpill.ok{background:color-mix(in srgb,var(--pass) 18%,transparent);color:var(--pass)}.hpill.bad{background:color-mix(in srgb,var(--fail) 18%,transparent);color:var(--fail)}
.hact{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:10px}.hbtn{all:unset;cursor:pointer;font:600 12px/1 "Helvetica Neue",Arial,sans-serif;padding:7px 10px;border-radius:999px;border:1px solid var(--rule);color:var(--ink)}.hbtn:hover{border-color:var(--live)}.hbtn:disabled{opacity:.5;cursor:default}.hsel{font:400 12.5px/1 "Helvetica Neue",Arial,sans-serif;padding:6px 8px;border-radius:8px;border:1px solid var(--rule);background:var(--sheet);color:var(--ink)}.hsay{font:400 12px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}
.edc{margin:0 0 18px}.edc .eh{display:flex;justify-content:space-between;align-items:baseline;font:600 11px/1.2 ui-monospace,Menlo,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}.edc .eh b{color:var(--ink);letter-spacing:0;font-size:12px}
.ehrs{display:flex;align-items:flex-end;gap:3px;height:64px;margin-top:10px}.ehrs i{flex:1;display:flex;flex-direction:column-reverse;height:100%;min-width:0}.ehrs i s{display:block;text-decoration:none;border-radius:2px 2px 0 0}.ehrs i s+s{border-radius:0}
.edc .hrl{display:flex;justify-content:space-between;font:400 11px/1 ui-monospace,Menlo,monospace;color:var(--muted);margin-top:6px}
.elg{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.elg span{display:inline-flex;align-items:center;gap:6px;font:400 11px/1.3 ui-monospace,Menlo,monospace;color:var(--ink);padding:3px 8px;border:1px solid var(--rule);border-radius:999px}.elg span i{width:8px;height:8px;border-radius:50%}
.agtr{display:flex;align-items:center;gap:10px;padding:6px 2px;border-top:1px solid color-mix(in srgb,var(--rule) 60%,transparent)}.agtr:first-child{border-top:0}.agpt{flex:none;display:flex;gap:4px}.agpt a{font:500 11px/1 "Helvetica Neue",Arial,sans-serif;color:var(--muted);text-decoration:none;border:1px solid var(--rule);border-radius:999px;padding:3px 7px}.agpt a:hover{color:var(--ink);border-color:var(--ink)}
.kgb{display:grid;gap:6px;margin:0 0 12px;padding:14px 16px;background:var(--sheet);border:1px solid var(--rule);border-radius:16px;box-shadow:0 16px 36px -24px rgba(0,0,0,.5)}.kgb[hidden]{display:none}.kgb p{margin:0}
.agl{list-style:none;margin:8px 0 0;padding:0}.agl li{display:block;padding:0;border-top:1px solid var(--rule)}.agl li:first-child{border-top:0}.agr{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:8px;width:100%;padding:7px 2px;cursor:pointer;border-radius:8px}.agr:hover{background:color-mix(in srgb,var(--ink) 6%,transparent)}.agr:focus-visible{outline:2px solid var(--ring)}.agr .wsdot{flex:none;width:8px;height:8px;border-radius:50%}.agrow-t{flex:1 1 auto;width:0;display:flex;flex-direction:column;min-width:0;text-align:left}.agrow-t b{font:600 12.5px/1.3 "Helvetica Neue",Arial,sans-serif;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.agrow-t span{font:400 12px/1.35 "Helvetica Neue",Arial,sans-serif;color:var(--muted);overflow-wrap:anywhere}.agd{padding:0 2px 8px 18px;font:400 12px/1.4 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}.agterm{font:600 11.5px/1.2 "Helvetica Neue",Arial,sans-serif;color:var(--muted);margin-top:4px;border-top:1px solid var(--rule);border-radius:0;padding-top:8px}
.lv.ag .wsdot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:8px;vertical-align:1px}
.livecol h3{margin:0;font:700 13px/1 "Helvetica Neue",Arial,sans-serif;color:var(--live);display:flex;align-items:center;gap:8px}
.pulse{width:9px;height:9px;border-radius:50%;background:var(--live)}
@media (prefers-reduced-motion:no-preference){.pulse{animation:pl 1.6s ease-in-out infinite}@keyframes pl{50%{opacity:.35}}}
.lv{margin-top:12px;background:var(--sheet);border:1px solid color-mix(in srgb,var(--live) 45%,var(--rule));border-radius:14px;padding:12px 14px}
.lv b{display:block;font:600 14px/1.3 "Helvetica Neue",Arial,sans-serif}.lv code{display:block;font:400 12px/1.4 ui-monospace,Menlo,monospace;color:var(--muted);margin-top:4px;overflow-wrap:anywhere}
.lv.recent{border-color:var(--rule);cursor:pointer}.lv.none{color:var(--muted);font-size:13.5px;border-style:dashed}
.lv .meta,.lv b,.sess,.sess b,.body,.body h2,.body p,.body li,.agh,.agkv dt,.dsum,.dsum li,.agc li{min-width:0;overflow-wrap:anywhere}
.lv .meta{font:400 12.5px/1.4 "Helvetica Neue",Arial,sans-serif;color:var(--muted);margin-top:3px}
.lv .pl{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.lv .pl a{font:600 11.5px/1 ui-monospace,Menlo,monospace;padding:5px 7px;border-radius:6px;border:1px solid var(--rule);color:var(--ink);text-decoration:none}
.lv .pl a:hover{border-color:var(--live)}
.lv.ag{border-color:color-mix(in srgb,var(--live) 55%,var(--rule))}
.lv.app{border-color:color-mix(in srgb,var(--ring) 45%,var(--rule))}
.lv .md{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}.lv .md span{font:500 11.5px/1 ui-monospace,Menlo,monospace;padding:5px 7px;border-radius:6px;background:color-mix(in srgb,var(--ring) 14%,transparent)}
.lv.new{animation:none}@media (prefers-reduced-motion:no-preference){.lv.new{animation:flash 1.6s ease-out}@keyframes flash{0%{box-shadow:0 0 0 3px var(--live)}100%{box-shadow:0 0 0 0 transparent}}}
.lv .tg{font:700 10.5px/1 "Helvetica Neue",Arial,sans-serif;letter-spacing:.04em;color:var(--live);margin-left:6px}
.lv.gone{opacity:.55;border-style:dashed}
.snapb{margin-top:10px;font:500 12.5px/1.4 "Helvetica Neue",Arial,sans-serif;padding:8px 10px;border-radius:9px;background:color-mix(in srgb,var(--ink) 6%,transparent);color:var(--muted)}
.snapb.old{background:color-mix(in srgb,var(--abstain) 18%,transparent);color:var(--ink)}.snapb code{font:500 11.5px/1.4 ui-monospace,Menlo,monospace}
.tick{display:inline-flex;align-items:center;gap:6px}.tick.stale{color:var(--abstain)}
.legend{margin-top:8px;font:400 11.5px/1.4 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}
.lvh{margin-top:18px;font:600 12px/1 "Helvetica Neue",Arial,sans-serif;color:var(--muted)}
.card:hover .bar{filter:saturate(1.3)}
.card.live .bar,.card.agcard .bar{background:color-mix(in srgb,var(--live) 16%,transparent);color:var(--live)}
.ags-h .dotm{background:var(--live)}
.body{padding:12px 14px 14px}
.body h2{font:600 15px/1.3 "Helvetica Neue",Arial,sans-serif;margin:0}
.body p{margin:2px 0 8px;color:var(--muted);font-size:13.5px}
ul{list-style:none;margin:0;padding:0;font:400 12px/1.5 "IBM Plex Mono",ui-monospace,Menlo,monospace}
li{display:grid;grid-template-columns:1.3em minmax(0,1fr);padding:2px 0;overflow-wrap:anywhere}li[hidden]{display:none}li.n{color:var(--muted)}
.more{all:unset;cursor:pointer;font:600 12px/1 "Helvetica Neue",Arial,sans-serif;color:var(--muted);margin-top:6px;display:inline-block}
.p{color:var(--pass)}.f{color:var(--fail)}.a{color:var(--abstain)}
.acct-b{all:unset;flex:none;white-space:nowrap;cursor:pointer;font:600 13px/1 "Helvetica Neue",Arial,sans-serif;padding:9px 12px;border-radius:9px;border:1px solid var(--rule);display:flex;align-items:center;gap:7px}
.acct-b:hover{border-color:var(--ink)}.acct-b i{width:8px;height:8px;border-radius:50%;background:var(--muted)}.acct-b.on i{background:var(--pass)}
.drawer{position:fixed;top:0;right:0;bottom:0;width:min(400px,100vw);z-index:30;background:var(--sheet);border-left:1px solid var(--rule);box-shadow:-24px 0 48px -32px rgba(0,0,0,.5);overflow:auto;padding:20px 20px 32px;transform:translateX(105%);visibility:hidden}
.drawer.open{transform:none;visibility:visible}
@media (prefers-reduced-motion:no-preference){.drawer{transition:transform .26s cubic-bezier(.2,0,.2,1),visibility 0s linear .26s}.drawer.open{transition:transform .26s cubic-bezier(.2,0,.2,1)}}
.drawer h2{margin:0;font:300 26px/1.1 "Hanken Grotesk","Helvetica Neue",Arial,sans-serif;letter-spacing:-.02em}
.drawer .x{all:unset;cursor:pointer;position:absolute;top:16px;right:16px;width:32px;height:32px;display:grid;place-items:center;border-radius:8px;font-size:18px}.drawer .x:hover{background:color-mix(in srgb,var(--ink) 8%,transparent)}
.kv{display:grid;grid-template-columns:auto 1fr;gap:6px 14px;font-size:14px}.kv dt{color:var(--muted)}.kv dd{margin:0;font-weight:600}
.meter{height:8px;border-radius:99px;background:color-mix(in srgb,var(--ink) 10%,transparent);overflow:hidden;margin-top:6px}.meter b{display:block;height:100%;background:var(--ring)}
.cov{display:grid;gap:8px}
.trend{display:grid;gap:10px}.tr{display:grid;grid-template-columns:120px 1fr;gap:10px;align-items:center;font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif}
.tr .dots{display:flex;flex-wrap:wrap;gap:4px}.tr .dots button{all:unset;cursor:pointer;width:12px;height:12px;border-radius:3px;background:var(--pass)}.tr .dots button.f{background:var(--fail)}.tr .dots button.t{background:var(--ring)}.tr .dots button:focus-visible{outline:2px solid var(--ink)}.cv{display:grid;grid-template-columns:22px 1fr auto;gap:2px 10px;align-items:start;padding:10px 12px;border:1px solid var(--rule);border-radius:12px}
.cv .g{font:700 14px/1.4 ui-monospace,Menlo,monospace}.cv.on .g{color:var(--pass)}.cv.off .g{color:var(--muted)}
.cv b{font:600 14px/1.35 "Helvetica Neue",Arial,sans-serif}.cv small{grid-column:2 / span 2;color:var(--muted);font-size:12.5px}
.cv .k{font:600 11px/1.4 "Helvetica Neue",Arial,sans-serif;color:var(--muted);text-align:right}.cv.need .k{color:var(--live)}
.cv code{grid-column:2 / span 2;font:400 11.5px/1.4 ui-monospace,Menlo,monospace;color:var(--muted);overflow-wrap:anywhere;margin-top:4px}
.covsum{font-size:14px;color:var(--muted)}.covsum b{color:var(--ink)}
.drawer{--f-mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;--f-head:"Hanken Grotesk","Helvetica Neue",Arial,sans-serif}
.drawer .eb{margin:0 0 8px;font:500 11px/1 var(--f-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--ring)}
.drawer h3{margin:30px 0 4px;font:500 11px/1.2 var(--f-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
.drawer .lede{margin:6px 0 0;font:300 15px/1.45 var(--f-head);color:var(--muted)}
.apis{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:14px;font:500 11.5px/1 var(--f-mono)}
.apis span{padding:6px 8px;border-radius:6px;border:1px solid var(--rule);color:var(--muted)}
.apis .up{color:var(--pass);border-color:color-mix(in srgb,var(--pass) 45%,var(--rule))}.apis .down{color:var(--fail);border-color:color-mix(in srgb,var(--fail) 45%,var(--rule))}
.apis .pl{background:var(--ink);color:var(--paper);border-color:var(--ink)}
.stg{list-style:none;margin:10px 0 0;padding:0;border-top:1px solid var(--rule)}
.stg li{display:grid;grid-template-columns:30px 1fr auto;gap:3px 10px;padding:12px 0;border-bottom:1px solid var(--rule);align-items:baseline}
.stg .n{font:500 11px/1.4 var(--f-mono);color:var(--muted)}
.stg b{font:500 15px/1.3 var(--f-head);letter-spacing:-.01em}
.stg .ep{grid-column:2 / span 2;font:400 11.5px/1.4 var(--f-mono);color:var(--muted);overflow-wrap:anywhere}
.stg .d{grid-column:2 / span 2;font-size:12.5px;color:var(--muted)}
.stg code{grid-column:2 / span 2;margin-top:4px;font:400 11.5px/1.4 var(--f-mono);color:var(--ink);background:color-mix(in srgb,var(--ink) 6%,transparent);border-radius:6px;padding:6px 8px;overflow-wrap:anywhere}
.stg .st{font:600 10.5px/1 var(--f-mono);letter-spacing:.08em;text-transform:uppercase;padding:5px 7px;border-radius:5px;border:1px solid var(--rule);color:var(--muted);white-space:nowrap}
.stg .st.ran{color:var(--pass);border-color:color-mix(in srgb,var(--pass) 45%,var(--rule))}.stg .st.ok{color:var(--ink)}.stg .st.lock{border-style:dashed}
.stg li.go{cursor:pointer}.stg li.go:hover b{text-decoration:underline;text-underline-offset:3px}
body{animation:bin .22s ease-out both}body.out #surface{opacity:.55;transition:opacity .14s ease}@keyframes bin{from{opacity:.6}to{opacity:1}}
@media (prefers-reduced-motion:reduce){body{animation:none}}
.empty{position:fixed;inset:0;display:grid;place-items:center;color:var(--muted)}
.fab{all:unset;position:fixed;right:16px;bottom:16px;z-index:25;width:54px;height:54px;border-radius:50%;background:var(--ink);display:grid;place-items:center;cursor:pointer;box-shadow:0 10px 26px -10px rgba(0,0,0,.6)}
.fab svg{width:28px;height:28px}.fab:focus-visible{outline:3px solid var(--ring);outline-offset:3px}
.fab[aria-expanded="true"]{transform:scale(.92)}
@media (prefers-reduced-motion:no-preference){.fab{transition:transform .18s}.fab:hover{transform:translateY(-2px)}.fab.hi svg{animation:pp 1.6s ease-in-out 2}@keyframes pp{50%{transform:rotate(-12deg) scale(1.08)}}}
.chat{position:fixed;right:16px;bottom:84px;z-index:26;width:min(380px,calc(100vw - 32px));max-height:min(620px,calc(100vh - 120px));display:flex;flex-direction:column;background:var(--sheet);border:1px solid var(--rule);border-radius:14px;box-shadow:0 24px 60px -24px rgba(0,0,0,.6);overflow:hidden}
.chat[hidden]{display:none}
.chat header{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid var(--rule)}
.chat header b{font:500 15px/1.2 "Hanken Grotesk","Helvetica Neue",Arial,sans-serif}.chat header small{display:block;font:500 10.5px/1.3 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.prov{margin-left:auto;position:relative}
#pv{all:unset;cursor:pointer;display:flex;align-items:center;gap:7px;max-width:190px;padding:6px 9px;border-radius:8px;border:1px solid var(--rule);font:600 12px/1 "Helvetica Neue",Arial,sans-serif;color:var(--ink)}
#pv span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#pv svg{flex:none;width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:2.4}#pv:hover{border-color:var(--ink)}#pv:focus-visible{outline:2px solid var(--ring)}
#pvd,.pvm i{flex:none;width:8px;height:8px;border-radius:50%;background:var(--pass)}#pvd.cloud,.pvm i.cloud{background:var(--abstain)}
.pvm{position:absolute;right:0;top:calc(100% + 6px);z-index:2;width:280px;padding:6px;background:var(--sheet);border:1px solid var(--rule);border-radius:12px;box-shadow:0 18px 40px -18px rgba(0,0,0,.6)}.pvm[hidden]{display:none}
.pvm button{all:unset;box-sizing:border-box;cursor:pointer;width:100%;display:grid;grid-template-columns:10px 1fr auto;grid-template-areas:"d n w" "d m w";column-gap:8px;align-items:center;padding:8px;border-radius:8px}
.pvm button:hover,.pvm button[aria-checked="true"]{background:color-mix(in srgb,var(--ink) 8%,transparent)}.pvm i{grid-area:d}.pvm b{grid-area:n;font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif}
.pvm small{grid-area:m;font:400 11px/1.3 ui-monospace,Menlo,monospace;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.pvm em{grid-area:w;font:500 10px/1 ui-monospace,Menlo,monospace;font-style:normal;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}
.pvn[hidden]{display:none}.pva,.pvr{all:unset;box-sizing:border-box;cursor:pointer;display:block;width:100%;padding:8px;border-radius:8px;font:600 12.5px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--ring)}.pvr{color:var(--muted);font-weight:500}
.pva:hover,.pvr:hover{background:color-mix(in srgb,var(--ink) 8%,transparent)}
.pvf{display:grid;gap:6px;padding:6px}.pvf b{font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif}.pvf select,.pvf input{font:400 13px/1.2 "Helvetica Neue",Arial,sans-serif;padding:8px;border-radius:8px;border:1px solid var(--rule);background:var(--paper);color:var(--ink)}.pvf input[hidden]{display:none}
.pvf button[type=submit]{all:unset;cursor:pointer;text-align:center;padding:9px;border-radius:8px;background:var(--ink);color:var(--paper);font:600 13px/1 "Helvetica Neue",Arial,sans-serif}.pvh{margin:6px 4px 2px;font-size:11.5px;line-height:1.4;color:var(--muted)}.pvn{margin:0;padding:6px 14px;border-bottom:1px solid var(--rule);font-size:11.5px;color:var(--muted)}
.bub.wait{opacity:.6}
.chat header .x{all:unset;cursor:pointer;margin-left:auto;width:28px;height:28px;display:grid;place-items:center;border-radius:7px}.chat header .x:hover{background:color-mix(in srgb,var(--ink) 8%,transparent)}
.av{flex:none;width:28px;height:28px;border-radius:50%;background:var(--ink);display:grid;place-items:center}.av svg{width:17px;height:17px}
.log{flex:1;overflow:auto;padding:14px;display:grid;gap:10px;align-content:start;font:400 14px/1.45 "Helvetica Neue",Arial,sans-serif}
.msg{display:flex;gap:8px;align-items:flex-end}.msg .bub{background:color-mix(in srgb,var(--ink) 7%,transparent);padding:8px 11px;border-radius:12px 12px 12px 3px;max-width:85%}
.msg.me{justify-content:flex-end}.msg.me .bub{background:var(--ink);color:var(--paper);border-radius:12px 12px 3px 12px}
.bub code{display:block;margin-top:6px;font:400 12px/1.4 "IBM Plex Mono",ui-monospace,monospace;background:color-mix(in srgb,var(--ink) 8%,transparent);padding:6px 8px;border-radius:6px;overflow-wrap:anywhere}
.bub button.lk{all:unset;cursor:pointer;display:block;margin-top:4px;color:var(--ring);font-weight:600}
.chips{display:flex;flex-wrap:wrap;gap:6px;padding:10px 14px;border-top:1px solid var(--rule)}.chips[hidden]{display:none}
@media (prefers-reduced-motion:no-preference){.chips:not([hidden]){animation:sgin .16s ease-out}@keyframes sgin{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}}
.sug{all:unset;cursor:pointer;flex:none;width:36px;display:grid;place-items:center;border-radius:9px;border:1px solid var(--rule);color:var(--ink)}.sug svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.sug[aria-expanded="true"] svg{transform:rotate(180deg)}.sug:hover{border-color:var(--ink)}.sug:focus-visible{outline:2px solid var(--ring)}
.chips button{all:unset;cursor:pointer;font:500 12.5px/1 "Helvetica Neue",Arial,sans-serif;padding:8px 10px;border-radius:999px;border:1px solid var(--rule)}.chips button:hover{border-color:var(--ink)}
.ask{display:flex;gap:6px;padding:10px 14px 14px;border-top:1px solid var(--rule)}
.ask input{flex:1;min-width:0;font:400 14px/1.2 "Helvetica Neue",Arial,sans-serif;padding:9px 11px;border-radius:9px;border:1px solid var(--rule);background:var(--paper);color:var(--ink)}
.ask button{all:unset;cursor:pointer;padding:0 12px;border-radius:9px;background:var(--ink);color:var(--paper);font:600 13px/1 "Helvetica Neue",Arial,sans-serif}
.lr{margin-top:8px;border:1px solid var(--rule);border-radius:10px;padding:10px;background:var(--sheet);display:grid;gap:6px;font-size:13px}
.lr .h{display:flex;justify-content:space-between;align-items:center;gap:8px}.lr .h b{font-size:13px}
.lr .sl{font:700 11px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.08em;padding:5px 7px;border-radius:5px;border:1px solid currentColor}
.lr .sl.ok{color:var(--pass)}.lr .sl.bad{color:var(--fail)}
.lr label{display:flex;justify-content:space-between;align-items:center;gap:8px;color:var(--muted)}
.lr input{width:7ch;font:600 13px/1 "IBM Plex Mono",ui-monospace,monospace;padding:5px 6px;border-radius:6px;border:1px solid var(--rule);background:var(--paper);color:var(--ink);text-align:right;-moz-appearance:textfield}
.lr input::-webkit-inner-spin-button,.lr input::-webkit-outer-spin-button{-webkit-appearance:none;margin:0}
.lr input.ed{border-color:var(--fail)}
.zl{display:flex;gap:2px;margin-right:4px;padding-right:6px;border-right:1px solid var(--rule)}.zoom .zl button{min-width:0;padding:0 9px;font-size:12px}.zoom .zl button[aria-pressed="true"]{background:var(--ink);color:var(--paper)}
.card .sq{display:none}
/* Week: the time axis stays; each run shrinks to its squares, the Agents card to its hour strip */
body[data-zl="week"] .card.rpt .body,body[data-zl="week"] .card.rpt .bar .tag{display:none}body[data-zl="week"] .card .sq{display:flex;flex-wrap:wrap;gap:6px;padding:14px;cursor:zoom-in}
.card .sq i{display:grid;place-items:center;width:38px;height:38px;border-radius:7px;font:700 20px/1 ui-monospace,Menlo,monospace;font-style:normal;color:var(--paper)}.card .sq i.p{background:var(--pass)}.card .sq i.f{background:var(--fail)}
body[data-zl="week"] .card.agcard .body>*:not(.hrs):not(.hrl){display:none}body[data-zl="week"] .card.guard{display:none}
body[data-zl="week"] .sess code,body[data-zl="week"] .sess>div{display:none}body[data-zl="week"] .sess b{font-size:34px}
/* Day: reports keep their rows and pills; details and long text step back */
body[data-zl="day"] .rdet,body[data-zl="day"] .card.agcard .agkv,body[data-zl="day"] .card.agcard .agbar{display:none}
.rwhere{margin:0 0 8px;display:flex;flex-wrap:wrap;align-items:baseline;gap:2px 8px;font-size:12.5px;color:var(--muted);min-width:0}.rwhere .rw-k{font:500 10.5px/1 ui-monospace,Menlo,monospace;letter-spacing:.1em;text-transform:uppercase}
.rwhere b{font:600 13px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--ink);overflow-wrap:anywhere}.rwhere .rw-w{flex-basis:100%;font:400 11.5px/1.35 ui-monospace,Menlo,monospace;overflow-wrap:anywhere}
.card.rpt .body{padding:12px 14px 14px}
.rslip{position:relative;padding:10px 0 2px}.rslip::before{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:repeating-linear-gradient(90deg,var(--ink) 0 6px,transparent 6px 10px);opacity:.14}
.rcap,.rcap *{overflow-wrap:normal;white-space:nowrap}.rcap .rtl{flex-basis:100%;display:flex;flex-wrap:wrap;gap:3px 0;margin-top:2px}.rcap .rtl span:not(:last-child)::after{content:'\00B7';margin:0 6px}.rcap{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 8px;margin:6px 0 6px;font:500 11px/1 ui-monospace,Menlo,monospace;letter-spacing:.06em;color:var(--muted)}.rcap b{color:var(--ink);font-weight:600;font-size:12px}
.rcap .rs-v{padding:2px 6px;border-radius:5px;background:color-mix(in srgb,var(--ink) 9%,transparent);color:var(--ink)}.rcap .rs-d{margin-left:auto}
.rslip ol{list-style:none;margin:0;padding:0}.rslip>ol>li{display:block;padding:0;border-top:1px dashed var(--rule)}
.rrw{all:unset;box-sizing:border-box;cursor:pointer;width:100%;display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:10px;padding:8px 0;font:400 14px/1.3 "Helvetica Neue",Arial,sans-serif;color:var(--ink)}
.rrw:hover span{text-decoration:underline;text-underline-offset:3px}.rrw:focus-visible{outline:2px solid var(--ring);outline-offset:2px}
.flip{display:inline-block;min-width:66px;height:22px;border-radius:5px;font:600 11px/22px ui-monospace,Menlo,monospace;letter-spacing:.08em;text-align:center}.flip i{font-style:normal}
.rslip li[data-v="PASS"] .flip{background:color-mix(in srgb,var(--pass) 14%,transparent);color:var(--pass)}.rslip li[data-v="FAIL"] .flip{background:color-mix(in srgb,var(--fail) 14%,transparent);color:var(--fail)}
.rslip li[data-v="ABSTAIN"] .flip{background:color-mix(in srgb,var(--abstain) 16%,transparent);color:var(--abstain)}.card.pend .bar{background:color-mix(in srgb,var(--ink) 8%,transparent);color:var(--muted)}.rslip li[data-v="PENDING"] .flip{background:color-mix(in srgb,var(--ink) 8%,transparent);color:var(--muted)}.rslip li[data-v="PENDING"] .flip i{font-size:0}.rslip li[data-v="PENDING"] .flip i::after{content:'NOT YET';font-size:11px}
.card.abst .bar{background:color-mix(in srgb,var(--abstain) 16%,transparent);color:var(--abstain)}.card .sq i.a{background:var(--abstain)}
.card.rpt.chain .bar{background:color-mix(in srgb,var(--ink) 8%,transparent);color:var(--ink)}
.rslip li[data-v="WARN"] .flip{background:color-mix(in srgb,var(--abstain) 16%,transparent);color:var(--abstain)}.rslip li[data-v="INFO"] .flip{background:color-mix(in srgb,var(--ink) 8%,transparent);color:var(--ink)}
.rslip>ol>li.rgrp{padding:10px 0 2px;border-top:0;font:500 10.5px/1 ui-monospace,Menlo,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.card.guard .bar{background:color-mix(in srgb,var(--live) 16%,transparent);color:var(--live)}
.rdet{padding:0 0 10px}.rdet[hidden]{display:none}.rdet p{margin:0 0 6px;color:var(--muted);font-size:13px}
.card.hov{outline:2px solid var(--ring);outline-offset:3px}
.agview{position:fixed;inset:0;z-index:28;background:var(--paper);overflow:auto;--f-mono:"IBM Plex Mono",ui-monospace,Menlo,monospace;--f-head:"Hanken Grotesk","Helvetica Neue",Arial,sans-serif}.agview[hidden]{display:none}
.ag-in{max-width:1180px;margin:0 auto;padding:28px 24px 64px;font:400 14px/1.45 "Helvetica Neue",Arial,sans-serif}
.agview .eb{margin:0 0 8px;font:500 11px/1 var(--f-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--ring)}
.ag-h{display:flex;justify-content:space-between;gap:16px;align-items:flex-start}.ag-h h2{margin:0;font:300 clamp(28px,4vw,44px)/1.05 var(--f-head);letter-spacing:-.03em}
.agview .lede{margin:10px 0 0;font:300 17px/1.45 var(--f-head);color:var(--muted);max-width:70ch}
.agview .x{all:unset;cursor:pointer;width:36px;height:36px;display:grid;place-items:center;border-radius:9px;border:1px solid var(--rule);font-size:18px}
.roles{display:grid;gap:8px;margin:22px 0 18px}.rrow{display:flex;flex-wrap:wrap;gap:6px;align-items:center}.rl{width:72px;font:500 10.5px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.rrow button[hidden]{display:none}.rrow.ind button svg{width:14px;height:14px;margin-right:6px;vertical-align:-2px}
.rrow .chg{display:inline-flex;align-items:center;gap:6px;padding:9px 12px;border-style:dashed;color:var(--muted)}.rrow .chg:hover{color:var(--ink);border-color:var(--ink)}
.rrow .chg svg{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;transform:rotate(-90deg)}.rrow .chg[aria-expanded="true"] svg{transform:rotate(90deg)}
@media (prefers-reduced-motion:no-preference){.rrow .chg svg{transition:transform .18s}.rrow.ind button[data-r]{animation:rin .2s ease both}@keyframes rin{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}}
.kpis.indk{margin-bottom:12px}.kpis[hidden]{display:none}
.kpi.stg-k b{font-size:19px;line-height:1.2}.kpi.stg-k.on{border-color:color-mix(in srgb,var(--pass) 50%,var(--rule))}.kpi.stg-k.on small{color:var(--pass)}
.kpi code{display:block;margin-top:8px;font:400 11.5px/1.4 "IBM Plex Mono",ui-monospace,monospace;background:color-mix(in srgb,var(--ink) 6%,transparent);padding:6px 8px;border-radius:6px;cursor:copy;overflow-wrap:anywhere}.roles button{all:unset;cursor:pointer;padding:9px 13px;border-radius:999px;border:1px solid var(--rule);font:600 13px/1 "Helvetica Neue",Arial,sans-serif}
.roles button[aria-pressed="true"]{background:var(--ink);color:var(--paper);border-color:var(--ink)}.roles button:focus-visible{outline:2px solid var(--ring)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}
.kpi{border:1px solid var(--rule);border-radius:8px;background:var(--sheet);padding:14px;min-width:0}.kpi b{display:block;font:300 30px/1 var(--f-head);letter-spacing:-.02em}
.kpi span{display:block;margin-top:6px;font:500 10.5px/1.3 var(--f-mono);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);overflow-wrap:anywhere}.kpi small{display:block;margin-top:6px;color:var(--muted);font-size:12px}
.kpi.warn b{color:var(--fail)}
.agview .grid{margin-top:22px;border-top:1px solid var(--rule)}
.gr{display:grid;grid-template-columns:minmax(150px,1.3fr) repeat(7,minmax(34px,1fr)) minmax(90px,.8fr);gap:4px;align-items:center;padding:8px 0;border-bottom:1px solid var(--rule)}
.gr.hd{font:500 10.5px/1.2 var(--f-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}.gr.hd,.gr.hd.ok,.gr.hd.bad{width:auto;height:auto;border-radius:0;background:none}/* 12-31: the header row shares the status-dot class name .hd; it was drawn as a yellow dot */
.gr button.w{all:unset;cursor:pointer;min-width:0;font:500 14px/1.25 var(--f-head);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.gr button.w:hover{text-decoration:underline;text-underline-offset:3px}
.gr .w small{display:block;font:400 11px/1.3 var(--f-mono);color:var(--muted);overflow:hidden;text-overflow:ellipsis}
.cell{height:30px;border-radius:5px;display:grid;place-items:center;font:500 11px/1 var(--f-mono);color:var(--ink);background:color-mix(in srgb,var(--ring) calc(var(--a,0)*80%),color-mix(in srgb,var(--ink) 5%,transparent))}
.cell.z{color:transparent}.gr .tot{text-align:right;font:500 13px/1 var(--f-mono)}
.chipm{display:inline-block;margin:2px 4px 0 0;padding:3px 6px;border-radius:5px;border:1px solid var(--rule);font:500 10.5px/1.2 var(--f-mono);color:var(--muted)}.chipm.hot{color:var(--fail);border-color:color-mix(in srgb,var(--fail) 45%,var(--rule))}
.sl{margin:6px 0 10px;display:grid;gap:4px}.sl[hidden]{display:none}.sl div{display:grid;grid-template-columns:110px 120px 1fr;gap:10px;font:400 12px/1.4 var(--f-mono);color:var(--muted);padding:6px 8px;border-radius:6px;background:var(--sheet)}
.ag-f{margin-top:26px}
.agview .eb .wk{all:unset;cursor:pointer;margin-left:10px;padding:4px 8px;border-radius:999px;border:1px solid var(--rule);color:var(--ink);letter-spacing:.06em}.agview .eb .wk:hover{border-color:var(--ink)}
@media (max-width:760px){.gr{grid-template-columns:minmax(100px,1fr) repeat(7,minmax(22px,1fr)) 54px}.cell{font-size:0}.sl div{grid-template-columns:1fr}}

/* 12-29 designer pass (operator): labels read in the title sans, in sentence case; caps only for the three verdict words; code and paths stay mono */
.agc .agk,.agused .agk2,.agx .agk,.agf button,.agc em,.dsum em,.lgrid .gcol>h4,.edc .eh,.drawer .eb,.drawer h3,.chat header small,.pvm em,.rwhere .rw-k,.rslip>ol>li.rgrp,.agview .eb,.rl,.kpi span,.gr.hd,.dcol{font-family:"Helvetica Neue",Arial,sans-serif!important;text-transform:none!important;letter-spacing:0!important;font-size:12.5px!important;font-weight:600!important}
.rwhere .rw-k{display:inline-block;color:var(--muted)}.rwhere .rw-k::first-letter{text-transform:uppercase}
.rslip>ol>li.rgrp{color:var(--muted);padding-top:12px}
.edc .eh b{font-family:"Hanken Grotesk","Helvetica Neue",Arial,sans-serif;font-weight:500;font-size:15px}
.bar{font:700 11px/1 ui-monospace,Menlo,monospace;letter-spacing:.06em}/* 12-31 operator: card headers match the Monitor strips (.ryh) */
.card.guard .bar .st,.card.agcard .bar .st,.bar .tag{display:inline-block;text-transform:lowercase}
.card.guard .bar .st::first-letter,.card.agcard .bar .st::first-letter,.bar .tag::first-letter{text-transform:uppercase}
.bar .tag{font-weight:500;font-size:11px}
.rcap{font:500 12.5px/1.2 "Helvetica Neue",Arial,sans-serif;letter-spacing:0}.rcap b{font-size:13px}.rcap .rs-v{font-size:12px}
.flip{font:650 11px/22px "Helvetica Neue",Arial,sans-serif;letter-spacing:.04em}
.stg .st{font-family:"Helvetica Neue",Arial,sans-serif;letter-spacing:.03em}
</style></head><body>
<div class="hud"><span class="mk"><svg viewBox="110 82 292 332" aria-hidden="true"><circle cx="256" cy="268" r="140" fill="none" stroke="var(--ring)" stroke-width="30"/><line x1="256" y1="88" x2="256" y2="122" stroke="var(--ring)" stroke-width="30" stroke-linecap="round"/></svg>iolin</span><nav class="days" id="days" aria-label="Days"></nav><button class="acct-b" id="ag-b" type="button" aria-expanded="false" aria-controls="ag"><i></i>Agents</button><button class="acct-b" id="acct-b" type="button" aria-expanded="false" aria-controls="drawer"><i></i>Account</button></div>
<button class="thm" id="thm" type="button" aria-label="Change theme"><i></i><span id="thm-n">Auto</span></button>
<button class="fab" id="fab" type="button" aria-label="Ask iolin" aria-expanded="false" aria-controls="chat" title="Ask iolin"><svg viewBox="110 82 292 332" aria-hidden="true"><circle cx="256" cy="268" r="140" fill="none" stroke="var(--ring)" stroke-width="34"/><line x1="256" y1="88" x2="256" y2="122" stroke="var(--ring)" stroke-width="34" stroke-linecap="round"/></svg></button>
<section class="chat" id="chat" hidden aria-label="Ask iolin"><header><span class="av"><svg viewBox="110 82 292 332" aria-hidden="true"><circle cx="256" cy="268" r="140" fill="none" stroke="var(--ring)" stroke-width="34"/><line x1="256" y1="88" x2="256" y2="122" stroke="var(--ring)" stroke-width="34" stroke-linecap="round"/></svg></span><div><b>Ask iolin</b><small>Reads this bridge · runs in this page</small></div><div class="prov"><button id="pv" type="button" aria-haspopup="menu" aria-expanded="false"><i id="pvd"></i><span id="pvl">Bridge (offline)</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg></button><div id="pvm" class="pvm" role="menu" hidden></div></div></header><p class="pvn" id="pvn" hidden></p>
<div class="log" id="log" aria-live="polite"></div><div class="chips" id="chips" hidden role="menu" aria-label="Suggested questions"></div><form class="ask" id="ask"><button type="button" class="sug" id="sug" aria-expanded="false" aria-controls="chips" title="Suggested questions"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 15l6-6 6 6"/></svg></button><input id="q" autocomplete="off" placeholder="Ask about a run, a check or a plan" aria-label="Your question"><button type="submit">Ask</button></form></section>
<section class="agview" id="ag" hidden aria-label="Agents on this computer"><div class="ag-in">
<header class="ag-h"><div><p class="eb">Agents on this computer · last 7 days</p><h2 id="ag-t">Agent landscape</h2><p class="lede" id="ag-l"></p></div><button class="x" id="ag-x" type="button" aria-label="Close">×</button></header>
<nav class="roles" id="roles" aria-label="View for"></nav><div class="kpis indk" id="indk" hidden></div><div class="kpis" id="kpis"></div><div class="grid" id="ag-g" role="table"></div>
<p class="covsum ag-f">Read from this computer's own session files: times, folder, model, tool names, token counts and permission mode. No prompt or answer text is read. Nothing is sent anywhere.</p></div></section>
<aside class="drawer" id="drawer" aria-label="Account and coverage"><button class="x" id="dx" type="button" aria-label="Close">×</button><div id="dbody"></div></aside>
<div id="view" aria-label="Your check sessions, newest on the right"><div id="surface"></div></div>
<div class="zoom" role="group" aria-label="Move and zoom"><span class="zl" role="group" aria-label="Zoom level"><button type="button" data-zl="week" title="The whole week: one square per check">Week</button><button type="button" data-zl="day" title="Reports with their rows">Day</button><button type="button" data-zl="cards" title="Every card in full">Cards</button></span><button id="dp" aria-label="Previous day">‹</button><button id="dn" aria-label="Next day">›</button><button id="zo" aria-label="Zoom out">−</button><button id="zi" aria-label="Zoom in">+</button></div>
<div class="hint">Tap a day to jump to it. Scroll to read down the day. Drag a card by its handle; it snaps into its column. ← → change day.</div>
<script id="data" type="application/json">__DATA__</script>
<script>
(function(){
var D=JSON.parse(document.getElementById('data').textContent),S=D.sessions||D,
// a run whose input file wasn't there checked nothing: it is set aside (the history file keeps it), not drawn as a FAIL
NOTRUN=0,LV=D.live||[];S=S.filter(function(s){var k=s.checks.filter(function(c){return !(!c.ok&&c.lines.some(function(l){return /couldn't read the input/.test(l[1])}))});NOTRUN+=s.checks.length-k.length;s.checks=k;return k.length});
// every session needs its own time key (cards, columns and saved positions are keyed by it): older history kept whole seconds, so same-second runs get a 1 ms step
(function(){var seen={};S.forEach(function(s){var a=s.at;while(seen[a]){var t=new Date(a).getTime()+1;a=new Date(t).toISOString()}seen[a]=1;s.at=a})})();
var view=document.getElementById('view'),surf=document.getElementById('surface');
// every folder, path or id shown on a card goes through shortPath: temp folders by name, home as ~, long ones cut in the middle (full value on hover)
function shortPath(f){f=String(f||'');if(!f)return 'folder unknown';if(/^\/(private\/)?var\/folders\/|^\/private\/tmp(\/|$)|^\/tmp(\/|$)/.test(f))return 'Temporary folder';
  f=f.replace(/^\/Users\/[^/]+/,'~');if(f.length<=48)return f;var p=f.split('/');return p.length>4?p.slice(0,2).join('/')+'/\u2026/'+p.slice(-2).join('/'):f.slice(0,22)+'\u2026'+f.slice(-22)}
function appName(n,t){return n+' \u00B7 '+(t||'terminal')}
var G={p:'✓',f:'✗',a:'?'},V={PASS:'p',FAIL:'f',ABSTAIN:'a'};
var ICON={ag:'<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="7"/><path d="M12 3v3"/></svg>',mv:'<svg viewBox="0 0 24 24"><path d="M12 3v18M3 12h18M12 3l-3 3M12 3l3 3M12 21l-3-3M12 21l3-3M3 12l3-3M3 12l3 3M21 12l-3-3M21 12l-3 3"/></svg>',fo:'<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="7"/><circle cx="12" cy="12" r="1.5"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg>',ex:'<svg viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg>'};
var cam={x:40,y:110,z:1},KEY='iolin-board-pos',pos={};try{pos=JSON.parse(localStorage.getItem(KEY)||'{}')}catch(e){}
function apply(){surf.style.transform='translate('+cam.x+'px,'+cam.y+'px) scale('+cam.z+')';var lv=cam.z<.5?'week':cam.z<.9?'day':'cards';
  if(document.body.dataset.zl!==lv){document.body.dataset.zl=lv;[].forEach.call(document.querySelectorAll('.zl button'),function(b){b.setAttribute('aria-pressed',b.dataset.zl===lv)})}}
function el(t,c,txt){var e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e}
function when(iso){var d=new Date(iso);return isNaN(d)?iso:d.toLocaleString([], {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})}
if(!S.length&&!LV.length){var em=el('div','empty','No checks yet. Run python3 iolin.py to add one.');em.style.pointerEvents='none';document.body.appendChild(em)}
var passed=0,checks=0;S.forEach(function(s){s.checks.forEach(function(c){checks++;if(c.ok)passed++})});
var COLW=330,GAP=40,maxH=0,LANE=60,TOP=150;
// last 7 days as columns (empty days stay, so gaps show); older sessions are kept on the left
function dkey(d){d=new Date(d);return d.getFullYear()+'-'+(d.getMonth()+1)+'-'+d.getDate()}
var last=new Date(Math.max(Date.now(),S.length?new Date(S[S.length-1].at).getTime():0)),days=[],SLOTS=[],SLOTAT={},ATX={};
for(var k=6;k>=0;k--){var d=new Date(last);d.setHours(12,0,0,0);d.setDate(d.getDate()-k);days.push(d)}
var start=new Date(days[0]);start.setHours(0,0,0,0);
var byDay={};S.forEach(function(s){(byDay[dkey(s.at)]=byDay[dkey(s.at)]||[]).push(s)});
var older=S.filter(function(s){return new Date(s.at)<start}),cols=[];
if(older.length)cols.push({label:'Earlier',sub:older.length+' session'+(older.length>1?'s':''),list:older,ag:[]});
// agent and model sessions from this computer (D.agents) join their day, so a day with agent work isn't empty
var agDay={};(D.agents||[]).forEach(function(a){(agDay[dkey(a.start)]=agDay[dkey(a.start)]||[]).push(a)});
function plural(n,w){return n+' '+w+(n===1?'':'s')}
// a day's identical offline runs (same command, same checks, all passed) fold into one report that keeps every run's time
function fold(L){var out=[],by={};L.forEach(function(s){var ok=s.checks.every(function(c){return c.ok});
  if(!((s.kind==='offline'&&ok)||s.kind==='chain')){out.push(s);return}var k=s.kind+'|'+String(s.cmd).trim()+'|'+s.checks.map(function(c){return c.title+(c.v||'')+(c.tamper?'*':'')}).join(',');
  if(by[k]){by[k].runs.push(s.at);by[k].at=s.at;by[k].checks=s.checks}else{var m=Object.assign({},s,{runs:[s.at]});by[k]=m;out.push(m)}});return out}
days.forEach(function(d){var l=fold(byDay[dkey(d)]||[]),ag=agDay[dkey(d)]||[],sub=[];var raw=(byDay[dkey(d)]||[]).length;if(raw)sub.push(plural(raw,'check run'));if(ag.length)sub.push(plural(ag.length,'agent session'));
  cols.push({label:d.toLocaleDateString([],{weekday:'short',month:'short',day:'numeric'}),sub:sub.join(' \u00B7 ')||'no runs',list:l,ag:ag,none:!l.length&&!ag.length})});
var x=0,lane=el('div','lane');surf.appendChild(lane);
// past days start collapsed to one summary card; the latest day with runs is open. A day you open stays open in this tab.
var OPEN=[],SHUT=[],INS=[];try{INS=JSON.parse(sessionStorage.getItem('iolin-ins')||'[]');OPEN=JSON.parse(sessionStorage.getItem('iolin-open')||'[]');SHUT=JSON.parse(sessionStorage.getItem('iolin-shut')||'[]')}catch(e){}
var lastRun=-1;cols.forEach(function(c,i){if(c.list.length||(c.ag&&c.ag.length))lastRun=i});
function agWs(a){if(a.local)return a.agent;var f=a.folder||'';if(/\/var\/folders\/|\/private\/tmp\//.test(f))return 'Temporary folders';var m=f.match(/\/Projects\/([^/]+)/);if(m)return m[1];var h=shortPath(f);return h==='~'?'Home folder':h}
function agCard(A,x,label){
  var tk=function(a){return (a.tokens_in||0)+(a.tokens_out||0)},hrs=A.reduce(function(n,a){return n+(a.active_s||0)},0)/3600,you=A.filter(function(a){return !a.auto}).length;
  var rel=A.filter(function(a){return (a.perms||[]).some(function(p){return /bypass|accept|auto|dontAsk/i.test(p)})}).length,ins=INS.indexOf(label)>=0;
  var h=el('div','sess ags-h');h.style.left=x+'px';h.style.top=(LANE+30)+'px';h.appendChild(el('span','dotm'));
  var first=A.reduce(function(m,a){return a.start<m?a.start:m},A[0].start),last=A.reduce(function(m,a){return a.end>m?a.end:m},A[0].end);
  function hm(t){return new Date(t).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})}
  h.appendChild(document.createTextNode(hm(first)+' – '+hm(last)));h.appendChild(el('b',null,plural(A.length,'agent session')));
  var c0=el('div',null,(hrs<10?hrs.toFixed(1):Math.round(hrs))+' active h · '+(you?you+' by you, ':'')+(A.length-you)+' automated');c0.style.cssText='font:400 12px/1.4 ui-monospace,Menlo,monospace;margin-top:6px';h.appendChild(c0);surf.appendChild(h);
  var y=LANE+TOP,c=el('div','card agcard');c._x=c._dx=x;c._y=y;c.style.transform='translate('+x+'px,'+y+'px)';c.dataset.id='ag|'+x;
  var bar=el('div','bar'),ic=el('span','ib');ic.innerHTML=ICON.ag;ic.setAttribute('aria-hidden','true');bar.appendChild(ic);bar.appendChild(el('span','st','AGENTS'));
  if(rel)bar.appendChild(el('span','tag',rel+' RELAXED'));c.appendChild(bar);
  var bd=el('div','body');
  // when: sessions per hour of this day, so the day reads at a glance
  var H=[];for(var q=0;q<24;q++)H.push(0);A.forEach(function(a){H[new Date(a.start).getHours()]++});var mx=Math.max.apply(null,H.concat([1]));
  var hs=el('div','hrs');hs.setAttribute('aria-label','Sessions by hour');H.forEach(function(v,q){var b=el('i');b.style.height=(v?Math.max(12,100*v/mx):0)+'%';b.title=(q%12||12)+(q<12?' am':' pm')+': '+plural(v,'session');hs.appendChild(b)});bd.appendChild(hs);
  var hl=el('div','hrl');['12a','6a','12p','6p',''].forEach(function(t){hl.appendChild(el('span',null,t))});bd.appendChild(hl);
  // where: folder and count, counts aligned right
  var W={};A.forEach(function(a){var w=agWs(a);W[w]=(W[w]||0)+1});var kv=el('dl','agkv');
  Object.keys(W).sort(function(p,q){return W[q]-W[p]}).slice(0,4).forEach(function(w){kv.appendChild(el('dt',null,w));kv.appendChild(el('dd',null,String(W[w])))});bd.appendChild(kv);
  // used: tokens by model, as the agents report them
  var tot=A.reduce(function(n,a){return n+tk(a)},0),M={};A.forEach(function(a){var ks=Object.keys(a.models||{});ks.forEach(function(m){M[m]=(M[m]||0)+tk(a)/Math.max(1,ks.length)})});
  var um=el('div','agused');um.appendChild(el('span','agk2','Used'));um.appendChild(el('b',null,fmtN(tot)+' tokens'));bd.appendChild(um);
  var mm=Math.max.apply(null,Object.keys(M).map(function(m){return M[m]}).concat([1]));
  Object.keys(M).sort(function(p,q){return M[q]-M[p]}).slice(0,3).forEach(function(m){var r=el('div','agbar');r.appendChild(el('span',null,m.replace(/^claude-/,'')));var t=el('i');t.style.width=Math.max(3,100*M[m]/mm)+'%';var tr=el('em');tr.appendChild(t);r.appendChild(tr);r.appendChild(el('small',null,fmtN(M[m])));bd.appendChild(r)});
  if(rel){var wr=el('p','agwarn');wr.appendChild(el('span','f','!'));wr.appendChild(document.createTextNode(' '+rel+' ran with relaxed permissions'));bd.appendChild(wr)}
  var more=el('button','more',ins?'Close this day’s sessions':'Show this day’s sessions →');more.type='button';more.addEventListener('click',function(){setIns(label,!ins)});bd.appendChild(more);
  c.appendChild(bd);c.addEventListener('pointerdown',function(e){e.stopPropagation()});surf.appendChild(c)}
// guardrails: what governs the agents here (permission mode, the auto-mode classifier, rules, hooks, MCP servers), in the report style
function guardCard(x,A,host){var G=(host&&window.__guard)||D.guard;if(!G||!G.claude)return;var C=G.claude,ag=surf.querySelector('.card.agcard[data-id="ag|'+x+'"]');
  var y=ag?ag._y+ag.offsetHeight+16:LANE+TOP+300,c=el('div','card rpt guard'+(host?' glive':''));if(!host){c._x=c._dx=x;c._y=y;c.style.transform='translate('+x+'px,'+y+'px)';c.dataset.id='gd|'+x}
  var bar=el('div','bar'),ic=el('span','ib');ic.innerHTML=ICON.ag;bar.appendChild(ic);bar.appendChild(el('span','st','GUARDRAILS'));if(!C.deny)bar.appendChild(el('span','tag','NO DENY RULES'));c.appendChild(bar);
  var slip=el('div','rslip'),cap=el('div','rcap');cap.appendChild(el('b',null,'guardrails'));cap.appendChild(el('span','rs-v','every agent here'));slip.appendChild(cap);
  var rel=(D.agents||A).filter(function(a){return (a.perms||[]).some(function(p){return /bypass|accept|auto|dontAsk/i.test(p)})}).length,modes={};(D.agents||A).forEach(function(a){(a.perms||[]).forEach(function(p){modes[p]=(modes[p]||0)+1})});
  function kv(o){return Object.keys(o).map(function(k){return k+' '+o[k]})}
  var ROWS=[
    ['Permission mode',C.mode.toUpperCase(),C.mode==='default'?'n':'w',['Default for new sessions: '+C.mode,'Used this week: '+(kv(modes).join(', ')||'none recorded')]],
    ['Auto-mode classifier',C.auto?'ON':'OFF',C.auto?'p':'n',C.auto?kv(C.auto).map(function(t){return 'context: '+t+' entries'}).concat(['Reviews tool calls in auto mode before they run']):['Not set up']],
    ['Allow rules',String(C.allow),'n',kv(C.allow_by)],
    ['Deny rules',C.deny?String(C.deny):'NONE',C.deny?'p':'w',C.deny?kv(C.deny_by):['Nothing is blocked by rule; a deny list for secrets, pushes and deletes is the usual floor']],
    ['Ask rules',C.ask?String(C.ask):'NONE','n',C.ask?kv(C.ask_by):['Nothing forces a prompt by rule']],
    ['Hooks',String(C.hooks.length),C.hooks.length?'p':'n',C.hooks.map(function(h){return h.event+' · '+h.matcher+' · '+h.script})],
    ['Project settings',String(G.projects.length),'n',G.projects.slice(0,8).map(function(p){return p.name+' · '+p.hooks+' hooks'+(p.rules?', '+p.rules+' rules':'')+(p.events.length?' ('+p.events.join(', ')+')':'')})],
    ['MCP servers',String(G.mcp.length),'n',G.mcp],
    ['Relaxed sessions this week',String(rel),rel?'w':'p',['Sessions that ran in bypass, accept-edits or auto mode: '+rel+' of '+(D.agents||A).length]]];
  // 1. what happened at the permission gate, per day
  var WK=D.agents||A;   // the gate rows cover the whole week, not only the latest day
  function perDay(f){var o={};WK.forEach(function(a){var n=f(a);if(n){var d=new Date(a.start).toLocaleDateString([],{weekday:'short',month:'short',day:'numeric'});o[d]=(o[d]||0)+n}});return kv(o)}
  var ref=WK.reduce(function(n,a){return n+(a.refused||0)},0),blk=WK.reduce(function(n,a){return n+(a.blocked||0)},0),rul=WK.reduce(function(n,a){return n+(a.ruled||0)},0),RS={};
  WK.forEach(function(a){Object.keys(a.reasons||{}).forEach(function(r){RS[r]=(RS[r]||0)+a.reasons[r]})});
  ROWS.splice(1,0,['Prompts you declined this week',String(ref),'n',perDay(function(a){return a.refused||0}).concat(ref?[]:['none this week'])],
    ['Blocked by the classifier this week',String(blk),blk?'p':'n',kv(RS).map(function(t){return 'reason: '+t}).concat(perDay(function(a){return a.blocked||0}))],
    ['Blocked by rules this week',String(rul),'n',perDay(function(a){return a.ruled||0}).concat(rul?[]:['none this week'])]);
  // 2. .env files agents could read (names only; the files are never opened)
  var EV=G.envs||[],evn=EV.reduce(function(n,e){return n+e.files.length},0);
  ROWS.push(['.env files agents can reach',evn?String(evn):'NONE',evn?'w':'p',EV.length?EV.map(function(e){return e.folder+' · '+e.files.join(', ')}).concat(['A deny rule such as Read(**/.env*) keeps agents out of them']):['No .env files in the folders agents worked in this week']]);
  // 4. rule changes since last week
  var CH=G.changes||{};
  ROWS.push(CH.since?['Rule changes since '+new Date(CH.since+'T12:00:00').toLocaleDateString([],{month:'short',day:'numeric'}),(CH.rules_added||CH.rules_removed||CH.hooks_added.length||CH.hooks_removed.length||CH.mode)?'+'+(CH.rules_added+CH.hooks_added.length)+' −'+(CH.rules_removed+CH.hooks_removed.length):'NONE',(CH.rules_removed||CH.hooks_removed.length)?'w':'n',
      ['rules added: '+CH.rules_added,'rules removed: '+CH.rules_removed].concat(CH.hooks_added.map(function(h){return 'hook added: '+h.split('|').join(' · ')}),CH.hooks_removed.map(function(h){return 'hook removed: '+h.split('|').join(' · ')}),CH.mode?['permission mode: '+CH.mode[0]+' → '+CH.mode[1]]:[])]
    :['Rule changes','FIRST LOOK','n',['The bridge keeps one snapshot a day (rule fingerprints, hooks, mode). Changes show from tomorrow; the week view after 7 days.']]);
  if(G.codex)ROWS.push(['Codex: asks before commands',G.codex.approval_policy==='default'?'DEFAULT':G.codex.approval_policy.toUpperCase(),'n',['When Codex stops to ask before running a command: untrusted, on-request, on-failure or never. '+(G.codex.approval_policy==='default'?'Not set in ~/.codex/config.toml, so Codex uses its own default.':'Set to '+G.codex.approval_policy+'.'),'What its commands can touch (sandbox): '+(G.codex.sandbox_mode==='default'?'not set, Codex default':G.codex.sandbox_mode)+'. Options: read-only, workspace-write, danger-full-access.']]);
  // which tool each row is about; rows that span every agent come first
  var GRP={'Relaxed sessions this week':'All agents','.env files agents can reach':'All agents'};ROWS.forEach(function(r){r[4]=GRP[r[0]]||(/^Rule changes/.test(r[0])?'All agents':/^Codex/.test(r[0])?'Codex':'Claude Code')});
  if(G.gemini)ROWS.push(['Asks before running tools',G.gemini.approval.toUpperCase(),'n',['Gemini CLI approval mode: '+G.gemini.approval+(G.gemini.approval==='default'?' (not set in ~/.gemini/settings.json; Gemini asks before tools that change things)':''),'sandbox: '+G.gemini.sandbox,'tools turned off: '+G.gemini.excluded,'MCP servers: '+G.gemini.mcp],'Gemini CLI']);
  if(G.cursor)ROWS.push(['Agent permissions file',G.cursor.permissions?'SET':'NONE','n',['Cursor keeps its agent permissions in the app; no permissions file here','MCP servers: '+G.cursor.mcp],'Cursor']);
  var LM=((window.__w||D.watch||{}).apps||[]).filter(function(a){return /LM Studio|Ollama|Jan|Msty|GPT4All|llama/.test(a.name)});
  LM.forEach(function(a){ROWS.push([a.name,(a.models||[]).length+' LOADED','n',(a.models||[]).map(function(m){return 'model: '+(m.id||m)}).concat(['A local model server: it answers prompts and has no tool permissions of its own; the agents that call it follow their own rules above']),'Local models'])});
  var ORDER=['All agents','Claude Code','Codex','Gemini CLI','Cursor','Local models'],tools=ORDER.filter(function(g){return g!=='All agents'&&ROWS.some(function(r){return r[4]===g})});
  var tl=el('span','rtl');tools.forEach(function(t){tl.appendChild(el('span',null,t))});cap.appendChild(tl);
  ROWS.sort(function(a,b){return ORDER.indexOf(a[4])-ORDER.indexOf(b[4])});
  var ol=el('ol'),lastG='';ROWS.forEach(function(r){if(r[4]!==lastG){lastG=r[4];ol.appendChild(el('li','rgrp',r[4]))}var li=el('li');li.dataset.v=r[2]==='p'?'PASS':r[2]==='w'?'WARN':'INFO';var row=el('button','rrw');row.type='button';row.setAttribute('aria-expanded','false');
    row.appendChild(el('span',null,r[0]));var pill=el('b','flip');pill.appendChild(el('i',null,r[1]));row.appendChild(pill);li.appendChild(row);
    var det=el('div','rdet');det.hidden=true;var ul=el('ul');(r[3].length?r[3]:['none']).forEach(function(t){var x2=el('li','n');x2.appendChild(el('span',null,'·'));x2.appendChild(el('span',null,shortPath(t).indexOf('Temporary')===0?'Temporary folder':t));ul.appendChild(x2)});det.appendChild(ul);li.appendChild(det);
    row.addEventListener('click',function(){var on=det.hidden;det.hidden=!on;row.setAttribute('aria-expanded',on)});ol.appendChild(li)});
  slip.appendChild(ol);var bd=el('div','body');bd.appendChild(slip);c.appendChild(bd);c.addEventListener('pointerdown',function(e){e.stopPropagation()});(host||surf).appendChild(c)}
// an inspected day: its sessions as columns, each with its time, title and card, like a day of check runs
function agCols(A,x){var tk=function(a){return (a.tokens_in||0)+(a.tokens_out||0)};
  var top=A.slice().sort(function(p,q){return tk(q)-tk(p)}).slice(0,12).sort(function(p,q){return p.start<q.start?-1:1});
  top.forEach(function(a,i){var rel=(a.perms||[]).filter(function(p){return /bypass|accept|auto|dontAsk/i.test(p)}),ms=Object.keys(a.models||{});
    var h=el('div','sess ags-h');h.style.left=x+'px';h.style.top=(LANE+30)+'px';h.appendChild(el('span','dotm'));
    h.appendChild(document.createTextNode(new Date(a.start).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})+(a.auto?' · automated':' · by you')));h.appendChild(el('b',null,agWs(a)));
    var c0=el('div',null,'$ '+(a.agent==='Claude Code'?'claude':a.agent.toLowerCase())+(a.auto?' -p':'')+(ms[0]?' · '+ms[0]:''));c0.style.cssText='font:400 12px/1.4 ui-monospace,Menlo,monospace;margin-top:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap';h.appendChild(c0);surf.appendChild(h);
    var y=LANE+TOP,c=el('div','card agcard');c._x=c._dx=x;c._y=y;c.style.transform='translate('+x+'px,'+y+'px)';c.dataset.id='ags|'+x;
    var bar=el('div','bar'),ic=el('span','ib');ic.innerHTML=ICON.ag;bar.appendChild(ic);bar.appendChild(el('span','st',a.agent.toUpperCase()));if(rel.length)bar.appendChild(el('span','tag',rel[0].toUpperCase()));c.appendChild(bar);
    var bd=el('div','body');bd.appendChild(el('h2',null,fmtN(tk(a))+' tokens · '+Math.max(1,Math.round((a.active_s||0)/60))+' min'));
    bd.appendChild(el('p',null,(a.prompts?plural(a.prompts,'prompt')+', ':'')+plural(a.tool_calls,'tool call')+(a.subagents?', '+plural(a.subagents,'sub-agent'):'')));
    var kv=el('dl','agkv');Object.keys(a.tools||{}).slice(0,4).forEach(function(k){kv.appendChild(el('dt',null,k));kv.appendChild(el('dd',null,String(a.tools[k])))});if(a.branch&&a.branch!=='HEAD'){kv.appendChild(el('dt',null,'branch'));kv.appendChild(el('dd',null,a.branch))}bd.appendChild(kv);
    if(rel.length){var wr=el('p','agwarn');wr.appendChild(el('span','f','!'));wr.appendChild(document.createTextNode(' ran with '+rel.join(', ')));bd.appendChild(wr)}
    if(i===top.length-1&&A.length>top.length)bd.appendChild(el('p','agnote','The '+top.length+' biggest of '+A.length+' sessions this day, by tokens.'));
    c.appendChild(bd);c.addEventListener('pointerdown',function(e){e.stopPropagation()});c.style.opacity=0;surf.appendChild(c);
    setTimeout(function(){c.classList.add('flow');c.style.opacity=1},40+i*45);x+=COLW});return x}
function fmtN(n){return n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(n>=1e4?0:1)+'k':String(Math.round(n))}
// one day, inspected in place: what it used (tokens by model, as the agents report them), then each session, cascading down and a little to the right
function setOpen(label,on){OPEN=OPEN.filter(function(l){return l!==label});SHUT=SHUT.filter(function(l){return l!==label});if(on)OPEN.push(label);else SHUT.push(label);try{sessionStorage.setItem('iolin-open',JSON.stringify(OPEN));sessionStorage.setItem('iolin-shut',JSON.stringify(SHUT));sessionStorage.setItem('iolin-goto',label);sessionStorage.setItem('iolin-cam',JSON.stringify({cam:cam,cur:cur}))}catch(e){}document.body.classList.add('out');setTimeout(function(){location.reload()},140)}
window.__expand=function(i){setOpen(cols[i].label,true)};
function setIns(label,on){INS=INS.filter(function(l){return l!==label});if(on)INS.push(label);try{sessionStorage.setItem('iolin-ins',JSON.stringify(INS))}catch(e){}setOpen(label,true)}
cols.forEach(function(col,ci){
  col.x=x;col.coll=!col.none&&(ci===lastRun?SHUT.indexOf(col.label)>=0:OPEN.indexOf(col.label)<0);
  var dh=el('div','day'+(col.none?' none':''),col.label);col.el=dh;dh.appendChild(el('span',null,col.sub));dh.style.left=x+'px';dh.style.top='0px';surf.appendChild(dh);
  var t=el('div','tickm');t.style.left=x+'px';t.style.top=(LANE-5)+'px';surf.appendChild(t);
  if(col.none){x+=150;return}
  var ar=el('button','dar');ar.type='button';ar.innerHTML=ICON.ex;ar.setAttribute('aria-expanded',!col.coll);ar.setAttribute('aria-label',(col.coll?'Open ':'Close ')+col.label);ar.title=col.coll?'Show this day\u2019s cards':'Close this day';
  ar.addEventListener('pointerdown',function(e){e.stopPropagation()});ar.addEventListener('click',function(e){e.stopPropagation();ar.setAttribute('aria-expanded',col.coll);setTimeout(function(){setOpen(col.label,col.coll)},180)});
  dh.insertBefore(ar,dh.firstChild);
  if(col.coll){
    var pc=0,cc=0;col.list.forEach(function(s){s.checks.forEach(function(c){cc++;if(c.ok)pc++})});
    var sm=el('button','dsum'+(pc<cc?' bad':'')+(cc?'':' agonly'));sm.type='button';sm.style.left=x+'px';sm.style.top=(LANE+30)+'px';
    sm.appendChild(el('b',null,col.list.length?plural(col.list.length,'check run'):plural(col.ag.length,'agent session')));sm.appendChild(el('span',null,(cc?pc+' of '+cc+' checks passed':'no checks')+(col.ag&&col.ag.length&&col.list.length?' \u00B7 '+plural(col.ag.length,'agent session'):'')));
    var ul=el('ul');col.list.slice(-4).forEach(function(s){var ok=s.checks.every(function(c){return c.ok});var li=el('li',ok?'':'f');li.appendChild(el('i'));
      li.appendChild(document.createTextNode(new Date(s.at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})+' · '+(s.title||(ok?'All passed':'A check failed'))));ul.appendChild(li)});
    if(col.list.length>4)ul.appendChild(el('li','more','and '+(col.list.length-4)+' more'));
    sm.appendChild(ul);sm.appendChild(el('em',null,'Show runs'));sm.addEventListener('pointerdown',function(e){e.stopPropagation()});sm.addEventListener('click',function(){setOpen(col.label,true)});
    surf.appendChild(sm);x+=COLW;col.w=290;return}
  if(col.ag&&col.ag.length){agCard(col.ag,x,col.label);x+=COLW;if(INS.indexOf(col.label)>=0)x=agCols(col.ag,x)}
  col.list.forEach(function(s){
    SLOTS.push(x);SLOTAT[x]=s.at;ATX[s.at]=x;
    var ok=s.checks.every(function(c){return c.ok});
    var h=el('div','sess'+(ok?'':' bad')+(s.kind==='live'?' live':''));h.style.left=x+'px';h.style.top=(LANE+30)+'px';
    var tm=function(t){return new Date(t).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})},many=s.runs&&s.runs.length>1;
    h.appendChild(el('span','dotm'));h.appendChild(document.createTextNode(many?tm(s.runs[0])+' \u2013 '+tm(s.runs[s.runs.length-1])+' \u00B7 '+s.runs.length+' runs':tm(s.at)+(s.kind==='live'?' · live call':'')));
    h.appendChild(el('b',null,(s.title||(ok?'All checks passed':'A check failed'))+(many?' \u00D7'+s.runs.length:'')));if(many)h.title=s.runs.map(tm).join(', ');
    var c0=el('div',null,'$ '+String(s.cmd).trim());c0.style.cssText='font:400 12px/1.4 ui-monospace,Menlo,monospace;margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis';c0.title=String(s.cmd).trim();h.appendChild(c0);
    surf.appendChild(h);
    var y=LANE+TOP;
    // one report card per run, like the enterprise report slip: a row per check with its verdict pill; tap a row for its lines
    (function(){var id=s.at+'|0',VV=function(c){return c.v||(c.ok?'PASS':'FAIL')},fails=s.checks.filter(function(c){return VV(c)==='FAIL'}).length,abst=s.checks.filter(function(c){return VV(c)==='ABSTAIN'}).length,pend=s.checks.every(function(c){return VV(c)==='PENDING'}),tam=s.checks.some(function(c){return c.tamper});
      var card=el('div','card rpt'+(fails?' bad':abst?' abst':pend?' pend':'')+(tam?' tamper':'')+(s.kind==='live'?' live':'')+(s.kind==='chain'?' chain':''));
      var p=pos[id]&&pos[id].col?pos[id]:{y:y};card._dx=x;card._col=p.col;card._x=x;card._y=p.y;card.style.transform='translate('+x+'px,'+p.y+'px)';card.dataset.id=id;
      var bar=el('div','bar'),mvb=el('span','ib mv');mvb.innerHTML=ICON.mv;mvb.setAttribute('aria-hidden','true');bar.appendChild(mvb);
      bar.appendChild(el('span','st',fails?'✗ '+fails+' FAIL':abst?'? ABSTAIN':pend?'\u2026 NOT CHECKED YET':'✓ '+(s.checks.length>1?'ALL PASS':'PASS')));if(tam||s.kind==='live')bar.appendChild(el('span','tag',tam?'TAMPER TEST':'LIVE'));
      var fo=el('button','ib');fo.type='button';fo.innerHTML=ICON.fo;fo.title='Center this card';fo.addEventListener('click',function(){centerOn(card._x,card._y,card.offsetWidth)});bar.appendChild(fo);card.appendChild(bar);
      var R=s.reads||(function(){var c=String(s.cmd),m=c.match(/call (\w+)/);if(s.kind==='live'&&m)return {where:'iolin API',what:[m[1]+(/--example/.test(c)?' (kit example)':'')]};
        var f=c.match(/verify\s+(\S+\.json)/);if(f)return {where:shortPath(f[1].indexOf('/')>=0?f[1].replace(/\/[^/]*$/,''):'the folder it ran in'),what:[f[1].split('/').pop()]};return {where:'kit samples',what:s.checks.map(function(k){return k.title})}})();
      var wr=el('p','rwhere');wr.appendChild(el('span','rw-k',s.kind==='live'?'sent to':s.kind==='chain'?'signed on your key':s.kind==='checked'?(R.where==='session files'?'counted from':'checked in'):s.kind==='host'?'signed by':'read'));wr.appendChild(el('b',null,R.where==='kit samples'?'kit samples':shortPath(R.where)));
      if(R.what&&R.what.length)wr.appendChild(el('span','rw-w',R.what.join(', ')));wr.title=(R.kit?R.kit+' \u00B7 ':'')+(R.what||[]).join(', ');
      var slip=el('div','rslip'),cap=el('div','rcap');cap.appendChild(el('b',null,'report'));cap.appendChild(el('span','rs-v',s.kind==='live'?'live':s.kind==='chain'?'other client':s.kind==='checked'?'every call':'offline'));if(s.runs&&s.runs.length>1)cap.appendChild(el('span','rs-v','\u00D7'+s.runs.length+' runs'));
      cap.appendChild(el('span','rs-d',new Date(s.at).toLocaleDateString([],{month:'short',day:'numeric',year:'numeric'})));slip.appendChild(cap);
      var ol=el('ol');s.checks.forEach(function(c){var v=c.v||(c.ok?'PASS':'FAIL'),li=el('li');li.dataset.v=v;var row=el('button','rrw');row.type='button';row.setAttribute('aria-expanded','false');
        row.appendChild(el('span',null,c.title+(c.tamper?' (edited on purpose)':'')));var pill=el('b','flip');pill.appendChild(el('i',null,v));row.appendChild(pill);li.appendChild(row);
        var det=el('div','rdet');det.hidden=true;det.appendChild(el('p',null,c.what));var ul=el('ul');c.lines.forEach(function(l){var x2=el('li',l[0]?'':'n');x2.appendChild(el('span',V[l[0]]||'',G[V[l[0]]]||'·'));x2.appendChild(el('span',null,l[1]));ul.appendChild(x2)});det.appendChild(ul);
        var W2=c.why||{};if(W2.culprit&&W2.culprit.length){var wc=el('div','why cul');wc.appendChild(el('h5',null,v==='ABSTAIN'?'Why it can\'t decide':'What failed'));var u2=el('ul');W2.culprit.forEach(function(l){var x3=el('li');x3.appendChild(el('span',V[l[0]]||'',G[V[l[0]]]||'·'));x3.appendChild(el('span',null,l[1]));u2.appendChild(x3)});wc.appendChild(u2);det.appendChild(wc)}
        if(W2.next&&W2.next.length){var wn=el('div','why nxt');wn.appendChild(el('h5',null,'Do next'));var o2=el('ol');W2.next.forEach(function(t){o2.appendChild(el('li',null,t))});wn.appendChild(o2);det.appendChild(wn)}
        if(W2.audit&&W2.audit.length){var wa=el('div','why aud');wa.appendChild(el('h5',null,'Audit trail'));var dl=el('dl');W2.audit.forEach(function(l){dl.appendChild(el('dt',null,l[0]));var dd=el('dd',null,l[1]);if(l[0]==='re-check'||l[0]==='request'){dd.title='Click to copy';dd.addEventListener('click',function(e){e.stopPropagation();try{navigator.clipboard.writeText(l[1])}catch(_){}})}dl.appendChild(dd)});wa.appendChild(dl);det.appendChild(wa)}
        li.appendChild(det);
        row.addEventListener('click',function(){var on=det.hidden;det.hidden=!on;row.setAttribute('aria-expanded',on);reflow(card._x)});ol.appendChild(li)});
      var sq=el('div','sq');s.checks.forEach(function(c){var vv=c.v||(c.ok?'PASS':'FAIL'),b=el('i',vv==='PASS'?'p':vv==='ABSTAIN'?'a':'f',vv==='PASS'?'\u2713':vv==='ABSTAIN'?'?':'\u2717');b.title=c.title+': '+vv;b.setAttribute('aria-label',b.title);sq.appendChild(b)});
      sq.setAttribute('role','button');sq.tabIndex=0;sq.addEventListener('click',function(e){e.stopPropagation();cam.z=readZ();centerOn(card._x,card._y,card.offsetWidth)});sq.addEventListener('keydown',function(e){if(e.key==='Enter')sq.click()});card.appendChild(sq);
      slip.appendChild(ol);var bd=el('div','body');bd.appendChild(wr);bd.appendChild(slip);
      var fw=s.checks.filter(function(c){return c.why&&c.why.culprit&&c.why.culprit.length})[0];if(fw){var cl=el('div','rcul');cl.appendChild(el('b',null,'Culprit'));cl.appendChild(el('span',null,fw.why.culprit[0][1]));if(fw.why.next&&fw.why.next[0]){cl.appendChild(el('b',null,'Next'));cl.appendChild(el('span',null,fw.why.next[0]))}bd.appendChild(cl)}card.appendChild(bd);surf.appendChild(card);
      y+=card.offsetHeight+16;maxH=Math.max(maxH,y);drag(card)})();
    x+=COLW;
  });
  col.w=x-col.x;
  x+=GAP;
});
// Live: coding agents running here (terminal, folder, ports), iolin runs, local servers, then the last 15 minutes
var LX=x,lc=el('div','livecol');lc.style.left=LX+'px';lc.style.top='0px';var lh=el('h3');lh.appendChild(el('span','pulse'));lh.appendChild(document.createTextNode('Live now'));lc.appendChild(lh);
var lsub=el('div');lsub.style.cssText='font:400 12px/1.3 Helvetica Neue,Arial,sans-serif;color:var(--muted);margin-top:4px';lc.appendChild(lsub);
var lgrid=el('div','lgrid');lgrid.style.marginTop=(LANE+30-40)+'px';var lbox=el('div');var gcol=el('div','gcol');var mbox=el('div');gcol.appendChild(mbox);gcol.appendChild(el('h4',null,'Guardrails · live'));   /* Monitor sits above the guardrails */var gbox=el('div');gcol.appendChild(gbox);var kcol=el('div','gcol kcol');kcol.hidden=true;var kh=el('h4',null,'Knowledge base · today');kcol.appendChild(kh);var kbox=el('div','kgb');kcol.appendChild(kbox);   /* its own column, right of Monitor */lgrid.appendChild(lbox);lgrid.appendChild(gcol);lgrid.appendChild(kcol);lc.appendChild(lgrid);
var gSig='';function fillGuard(G){if(G)window.__guard=G;var sig=JSON.stringify(window.__guard||D.guard||null)+'|'+((window.__w||{}).apps||[]).length;if(sig===gSig)return;gSig=sig;gbox.textContent='';guardCard(0,D.agents||[],gbox)}   // redrawn only when the figures change, so an open row stays open
function dur(s){return s<3600?Math.max(1,Math.round(s/60))+' min':s<86400?Math.floor(s/3600)+' h '+Math.round(s%3600/60)+' min':Math.floor(s/86400)+' d '+Math.floor(s%86400/3600)+' h'}
function plinks(list){var w=el('div','pl');list.forEach(function(p){var a=el('a',null,':'+p.port+' '+p.proc);a.href='http://127.0.0.1:'+p.port+'/';a.target='_blank';a.rel='noopener noreferrer';a.title=(p.local?'This computer only':'Open to your network')+' · pid '+p.pid;w.appendChild(a)});return w}
var prevKeys=null,gone=[],lastOk=D.serve?Date.now():0,firstSeen={};
function keyOf(kind,x){return kind+':'+(x.pid||x.port||x.name)}
function patchToday(T){if(!T)return;Object.keys(T).forEach(function(a){var t=T[a],ti=a+' today: '+t.calls.toLocaleString()+' calls in '+t.sessions+' session'+(t.sessions===1?'':'s'),cm='$ '+a+' · '+t.calls+' calls in '+t.sessions+' sessions';
  [].forEach.call(document.querySelectorAll('.sess b,.sess div,.sess code,.sess span'),function(e){if(e.children.length)return;var x=e.textContent;if(x.indexOf(a+' today:')===0&&x!==ti)e.textContent=ti;else if(x.indexOf('$ '+a+' · ')===0&&x!==cm)e.textContent=cm})})}   // today's counts move without a reload
(function(){   /* hover cards: any element with a title shows a styled card at once (instead of the browser's slow plain tooltip) */
  var tip=null,cur=null;function mk(){tip=document.createElement('div');tip.className='btip';tip.hidden=true;document.body.appendChild(tip)}
  function show(e){if(!tip)mk();var t=e.getAttribute('data-tip');if(!t)return;cur=e;tip.textContent='';t.split('\n').forEach(function(l,i){var d=document.createElement(i?'i':'b');d.textContent=l;tip.appendChild(d)});tip.hidden=false;
    var r=e.getBoundingClientRect(),w=tip.offsetWidth,h=tip.offsetHeight,x=Math.max(8,Math.min(r.left+r.width/2-w/2,innerWidth-w-8)),y=r.top-h-8;if(y<8)y=r.bottom+8;tip.style.left=x+'px';tip.style.top=y+'px'}
  function hide(){if(tip)tip.hidden=true;cur=null}
  document.addEventListener('mouseover',function(ev){if(matchMedia('(hover:none)').matches)return;var e=ev.target&&ev.target.closest?ev.target.closest('[title],[data-tip]'):null;if(!e||e.closest('.kgg'))return;
    if(e.hasAttribute('title')){var t=e.getAttribute('title');if(t)e.setAttribute('data-tip',t);e.removeAttribute('title')}if(e!==cur)show(e)});
  document.addEventListener('mouseout',function(ev){if(cur&&(!ev.relatedTarget||!cur.contains(ev.relatedTarget)))hide()});
  addEventListener('scroll',hide,true);addEventListener('pointerdown',hide,true);document.addEventListener('keydown',function(e){if(e.key==='Escape')hide()})})();
var KG={W:300,H:250,R:96,TILT:.42,g:null,raf:0,cur:null,pin:false,t0:0};
var KC={S:{healthy:'#7FC8A0',saturated:'#E6BC5C',stale:'#E6BC5C',broken:'#E58474'},H:'#F4EFE6',F:'#9DBBFF',D:'#F0A07E',P:{open:'#7FD6A4',done:'#8A8F98'},X:'#E58474'};
function kgColor(n){var c=KC[n.k];return typeof c==='string'?c:((c&&c[n.v])||'#9DBBFF')}
function kgShell(n,rad,ph){var o=[];for(var i=0;i<n;i++){var y=n<2?0:(-1+2*i/(n-1))*.82,r=Math.sqrt(1-y*y),a=i*2.39996+ph;o.push({x:Math.cos(a)*r*rad,y:y*rad,z:Math.sin(a)*r*rad})}return o}
function kgGraph(G0){var W=KG.W,H=KG.H,CX=W/2,CY=H/2+10,R=KG.R,cT=Math.cos(KG.TILT),sT=Math.sin(KG.TILT),RMq=window.matchMedia?matchMedia('(prefers-reduced-motion: reduce)'):{matches:false},NS='http://www.w3.org/2000/svg';
  var N=G0.nodes,E=G0.edges,pos=[],by={};N.forEach(function(n,i){(by[n.k]=by[n.k]||[]).push(i)});
  [['H',0,0],['D',.38,1.2],['F',.62,2.3],['S',.92,.4],['P',.78,3.1],['X',1.02,4.2]].forEach(function(q){var L=by[q[0]]||[],P=kgShell(L.length,R*q[1],q[2]);L.forEach(function(i,j){pos[i]=P[j]})});
  var g=el('div','kgg');g.setAttribute('role','group');g.setAttribute('aria-label','Knowledge base: '+N.length+' nodes, sources, kinds of entry, departments, proposals and freshness problems; drag to turn');
  var svg=document.createElementNS(NS,'svg');svg.setAttribute('viewBox','0 0 '+W+' '+H);svg.setAttribute('aria-hidden','true');g.appendChild(svg);
  var cap=el('p','kgg-cap');var c1=el('span');var nb=el('b',null,'0');c1.appendChild(nb);c1.appendChild(document.createTextNode(' added in 24 h'));cap.appendChild(c1);cap.appendChild(el('span',null,N.length+' nodes · drag'));g.appendChild(cap);
  var tip=el('div','kgg-tip');tip.hidden=true;g.appendChild(tip);
  var S={th:.6,drag:null,moved:false,hold:false,on:-1,b:[],vis:true},bub=[];for(var k=0;k<7;k++)bub.push({x:20+((k*97)%260),o:k*37,v:6+(k%3)*3,r:(1+(k%3)*.6).toFixed(1)});
  function proj(p){var ct=Math.cos(S.th),st=Math.sin(S.th),x1=p.x*ct+p.z*st,z1=-p.x*st+p.z*ct;return {x:CX+x1,y:CY+p.y*cT-z1*sT,d:p.y*sT+z1*cT}}
  function f(v){return v.toFixed(1)}
  function render(t){var T=function(d){return Math.max(0,Math.min(1,(d+R)/(2*R)))},P=pos.map(function(p,i){var q=proj(p);if(!RMq.matches){q.y+=Math.sin(t*.7+i*1.3)*2;q.x+=Math.sin(t*.35+i*2.1)*1.4}return q}),s='';
    E.forEach(function(e){var a=P[e[0]],b=P[e[1]];if(!a||!b)return;s+='<line class="kgg-e'+(e[2]?' x':'')+'" x1="'+f(a.x)+'" y1="'+f(a.y)+'" x2="'+f(b.x)+'" y2="'+f(b.y)+'" style="opacity:'+((e[2]?.08:.12)+T((a.d+b.d)/2)*(e[2]?.22:.4)).toFixed(2)+'"/>'});
    if(!RMq.matches)bub.forEach(function(b){var y=H+10-((t*b.v+b.o)%(H+30));s+='<circle class="kgg-bub" cx="'+f(b.x+Math.sin(t*1.3+b.o)*3)+'" cy="'+f(y)+'" r="'+b.r+'" style="opacity:'+Math.min(1,(y/H)*1.2).toFixed(2)+'"/>'});
    P.map(function(p,i){return i}).sort(function(a,b){return P[a].d-P[b].d}).forEach(function(i){var p=P[i],n=N[i],tt=T(p.d),r=(n.k==='H'?7:n.k==='D'?5:n.k==='X'?3.2:3.8)+tt*3,op=.3+tt*.7,c=kgColor(n);
      if(S.on===i){r+=1.5;op=1;s+='<circle class="kgg-ring" cx="'+f(p.x)+'" cy="'+f(p.y)+'" r="'+f(r+5)+'" style="--c:'+c+';stroke:'+c+'"/>'}
      s+='<circle class="kgg-dot" cx="'+f(p.x)+'" cy="'+f(p.y)+'" r="'+f(r)+'" style="--c:'+c+';fill:'+c+';opacity:'+op.toFixed(2)+'"/>'});
    svg.innerHTML=s;   /* numbers and fixed class names only; labels live in the buttons and the tooltip (textContent) */
    S.b.forEach(function(b,i){var p=P[i];b.style.left=(p.x/W*100).toFixed(2)+'%';b.style.top=(p.y/H*100).toFixed(2)+'%';b.style.zIndex=String(Math.round(p.d+R+1))});if(KG.cur)place(KG.cur)}
  function place(b){if(tip.hidden)return;var br=g.getBoundingClientRect(),nr=b.getBoundingClientRect(),tw=tip.offsetWidth,th=tip.offsetHeight,cx=nr.left+nr.width/2-br.left,top=nr.top-br.top-th-4;if(top<30)top=nr.bottom-br.top+4;
    tip.style.left=Math.max(8,Math.min(cx-tw/2,br.width-tw-8))+'px';tip.style.top=top+'px'}
  function show(b){var i=+b.getAttribute('data-i'),n=N[i];KG.cur=b;tip.textContent=n.n;tip.appendChild(el('i',null,n.t+(n.k==='P'?' · click to open on the desk':'')));tip.style.setProperty('--c',kgColor(n));tip.hidden=false;S.on=i;render(now())}
  function hide(){KG.cur=null;KG.pin=false;tip.hidden=true;S.on=-1;render(now())}
  N.forEach(function(n,i){var b=el('button','kgg-b');b.type='button';b.setAttribute('data-i',i);b.setAttribute('aria-label',n.n+' · '+n.t);g.appendChild(b);S.b.push(b);
    b.addEventListener('mouseenter',function(){if(!KG.pin&&!S.moved)show(b)});b.addEventListener('mouseleave',function(){if(!KG.pin)hide()});b.addEventListener('focus',function(){show(b)});b.addEventListener('blur',function(){if(KG.cur===b)hide()});
    b.addEventListener('click',function(e){e.stopPropagation();if(S.moved){S.moved=false;return}if(n.k==='P'&&n.id){window.open('/api/kg/desk?id='+encodeURIComponent(n.id)+'&t='+encodeURIComponent(TOK),'_blank','noopener');return}if(KG.cur===b&&KG.pin){hide();return}show(b);KG.pin=true})});
  g.addEventListener('pointerdown',function(e){e.stopPropagation();if(e.button>0)return;S.drag={x:e.clientX,th:S.th};S.moved=false});   /* the board doesn't pan from the graph */
  g.addEventListener('pointerenter',function(e){if(e.pointerType==='mouse')S.hold=true});g.addEventListener('pointerleave',function(e){if(e.pointerType==='mouse')S.hold=false});
  addEventListener('pointermove',function(e){if(!S.drag)return;var dx=e.clientX-S.drag.x;if(!S.moved&&Math.abs(dx)>5){S.moved=true;g.classList.add('drag')}if(S.moved){S.th=S.drag.th+dx*.01;render(now())}});
  addEventListener('pointerup',function(){if(S.drag){S.drag=null;g.classList.remove('drag');setTimeout(function(){S.moved=false},0)}});
  function now(){return (performance.now()-KG.t0)/1000}
  if(!KG.t0)KG.t0=performance.now();var last=0;
  function tick(ts){if(!g.isConnected){KG.raf=0;return}var dt=last?Math.min(50,ts-last):16;last=ts;
    if(!document.hidden&&S.vis&&!RMq.matches){if(!S.drag&&!S.hold&&!KG.cur)S.th+=.0022*dt/16;render(now())}
    KG.raf=setTimeout(function(){requestAnimationFrame(tick)},33)}   /* ~30 fps while shown */
  if(window.IntersectionObserver)new IntersectionObserver(function(es){es.forEach(function(e){S.vis=e.isIntersecting})}).observe(g);
  render(0);if(KG.raf)clearTimeout(KG.raf);requestAnimationFrame(tick);
  var tot=G0.day24||0,st0=performance.now();(function up(){var k=Math.min(1,(performance.now()-st0)/900),v=Math.round(tot*(1-Math.pow(1-k,3)));nb.textContent=v.toLocaleString();if(k<1&&!RMq.matches)requestAnimationFrame(up);else nb.textContent=tot.toLocaleString()})();   /* odometer count-up */
  var key=el('p','kgg-key');[['#7FC8A0','sources'],['#9DBBFF','kinds of entry'],['#F0A07E','departments'],['#7FD6A4','proposals'],['#E58474','problems']].forEach(function(q){var s=el('span',null,q[1]);s.style.setProperty('--c',q[0]);key.appendChild(s)});
  var wrap=el('div');wrap.appendChild(g);wrap.appendChild(key);return wrap}
var kSig='';function fillKg(K){K=K||D.kg||null;var sig=JSON.stringify(K);if(sig===kSig)return;kSig=sig;kbox.textContent='';kcol.hidden=!K;lgrid.classList.toggle('haskg',!!K);if(!K)return;
  if(K.graph&&K.graph.nodes&&K.graph.nodes.length){var gsig=JSON.stringify(K.graph);if(gsig!==KG.sig){KG.sig=gsig;if(KG.g&&KG.g.parentNode)KG.g.parentNode.removeChild(KG.g);KG.g=kgGraph(K.graph)}kcol.insertBefore(KG.g,kbox)}
  var rows=K.rows||[],pr=K.problems||[],nP=rows.length||pr.length,hd=el('div','kgh');hd.appendChild(el('span',null,'Freshness'));hd.appendChild(el('b','kgn'+(nP?' bad':''),nP?nP+' to fix':'all fresh'));kbox.appendChild(hd);
  var ix=0;function stag(e){e.style.setProperty('--d',(ix++*45)+'ms');return e}   /* stagger: rows arrive one after another */
  rows.forEach(function(r){var w=stag(el('div','kgr s-'+r.sev));w.title=r.detail||'';w.appendChild(el('i','kgd'));var t=el('span','kgrt',r.name);w.appendChild(t);w.appendChild(el('span','kgpill',r.badge));kbox.appendChild(w)});
  if(!rows.length)pr.slice(0,2).forEach(function(t){kbox.appendChild(stag(el('p','kgi',t)))});
  var props=K.proposals||[];if(props.length){var h2=el('div','kgh');h2.appendChild(el('span',null,'Proposals'));h2.appendChild(el('b','kgn',(K.open||0)+' waiting on you'));kbox.appendChild(h2)}
  var DEPT={ui:['UI','#9DBBFF'],feature:['Feature','#F0A07E'],outreach:['Outreach','#7FD6A4'],infra:['Infra','#E6BC5C']};
  props.forEach(function(x){var rule=String(x.id||'').split('-')[1]||'',dp=DEPT[rule]||[rule,'#9DBBFF'],a=stag(el('div','kgp'));
    a.title=(x.found||x.title||'')+'\nStart: approve and open Claude Code on it · Desk: the full card';var chip=el('span','kgc',dp[0]);chip.style.setProperty('--c',dp[1]);a.appendChild(chip);
    a.appendChild(el('span','kgpt',String(x.title||'').replace(/^(UI|Infra|Feature watch|Outreach angle):\s*/,'').replace(/\s*\(unverified cause\)$/,'')));
    var act=el('span','kgact');
    if(K.can_start&&x.status==='open'){var go=el('button','kgbtn',"Start");go.type='button';go.title='Approve this card and open Claude Code in the right workspace on it';
      go.addEventListener('click',function(e){e.stopPropagation();go.disabled=true;go.textContent='Starting\u2026';fetch('/api/kg/start',{method:'POST',headers:{'Content-Type':'application/json','X-Iolin-Token':TOK},body:JSON.stringify({id:x.id})}).then(function(r){return r.json().then(function(j){go.textContent=r.ok?'Started':(j.error?'Not started':'Error');go.title=j.error||j.ran||'';if(!r.ok)setTimeout(function(){go.textContent='Start';go.disabled=false},3000)})}).catch(function(){go.textContent='Start';go.disabled=false})});act.appendChild(go)}
    else if(x.status!=='open')act.appendChild(el('span','kga',x.status));
    var dk=el('a','kgdesk','Desk');dk.href='/api/kg/desk?id='+encodeURIComponent(x.id)+'&t='+encodeURIComponent(TOK);dk.target='_blank';dk.rel='noopener noreferrer';dk.title='Open this card on the review desk';act.appendChild(dk);
    a.appendChild(act);kbox.appendChild(a)})}   /* local knowledge base: shown only when it exists on this computer */
function fillLive(W,runs){window.__w=W;try{fillGuard(W&&W.guard)}catch(e){}try{fillKg(W&&W.kg)}catch(e){window.__kgErr=String(e&&e.stack||e)}try{patchToday(W&&W.today)}catch(e){}
  lbox.textContent='';var n=0,now={};
  function card(cls,k,title){now[k]=1;var isNew=prevKeys&&!prevKeys[k];if(isNew)firstSeen[k]=Date.now();var c=el('div','lv '+cls+(isNew?' new':''));var b=el('b',null,title);
    if(firstSeen[k]&&Date.now()-firstSeen[k]<30000)b.appendChild(el('span','tg','STARTED'));c.appendChild(b);return c}
  if(!D.serve){var age=W&&W.at?(Date.now()-new Date(W.at))/1000:1e9,sb=el('div','snapb'+(age>300?' old':''));
    sb.appendChild(document.createTextNode((W&&W.at?'Snapshot from '+new Date(W.at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})+'. ':'No live data in this file. ')+'For live updates every 3 seconds, run '));sb.appendChild(el('code',null,'python3 iolin.py bridge'));lbox.appendChild(sb)}
  // Monitor (above the guardrails): the API commands from the site, each lit when a signed answer for it comes back today (any client: the kit, curl, MCP)
  var RUNS=(W&&W.ran)||[],CMDS=[['gates','Release gate','/v1/forwardtrain/gates'],['pretrain','Training data checks','/v1/pretrain/checks'],['intratrain','Checkpoint scores','/v1/intratrain/checkpoints'],['agents','Agent scores','/v1/agents/scores'],['otel','Production traces','/v1/otel/v1/traces'],['threads','Metered agent use','/v1/threads/use']];
  var now0=Date.now(),monSig=JSON.stringify([RUNS,W&&W.week,CMDS.map(function(c){return (window.__sentT&&window.__sentT[c[0]]||0)>now0}),!!D.serve]);   // redraw the Monitor only when something in it changed: no flicker, hover and focus stay put
  if(!(D.serve||RUNS.length))mbox.textContent='';
  if((D.serve||RUNS.length)&&!(monSig===window.__monSig&&mbox.firstChild)){window.__monSig=monSig;mbox.textContent='';var rc=el('div','ryc'),rh=el('div','eh');rh.appendChild(el('span',null,'Monitor'));var lit=CMDS.filter(function(c){return RUNS.some(function(r){return r.ep===c[2]})}).length;rh.appendChild(el('b',null,lit+' of '+CMDS.length+' today'));rc.appendChild(rh);
    var WK=W&&W.week;if(WK&&WK.by){var mx=1,tn=0,tf=0;CMDS.forEach(function(c){(WK.by[c[2]]||[]).forEach(function(d){mx=Math.max(mx,d.n);tn+=d.n;tf+=d.f})});
      var wg=el('div','ryw');wg.setAttribute('aria-label','Signed calls per command, last 7 days');var wh=el('div','rywh');wh.appendChild(el('span',null,'Last 7 days'));var whb=el('b',null,tn.toLocaleString()+' call'+(tn===1?'':'s'));if(tf){whb.appendChild(document.createTextNode(' \u00B7 '));whb.appendChild(el('span','rywf',tf+' fail'))}wh.appendChild(whb);wg.appendChild(wh);
      CMDS.forEach(function(c){var r=el('div','rywr');r.appendChild(el('span','rywl',c[1]));(WK.by[c[2]]||[]).forEach(function(d,i){var q=el('i',d.f&&d.f>=d.n?'f':d.f?'m':d.n?'p':'');if(d.n)q.style.setProperty('--a',String(Math.round(40+60*d.n/mx))+'%');if(d.f&&d.f<d.n)q.style.setProperty('--fr',Math.round(100*d.f/d.n)+'%');q.style.setProperty('--d',(i*35)+'ms');if(i===6)q.classList.add('td');q.title=c[1]+' \u00B7 '+WK.days[i]+': '+d.n+' call'+(d.n===1?'':'s')+(d.f?', '+d.f+' fail':'');r.appendChild(q)});wg.appendChild(r)});
      var dr=el('div','rywr rywd');dr.appendChild(el('span','rywl',''));WK.days.forEach(function(dd,i){dr.appendChild(el('span',null,i===6?'today':new Date(dd+'T12:00').toLocaleDateString([],{weekday:'narrow'})))});wg.appendChild(dr);rc.appendChild(wg)}
    var KGW=(W&&W.kg)||D.kg,ROWS=CMDS.slice();if(KGW&&D.serve)ROWS.push(['kg','Knowledge base freshness','kg']);
    if(KGW){var nfx=(KGW.rows||KGW.problems||[]).length;RUNS=RUNS.filter(function(x){return x.ep!=='kg'}).concat(KGW.at?[{ep:'kg',at:KGW.at,v:nfx?'ABSTAIN':'PASS',kgn:nfx}]:[])}
    window.__seenRun=window.__seenRun||{};var newRun='';ROWS.forEach(function(c){var r=RUNS.filter(function(x){return x.ep===c[2]})[0],row=el('div','ryr'+(r?' ran':''));
      window.__flashT=window.__flashT||{};if(r&&window.__seenRun[c[2]]!==undefined&&window.__seenRun[c[2]]!==r.at){window.__flashT[c[2]]=Date.now()+12000;newRun=c[1]+' '+(r.v||'')}var fl=(window.__flashT[c[2]]||0)-Date.now();if(fl>0){row.classList.add('flash');setTimeout(function(){row.classList.remove('flash')},fl)}   /* the column redraws every 3 s: keep the flash for 12 s */if(window.__seenRun[c[2]]===undefined)window.__seenRun[c[2]]=r?r.at:'';else if(r)window.__seenRun[c[2]]=r.at;
      var WHAT={gates:'Release gate: holds a candidate model to your bar (accuracy, injection, regression) before it ships',pretrain:'Training data checks: leakage, duplicates and label noise before training',intratrain:'Checkpoint scores: is each checkpoint better than the last, within its interval',agents:'Agent scores: tool-use success and refusals across your agent runs',otel:'Production traces: your OTel spans checked against your bar while you run',threads:'Metered agent use: each use signed, plus thread reads',kg:'Knowledge base freshness: every source, output and intake step, and what needs fixing'};
      row.title=(WHAT[c[0]]||c[1])+'\n'+(c[2]!=='kg'?'Endpoint '+c[2]+'\n':'')+(r?'Last: '+(r.v||'ran')+' at '+new Date(r.at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})+(c[0]!=='kg'?' · signed receipt saved':''):'Not run today')+'\nSend runs: '+(c[0]==='kg'?'python3 kg_freshness.py':'iolin call '+c[0]+' --example');
      var vv=r?String(r.v||'').toUpperCase():'',vk=vv==='FAIL'?'fail':vv==='ABSTAIN'?'abst':vv==='PASS'?'pass':'none';row.classList.add('v-'+vk);   /* the same verdict header as the cards on the left */
      var hh=el('div','ryh');hh.appendChild(el('span','st',vk==='fail'?'✗ FAIL':vk==='abst'?'? ABSTAIN':vk==='pass'?'✓ PASS':r?'… RAN':'… NOT RUN TODAY'));
      if(r)hh.appendChild(el('span','tm',new Date(r.at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})));row.appendChild(hh);
      var tx=el('div','ryt');tx.appendChild(el('b',null,c[1]));var cmd=c[0]==='kg'?'python3 kg_freshness.py':'iolin call '+c[0]+' --example';tx.appendChild(el('code',null,cmd));row.appendChild(tx);
      var st=el('span','rys',r?(c[0]==='kg'?(r.kgn?r.kgn+' to fix · graph redrawn':'every source fresh'):'receipt saved'):'not run today');row.appendChild(st);
      window.__sentT=window.__sentT||{};var sent=(window.__sentT[c[0]]||0)>Date.now()&&!(r&&new Date(r.at).getTime()>(window.__sentT[c[0]]-45000));
      var cp=el('button','ryb'+(sent?' sending':''),D.serve?(sent?'Running\u2026':'Send'):'Copy');cp.type='button';cp.title=D.serve?'Opens Terminal and runs: '+cmd:'Copy: '+cmd;
      cp.addEventListener('click',function(){if(!D.serve){try{navigator.clipboard.writeText(cmd).then(function(){cp.textContent='Copied';setTimeout(function(){cp.textContent='Copy'},1200)})}catch(e){}return}
        cp.disabled=true;cp.textContent='Opening\u2026';window.__sentT[c[0]]=Date.now()+45000;/* set now: the column redraws every 3 s, so the next button already reads Running */fetch('/api/run',{method:'POST',headers:{'Content-Type':'application/json','X-Iolin-Token':TOK},body:JSON.stringify({cmd:c[0],look:termLook()})}).then(function(x){return x.json().then(function(j){
          if(x.ok){window.__sentT[c[0]]=Date.now()+45000;cp.textContent='Running\u2026';cp.classList.add('sending')}else{if(j.copy){try{navigator.clipboard.writeText(j.copy)}catch(e){}}window.__sentT[c[0]]=0;cp.textContent=j.copy?'Copied':'Not sent';cp.title=j.error||'';setTimeout(function(){cp.textContent='Send';cp.disabled=false},2500)}})}).catch(function(){window.__sentT[c[0]]=0;cp.textContent='Not sent';setTimeout(function(){cp.textContent='Send';cp.disabled=false},2500)})});row.appendChild(cp);rc.appendChild(row)});
    rc.appendChild(el('div','ryn',D.serve?'Send opens Terminal and runs it on your key. A curl from the site works too: its row lights up here when the signed answer comes back.':'Run one in your terminal, or the curl from the site: its row lights up here when the signed answer comes back.'));mbox.appendChild(rc);
    if(newRun){var ch=window.__chips;if(ch&&ch.length&&!document.hidden)ch[ch.length-1].click();var t0=document.title;document.title='\u25CF '+newRun.trim()+' \u00B7 receipt saved';clearTimeout(window.__tt);window.__tt=setTimeout(function(){document.title=t0.replace(/^\u25CF .*$/,'iolin | io threads')},15000)}}
  // today's code edits by workspace, coloured to match the agent cards below
  var ED=(W&&W.edits)||null,PAL=['#8FA8F0','#7FD6A4','#F2C46D','#F08A80','#C29BFF','#5FC9D6','#FF9FCB','#B8C77A'],WS=ED?ED.ws.slice(0,7):[],wcol=function(f){if(!f)return null;var best=-1,bl=-1;for(var i=0;i<WS.length;i++){var w=WS[i].cwd;if(f===w)return PAL[i];if(w!=='~'&&f.indexOf(w+'/')===0&&w.length>bl){best=i;bl=w.length}}return best>=0?PAL[best]:null};   // exact folder first, then the closest enclosing workspace
  if(ED&&ED.total){var ec=el('div','edc'),eh=el('div','eh');eh.appendChild(el('span',null,'Code edits today'));eh.appendChild(el('b',null,ED.total.toLocaleString()));ec.appendChild(eh);
    var rest=ED.ws.slice(7),mx=1;for(var q=0;q<24;q++){var tot=0;ED.ws.forEach(function(w){tot+=w.h[q]});mx=Math.max(mx,tot)}
    var hs=el('div','ehrs');hs.setAttribute('aria-label','Code edits by hour and workspace');var nowH=new Date().getHours();for(var q2=0;q2<24;q2++){var col=el('i',q2===nowH?'now':''),tt=[];
      WS.forEach(function(w,i){var v=w.h[q2];if(!v)return;var sg=el('s');sg.style.height=(100*v/mx)+'%';sg.style.background=PAL[i];col.appendChild(sg);tt.push(shortPath(w.cwd)+' '+v)});
      var ov=rest.reduce(function(a,w){return a+w.h[q2]},0);if(ov){var so=el('s');so.style.height=(100*ov/mx)+'%';so.style.background='var(--rule)';col.appendChild(so);tt.push('other '+ov)}
      if(col.lastChild)col.lastChild.classList.add('top');col.title=((q2%12)||12)+(q2<12?' am':' pm')+(tt.length?': '+tt.join(', '):': no edits');hs.appendChild(col)}ec.appendChild(hs);
    var hl=el('div','hrl');for(var q3=0;q3<24;q3++){hl.appendChild(el('span',q3===nowH?'now':'',q3===nowH?'now':q3%6===0?(['12a','6a','12p','6p'][q3/6]):''))}ec.appendChild(hl);
    var lg=el('div','elg elg2'),emx=Math.max.apply(null,WS.map(function(w){return w.n}).concat([1]));
    function lrow(color,name,n,title){var sp=el('span');sp.title=title;var d=el('i');d.style.background=color;sp.appendChild(d);sp.appendChild(el('em',null,name));sp.appendChild(el('b',null,String(n)));
      var br=el('u');br.style.setProperty('--w',Math.max(6,Math.round(100*n/emx))+'%');br.style.setProperty('--c',color);sp.appendChild(br);lg.appendChild(sp)}
    WS.forEach(function(w,i){lrow(PAL[i],shortPath(w.cwd).split('/').pop(),w.n,shortPath(w.cwd)+'\n'+w.n+' edit'+(w.n===1?'':'s')+' today · '+Math.round(100*w.n/Math.max(1,ED.total))+'% of all edits')});
    if(rest.length)lrow('var(--muted)','other',rest.reduce(function(a,w){return a+w.n},0),rest.length+' more workspaces')
    ec.appendChild(lg);lbox.appendChild(ec)}
  // one card per agent (all the Claude Code terminals together): a row per recent session with its workspace and last edit; tap a row for more
  if(W&&W.agents&&W.agents.length){lbox.appendChild(el('div','lvh','Coding agents'));var AG={},AO=[];W.agents.forEach(function(a){if(!AG[a.name]){AG[a.name]=[];AO.push(a.name)}AG[a.name].push(a)});
    window.__agOpen=window.__agOpen||{};var ago=function(t){var m=Math.max(0,Math.round((Date.now()/1000-t)/60));return m<1?'just now':m<60?m+' min ago':m<1440?Math.round(m/60)+' h ago':Math.round(m/1440)+' d ago'};
    AO.forEach(function(nm){var L=AG[nm];n+=L.length;var anyNew=false,c=card('ag',keyOf('a',{name:nm,folder:'',term:''}),L.length>1?nm+' \u00B7 '+L.length+' running':appName(L[0].name,L[0].term));
      L.forEach(function(a){var k=keyOf('a',a);if(prevKeys&&!prevKeys[k])firstSeen[k]=Date.now();if(firstSeen[k]&&Date.now()-firstSeen[k]<30000)anyNew=true;now[k]=1});   /* STARTED for 30 s when a new terminal joins the group */if(anyNew&&!c.querySelector('.tg'))c.firstChild.appendChild(el('span','tg','STARTED'));
      var SS=(/claude/i.test(nm)&&ED&&ED.sess)?ED.sess.slice(0,Math.max(L.length,1)):[],ul=el('ul','agl');
      var rows=SS.length?SS.map(function(x){return {k:'s'+x.id,ws:x.cwd,last:x.last,n:x.n,seen:x.seen,id:x.id}}):L.map(function(a,i){return {k:'p'+(a.pid||i),ws:a.folder,run:a.secs,term:a.term,ports:a.ports||[]}});
      rows.forEach(function(r){var li=el('li'),bt=el('button','agr');bt.type='button';var wc=wcol(r.ws);var dt=el('span','wsdot');dt.style.background=wc||'var(--muted)';bt.appendChild(dt);
        var tx=el('span','agrow-t');tx.appendChild(el('b',null,r.ws?shortPath(r.ws):'?'));tx.appendChild(el('span',null,r.last?'last edit '+r.last.file+' \u00B7 '+ago(r.last.at):r.run!=null?(function(x){return x.charAt(0).toUpperCase()+x.slice(1)})(String(r.term||'terminal'))+' \u00B7 running '+dur(r.run):'no edits today'));bt.appendChild(tx);
        bt.setAttribute('aria-expanded',window.__agOpen[r.k]?'true':'false');li.appendChild(bt);var dd=el('div','agd');dd.hidden=!window.__agOpen[r.k];
        dd.appendChild(el('div',null,r.id?(r.n+' edit'+(r.n===1?'':'s')+' today \u00B7 active '+ago(r.seen)+' \u00B7 session '+r.id):(r.term?r.term+' \u00B7 ':'')+'folder '+(r.ws?shortPath(r.ws):'?')));if(r.ports&&r.ports.length)dd.appendChild(plinks(r.ports));li.appendChild(dd);
        bt.addEventListener('click',function(){window.__agOpen[r.k]=!window.__agOpen[r.k];dd.hidden=!window.__agOpen[r.k];bt.setAttribute('aria-expanded',String(!!window.__agOpen[r.k]))});ul.appendChild(li)});
      c.appendChild(ul);
      if(SS.length){var tk='t'+nm,tb=el('button','agr agterm');tb.type='button';tb.textContent=L.length+' terminal'+(L.length>1?'s':'')+(window.__agOpen[tk]?' \u25B4':' \u25BE');var td=el('div','agd');td.hidden=!window.__agOpen[tk];
        L.forEach(function(a){var tr=el('div','agtr'),tt=el('span','agrow-t');tt.appendChild(el('b',null,shortPath(a.folder)));var tm=String(a.term||'terminal');tt.appendChild(el('span',null,tm.charAt(0).toUpperCase()+tm.slice(1)+' \u00B7 running '+dur(a.secs)));if(a.folder)tt.title=a.folder;tr.appendChild(tt);   /* the same two lines as the session rows: folder, then terminal and how long */
          if(a.ports.length){var pp=el('span','agpt');a.ports.forEach(function(p){var x=el('a',null,':'+p);x.href='http://127.0.0.1:'+p+'/';x.target='_blank';x.rel='noopener';pp.appendChild(x)});tr.appendChild(pp)}td.appendChild(tr)});
        tb.addEventListener('click',function(){window.__agOpen[tk]=!window.__agOpen[tk];td.hidden=!window.__agOpen[tk];tb.textContent=L.length+' terminal'+(L.length>1?'s':'')+(window.__agOpen[tk]?' \u25B4':' \u25BE')});c.appendChild(tb);c.appendChild(td)}
      lbox.appendChild(c)})}
  // iopearl lives here now: the iolin host on this computer, its health rows, the model probe and gate, and the guests
  var HS=W&&W.host;if(HS&&HS.up){lbox.appendChild(el('div','lvh','iolin host'));
    var hc=card('host',keyOf('h',{name:'host'}),'Host · up '+dur(HS.uptime_s||0));var sv=HS.services||{},hl=el('ul','hsv');
    Object.keys(sv).forEach(function(nm){var r=sv[nm],li=el('li'),d=el('i','hd '+(/^(up|ok|pass)/i.test(r.status)?'ok':/^(down|fail|error)/i.test(r.status)?'bad':'warn'));li.appendChild(d);li.appendChild(el('b',null,nm));li.appendChild(el('span',null,r.status+(r.summary?' · '+r.summary:'')));hl.appendChild(li)});
    hc.appendChild(hl);if(HS.policy_version)hc.appendChild(el('div','meta','policy '+HS.policy_version+(HS.offline_mode?' · offline mode':'')));lbox.appendChild(hc);
    var P2=HS.probe||{},pc=card('host',keyOf('h',{name:'probe'}),'Model probe');var vr=P2.verdict||'NOT YET',pr=el('div','hpv');var pill=el('b','hpill '+(vr==='PASS'?'ok':vr==='FAIL'?'bad':'warn'),vr);pr.appendChild(pill);
    pr.appendChild(el('span',null,(P2.n?P2.passed+' of '+P2.n+' right'+(P2.p95_ms?' · p95 '+P2.p95_ms+' ms':''):'no result yet')+' · gate '+(P2.gate||'pending')));pc.appendChild(pr);
    if(P2.reason)pc.appendChild(el('div','meta',P2.reason));if(P2.model)pc.appendChild(el('div','meta',(P2.kind?P2.kind+' · ':'')+P2.model));
    if(HS.admin){var act=el('div','hact'),run=el('button','hbtn','Run probe now');run.type='button';act.appendChild(run);
      var acc=null;if(vr==='PASS'){acc=el('button','hbtn','Accept as last-known-good');acc.type='button';act.appendChild(acc)}
      var said=el('span','hsay');act.appendChild(said);pc.appendChild(act);
      function go(path,body,b){b.disabled=true;said.textContent='working…';fetch(path,{method:'POST',headers:{'Content-Type':'application/json','X-Iolin-Token':TOK},body:JSON.stringify(body)}).then(function(r){return r.json().then(function(j){said.textContent=r.ok?'done':(j.error||j.detail||'the host said no');b.disabled=false})}).catch(function(){said.textContent='the bridge could not reach the host';b.disabled=false})}
      run.addEventListener('click',function(){go('/api/host/probe',{},run)});if(acc)acc.addEventListener('click',function(){go('/api/host/probe',{accept:true},acc)})}
    lbox.appendChild(pc);
    var gc=card('host',keyOf('h',{name:'guests'}),'Guests');var GL=HS.guests||[];
    if(GL.length){var gl=el('ul','hsv');GL.forEach(function(g){var li=el('li');li.appendChild(el('i','hd '+(g.state==='running'?'ok':'warn')));li.appendChild(el('b',null,g.template||'guest'));li.appendChild(el('span',null,(g.state||'?')+(g.size?' · '+g.size:'')+' · '+String(g.id||'').slice(0,8)));gl.appendChild(li)});gc.appendChild(gl)}
    else gc.appendChild(el('div','meta','No guests from the bridge yet.'));
    if(HS.admin&&(HS.templates||[]).length){var ga=el('div','hact'),sel=el('select','hsel');HS.templates.forEach(function(t){var o=el('option',null,t);o.value=t;sel.appendChild(o)});ga.appendChild(sel);
      var add=el('button','hbtn','Add a guest');add.type='button';ga.appendChild(add);var gs=el('span','hsay');ga.appendChild(gs);gc.appendChild(ga);
      add.addEventListener('click',function(){add.disabled=true;gs.textContent='starting…';fetch('/api/host/guest',{method:'POST',headers:{'Content-Type':'application/json','X-Iolin-Token':TOK},body:JSON.stringify({template:sel.value})}).then(function(r){return r.json().then(function(j){gs.textContent=r.ok?'started':(j.error||j.detail||'the host said no');add.disabled=false})}).catch(function(){gs.textContent='the bridge could not reach the host';add.disabled=false})})}
    else if(!HS.admin)gc.appendChild(el('div','meta','Actions need the host console token (~/.iolin/console.token).'));
    lbox.appendChild(gc)}
  if(W&&W.apps&&W.apps.length){lbox.appendChild(el('div','lvh','AI apps and local models'));W.apps.forEach(function(a){n++;var c=card('app',keyOf('p',a),a.name);
    var m=a.models;c.appendChild(el('div','meta',(m?(m.length?m.length+' model'+(m.length>1?'s':'')+' loaded':'no model loaded')+' · ':'')+'running '+dur(a.secs)));
    if(m&&m.length){var md=el('div','md');m.forEach(function(x){md.appendChild(el('span',null,x.id+(x.type&&x.type!=='llm'?' · '+x.type:'')))});c.appendChild(md)}
    if(a.ports.length)c.appendChild(plinks(a.ports));lbox.appendChild(c)})}
  if(runs&&runs.length){lbox.appendChild(el('div','lvh','iolin runs'));runs.forEach(function(r){n++;var c=card('',keyOf('r',r),'Running since '+new Date(r.started).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}));c.appendChild(el('code',null,'$ '+r.cmd));lbox.appendChild(c)})}
  if(W&&W.ports&&W.ports.length){lbox.appendChild(el('div','lvh','Local servers'));var c=el('div','lv');c.appendChild(el('div','meta','Listening on this computer. Tap one to open it.'));c.appendChild(plinks(W.ports));lbox.appendChild(c)}
  // what stopped since the last look (kept for a minute)
  if(prevKeys)Object.keys(prevKeys).forEach(function(k){if(!now[k]&&prevKeys[k]!==1)return;if(!now[k])gone.push({k:k,t:Date.now(),label:prevKeys.__l[k]})});
  gone=gone.filter(function(g){return Date.now()-g.t<60000&&!now[g.k]});
  if(gone.length){lbox.appendChild(el('div','lvh','Ended in the last minute'));gone.forEach(function(g){lbox.appendChild(el('div','lv gone',g.label||'a session'))})}
  if(W&&W.ok===false)lbox.appendChild(el('div','lv none',W.why));
  if(!n&&!(W&&W.ports&&W.ports.length))lbox.appendChild(el('div','lv none',W?'Nothing running right now.':'Run python3 iolin.py bridge to watch agents, apps, models and ports live.'));
  var recent=S.filter(function(s){return Date.now()-new Date(s.at)<15*60*1000});
  if(recent.length){lbox.appendChild(el('div','lvh','Checks in the last 15 minutes'));recent.slice().reverse().forEach(function(s){var ok=s.checks.every(function(c){return c.ok}),c=el('div','lv recent');
    c.appendChild(el('b',null,(ok?'✓ ':'✗ ')+(s.title||(ok?'All checks passed':'A check failed'))));c.appendChild(el('code',null,'$ '+String(s.cmd).trim()));lbox.appendChild(c)})}
  var labels={};(W&&W.agents||[]).forEach(function(a){labels[keyOf('a',a)]=appName(a.name,a.term)+' ended'});(W&&W.apps||[]).forEach(function(a){labels[keyOf('p',a)]=a.name+' closed'});(runs||[]).forEach(function(r){labels[keyOf('r',r)]='$ '+r.cmd+' finished'});
  now.__l=labels;Object.keys(now).forEach(function(k){if(k!=='__l')now[k]=1});prevKeys=now;
  var na=W&&W.agents?W.agents.length:0,nm=0;(W&&W.apps||[]).forEach(function(a){nm+=(a.models||[]).length});
  liveCounts=(na?na+' agent'+(na>1?'s':''):'')+(nm?(na?' · ':'')+nm+' model'+(nm>1?'s':''):'');
  if(window.__chips&&__chips.length){var ch=__chips[__chips.length-1];if(ch&&ch.lastChild)ch.lastChild.textContent=liveCounts||(runs&&runs.length?runs.length+' running':'now')}
  tick();
}
var liveCounts='';
var legend=el('div','legend','Coding agents, AI apps and their loaded models, iolin runs and local servers, read on this computer. Nothing is sent.');lc.appendChild(legend);legend.style.marginTop='18px';
function tick(){lsub.textContent='';var t=el('span','tick');
  if(D.serve){var s=Math.round((Date.now()-lastOk)/1000);if(s>10)t.classList.add('stale');t.textContent=(s>45?'Bridge stopped · run  iolin bridge  to restart it':s>10?'Reconnecting · last update '+s+' s ago':'Updated '+(s<2?'just now':s+' s ago'))}
  else t.textContent='Snapshot'+(D.watch&&D.watch.at?' · '+new Date(D.watch.at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'');
  lsub.appendChild(t);if(liveCounts)lsub.appendChild(document.createTextNode('  ·  '+liveCounts))}
if(D.serve)setInterval(tick,1000);
fillLive(D.watch,LV);
surf.appendChild(lc);x+=COLW;cols.push({label:'Live',sub:LV.length?LV.length+' running':'',list:[],x:LX,w:300,el:lh,live:true});
var W=x;lane.style.cssText='left:0;top:'+LANE+'px;width:'+W+'px';
// drag: the whole card, transform only, one write per animation frame
function drag(card){
  var bar=card.querySelector('.bar');
  card.addEventListener('pointerdown',function(e){e.stopPropagation()});
  bar.addEventListener('pointerdown',function(e){
    if(e.button!==0||e.target.closest('button'))return;e.stopPropagation();e.preventDefault();card.setPointerCapture(e.pointerId);card.classList.add('moving');
    var sx=e.clientX,sy=e.clientY,ox=card._x,oy=card._y,raf=0,nx=ox,ny=oy;
    function paint(){raf=0;card.style.transform='translate('+nx+'px,'+ny+'px)'}
    function mv(ev){nx=ox+(ev.clientX-sx)/cam.z;ny=oy+(ev.clientY-sy)/cam.z;if(!raf)raf=requestAnimationFrame(paint)}
    function up(){card.removeEventListener('pointermove',mv);card.removeEventListener('pointerup',up);card.removeEventListener('pointercancel',up);
      card.classList.remove('moving');
      if(Math.abs(nx-ox)<4/cam.z&&Math.abs(ny-oy)<4/cam.z){nx=ox;ny=oy;paint();return}
      // snap: nearest session column, 8px rows, never above the session titles
      var best=SLOTS[0];SLOTS.forEach(function(sx){if(Math.abs(sx-nx)<Math.abs(best-nx))best=sx});nx=best;ny=Math.max(LANE+TOP,Math.round(ny/8)*8);
      var fromX=ox;card._x=nx;card._y=ny;paint();reflow(nx);if(fromX!==nx)reflow(fromX);pos[card.dataset.id]={col:SLOTAT[nx],y:ny};try{localStorage.setItem(KEY,JSON.stringify(pos))}catch(e){}}
    card.addEventListener('pointermove',mv);card.addEventListener('pointerup',up);card.addEventListener('pointercancel',up)})}
(function(){var h=document.querySelector('.hint'),t=setTimeout(go,9000);function go(){if(h)h.style.display='none';clearTimeout(t)}['pointerdown','wheel','keydown'].forEach(function(ev){addEventListener(ev,go,{once:true,passive:true})})})();
// ---- Account and coverage drawer ----
(function(){
  var A=D.account||{connected:false,me:null},me=A.me,btn=document.getElementById('acct-b'),dr=document.getElementById('drawer'),body=document.getElementById('dbody');
  if(A.connected&&me&&me.ok)btn.classList.add('on');
  function open_(on){dr.classList.toggle('open',on);btn.setAttribute('aria-expanded',on);if(on)dr.querySelector('.x').focus()}
  btn.onclick=function(){open_(!dr.classList.contains('open'))};document.getElementById('dx').onclick=function(){open_(false);btn.focus()};
  addEventListener('keydown',function(e){if(e.key==='Escape'&&dr.classList.contains('open')){open_(false);btn.focus()}});
  dr.addEventListener('pointerdown',function(e){e.stopPropagation()});dr.addEventListener('wheel',function(e){e.stopPropagation()},{passive:true});
  var PN={Reader:'No API plan',Builder:'Starter',Buyer:'Pro',Partner:'Scale',Lifetime:'Lifetime'},ok=A.connected&&me&&me.ok,plan=ok?(PN[me.plan]||me.plan):null;
  var tier=!ok?0:({Builder:1,Buyer:1,Lifetime:1,Partner:2}[me.plan]||0),trial=ok&&!!me.trial;
  body.appendChild(el('p','eb','Account'));
  body.appendChild(el('h2',null,ok?(plan+(trial?' · invite trial':'')):A.connected&&me&&!me.ok?'Key refused':'Not connected'));
  body.appendChild(el('p','lede',ok?(trial?'Trial answers are signed with trial: true and aren’t release evidence.':'Live checks on this key are below, with what your plan allows.')
    :A.connected&&me&&!me.ok?'The API answered '+me.code+'. Check IOT_KEY, then run python3 iolin.py bridge.':'Offline checks need no account. A key adds the live API checks below.'));
  var AP=D.api||{},ap=el('div','apis');
  ap.appendChild(el('span',AP.ok?'up':'down',AP.ok?'● API up':(AP.at?'○ API not reached':'○ API not checked')));
  if(AP.version)ap.appendChild(el('span',null,'release '+AP.version));
  if(AP.at)ap.appendChild(el('span',null,'checked '+new Date(AP.at).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'})));
  if(ok)ap.appendChild(el('span','pl',plan));body.appendChild(ap);
  if(ok){var L=me.limits||{},U=me.usage||{},win=L.hour?'hour':'day',lim=L[win],used=U[win]||0;
    var kv=el('dl','kv');kv.style.marginTop='16px';[['Key',(me.key_prefix||'')+'…'],['Status',me.status],['History',me.history_days?me.history_days+' days':null],['Calls',used+(lim?' of '+lim:'')+' this '+win]].forEach(function(r){if(r[1]==null)return;kv.appendChild(el('dt',null,r[0]));kv.appendChild(el('dd',null,String(r[1])))});body.appendChild(kv);
    var m=el('div','meter'),mb=el('b');mb.style.width=(lim?Math.min(100,100*used/lim):4)+'%';m.appendChild(mb);body.appendChild(m)}
  // every check and endpoint, in the home page's order; each says if it ran this week, is open on this plan, or what it needs
  var weekAgo=Date.now()-7*864e5,week=S.filter(function(s){return new Date(s.at)>=weekAgo});
  function chk(t,tam){return function(s){return s.kind!=='live'&&s.checks.some(function(c){return tam?c.tamper:(c.title===t&&!c.tamper)})}}
  function live(w){return function(s){return s.kind==='live'&&new RegExp('call '+w+'\\b').test(s.cmd)}}
  var GROUPS=[
    ['No key',[
      {t:'Signed receipt',d:'Our signature on an API answer, checked offline',ep:'offline',need:0,m:chk('Signed receipt'),run:'python3 iolin.py receipt'},
      {t:'Tamper test',d:'A changed count should fail',ep:'offline',need:0,m:chk('',1),run:'python3 iolin.py --tamper'},
      {t:'Agent log',d:'Chained receipts for each tool call',ep:'offline',need:0,m:chk('Agent log'),run:'python3 iolin.py agent'},
      {t:'Replay bundle',d:'A signed record of a session',ep:'offline',need:0,m:chk('Replay bundle'),run:'python3 iolin.py replay'},
      {t:'Check a receipt on the API',d:'10 an hour per address without a key; not counted with one',ep:'POST /v1/receipts/check',need:0}]],
    ['Starter and Pro',[
      {t:'Before training',d:'Leaks, duplicates and personal data in your rows',ep:'POST /v1/pretrain/checks',need:1,m:live('pretrain'),run:'python3 iolin.py call pretrain --example'},
      {t:'During training',d:'A checkpoint against earlier ones, with a 95% range',ep:'POST /v1/intratrain/checkpoints',need:1,m:live('intratrain'),run:'python3 iolin.py call intratrain --example'},
      {t:'Release gate',d:'Go or no-go on a new version against your bar',ep:'POST /v1/forwardtrain/gates',need:1,m:live('gates'),run:'python3 iolin.py call gates --example'},
      {t:'Agent setups',d:'Which setup is best, cost included',ep:'POST /v1/agents/scores',need:1,m:live('agents'),run:'python3 iolin.py call agents @arms.json'},
      {t:'Verdict chain and model history',d:'Every signed answer on your key, in order; not counted',ep:'GET /v1/chain · /v1/models/{digest}/history',need:1}]],
    ['Scale only',[
      {t:'After launch',d:'OTel GenAI spans from your collector against your bar',ep:'POST /v1/otel/v1/traces',need:2,lt:1,m:live('otel'),run:'python3 iolin.py call otel --example'},
      {t:'Metered use',d:'Each agent use your host runs for a caller, signed',ep:'POST /v1/threads/use · GET /v1/threads/{id}',need:2},
      {t:'Run your own host',d:'The iolin CLI: policy, one sandbox per agent, receipts',ep:'iolin CLI · 127.0.0.1',need:2}]]];
  var all=[],ran=0;GROUPS.forEach(function(g){g[1].forEach(function(it){it.hits=it.m?week.filter(it.m):[];if(it.hits.length)ran++;all.push(it)})});
  body.appendChild(el('h3',null,'What runs on '+(ok?'your plan':'each plan')));
  var cs=el('p','covsum');cs.appendChild(el('b',null,ran+' of '+all.filter(function(x){return x.m}).length));cs.appendChild(document.createTextNode(' ran in the last 7 days. Each open one shows the line that runs it.'));body.appendChild(cs);
  var n=0;GROUPS.forEach(function(g){var h=el('p','eb',g[0]);h.style.margin='18px 0 0';h.style.color='var(--muted)';body.appendChild(h);var ul=el('ul','stg');
    g[1].forEach(function(it){n++;var hit=it.hits.length,open=it.need===0||tier>=it.need||(it.lt&&ok&&me.plan==='Lifetime'),li=el('li',hit?'go':'');
      li.appendChild(el('span','n',(n<10?'0':'')+n));li.appendChild(el('b',null,it.t));
      var st=hit?['ran',hit+'× · '+new Date(it.hits[hit-1].at).toLocaleDateString([],{weekday:'short'})]
        :open?['ok',it.need===0?'No key':'Your plan']:!ok?['lock',it.need===2?'Scale':'Needs a key']:['lock',it.need===2?'Needs Scale':'Needs Starter'];
      li.appendChild(el('span','st '+st[0],st[1]));li.appendChild(el('span','ep',it.ep));li.appendChild(el('span','d',it.d));
      if(!hit&&it.run&&(open||!ok))li.appendChild(el('code',null,'$ '+it.run));
      if(hit){li.title='Jump to the last run';li.addEventListener('click',function(){var at=it.hits[hit-1].at;var cd=surf.querySelector('.card[data-id^="'+at+'|"]');if(cd){open_(false);centerOn(cd._x,cd._y,cd.offsetWidth)}})}
      ul.appendChild(li)});body.appendChild(ul)});
  if(!ok){var kc=el('code');kc.textContent='iolin login      # once: asks for your key, keeps it in your Keychain\niolin bridge      # this page, live';kc.style.cssText='display:block;white-space:pre-wrap;margin-top:14px;font:400 11.5px/1.5 var(--f-mono);background:color-mix(in srgb,var(--ink) 6%,transparent);border-radius:6px;padding:8px 10px';body.appendChild(kc);
    var pl=el('p','covsum');pl.style.marginTop='8px';pl.appendChild(document.createTextNode('Plans and limits: '));var pa=el('a',null,'io-threads.com/join.html');pa.href='https://io-threads.com/join.html#h-api';pa.target='_blank';pa.rel='noopener';pl.appendChild(pa);body.appendChild(pl)}
  // each check over time: one square per run, oldest first; a square jumps to that run
  body.appendChild(el('h3',null,'Each check over time'));var tp=el('p','covsum','Every run on this computer, oldest first. Red is a failed check.');body.appendChild(tp);
  var rows={},order=[];S.forEach(function(s){s.checks.forEach(function(c,j){var k=c.tamper?'Tamper test':(s.kind==='live'?'Live: '+(String(s.cmd).split(' ')[2]||'call'):c.title);if(!rows[k]){rows[k]=[];order.push(k)}rows[k].push({s:s,j:j,c:c})})});
  var tr=el('div','trend');order.forEach(function(k){var r=el('div','tr');r.appendChild(el('span',null,k));var d=el('div','dots');rows[k].forEach(function(x){var b=el('button',x.c.ok?(x.c.tamper?'t':''):'f');b.type='button';
    b.title=new Date(x.s.at).toLocaleString([],{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})+(x.c.ok?' · passed':' · failed');b.setAttribute('aria-label',b.title);
    b.addEventListener('click',function(){var cd=surf.querySelector('.card[data-id="'+x.s.at+'|'+x.j+'"]');if(cd){open_(false);centerOn(cd._x,cd._y,cd.offsetWidth)}});d.appendChild(b)});r.appendChild(d);tr.appendChild(r)});body.appendChild(tr);
  body.appendChild(el('h3',null,'Keep your evidence'));var kp=el('p','covsum','One zip with this history, your saved live answers and the verifiers. It re-checks with no account and without us.');body.appendChild(kp);
  var kc=el('div','cv');kc.style.gridTemplateColumns='1fr';var kcode=el('code',null,'$ python3 iolin.py export');kcode.style.gridColumn='1';kc.appendChild(kcode);body.appendChild(kc);
  if(NOTRUN)body.appendChild(el('p','covsum',NOTRUN+' run'+(NOTRUN>1?'s':'')+' that couldn\u2019t find its input file '+(NOTRUN>1?'are':'is')+' left off the bridge.')).style.marginTop='18px';
  body.appendChild(el('p','covsum','History stays in the iolin folder in your home. The page itself makes no calls; the CLI reads the public GET /v1/health (no key, not counted) at most every 10 minutes.')).style.marginTop='18px';
})();
// theme: Auto follows the device; Light, Dawn, Twilight and Dusk match the site
(function(){var T=['','light','dawn','twilight','dusk'],N={'':'Auto',light:'Light',dawn:'Dawn',twilight:'Twilight',dusk:'Dusk'},b=document.getElementById('thm'),n=document.getElementById('thm-n');
  var cur=document.documentElement.getAttribute('data-theme')||'';n.textContent=N[cur]||'Auto';b.title='Theme: '+n.textContent+'. Click for the next one.';
  b.addEventListener('pointerdown',function(e){e.stopPropagation()});
  b.onclick=function(){cur=T[(T.indexOf(cur)+1)%T.length];if(cur)document.documentElement.setAttribute('data-theme',cur);else document.documentElement.removeAttribute('data-theme');
    try{if(cur)localStorage.setItem('iolin-theme',cur);else localStorage.removeItem('iolin-theme')}catch(e){}n.textContent=N[cur];b.title='Theme: '+N[cur]+'. Click for the next one.'}})();
// ---- Agents: the landscape of agent and model sessions on this computer, by workspace, with one view per role ----
(function(){
  var AG=D.agents||[],box=document.getElementById('ag'),b=document.getElementById('ag-b');
  if(AG.length)b.classList.add('on');
  var DAY=null,DAYD=null;
  function open(on){box.hidden=!on;b.setAttribute('aria-expanded',on);if(on)draw();else DAY=null}
  window.__agOpen=function(k,d){DAY=k;DAYD=d;open(true)};
  b.onclick=function(){if(box.hidden)DAY=null;open(box.hidden)};document.getElementById('ag-x').onclick=function(){open(false);b.focus()};
  addEventListener('keydown',function(e){if(e.key==='Escape'&&!box.hidden)open(false)});
  box.addEventListener('pointerdown',function(e){e.stopPropagation()});box.addEventListener('wheel',function(e){e.stopPropagation()},{passive:true});
  function ws(a){if(a.local)return a.agent;var f=a.folder||'';if(/\/var\/folders\/|\/private\/tmp\//.test(f))return 'Temporary folders';var m=f.match(/\/Projects\/([^/]+)/);
    if(m){var rest=f.slice(f.indexOf(m[0])+m[0].length).split('/').filter(function(x){return x&&!/^\.?(wt|worktrees)/.test(x)});return m[1]+(rest.length?' / '+rest[rest.length-1]:'')}
    var h=shortPath(f);return h==='~'?'Home folder':h||'Unknown'}
  function hrs(a){return a.active_s!=null?a.active_s/3600:Math.max(0,(new Date(a.end)-new Date(a.start))/36e5)}
  function tok(a){return (a.tokens_in||0)+(a.tokens_out||0)}
  function elev(a){return (a.perms||[]).some(function(p){return /bypass|accept|auto|dontAsk/i.test(p)})}
  function fmt(n){return n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(n>=1e4?0:1)+'k':String(Math.round(n*10)/10)}
  function sum(A,f){return A.reduce(function(n,a){return n+(+f(a)||0)},0)}
  function uniq(A,f){var o={};A.forEach(function(a){var v=f(a);if(v)o[v]=1});return Object.keys(o)}
  function models(A){var o={};A.forEach(function(a){Object.keys(a.models||{}).forEach(function(m){o[m]=(o[m]||0)+a.models[m]})});return Object.keys(o).map(function(m){return [m,o[m]]}).sort(function(x,y){return y[1]-x[1]})}
  function toolsum(A){var o={};A.forEach(function(a){Object.keys(a.tools||{}).forEach(function(t){o[t]=(o[t]||0)+a.tools[t]})});return Object.keys(o).map(function(t){return [t,o[t]]}).sort(function(x,y){return y[1]-x[1]})}
  function groups(A){var o={};A.forEach(function(a){var w=ws(a);(o[w]=o[w]||[]).push(a)});return Object.keys(o).map(function(w){return [w,o[w],sum(o[w],hrs)]})}
  var days=[];for(var k=6;k>=0;k--){var d=new Date();d.setHours(12,0,0,0);d.setDate(d.getDate()-k);days.push(d)}
  function di(a){var t=new Date(a.start);for(var i=0;i<7;i++){var d=days[i];if(t.getFullYear()===d.getFullYear()&&t.getMonth()===d.getMonth()&&t.getDate()===d.getDate())return i}return -1}
  var agentLogs=S.filter(function(s){return s.checks.some(function(c){return c.title==='Agent log'})}).length;
  var ROLES={
    all:{n:'All',t:'Agent landscape',m:function(){return 1},u:'sessions',
      l:function(A){return A.length+' agent sessions across '+groups(A).length+' workspaces this week, '+fmt(sum(A,hrs))+' active hours in all.'},
      k:function(A){var M=models(A);return [[A.length,'Sessions',A.filter(function(a){return !a.auto}).length+' by you, '+A.filter(function(a){return a.auto}).length+' automated'],[fmt(sum(A,hrs)),'Active hours','time with activity; idle gaps over 5 min left out'],[groups(A).length,'Workspaces'],[M.length,'Models',M.slice(0,3).map(function(m){return m[0]}).join(', ')]]}},
    eng:{n:'Engineering',t:'What the agents did',m:function(a){return a.tool_calls},u:'tool calls',
      l:function(A){var t=toolsum(A);return fmt(sum(A,function(a){return a.tool_calls}))+' tool calls this week. Most used: '+t.slice(0,3).map(function(x){return x[0]+' '+fmt(x[1])}).join(', ')+'.'},
      k:function(A){var t=toolsum(A);return [[fmt(sum(A,function(a){return a.tool_calls})),'Tool calls'],[fmt(sum(A,function(a){return a.subagents})),'Sub-agents'],[uniq(A,function(a){return a.branch&&a.branch!=='HEAD'?a.branch:null}).length,'Branches touched']].concat(t.slice(0,2).map(function(x){return [fmt(x[1]),x[0]+' calls']}))}},
    ml:{n:'ML',t:'Models in use',m:function(a){return tok(a)},u:'tokens',
      l:function(A){var M=models(A);return M.length+' models this week'+(A.some(function(a){return a.local})?', local ones included':'')+'. Most used: '+(M[0]?M[0][0]:'none')+'.'},
      k:function(A){return models(A).slice(0,4).map(function(m){return [fmt(m[1]),m[0],'model turns']}).concat([[A.filter(function(a){return a.local}).length,'Local model chats','LM Studio']])}},
    sec:{n:'Security',t:'Where agents ran unattended',m:function(a){return elev(a)||a.auto?1:0},u:'unattended',
      l:function(A){var e=A.filter(elev).length,au=A.filter(function(a){return a.auto}).length;return e+' sessions ran with relaxed permissions and '+au+' ran unattended. '+(agentLogs?agentLogs+' iolin agent-log check'+(agentLogs>1?'s':'')+' on the bridge.':'None has a signed agent log yet.')},
      k:function(A){var sh=A.filter(function(a){return (a.tools||{}).Bash}).length,web=A.filter(function(a){return (a.tools||{}).WebFetch||(a.tools||{}).WebSearch}).length;
        return [[A.filter(elev).length,'Relaxed permissions','bypass, accept-edits or auto modes',1],[A.filter(function(a){return a.auto}).length,'Unattended runs','claude -p and SDK runs'],[sh,'Ran shell commands'],[web,'Read the web'],[agentLogs,'Signed agent logs','python3 iolin.py agent',!agentLogs]]}},
    lead:{n:'Leadership',t:'This week in one line',m:function(a){return hrs(a)},u:'hours',
      l:function(A){var G=groups(A).sort(function(x,y){return y[2]-x[2]}),p=S.reduce(function(n,s){return n+s.checks.filter(function(c){return c.ok}).length},0),c=S.reduce(function(n,s){return n+s.checks.length},0);
        return fmt(sum(A,hrs))+' active agent hours across '+G.length+' workspaces, most in '+(G[0]?G[0][0]:'none')+'. iolin checked '+c+' things and '+p+' passed.'},
      k:function(A){return groups(A).sort(function(x,y){return y[2]-x[2]}).slice(0,4).map(function(g){return [fmt(g[2]),g[0],'hours']})}},
    fin:{n:'Finance',t:'Usage by model and workspace',m:function(a){return tok(a)},u:'tokens',
      l:function(A){return fmt(sum(A,tok))+' tokens this week, as the agents report them. Your iolin API calls are in Account.'},
      k:function(A){var M={};A.forEach(function(a){var ks=Object.keys(a.models||{});ks.forEach(function(m){M[m]=(M[m]||0)+tok(a)/ks.length})});
        return [[fmt(sum(A,tok)),'Tokens','input and output']].concat(Object.keys(M).sort(function(x,y){return M[y]-M[x]}).slice(0,3).map(function(m){return [fmt(M[m]),m,'tokens']}))}}};
  // the industry tabs from the home page and the iolin API page: each stage, whether a live call for it ran on this bridge, and the line that runs it
  var IND={"ai": ["End to End AI", [["Pre-train", "Data and the bar"], ["Intra-train", "Checkpoints and cost"], ["Forward-train", "Ship safely"], ["Recheck", "True after launch"]]], "train": ["Training", [["Pre-train", "Clean data first"], ["Intra-train", "Real drop or noise"], ["Forward-train", "Release against the bar"], ["Recheck", "Same checks, every week"]]], "bio": ["Biomedical", [["Data", "Data you can defend"], ["Validation", "Holds on the unseen"], ["Deployment", "Safe in the clinic"], ["Review", "Ready for review"]]], "fin": ["Finance", [["Backtest", "An edge that's real"], ["Drift", "Live, not paper"], ["Rules", "Inside the rules"]]], "hw": ["Hardware and IoT", [["Bench", "The bench matches the field"], ["Builds", "On-device, under limits"], ["Release", "Ten thousand units later"], ["Fleet", "The fleet, over time"]]], "media": ["Media and growth", [["Bar", "Set the bar"], ["Production", "Volume without rework"], ["Launch", "Ship on a bar"]]], "people": ["People", [["Map", "Approvals set before launch"], ["Trail", "Approvals that hold up"], ["Record", "On the record"], ["Current", "Approvals still current"]]], "compliance": ["Compliance", [["Rules", "Rules mapped before launch"], ["Disclosures", "Notices that match the system"], ["Evidence", "Evidence filed per release"], ["Review", "Ready for review"]]], "sec": ["Cybersecurity", [["Surface", "Know what you test with"], ["Red team", "Attack rounds, read right"], ["Release", "Ship under the limits"], ["Recheck", "Earlier exploits, re-run"]]]},CLI=['pretrain','intratrain','gates','gates'];
  Object.keys(IND).forEach(function(k){var I=IND[k];ROLES['i-'+k]={n:I[0],ind:I,t:I[0]+': checks by stage',m:function(){return 1},u:'sessions'}});
  function ranLive(st){return S.filter(function(s){return s.kind==='live'&&new RegExp('call '+st+'\\b').test(s.cmd)})}
  // two separate choices: an industry (stays put) and a team; tapping the chosen industry again clears it
  var team='all',ind=null;try{team=localStorage.getItem('iolin-team')||'all';ind=localStorage.getItem('iolin-ind')||null}catch(e){}if(!ROLES[team]||/^i-/.test(team))team='all';if(ind&&!ROLES[ind])ind=null;
  function save(){try{localStorage.setItem('iolin-team',team);if(ind)localStorage.setItem('iolin-ind',ind);else localStorage.removeItem('iolin-ind')}catch(e){}}
  var nav=document.getElementById('roles');
  var indOpen=false,ICONS={"ai": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M8 1.8l1.5 4.7 4.7 1.5-4.7 1.5L8 14.2l-1.5-4.7L1.8 8l4.7-1.5z\"/><\/svg>", "train": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M1.8 6.2L8 3.2l6.2 3L8 9.2z\"/><path d=\"M4.5 7.6v3.2c1 .9 2.2 1.4 3.5 1.4s2.5-.5 3.5-1.4V7.6\"/><path d=\"M14.2 6.2v3.6\"/><\/svg>", "bio": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M1.5 8.5h3l1.5-4 2.5 8 1.8-5.5 1 1.5h3.2\"/><\/svg>", "fin": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M2 13.5h12M3.5 11V8.5M7 11V5.5M10.5 11V7M13 3l-3 2.5-3-1.5-3.5 2.5\"/><\/svg>", "hw": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect x=\"4\" y=\"4\" width=\"8\" height=\"8\" rx=\"1.5\"/><path d=\"M6.5 1.8V4M9.5 1.8V4M6.5 12v2.2M9.5 12v2.2M1.8 6.5H4M1.8 9.5H4M12 6.5h2.2M12 9.5h2.2\"/><\/svg>", "media": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect x=\"1.8\" y=\"3\" width=\"12.4\" height=\"10\" rx=\"2\"/><path d=\"M6.8 6v4l3.4-2z\"/><\/svg>", "people": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><circle cx=\"6\" cy=\"5.5\" r=\"2.3\"/><path d=\"M1.8 13.5c.6-2.4 2.2-3.6 4.2-3.6s3.6 1.2 4.2 3.6\"/><path d=\"M10.6 3.4a2.2 2.2 0 010 4.3M12.2 10.2c1 .6 1.7 1.7 2 3.3\"/><\/svg>", "compliance": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><path d=\"M8 1.8l5 2v3.8c0 3-2.1 5.3-5 6.6-2.9-1.3-5-3.6-5-6.6V3.8z\"/><path d=\"M5.8 8l1.6 1.6 3-3.2\"/><\/svg>", "sec": "<svg class=\"ti\" viewBox=\"0 0 16 16\" width=\"16\" height=\"16\" aria-hidden=\"true\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.4\" stroke-linecap=\"round\" stroke-linejoin=\"round\"><rect x=\"3.5\" y=\"7\" width=\"9\" height=\"7\" rx=\"1.5\"/><path d=\"M5.5 7V5a2.5 2.5 0 015 0v2\"/><path d=\"M8 10v1.5\"/><\/svg>"};   // the same icons as the industry tabs on the home and iolin API pages
  function addRow(label,keys,cls){var r=el('div','rrow'+(cls?' '+cls:''));r.appendChild(el('span','rl',label));keys.forEach(function(k){var x=el('button',null,ROLES[k].n);if(cls&&ICONS[k.slice(2)]){x.insertAdjacentHTML('afterbegin',ICONS[k.slice(2)])}x.type='button';x.dataset.r=k;x.onclick=function(){if(cls){ind=ind===k&&!indOpen?null:k;indOpen=false}else team=k;save();draw()};r.appendChild(x)});nav.appendChild(r);return r}
  // Industry first; once one is picked the row folds to that one and a Change button
  var indRow=addRow('Industry',Object.keys(IND).map(function(k){return 'i-'+k}),'ind');
  var chg=el('button','chg');chg.type='button';chg.innerHTML=ICON.ex+'<span></span>';chg.onclick=function(){indOpen=!indOpen;draw()};indRow.appendChild(chg);
  addRow('Team',['all','eng','ml','sec','lead','fin']);
  function foldInd(){var picked=!!ind,fold=picked&&!indOpen;indRow.classList.toggle('fold',fold);chg.hidden=!picked;chg.setAttribute('aria-expanded',!fold);
    chg.querySelector('span').textContent=fold?'Change industry':'Close';
    [].forEach.call(indRow.querySelectorAll('button[data-r]'),function(b){b.hidden=fold&&b.dataset.r!==ind})}
  function draw(){var R=ROLES[team],A=AG.filter(function(a){return DAY?dkey(a.start)===DAY:di(a)>=0});
    var eb=box.querySelector('.ag-h .eb');eb.textContent=DAY?'Agents on this computer \u00B7 '+DAYD.toLocaleDateString([],{weekday:'long',month:'short',day:'numeric'}):'Agents on this computer \u00B7 last 7 days';
    if(DAY&&!eb.querySelector('button')){var wk=el('button','wk','Show the whole week');wk.type='button';wk.onclick=function(){DAY=null;draw()};eb.appendChild(document.createTextNode(' '));eb.appendChild(wk)}
    [].forEach.call(nav.querySelectorAll('button[data-r]'),function(x){x.setAttribute('aria-pressed',x.dataset.r===ind||x.dataset.r===team)});foldInd();
    var K0=document.getElementById('indk'),indLine='';K0.innerHTML='';K0.hidden=!ind;
    if(ind){var st=ROLES[ind].ind[1],done=0;
      st.concat([['After launch','Production traces against your bar']]).forEach(function(x,i){var cli=i<st.length?CLI[Math.min(i,3)]:'otel',hit=ranLive(cli);if(hit.length)done++;
        var c=el('div','kpi stg-k'+(hit.length?' on':''));c.appendChild(el('span',null,(i<9?'0':'')+(i+1)+' \u00B7 '+x[0]+(cli==='otel'?' \u00B7 Scale':'')));c.appendChild(el('b',null,x[1]));
        c.appendChild(el('small',null,hit.length?'Ran '+hit.length+'\u00D7, last '+new Date(hit[hit.length-1].at).toLocaleDateString([],{weekday:'short'}):'Not run on this computer yet'));
        var cd=el('code',null,'iolin call '+cli+' --example');cd.title='Click to copy';cd.onclick=function(){try{navigator.clipboard.writeText(cd.textContent);cd.textContent='Copied'}catch(e){}};c.appendChild(cd);K0.appendChild(c)});
      indLine=ROLES[ind].n+': '+done+' of '+(st.length+1)+' stages have a live run on this bridge; each card has the line that runs it. '}
    document.getElementById('ag-t').textContent=(ind?ROLES[ind].n+' \u00B7 ':'')+R.t;document.getElementById('ag-l').textContent=indLine+(A.length?R.l(A):'No agent sessions found this week. Claude Code and LM Studio sessions show up here once you use them.');
    var K=document.getElementById('kpis');K.innerHTML='';if(A.length)R.k(A).forEach(function(k){var c=el('div','kpi'+(k[3]?' warn':''));c.appendChild(el('b',null,String(k[0])));c.appendChild(el('span',null,k[1]));if(k[2])c.appendChild(el('small',null,k[2]));K.appendChild(c)});
    drawGrid(R,A)}
  function drawGrid(R,A){
    var G=document.getElementById('ag-g');G.innerHTML='';if(!A.length)return;
    var h=el('div','gr hd');h.setAttribute('role','row');h.appendChild(el('span',null,'Workspace'));days.forEach(function(d){h.appendChild(el('span',null,d.toLocaleDateString([],{weekday:'short'})))});h.appendChild(el('span','tot',R.u));G.appendChild(h);
    var rows=groups(A).map(function(g){var v=[0,0,0,0,0,0,0];g[1].forEach(function(a){var i=di(a);if(i>=0)v[i]+=+R.m(a)||0});return [g[0],g[1],v,v.reduce(function(x,y){return x+y},0)]}).filter(function(r){return r[3]>0||team==='all'}).sort(function(x,y){return y[3]-x[3]});
    var mx=Math.max.apply(null,rows.map(function(r){return Math.max.apply(null,r[2])}).concat([1]));
    rows.forEach(function(r){var row=el('div','gr');row.setAttribute('role','row');var w=el('button','w',r[0]);w.type='button';w.title='Show these sessions';
      var ag=uniq(r[1],function(a){return a.agent}),ms=models(r[1]).slice(0,2).map(function(m){return m[0].replace(/^claude-/,'')});w.appendChild(el('small',null,ag.join(', ')+(ms.length?' · '+ms.join(', '):'')));row.appendChild(w);
      r[2].forEach(function(v,i){var c=el('span','cell'+(v?'':' z'),v?fmt(v):'0');c.style.setProperty('--a',v?(.18+.82*v/mx).toFixed(2):0);c.title=days[i].toLocaleDateString()+': '+fmt(v)+' '+R.u;row.appendChild(c)});
      row.appendChild(el('span','tot',fmt(r[3])));G.appendChild(row);
      var list=el('div','sl');list.hidden=true;r[1].slice().reverse().slice(0,30).forEach(function(a){var x=el('div');x.appendChild(el('span',null,new Date(a.start).toLocaleString([],{weekday:'short',hour:'2-digit',minute:'2-digit'})));
        x.appendChild(el('span',null,a.agent+(a.auto?' · auto':'')));var t=el('span');Object.keys(a.models||{}).forEach(function(m){t.appendChild(el('span','chipm',m))});
        (a.perms||[]).filter(function(p){return p!=='default'}).forEach(function(p){t.appendChild(el('span','chipm'+(elev(a)?' hot':''),p))});
        Object.keys(a.tools||{}).slice(0,4).forEach(function(k){t.appendChild(el('span','chipm',k+' '+a.tools[k]))});
        t.appendChild(el('span','chipm',fmt(hrs(a)*60)+' min'));x.appendChild(t);list.appendChild(x)});
      if(r[1].length>30)list.appendChild(el('div',null,'and '+(r[1].length-30)+' earlier'));
      G.appendChild(list);w.onclick=function(){list.hidden=!list.hidden}});
  }
})();
// ---- Ask iolin: the pip from /verify/. It answers from this bridge's own data and runs live signature checks in this page; nothing is sent ----
(function(){
  var fab=document.getElementById('fab'),box=document.getElementById('chat'),log=document.getElementById('log'),chips=document.getElementById('chips'),form=document.getElementById('ask'),q=document.getElementById('q');
  var PUB="WtDlrRqTDgiWoOSwq/l/tRo1L4tik7aa8hnU8lxsn2k=",KID="d1f8f0d08e9124a1",greeted=false;
  var MARK=fab.innerHTML;
  function show(on){box.hidden=!on;fab.setAttribute('aria-expanded',on);if(on){if(!greeted){greeted=true;hello()}q.focus()}else fab.focus()}
  fab.onclick=function(){show(box.hidden)};
  box.addEventListener('pointerdown',function(e){e.stopPropagation()});box.addEventListener('wheel',function(e){e.stopPropagation()},{passive:true});
  addEventListener('keydown',function(e){if(e.key==='Escape'&&!box.hidden)show(false)});
  if(!S.length||!sessionStorage.getItem('iolin-pip'))fab.classList.add('hi');try{sessionStorage.setItem('iolin-pip','1')}catch(e){}
  function say(node,me){var m=el('div','msg'+(me?' me':''));if(!me){var a=el('span','av');a.innerHTML=MARK;m.appendChild(a)}var b=el('div','bub');
    if(typeof node==='string')b.textContent=node;else node.forEach(function(x){b.appendChild(typeof x==='string'?document.createTextNode(x):x)});
    m.appendChild(b);log.appendChild(m);log.scrollTop=log.scrollHeight;return b}
  function cmd(t){var c=el('code',null,'$ '+t);c.title='Click to copy';c.style.cursor='copy';c.onclick=function(){try{navigator.clipboard.writeText(t);c.textContent='Copied: '+t}catch(e){}};return c}
  function jump(label,at,j){var b=el('button','lk',label);b.type='button';b.onclick=function(){var cd=surf.querySelector('.card[data-id'+(j==null?'^="'+at+'|"':'="'+at+'|'+j+'"')+']');if(cd){cd.classList.add('hov');setTimeout(function(){cd.classList.remove('hov')},1800);centerOn(cd._x,cd._y,cd.offsetWidth)}};return b}
  function when(at){return new Date(at).toLocaleString([],{weekday:'short',hour:'2-digit',minute:'2-digit'})}
  // live signature check, the same one /verify/ runs: Ed25519 over the receipt as canonical JSON, against the production key
  function b64(x){return Uint8Array.from(atob(x),function(c){return c.charCodeAt(0)})}
  function canon(v){if(v===null||typeof v!=="object")return JSON.stringify(v);if(Array.isArray(v))return "["+v.map(canon).join(",")+"]";return "{"+Object.keys(v).sort().map(function(k){return JSON.stringify(k)+":"+canon(v[k])}).join(",")+"}"}
  function verify(r){if(!(window.crypto&&crypto.subtle))return Promise.reject();var x=JSON.parse(JSON.stringify(r)),sig=x.signature;delete x.signature;
    return crypto.subtle.importKey("raw",b64(PUB),{name:"Ed25519"},false,["verify"]).then(function(k){return crypto.subtle.verify({name:"Ed25519"},k,b64(sig),new TextEncoder().encode(canon(x)))}).then(function(ok){return ok&&x.key_id===KID})}
  function lab(r,name){var g=r.summary&&r.summary.gates||{};return Object.keys(g).map(function(k){return [k,g[k]]})}
  function receiptBox(r,title,agent){
    var w=el('div','lr'),h=el('div','h');h.appendChild(el('b',null,title));var sl=el('span','sl','…');h.appendChild(sl);w.appendChild(h);
    var ins=[];lab(r).forEach(function(p){if(typeof p[1].k!=='number')return;var l=el('label');l.appendChild(document.createTextNode(p[0].replace(/_/g,' ')+' ('+p[1].rule+' '+(p[1].threshold_bp/100)+'%, of '+p[1].n+')'));
      var i=el('input');i.type='number';i.value=p[1].k;i.dataset.was=p[1].k;i.dataset.g=p[0];i.setAttribute('aria-label',p[0]+' count');l.appendChild(i);w.appendChild(l);ins.push(i)});
    var note=el('div',null,'');note.style.color='var(--muted)';w.appendChild(note);
    function run(){var x=JSON.parse(JSON.stringify(r));ins.forEach(function(i){x.summary.gates[i.dataset.g].k=Number(i.value);i.classList.toggle('ed',i.value!==i.dataset.was)});
      return verify(x).then(function(ok){sl.textContent=ok?'VALID':'BROKEN';sl.className='sl '+(ok?'ok':'bad');note.textContent=ok?'Signed by key '+KID+', unchanged since '+when(r.signed_at)+'.':'A number changed after signing, so the signature no longer matches.'})
        .catch(function(){sl.textContent='—';note.textContent='This browser can’t run Ed25519. The CLI runs the same check: python3 iolin.py verify'})}
    ins.forEach(function(i){i.addEventListener('input',run)});run();
    if(agent&&ins.length){var stop=false;ins.forEach(function(i){i.addEventListener('pointerdown',function(){stop=true})});
      var i0=ins[0],up=Number(i0.dataset.was)+50;
      setTimeout(function(){if(stop)return;say("I’m an agent. I’ll make "+i0.dataset.g.replace(/_/g,' ')+" look better: "+i0.dataset.was+" → "+up+".");i0.value=up;run().then(function(){
        setTimeout(function(){if(stop)return;say('The seal broke. Any edit does. Putting it back.');i0.value=i0.dataset.was;run()},1400)})},900)}
    return w}
  var LIVE=S.filter(function(s){return s.receipt}),FAIL=[];S.forEach(function(s){s.checks.forEach(function(c,j){if(!c.ok)FAIL.push([s,c,j])})});
  var A={
    fake:function(){if(!D.sample){say('The kit’s sample receipt isn’t here. Run the bridge from the kit folder.');return}
      say(['A real receipt our production key signed. Change a number and the check runs again, here in the page.',receiptBox(D.sample,'Sample release check',true)])},
    mine:function(){if(!LIVE.length){say(['None of your live answers are on this bridge yet. Run one and its receipt shows up here to re-check:',cmd('python3 iolin.py call gates --example')]);return}
      var r=LIVE[LIVE.length-1];say(['Your latest live answer, '+when(r.at)+', re-checked in this page:',receiptBox(r.receipt,r.title||'Live answer'),jump('Show it on the bridge',r.at)]);
      if(LIVE.length>1)say(LIVE.length+' live answers in all. Each card with a LIVE tag has its receipt.')},
    failed:function(){var real=FAIL.filter(function(f){return !f[1].tamper});if(!real.length){say('Nothing failed. Every check on this bridge passed'+(S.some(function(s){return s.checks.some(function(c){return c.tamper})})?' (the tamper tests caught their edit, which counts as a pass).':'.'));return}
      var parts=[real.length+' failed check'+(real.length>1?'s':'')+':'];real.slice(-5).reverse().forEach(function(f){parts.push(jump(f[1].title+' · '+when(f[0].at),f[0].at,f[2]))});say(parts)},
    next:function(){var have={};S.forEach(function(s){if(s.kind==='live')have[(String(s.cmd).split(' ')[2]||'')]=1;s.checks.forEach(function(c){have[c.tamper?'tamper':c.title]=1})});
      var todo=[['Tamper test','tamper','python3 iolin.py --tamper'],['Agent log','Agent log','python3 iolin.py agent'],['Replay bundle','Replay bundle','python3 iolin.py replay'],['A live release gate','gates','python3 iolin.py call gates --example'],['Before training','pretrain','python3 iolin.py call pretrain --example'],['During training','intratrain','python3 iolin.py call intratrain --example']].filter(function(t){return !have[t[1]]});
      if(!todo.length){say(['You’ve run every kind of check. Keep the evidence:',cmd('python3 iolin.py export')]);return}
      var p=['Not run on this computer yet:'];todo.slice(0,3).forEach(function(t){p.push(el('div',null,t[0]));p.push(cmd(t[2]))});if(/call/.test(todo[0][2])&&!(D.account&&D.account.connected))p.push('Live ones need you signed in once: iolin login');say(p)},
    agents:function(){document.getElementById('ag-b').click();say('Opened Agents: every agent session on this computer this week, by workspace. Pick a role at the top.')},
    now:function(){var W=window.__w||D.watch||{},ag=(W.agents||[]).length,ap=(W.apps||[]).length,mo=(W.apps||[]).reduce(function(n,a){return n+(a.models||[]).length},0),rn=(W.runs||LV||[]).length;
      say((ag||ap||rn)?('Right now: '+ag+' coding agent'+(ag===1?'':'s')+', '+ap+' AI app'+(ap===1?'':'s')+(mo?' with '+mo+' loaded model'+(mo===1?'':'s'):'')+', '+rn+' iolin run'+(rn===1?'':'s')+'. The Live column on today has the detail.'):'Nothing is running right now. The Live column fills in when an agent or an iolin run starts.')},
    plan:function(){document.getElementById('acct-b').click();say('Opened Account: your plan, and which checks and endpoints it runs.')},
    tidy:function(){say('Putting every card back in its column.');setTimeout(window.__tidy,500)},
    help:function(){say(['I read this bridge and run signature checks in this page. I can’t see your files or call the API. Ask about failed checks, what to run next, what’s running now, your plan, or try to fake a receipt.'])}};
  var CH=[['Try to fake a receipt','fake'],['Re-check my live answer','mine'],['What failed?','failed'],['What should I run next?','next'],['What\u2019s running now?','now'],['Agent landscape','agents'],['My plan','plan'],['Put the cards back','tidy']];
  var sug=document.getElementById('sug');function sugs(on){chips.hidden=!on;sug.setAttribute('aria-expanded',on)}sug.onclick=function(){sugs(chips.hidden)};
  chips.addEventListener('click',function(){sugs(false)});
  CH.forEach(function(c){var b=el('button',null,c[0]);b.setAttribute('role','menuitem');b.type='button';b.onclick=function(){say(c[0],true);A[c[1]]()};chips.appendChild(b)});
  function route(t){t=t.toLowerCase();
    if(/fake|tamper|forge|edit|change|cheat/.test(t))return 'fake';if(/my (live|answer|receipt)|re-?check|saved/.test(t))return 'mine';
    if(/fail|broke|wrong|\bred\b/.test(t))return 'failed';if(/running|lm studio|ollama|\bports?\b|right now|\bopen\b/.test(t))return 'now';if(/\bnext\b|\brun\b|\bstart|todo|should/.test(t))return 'next';
    if(/landscape|role|team|department|claude|codex|gemini|sessions|workspace|compan/.test(t))return 'agents';if(/now|running|live|agent|model|lm studio|ollama|port/.test(t))return 'now';if(/plan|account|key|endpoint|scale|pro|starter|price|limit/.test(t))return 'plan';
    if(/tidy|order|reset|mess/.test(t))return 'tidy';return 'help'}
  // provider picker, like the iolin CLI's /backend: the bridge's own answers, a local model that's already loaded, or a cloud model with its key set up
  var PROV=[{id:'board',name:'Bridge (offline)',where:'local',models:['']}],cur={id:'board',model:''},TURNS=[];
  var pv=document.getElementById('pv'),pvm=document.getElementById('pvm'),pvl=document.getElementById('pvl'),pvn=document.getElementById('pvn'),pvd=document.getElementById('pvd');
  try{var sv=JSON.parse(localStorage.getItem('iolin-prov')||'null');if(sv)cur=sv}catch(e){}
  function note(){var p=PROV.filter(function(x){return x.id===cur.id})[0]||PROV[0];if(p.id!==cur.id)cur={id:'board',model:''};
    pvl.textContent=p.id==='board'?p.name:p.name+' · '+cur.model;pvd.className=p.where;
    pvn.hidden=p.where!=='cloud';pvn.textContent=p.where==='cloud'?'Your question and a short bridge summary (counts, check names, run times; no keys, no folders) go to '+p.name+'.':''}
  function menu(){pvm.innerHTML='';PROV.forEach(function(p){p.models.forEach(function(m){var b=el('button',null,'');b.type='button';b.setAttribute('role','menuitemradio');b.setAttribute('aria-checked',cur.id===p.id&&cur.model===m);
      b.appendChild(el('i',p.where));b.appendChild(el('b',null,p.name));if(m)b.appendChild(el('small',null,m));b.appendChild(el('em',null,p.where==='cloud'?'cloud':'local'));
      b.onclick=function(){cur={id:p.id,model:m};try{localStorage.setItem('iolin-prov',JSON.stringify(cur))}catch(e){}pvm.hidden=true;pv.setAttribute('aria-expanded','false');note();say(p.id==='board'?'Back to answers from the bridge itself.':p.name+(m?' ('+m+')':'')+' will answer your questions. The buttons below still answer from the bridge.')};pvm.appendChild(b)})});
    if(D.serve){var ad=el('button','pva','+ Add a provider (frontier or local)');ad.type='button';ad.onclick=function(e){e.stopPropagation();addForm()};pvm.appendChild(ad)}
    PROV.filter(function(p){return p.added}).forEach(function(p){var rm=el('button','pvr','Remove '+p.name+' \u00B7 '+p.models[0]);rm.type='button';rm.onclick=function(e){e.stopPropagation();post('/api/providers/remove',{id:p.id}).then(reloadProv)};pvm.appendChild(rm)});
    var hint=el('p','pvh',D.serve?'Local models show here once loaded in LM Studio or Ollama (the bridge never loads one). Cloud: set ANTHROPIC_API_KEY, or OPENAI_API_KEY with IOLIN_OPENAI_MODEL, then run iolin bridge.':'Run iolin bridge to use LM Studio, Ollama or a cloud model here. This file can only use the bridge’s own answers.');pvm.appendChild(hint)}
  function post(u,b){return fetch(u,{method:'POST',headers:{'Content-Type':'application/json','X-Iolin-Token':TK},body:JSON.stringify(b)}).then(function(r){return r.json()})}
  function reloadProv(){return fetch('/api/providers',{headers:{'X-Iolin-Token':TK},cache:'no-store'}).then(function(r){return r.json()}).then(function(p){PROV=p;note();menu()})}
  var HINT={claude:'claude-sonnet-5-5',openai:'the model id in your OpenAI account',gemini:'the Gemini model id',openrouter:'a model id from openrouter.ai',local:'the model the server has loaded'};
  function addForm(){pvm.innerHTML='';var f=el('form','pvf');f.appendChild(el('b',null,'Add a provider'));
    var sel=el('select');[['claude','Claude (Anthropic)'],['openai','OpenAI'],['gemini','Gemini (Google)'],['openrouter','OpenRouter'],['local','Local or network server (OpenAI-style: LM Studio, Ollama, vLLM)']].forEach(function(o){var op=el('option',null,o[1]);op.value=o[0];sel.appendChild(op)});
    var base=el('input');base.placeholder='http://192.168.1.20:1234/v1';var nm=el('input');nm.placeholder='Name (optional), e.g. Studio Mac';var md=el('input');md.required=true;var ky=el('input');ky.type='password';ky.autocomplete='off';ky.placeholder='API key';
    var msg=el('p','pvh','');function kind(){var l=sel.value==='local';base.hidden=nm.hidden=!l;ky.hidden=l;md.placeholder='Model: '+HINT[sel.value];msg.textContent=l?'Nothing is loaded: the server answers only with a model it already has.':'The key goes to the bridge server on this computer and is kept in your Keychain. This page doesn\u2019t keep it.'}
    sel.onchange=kind;[sel,base,nm,md,ky].forEach(function(x){x.setAttribute('aria-label',x.placeholder||'Provider');f.appendChild(x)});var go=el('button',null,'Save');go.type='submit';f.appendChild(go);var bk=el('button','pvr','Back');bk.type='button';bk.onclick=function(){menu()};f.appendChild(bk);f.appendChild(msg);kind();
    f.addEventListener('click',function(e){e.stopPropagation()});
    f.onsubmit=function(e){e.preventDefault();msg.textContent='Saving\u2026';post('/api/providers/add',{preset:sel.value,base:base.value,name:nm.value,model:md.value,key:ky.value}).then(function(d){ky.value='';if(d.ok){cur={id:d.id,model:md.value};try{localStorage.setItem('iolin-prov',JSON.stringify(cur))}catch(x){}reloadProv().then(function(){pvm.hidden=true;pv.setAttribute('aria-expanded','false')})}else msg.textContent=d.error||'Not saved.'}).catch(function(){msg.textContent='The bridge server didn\u2019t answer.'})};
    pvm.appendChild(f);md.focus()}
  pv.onclick=function(){var on=pvm.hidden;pvm.hidden=!on;pv.setAttribute('aria-expanded',on);if(on)menu()};
  if(D.serve){var TK=new URLSearchParams(location.search).get('t');fetch('/api/providers',{headers:{'X-Iolin-Token':TK},cache:'no-store'}).then(function(r){return r.json()}).then(function(p){PROV=p;note()}).catch(function(){note()})}else note();
  function summary(){var home=/\/Users\/[^/\s]+/g,p=0,c=0,f=[];S.forEach(function(s){s.checks.forEach(function(k){c++;if(k.ok)p++;else f.push(k.title+' ('+s.at.slice(0,10)+')')})});
    var L=['Checks: '+p+' of '+c+' passed across '+S.length+' runs.'];if(f.length)L.push('Failed: '+f.slice(-6).join('; '));
    S.slice(-8).forEach(function(s){L.push('Run '+s.at.slice(0,16).replace('T',' ')+' UTC: '+(s.title||(s.checks.every(function(k){return k.ok})?'all passed':'a check failed'))+' · '+String(s.cmd).replace(home,'~'))});
    var ag=D.agents||[];if(ag.length){var W={};ag.forEach(function(a){var w=agWs(a);W[w]=(W[w]||0)+1});L.push('Agent sessions this week: '+ag.length+'; by workspace: '+Object.keys(W).slice(0,5).map(function(w){return w+' '+W[w]}).join(', '))}
    var A2=D.account||{};if(A2.me&&A2.me.ok)L.push('Plan: '+A2.me.plan);return L.join('\n')}
  form.onsubmit=function(e){e.preventDefault();var t=q.value.trim();if(!t)return;q.value='';say(t,true);
    if(cur.id==='board'||!D.serve){A[route(t)]();return}
    TURNS.push({role:'user',content:t});var b=say('…');b.classList.add('wait');
    fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','X-Iolin-Token':TK},body:JSON.stringify({provider:cur.id,model:cur.model,messages:TURNS,context:summary()})})
      .then(function(r){return r.json()}).then(function(d){b.classList.remove('wait');b.textContent=d.text||d.error||'No answer.';if(d.text)TURNS.push({role:'assistant',content:d.text});log.scrollTop=log.scrollHeight})
      .catch(function(){b.classList.remove('wait');b.textContent='The bridge server didn’t answer. Is iolin bridge still running?'})};
  function hello(){var n=S.length,p=S.reduce(function(a,s){return a+s.checks.filter(function(c){return c.ok}).length},0),all=S.reduce(function(a,s){return a+s.checks.length},0);
    say(n?('Hi. This bridge has '+n+' session'+(n>1?'s':'')+', '+p+' of '+all+' checks passed. Ask, or tap the arrow by the box for suggestions.'):'Hi. Nothing has run yet. Try faking a receipt, or run python3 iolin.py in the kit folder.')}
  // hover a card while the chat is open: the pip offers to explain it
  surf.addEventListener('pointerover',function(e){if(box.hidden)return;var cd=e.target.closest&&e.target.closest('.card');if(!cd||cd===surf.__hv)return;surf.__hv=cd;
    clearTimeout(surf.__ht);surf.__ht=setTimeout(function(){var id=cd.dataset.id.split('|'),s=S.filter(function(x){return x.at===id[0]})[0],c=s&&s.checks[+id[1]];if(!c)return;
      say([c.title+' · '+(c.ok?'passed':'failed')+' · '+when(s.at)+'. '+c.what].concat(s.receipt&&+id[1]===0?[receiptBox(s.receipt,'Its receipt, re-checked now')]:[]))},700)});
})();
// reflow: the cards in one column stack top to bottom in their order, 16px apart, so nothing overlaps
function reflow(colX){
  var list=[].filter.call(surf.querySelectorAll('.card'),function(c){return Math.abs(c._x-colX)<1}).sort(function(a,b){return a._y-b._y});
  var y=LANE+TOP;list.forEach(function(c){c._y=y;c.classList.add('flow');c.style.transform='translate('+c._x+'px,'+y+'px)';pos[c.dataset.id]={col:SLOTAT[c._x],y:y};y+=c.offsetHeight+16});
  setTimeout(function(){list.forEach(function(c){c.classList.remove('flow')})},260);
  try{localStorage.setItem(KEY,JSON.stringify(pos))}catch(e){}}
// a position saved under an older layout can sit where an Agents card now is: such a card goes back to its own column
[].forEach.call(surf.querySelectorAll('.card'),function(c){var x=c._col&&ATX[c._col]!=null?ATX[c._col]:c._dx;if(x==null)return;c._x=x;c.style.transform='translate('+x+'px,'+c._y+'px)'});
SLOTS.forEach(function(x){reflow(x)});
window.__tidy=function(){pos={};try{localStorage.removeItem(KEY)}catch(e){}location.reload()};
view.addEventListener('pointerdown',function(e){if(e.target.closest('.card,button,a,input,select,textarea,label,summary,[role=button]'))return;   /* a press on a control is a click, not the start of a pan: capturing the pointer would swallow it */surf.classList.remove('snap');view.setPointerCapture(e.pointerId);view.classList.add('panning');
  var sx=e.clientX-cam.x,sy=e.clientY-cam.y,raf=0;function mv(ev){cam.x=ev.clientX-sx;cam.y=ev.clientY-sy;if(!raf)raf=requestAnimationFrame(function(){raf=0;apply()})}
  function up(){view.removeEventListener('pointermove',mv);view.removeEventListener('pointerup',up);view.classList.remove('panning')}
  view.addEventListener('pointermove',mv);view.addEventListener('pointerup',up)});
function zoomAt(f,cx,cy){surf.classList.remove('snap');var z=Math.min(2.5,Math.max(.2,cam.z*f));cam.x=cx-(cx-cam.x)*(z/cam.z);cam.y=cy-(cy-cam.y)*(z/cam.z);cam.z=z;apply()}
view.addEventListener('wheel',function(e){e.preventDefault();surf.classList.remove('snap');if(e.ctrlKey||e.metaKey)zoomAt(Math.exp(-e.deltaY/300),e.clientX,e.clientY);else{cam.x-=e.deltaX;cam.y-=e.deltaY;apply()}},{passive:false});
function readZ(){return Math.min(1,Math.max(.55,(innerWidth-24)/(COLW+20)))}
function hudH(){return document.querySelector('.hud').getBoundingClientRect().bottom}
function glide(){surf.classList.add('snap');apply()}
// tap a card: it comes to the middle at reading size
function centerOn(x0,y0,w){cam.z=readZ();cam.x=innerWidth/2-(x0+w/2)*cam.z;cam.y=hudH()+20-y0*cam.z;glide()}
var cur=-1,chips=window.__chips=[];
function place(i){var c=cols[i],z=readZ(),w=Math.max(c.w,300);cam.z=z;cam.x=w*z<=innerWidth-40?(innerWidth-w*z)/2-c.x*z:20-c.x*z;cam.y=hudH()+20;
  cur=i;chips.forEach(function(b,k){b.setAttribute('aria-current',k===i)});cols.forEach(function(cc,k){cc.el.classList.toggle('cur',k===i)});
  if(chips[i])chips[i].scrollIntoView({block:'nearest',inline:'nearest'})}
// tap a day: the bridge glides to that day at reading size; scroll reads down it
function snapDay(i){if(!cols[i]||cols[i].none)return;if(cols[i].coll){window.__expand(i);return}place(i);glide()}
var nav=document.getElementById('days');
cols.forEach(function(c,i){
  var b=el('button',c.none?'none':''),parts=c.label.split(', ');
  b.appendChild(document.createTextNode(parts.length>1?parts[0]+' '+(parts[1].match(/\d+/)||[''])[0]:c.label));
  b.appendChild(el('small',null,c.live?(LV.length?LV.length+' running':'now'):c.none?'no runs':[c.list.length?(function(n){return n+' run'+(n>1?'s':'')})(c.list.reduce(function(a,x){return a+(x.runs?x.runs.length:1)},0)):'',c.ag&&c.ag.length?c.ag.length+' agent'+(c.ag.length>1?'s':''):''].filter(Boolean).join(' \u00B7 ')));
  if(c.none)b.disabled=true;else b.addEventListener('click',function(){snapDay(i)});
  nav.appendChild(b);chips.push(b);
  if(!c.none){c.el.style.cursor='pointer';c.el.addEventListener('pointerdown',function(e){e.stopPropagation()});c.el.addEventListener('click',function(){snapDay(i)})}});
function step(d){var i=cur+d;while(cols[i]&&cols[i].none)i+=d;if(cols[i])snapDay(i)}
document.getElementById('dp').onclick=function(){step(-1)};
document.getElementById('dn').onclick=function(){step(1)};
[].forEach.call(document.querySelectorAll('.zl button'),function(b){b.onclick=function(){var lv=b.dataset.zl,i=cur>=0?cur:cols.length-1;
  if(lv==='cards'){place(i);glide();return}var z=lv==='week'?Math.max(.2,Math.min(.45,(innerWidth-40)/Math.max(1,W))):.7;var cx=innerWidth/2,c=cols[i];
  cam.z=z;cam.x=lv==='week'?20:cx-(c.x+150)*z;cam.y=hudH()+20;glide()}});
document.getElementById('zi').onclick=function(){zoomAt(1.2,innerWidth/2,innerHeight/2)};
document.getElementById('zo').onclick=function(){zoomAt(1/1.2,innerWidth/2,innerHeight/2)};
addEventListener('keydown',function(e){if(e.key==='ArrowLeft')step(-1);else if(e.key==='ArrowRight')step(1);else if(e.key==='+'||e.key==='=')zoomAt(1.2,innerWidth/2,innerHeight/2);else if(e.key==='-')zoomAt(1/1.2,innerWidth/2,innerHeight/2)});
// open on the latest day with runs, readable at once
fillLive(D.watch,LV);
var latest=cols.length-2;while(latest>0&&cols[latest].none)latest--;
var saved=null;try{saved=JSON.parse(sessionStorage.getItem('iolin-cam')||'null')}catch(e){}
var goto=null;try{goto=sessionStorage.getItem('iolin-goto');sessionStorage.removeItem('iolin-goto')}catch(e){}
var gi=goto?cols.map(function(c){return c.label}).indexOf(goto):-1;
if(gi>=0){if(saved){cam=saved.cam;apply()}requestAnimationFrame(function(){requestAnimationFrame(function(){place(gi);glide()})})}else if(saved){cam=saved.cam;cur=saved.cur;apply();chips.forEach(function(b,k){b.setAttribute('aria-current',k===cur)})}else{place(LV.length?cols.length-1:latest);apply()}
addEventListener('beforeunload',function(){try{sessionStorage.setItem('iolin-cam',JSON.stringify({cam:cam,cur:cur}))}catch(e){}});
function termLook(){   // the active theme's colours as #rrggbb, so Terminal opens in the same look (a 1px canvas resolves oklch and color-mix)
  try{var cs=getComputedStyle(document.documentElement),cv=document.createElement('canvas');cv.width=cv.height=1;var x=cv.getContext('2d',{willReadFrequently:true}),o={};
    [['bg','--paper'],['fg','--ink'],['accent','--ring'],['muted','--muted']].forEach(function(k){x.clearRect(0,0,1,1);x.fillStyle='#000';x.fillStyle=cs.getPropertyValue(k[1]).trim()||'#000';x.fillRect(0,0,1,1);var d=x.getImageData(0,0,1,1).data;o[k[0]]='#'+[d[0],d[1],d[2]].map(function(n){return ('0'+n.toString(16)).slice(-2)}).join('')});
    o.theme=document.documentElement.getAttribute('data-theme')||'auto';return o}catch(e){return null}}
if(D.serve){var TOK=new URLSearchParams(location.search).get('t');var pollN=0;(function poll(){pollN++;if(!document.hidden||pollN%20===0)fetch('/api/live',{headers:{'X-Iolin-Token':TOK},cache:'no-store'}).then(function(r){return r.json()}).then(function(w){lastOk=Date.now();if(w.v&&D.v&&w.v!==D.v&&Date.now()-(window.__t0||(window.__t0=Date.now()))>20000){location.reload();return}fillLive(w,w.runs)}).catch(function(){});var sending=Object.keys(window.__sentT||{}).some(function(k){return window.__sentT[k]>Date.now()});setTimeout(poll,sending?1000:3000)})();   /* every second while a Send is running, so its row lights as soon as the answer is signed */addEventListener('visibilitychange',function(){if(!document.hidden)pollN=19})}
else if(LV.length)setTimeout(function(){location.reload()},5000);   // the static file refreshes itself while an iolin run works
})();
</script></body></html>"""


ACCOUNT = BOARD_HOME / "account.json"


CHAIN = BOARD_HOME / "chain.json"
NAMES = {"/v1/pretrain/checks": "Before training", "/v1/intratrain/checkpoints": "During training", "/v1/forwardtrain/gates": "Release gate",
         "/v1/agents/scores": "Agent setups", "/v1/otel/v1/traces": "Production traces", "/v1/iolin/run_check": "iolin run", "/v1/threads/use": "Metered use"}


def _ts(at):
    """Seconds since 1970 from an ISO time with any number of fraction digits (the API sends 5 or 6; Python 3.9's parser takes only 3 or 6)."""
    import calendar
    a = str(at); m = re.match(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?", a)
    if not m: raise ValueError(a)
    return calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) + float(m.group(2) or 0)


def chain_sessions(days=7, max_age=30):
    """Every signed answer on your key in the last `days`, from GET /v1/chain (not counted): calls made by any client (the kit, MCP tools,
    the /iot skill, curl). Rows carry time, endpoint, verdict and request id, never the request or the answer. Cached 5 minutes."""
    key = os.environ.get("IOT_KEY", "").strip()
    if not key: return []
    try:
        c = json.loads(CHAIN.read_text())
        if time.time() - c.get("_t", 0) < max_age: return c.get("rows", [])
    except (OSError, ValueError): pass
    since = time.time() - days * 86400; rows, before = [], None
    try:
        t = term()
        for _ in range(20):   # at most 20 pages
            code, d, _, _ = t.http("GET", "/v1/chain?limit=200" + (f"&before_seq={before}" if before else ""), key=key)
            if code != 200 or not isinstance(d, dict): break
            page = d.get("rows") or []
            rows += page
            if not page or not d.get("next_before_seq"): break
            oldest = min(_ts(r["at"]) for r in page)
            if oldest < since: break
            before = d["next_before_seq"]
        ok = d.get("chain_ok") if isinstance(d, dict) else None
    except Exception: return []
    keep = []
    for r in rows:
        try: ts = _ts(r["at"])
        except (ValueError, KeyError): continue
        if ts < since: continue
        v = str(r.get("verdict") or "ABSTAIN").upper(); ep = str(r.get("endpoint") or "")
        keep.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(ts)) + ".%03dZ" % int(ts % 1 * 1000), "kind": "chain", "seq": r.get("seq"),
                     "request_id": r.get("request_id"), "cmd": "POST " + ep, "title": f"{NAMES.get(ep, ep)}: {v}",
                     "reads": {"where": "iolin API", "what": [ep, "another client: MCP tools, /iot, curl or the kit"]},
                     "checks": [{"title": NAMES.get(ep, ep), "what": "a signed answer on your key; the answer stayed with the client that asked, so it isn't re-checked here",
                                 "ok": v == "PASS", "v": v, "tamper": False, "lines": [[v, f"seq {r.get('seq')} on your key's chain" + (" (chain checks out)" if ok else "")]]}]})
    keep.sort(key=lambda x: x["at"])
    try: CHAIN.write_text(json.dumps({"_t": time.time(), "rows": keep}))
    except OSError: pass
    return keep


HOST_BASE = os.environ.get("IOLIN_HOST_BASE", "http://127.0.0.1:18787").rstrip("/")
HOST_HOME = Path(os.path.expanduser(os.environ.get("IOLIN_HOST_HOME", "~/.iolin")))   # the host's own home: console.token lives there
HOST_TENANT = BOARD_HOME / ".host-tenant.json"
_HOSTC = {"at": 0, "v": None, "sess_at": 0, "sess": []}


def _host_tok():
    try: return (HOST_HOME / "console.token").read_text().strip() or None
    except OSError: return None


def _host_call(path, body=None, admin=False, bearer=None, timeout=2.0):
    """One call to the iolin host on this computer. The console token and tenant key are read here and never reach the page."""
    import urllib.request, urllib.error
    h = {"Accept": "application/json"}
    t = _host_tok() if admin else None
    if t: h["X-Iolin-Console"] = t
    if bearer: h["Authorization"] = "Bearer " + bearer
    data = json.dumps(body).encode() if body is not None else None
    if data is not None: h["Content-Type"] = "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(HOST_BASE + path, data=data, headers=h), timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try: return e.code, json.loads(e.read() or b"{}")
        except ValueError: return e.code, {}
    except (OSError, ValueError): return 0, None


def _svc_summary(d):
    out = []
    for k, v in (d or {}).items():
        if k in ("probe", "gate") or isinstance(v, (dict, list)) or v in (None, ""): continue
        out.append(f"{k.replace('_', ' ')} {v}")
        if len(out) == 3: break
    return " · ".join(out)


def _host_key():
    try: return json.loads(HOST_TENANT.read_text()).get("key")
    except (OSError, ValueError): return None


def host_status(fresh=False):
    """iopearl, on the bridge: the host's /v1/health rows (host, policy, sandbox, receipts, model), the model probe and
    gate, and the bridge's guests. Read every live poll, cached 8 s. Nothing here when no host is running."""
    if not fresh and _HOSTC["v"] is not None and time.time() - _HOSTC["at"] < 8: return _HOSTC["v"]
    st, hl = _host_call("/v1/health", admin=True, timeout=6)   # the host's health checks the internet and the model server: give it time
    if st != 200 or not isinstance(hl, dict): v = {"up": False, "base": HOST_BASE}
    else:
        _, pr = _host_call("/v1/health/model-probe", admin=True, timeout=6); pr = pr if isinstance(pr, dict) else {}
        svcs = {}
        for n, sv in (hl.get("services") or {}).items():
            if isinstance(sv, dict): svcs[n] = {"status": str(sv.get("status") or "?"), "checked_at": sv.get("checked_at"), "summary": _svc_summary(sv.get("detail") if isinstance(sv.get("detail"), dict) else {})}
        g = pr.get("gate") or {}; pb = pr.get("probe") or {}
        v = {"up": True, "base": HOST_BASE, "admin": bool(_host_tok()), "uptime_s": hl.get("uptime_s"), "policy_version": hl.get("policy_version"),
             "offline_mode": hl.get("offline_mode"), "services": svcs,
             "probe": {"verdict": pb.get("verdict"), "passed": pb.get("passed"), "answered": pb.get("answered"), "n": pb.get("n"), "p95_ms": pb.get("p95_ms"),
                       "gate": g.get("state"), "reason": g.get("reason"), "model": pr.get("model"), "kind": pr.get("kind")}}
        k = _host_key()
        if k:
            gs, ga = _host_call("/v1/agents", bearer=k, timeout=1.5)
            lst = ga.get("agents", ga) if isinstance(ga, dict) else ga
            v["guests"] = [{"id": a.get("id"), "template": a.get("template"), "state": a.get("state"), "size": a.get("size")} for a in (lst if isinstance(lst, list) else []) if isinstance(a, dict)]
        if v["admin"]:
            _, tp = _host_call("/v1/templates", timeout=1.5)
            v["templates"] = sorted(tp) if isinstance(tp, dict) else []
    _HOSTC.update(at=time.time(), v=v); return v


def host_probe(req):
    """Run the model probe now; with accept, a PASS becomes the last-known-good (a signed admin event on the host)."""
    if not _host_tok(): return 403, {"error": "no host console token in " + str(HOST_HOME)}
    st, out = _host_call("/v1/health/model-probe", body={"accept": bool(req.get("accept"))}, admin=True, timeout=180)
    _HOSTC["at"] = 0; _HOSTC["sess_at"] = 0
    return (st or 502), (out if isinstance(out, dict) else {"error": "the host did not answer"})


def host_guest(req):
    """Add the next guest: the bridge keeps one tenant on the host (made once with the console token; its key stays in
    ~/iolin/.host-tenant.json, owner-only) and asks the host for a sandboxed agent from a template."""
    tpl = str(req.get("template") or "")
    if not _host_tok(): return 403, {"error": "no host console token in " + str(HOST_HOME)}
    key = _host_key()
    if not key:
        st, t = _host_call("/v1/console/tenants", body={"name": "board", "max_agents": 8, "kind": "internal"}, admin=True)
        if st != 200 or not isinstance(t, dict) or not t.get("key"): return (st or 502), {"error": "could not make the bridge's tenant on the host"}
        key = t["key"]
        try:
            BOARD_HOME.mkdir(parents=True, exist_ok=True); fd = os.open(HOST_TENANT, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f: json.dump({"key": key, "tenant": (t.get("tenant") or {}).get("id")}, f)
        except OSError: pass
    st, out = _host_call("/v1/agents", body={"template": tpl}, bearer=key, timeout=180)
    _HOSTC["at"] = 0; _HOSTC["sess_at"] = 0
    return (st or 502), (out if isinstance(out, dict) else {"error": "the host did not answer"})


def _edv():
    for f in (HERE / "receipt" / "verify_receipt.py", HERE.parent / "verify_receipt.py"):
        if f.exists():
            sp = importlib.util.spec_from_file_location("iolin_vr", f); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
            return m.ed25519_verify
    return None


def _hcanon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def host_sessions():
    """The host's signed admin events land on the bridge, one report per day: each event's Ed25519 signature checked
    against the host key and its link to the one before (the host's own verify_chain rule), plus the run receipts it indexed."""
    if time.time() - _HOSTC["sess_at"] < 30: return _HOSTC["sess"]
    out = []
    if _host_tok():
        st, ev = _host_call("/v1/admin/events?limit=500", admin=True, timeout=3)
        _, pk = _host_call("/v1/host/pubkey", timeout=2)
        _, rc = _host_call("/v1/admin/receipts?limit=200", admin=True, timeout=3)
        evs = (ev or {}).get("events") if isinstance(ev, dict) else None
        if st == 200 and isinstance(evs, list):
            import base64, hashlib
            vf = _edv()
            try: pub = base64.b64decode((pk or {}).get("pubkey") or (ev or {}).get("host_pubkey") or "")
            except ValueError: pub = b""
            prev, days = None, {}
            for i, e in enumerate(evs):
                rec = e.get("record", e) if isinstance(e, dict) else {}
                if isinstance(rec, str):
                    try: rec = json.loads(rec)
                    except ValueError: rec = {}
                body = {k: v for k, v in rec.items() if k != "signature"}
                try: sig = base64.b64decode(rec.get("signature") or "")
                except ValueError: sig = b""
                sig_ok = bool(vf and pub and body.get("alg", "ed25519") == "ed25519" and vf(pub, _hcanon(body), sig))
                link_ok = i == 0 or rec.get("prev_event_digest") == prev   # the first in this window may link to an older one
                prev = "sha256:" + hashlib.sha256(_hcanon(rec)).hexdigest()
                at = rec.get("at") or rec.get("signed_at") or ""
                try: d = time.strftime("%Y-%m-%d", time.localtime(_ts(at)))
                except (ValueError, TypeError): continue
                days.setdefault(d, []).append((sig_ok and link_ok, rec, at))
            rcs = (rc or {}).get("receipts") if isinstance(rc, dict) else []
            for r in rcs if isinstance(rcs, list) else []:
                try: d = time.strftime("%Y-%m-%d", time.localtime(_ts(r.get("created") or "")))
                except (ValueError, TypeError): continue
                days.setdefault(d, [])
            for d, items in sorted(days.items()):
                runs = [r for r in (rcs if isinstance(rcs, list) else []) if str(r.get("created", ""))[:10] == d]
                bad = [x for x in items if not x[0]]
                last = max([x[2] for x in items] + [str(r.get("created") or "") for r in runs] or [d + "T12:00:00Z"])
                lines = [["PASS" if ok else "FAIL", f"#{rec.get('seq')} {rec.get('event', '?')} · {rec.get('actor', '?')}"] for ok, rec, _ in items[-40:]]
                lines += [["LISTED", f"run receipt · {r.get('kind', '?')} · {str(r.get('digest', ''))[:23]}"] for r in runs[:40]]
                n = len(items)
                out.append({"at": last if "T" in last else d + "T12:00:00.000Z", "kind": "host", "cmd": f"iolin host · {n} signed events · {len(runs)} run receipts",
                            "title": f"iolin host: {n} signed event{'s' if n != 1 else ''}, {len(runs)} run receipt{'s' if len(runs) != 1 else ''}",
                            "reads": {"where": "iolin host", "what": [("chain intact" if not bad else f"{len(bad)} event(s) failed the check"), "checked offline with the host's public key"]},
                            "checks": [{"title": "Signed admin log", "what": "each event signed by the host key and linked to the one before", "ok": not bad,
                                        "v": "PASS" if not bad else "FAIL", "tamper": bool(bad), "lines": lines or [["LISTED", "no admin events this day"]]}]})
    _HOSTC.update(sess_at=time.time(), sess=out); return out


CALL_EP = {"gates": "/v1/forwardtrain/gates", "pretrain": "/v1/pretrain/checks", "intratrain": "/v1/intratrain/checkpoints", "agents": "/v1/agents/scores",
           "otel": "/v1/otel/v1/traces", "threads": "/v1/threads/use", "receipts": "/v1/receipts/check"}


def notify(title, text):
    """A desktop notification (macOS), so an answer signed by curl in another terminal shows up even with the browser behind."""
    if sys.platform != "darwin" or os.environ.get("IOLIN_NO_NOTIFY"): return
    q = lambda x: str(x).replace("\\", "").replace('"', "'")[:120]
    try: subprocess.Popen(["osascript", "-e", f'display notification "{q(text)}" with title "{q(title)}"'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError: pass


def ran_today():
    """Today's signed API calls by endpoint, for the bridge's "Run it yourself" card: every client on your key (GET /v1/chain,
    so a curl from the site lights it up too) plus the kit's own calls. Newest first per endpoint."""
    today, out = time.strftime("%Y-%m-%d"), {}
    def add(ep, at, v):
        try: ts = _ts(at)
        except (ValueError, TypeError): return
        if time.strftime("%Y-%m-%d", time.localtime(ts)) != today: return
        if ep not in out or ts > out[ep]["ts"]: out[ep] = {"ep": ep, "at": at, "ts": ts, "v": v}
    try:
        for c in chain_sessions(7, max_age=(10 if time.time() - _SEND_AT[0] < 120 else 300)): add(c["cmd"].split(" ", 1)[-1], c["at"], (c.get("title") or "").rsplit(": ", 1)[-1])
    except Exception: pass
    try:
        for hst in history():
            m = re.search(r"\bcall (\w+)", hst.get("cmd") or "")
            if m and m.group(1) in CALL_EP:
                ck = hst.get("checks") or []
                add(CALL_EP[m.group(1)], hst.get("at"), "PASS" if ck and all(x.get("ok") for x in ck) else "FAIL" if ck else "")
    except Exception: pass
    return sorted(out.values(), key=lambda x: -x["ts"])


def _num(x):
    if isinstance(x, float): return f"{x:.4g}"
    return str(x)


def _gate_line(where, g):
    m, v, t, rule = g.get("metric") or where, g.get("value"), g.get("threshold"), g.get("rule") or ""
    s = f"{where + ': ' if where and where != m else ''}{m} {_num(v)}, needs {rule} {_num(t)}".replace("  ", " ")
    ci = g.get("ci95")
    if isinstance(ci, list) and len(ci) == 2: s += f" (95% interval {_num(ci[0])}–{_num(ci[1])})"
    return s


def explain(ans, ep=""):
    """What failed and what to do next, from a saved answer: read straight off the signed answer (the API's own fields), no guessing.
    Returns {"culprit": [...], "next": [...]} for a FAIL or ABSTAIN, {} for a PASS."""
    if not isinstance(ans, dict): return {}
    v = str(ans.get("verdict") or "").upper(); ep = ep or str((ans.get("receipt") or {}).get("endpoint") or "")
    culprit, nxt, cand = [], [], ans.get("candidate") or ans.get("checkpoint") or ""
    def gates(gs, where=""):
        for name, g in (gs or {}).items():
            if isinstance(g, dict) and str(g.get("verdict", "")).upper() in ("FAIL", "ABSTAIN"):
                gv = str(g["verdict"]).upper(); culprit.append([gv, _gate_line(where, g)])
                m, t, rule = g.get("metric") or name, _num(g.get("threshold")), g.get("rule") or ""
                if gv == "ABSTAIN":
                    nxt.append(f"Send more rows for {m} (as {{k, n}} counts) so the interval clears {t}: too little evidence is never a pass.")
                elif rule == "at most":
                    nxt.append(f"Bring {m} under {t}{' in ' + where if where else ''}, then run the gate again.")
                else:
                    nxt.append(f"Raise {m} to at least {t}{' in ' + where if where else ''}, then run the gate again.")
    gates(ans.get("gates"))
    for grp in ans.get("groups") or []:   # production traces: one block per model and operation
        if isinstance(grp, dict) and str(grp.get("verdict", "")).upper() in ("FAIL", "ABSTAIN"):
            gates(grp.get("gates"), f"{grp.get('model', '?')} {grp.get('operation', '')}".strip())
    FIX = {"leakage": "Take the listed eval rows out of the training set, then run the checks again.",
           "dedup": "Drop the duplicate training rows listed, then run the checks again.",
           "pii": "Scrub the matches (or drop those rows) before training, then run the checks again."}
    for ck in ans.get("checks") or []:   # before training: leakage, dedup, pii …
        if isinstance(ck, dict) and str(ck.get("verdict", "")).upper() in ("FAIL", "ABSTAIN"):
            nm = ck.get("check") or ck.get("name") or "check"
            culprit.append([str(ck["verdict"]).upper(), f"{nm}: {ck.get('result') or ck.get('verdict')}"])
            nxt.append(FIX.get(nm, f"Fix what {nm} lists, then run the checks again."))
    if ep.endswith("/checkpoints") and v in ("FAIL", "ABSTAIN"):   # during training: a drop against the last checkpoint
        d = ans.get("delta_vs_prev")
        culprit.append([v, f"{ans.get('checkpoint', 'this checkpoint')} scored {_num(ans.get('score'))} on {ans.get('suite', 'the suite')}"
                        + (f", {_num(d)} vs {ans.get('compared_to')}" if d is not None else "") + (f" ({ans.get('signal')})" if ans.get("signal") else "")])
        nxt.append(f"Don't promote {ans.get('checkpoint', 'it')}: keep {ans.get('compared_to') or 'the last good checkpoint'} and look at what changed since it." if v == "FAIL"
                   else "Score more items (n) so the change clears the noise, then check again.")
    tr = ans.get("traps") or {}
    if isinstance(tr, dict) and tr.get("total") and tr.get("caught", 0) < tr["total"]:
        culprit.append(["FAIL", f"trap rows: caught {tr.get('caught')} of {tr['total']}, so the evidence sent doesn't hold up"])
        nxt.append("Re-export the rows from the source system unchanged and send them again.")
    for x in ans.get("next_run") or []:   # the API's own suggestion for the next run
        if isinstance(x, str) and x not in nxt: nxt.append("API suggests: " + x)
        elif isinstance(x, dict): nxt.append("API suggests: " + str(x.get("do") or x.get("text") or x.get("why") or json.dumps(x, ensure_ascii=False))[:240])
    if v not in ("FAIL", "ABSTAIN") and not culprit: return {}
    if not culprit: culprit.append([v or "FAIL", "the answer's verdict is " + (v or "FAIL") + "; open the saved answer for the full detail"])
    if v == "FAIL" and cand and ep.endswith("/gates"): nxt.insert(0, f"Hold the release of {cand} until this gate passes.")
    seen, out = set(), []
    for n in nxt:
        if n not in seen: seen.add(n); out.append(n)
    return {"culprit": culprit[:8], "next": out[:6]}


def audit_lines(ans, ans_path=None, req_path=None, seq=None, chain_ok=None):
    """The trail an auditor asks for: who signed, when, which request, where on the chain, and how to re-check it with no account."""
    rc = (ans or {}).get("receipt") or {}; ch = (ans or {}).get("chain") or {}
    out = []
    if rc.get("request_id") or (ans or {}).get("request_id"): out.append(["request", str(rc.get("request_id") or ans.get("request_id"))])
    s = ch.get("seq") or seq
    if s is not None: out.append(["chain", f"seq {s} on your key" + (" · chain checks out" if chain_ok else "")])
    if rc.get("signed_at"): out.append(["signed", f"{rc['signed_at']} · {rc.get('alg', 'ed25519')} key {rc.get('key_id', '?')}"])
    if rc.get("answer_sha256"): out.append(["answer", "sha256 " + rc["answer_sha256"][:16] + "…"])
    if ans_path: out.append(["re-check", f"iolin verify {shortp(ans_path)}" + (f" --request {shortp(req_path)}" if req_path else "")])
    return out


def shortp(p):
    p = str(p); h = str(Path.home())
    return "~" + p[len(h):] if p.startswith(h) else p


def answer_index():
    """Saved answers by request id: the kit's own calls, and any answer you save into ~/iolin/answers (curl -o …) shows its culprit too."""
    out, d = {}, BOARD_HOME / "answers"
    try: files = sorted(d.glob("*.answer.json"), key=lambda f: f.stat().st_mtime)[-400:]
    except OSError: return out
    for f in files:
        try: a = json.loads(f.read_text())
        except (OSError, ValueError): continue
        rid = (a.get("receipt") or {}).get("request_id") or a.get("request_id")
        if rid:
            rq = f.with_name(f.name.replace(".answer.json", ".request.json"))
            out[str(rid)] = (a, f, rq if rq.exists() else None)
    return out


def why_for(s, idx):
    """Adds `why` (culprit, next steps, audit) to a run's check: live runs and other clients' answers, when the answer is on this machine."""
    try:
        rid = str(((s.get("receipt") or {}).get("request_id")) or s.get("request_id") or "")
        hit = idx.get(rid) if rid else None
        if s.get("kind") == "chain":
            c = s["checks"][0]; v = c.get("v") or ""
            if hit:
                a, f, rq = hit; w = explain(a); w["audit"] = audit_lines(a, f, rq, s.get("seq"), "checks out" in str(c.get("lines")))
            else:
                w = {"audit": [["request", rid or "?"], ["chain", f"seq {s.get('seq')} on your key" + (" · chain checks out" if "checks out" in str(c.get("lines")) else "")]]}
                if v in ("FAIL", "ABSTAIN"):
                    w["culprit"] = [[v, "the failing check is in the answer, and the answer went to the client that asked (curl, MCP, /iot), not this machine"]]
                    w["next"] = ["Save the answer where the bridge reads it, and this card names the failing check: add  -o ~/iolin/answers/" + (rid or "ID") + ".answer.json  to the curl.",
                                 "Or re-run it through the kit with your own rows: iolin call " + ({"/v1/forwardtrain/gates": "gates", "/v1/pretrain/checks": "pretrain", "/v1/intratrain/checkpoints": "intratrain", "/v1/agents/scores": "agents", "/v1/otel/v1/traces": "otel"}.get(str(s.get("cmd", "")).split(" ", 1)[-1], "gates")) + " @body.json"]
            c["why"] = w
        elif s.get("kind") == "live" and hit:
            a, f, rq = hit; w = explain(a); w["audit"] = audit_lines(a, f, rq)
            for c in s.get("checks") or []: c["why"] = w
    except Exception: pass
    return s


def ran_week():
    """Signed calls per command for the last 7 days (oldest first), for the Monitor chart: {ep: [{"n": calls, "f": fails}, …7]}.
    Every client on your key (GET /v1/chain) plus the kit's own calls not on the chain yet."""
    days = [time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400 * i)) for i in range(6, -1, -1)]
    out = {ep: [{"n": 0, "f": 0} for _ in days] for ep in CALL_EP.values() if ep != "/v1/receipts/check"}
    seen = set()
    def add(ep, at, v, rid=None):
        if ep not in out or (rid and rid in seen): return
        if rid: seen.add(rid)
        try: d = time.strftime("%Y-%m-%d", time.localtime(_ts(at)))
        except (ValueError, TypeError): return
        if d in days:
            cell = out[ep][days.index(d)]; cell["n"] += 1
            if str(v).upper() == "FAIL": cell["f"] += 1
    try:
        for c in chain_sessions(7, max_age=(10 if time.time() - _SEND_AT[0] < 120 else 300)): add(c["cmd"].split(" ", 1)[-1], c["at"], (c.get("title") or "").rsplit(": ", 1)[-1], c.get("request_id"))
    except Exception: pass
    try:
        for hst in history():
            m = re.search(r"\bcall (\w+)", hst.get("cmd") or "")
            if m and m.group(1) in CALL_EP:
                v = str(hst.get("title") or "").rsplit(": ", 1)[-1]
                add(CALL_EP[m.group(1)], hst.get("at"), v, (hst.get("receipt") or {}).get("request_id"))
    except Exception: pass
    return {"days": days, "by": out}


_SEND_AT = [0.0]
SEND_CMDS = ("gates", "pretrain", "intratrain", "agents", "otel", "threads", "kg")


def _kg_check_script():
    """The local knowledge base's freshness check, if this computer has one (KG_DIR/drop-intake/kg_freshness.py); else None."""
    p = KG_DIR / "drop-intake" / "kg_freshness.py"
    return p if p.is_file() else None


def run_in_terminal(req):
    """Monitor's Send: open a Terminal window running one of the six example calls. Only those six, by name: the page never
    sends a command line, so nothing else can run from here."""
    name = str(req.get("cmd") or "")
    _SEND_AT[0] = time.time()
    if name not in SEND_CMDS: return 400, {"error": "That isn't one of the Monitor's commands."}
    kgs = _kg_check_script() if name == "kg" else None
    if name == "kg" and not kgs: return 404, {"error": "No local knowledge base on this computer."}
    shown = f"python3 {kgs}" if kgs else f"iolin call {name} --example"
    if sys.platform != "darwin": return 501, {"error": "Send opens Terminal on a Mac. Here, copy the command instead.", "copy": shown}
    exe = shutil.which("iolin")
    if kgs: line = f"{shlex.quote(sys.executable)} {shlex.quote(str(kgs))}"   # a fixed file next to the knowledge base; the page never sends a path
    else: line = (shlex.quote(exe) if exe else f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))}") + f" call {name} --example"
    look = req.get("look") if isinstance(req.get("look"), dict) else {}
    hexok = lambda v: isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) is not None
    rgb = lambda v: "{" + ", ".join(str(int(v[i:i + 2], 16) * 257) for i in (1, 3, 5)) + "}"   # Terminal takes 16-bit channels
    paint = []
    if hexok(look.get("bg")) and hexok(look.get("fg")):   # only colours, checked one by one: nothing from the page reaches the script as text
        paint = [f"set background color of t to {rgb(look['bg'])}", f"set normal text color of t to {rgb(look['fg'])}", f"set bold text color of t to {rgb(look['fg'])}"]
        if hexok(look.get("accent")): paint.append(f"set cursor color of t to {rgb(look['accent'])}")
    title = "iolin · " + {"gates": "Release gate", "pretrain": "Training data checks", "intratrain": "Checkpoint scores", "agents": "Agent scores", "otel": "Production traces", "threads": "Metered agent use", "kg": "Knowledge base freshness"}[name]
    if os.environ.get("IOLIN_SEND_DRY"): return 200, {"ok": True, "ran": line, "dry": True, "paint": paint, "title": title}
    q = line.replace("\\", "\\\\").replace('"', '\\"')
    script = ["tell application \"Terminal\"", f'set t to do script "{q}"'] + paint + [f'set custom title of t to "{title}"', "set title displays custom title of t to true", "activate", "end tell"]
    try:
        subprocess.Popen(["osascript"] + [a for l in script for a in ("-e", l)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e: return 500, {"error": f"Couldn't open Terminal ({e})."}
    return 200, {"ok": True, "ran": shown}

_KGID = re.compile(r"^kgp-[a-z]{2,12}-[0-9a-f]{10}$")


def _kg_cfg():
    """The local knowledge base's bridge.json (desk_py, tasks, workspaces), when there is one; else None."""
    try: c = json.loads((KG_DIR / "drop-intake" / "bridge.json").read_text())
    except (OSError, ValueError): return None
    return c if isinstance(c, dict) and isinstance(c.get("workspaces"), dict) else None


def kg_start(req):
    """Start a proposal: mark its review-desk card approved, then open Terminal in that department's workspace with Claude Code reading
    the card's task file. The page sends only the card id; the task file, workspace and desk script come from the local bridge.json."""
    cid, c = str(req.get("id") or ""), _kg_cfg()
    _SEND_AT[0] = time.time()
    if not c: return 404, {"error": "No local knowledge base on this computer."}
    if not _KGID.match(cid): return 400, {"error": "That isn't a proposal id."}
    tasks, home = Path(str(c.get("tasks") or "")).expanduser(), Path.home().resolve()
    task, ws = tasks / f"{cid}.md", Path(str(c["workspaces"].get(cid.split("-")[1]) or "")).expanduser()
    if not task.is_file() or task.parent.resolve() != tasks.resolve(): return 404, {"error": "No task file for that proposal yet (the proposer writes them)."}
    if not ws.is_dir() or home not in ws.resolve().parents: return 404, {"error": "No workspace set for that department."}
    desk = Path(str(c.get("desk_py") or "")).expanduser()
    prompt = (f"You were started from the iolin bridge on review-desk card {cid}, which the operator just approved. Read {task} "
              "(what was found, the change, scope, and what approval allows) and do your part within that scope: work in a git worktree, "
              "run the checks, open a PR; don't merge, send, publish or spend. When the PR is open, run: "
              f"python3 {desk} set {cid} applied --by claude --note '<PR link>'")
    line = f"cd {shlex.quote(str(ws))} && claude {shlex.quote(prompt)}"
    if os.environ.get("IOLIN_SEND_DRY"): return 200, {"ok": True, "dry": True, "ran": line, "approved": desk.is_file()}
    if desk.is_file():
        subprocess.run([sys.executable, str(desk), "set", cid, "approved", "--by", "operator", "--note", "started from the bridge"],
                       cwd=str(desk.parent.parent), capture_output=True, timeout=30)
    if sys.platform != "darwin": return 501, {"error": "Start opens Terminal on a Mac.", "copy": line}
    q = line.replace("\\", "\\\\").replace('"', '\\"')
    script = ["tell application \"Terminal\"", f'set t to do script "{q}"', 'set custom title of t to "iolin · proposal"', "set title displays custom title of t to true", "activate", "end tell"]
    try: subprocess.Popen(["osascript"] + [a for l in script for a in ("-e", l)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e: return 500, {"error": f"Couldn't open Terminal ({e})."}
    return 200, {"ok": True, "ran": f"claude on {cid} in {ws.name}"}


def kg_desk_url(cid):
    """The review desk's own link (it carries the desk's access token) for one card, or None."""
    c = _kg_cfg()
    if not c or not _KGID.match(cid): return None
    desk = Path(str(c.get("desk_py") or "")).expanduser()
    if not desk.is_file(): return None
    try: out = subprocess.run([sys.executable, str(desk), "url"], cwd=str(desk.parent.parent), capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired): return None
    u = next((l.strip() for l in out.splitlines() if l.strip().startswith("http://127.0.0.1:")), None)
    return (u + "#" + cid) if u else None


def all_sessions():
    """The kit's own runs plus signed answers from other clients on your key (a request the kit made is shown once)."""
    h = history(); ck = checked_sessions()
    seen = ({str((x.get("receipt") or {}).get("request_id") or "") for x in h} | {r for x in ck for r in x.get("request_ids", []) if r}) - {""}
    try: hs = host_sessions()
    except Exception: hs = []
    rows = sorted(h + ck + hs + [c for c in chain_sessions() if c["request_id"] not in seen], key=lambda x: x["at"])[-600:]
    idx = answer_index()
    return [why_for(r, idx) if r.get("kind") in ("live", "chain") else r for r in rows]


def account(fetch=False):
    """Plan and usage from GET /v1/me (not counted). Fetched only when the bridge is opened with IOT_KEY set;
    cached in ~/iolin/account.json. The key itself is never written: only what the API reports (its prefix)."""
    key = os.environ.get("IOT_KEY", "").strip()
    if fetch and key:
        try:
            t = term(); code, d, _, _ = t.http("GET", "/v1/me", key=key)
            a = {"ok": code == 200, "code": code, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            if code == 200:
                a.update({k: d.get(k) for k in ("plan", "status", "key_prefix", "limits", "usage", "history_days", "credits", "trial")})
            if code in (200, 401, 403):   # only a definite answer replaces the cache; a network blip or a 5xx keeps the last good one
                ACCOUNT.write_text(json.dumps(a))
        except Exception: pass
    try: a = json.loads(ACCOUNT.read_text())
    except (OSError, ValueError): a = None
    return {"connected": bool(key) or bool(a and a.get("ok")), "me": a}


AGCACHE = BOARD_HOME / "agents-cache.json"
_RX = {k: re.compile(v) for k, v in {
    "ts": rb'"timestamp":"([0-9T:.\-]+)Z?"', "cwd": rb'"cwd":"([^"]+)"', "model": rb'"model":"([a-z0-9][\w.\-]+)"',
    "tool": rb'"type":"tool_use","id":"[^"]+","name":"([\w\-]+)"', "user": rb'"type":"user","message":\{"role":"user","content":"',
    "in": rb'"input_tokens":(\d+)', "out": rb'"output_tokens":(\d+)', "perm": rb'"permissionMode":"(\w+)"', "branch": rb'"gitBranch":"([^"]*)"',
    "ver": rb'"version":"([\d.]+)"', "entry": rb'"entrypoint":"([\w\-]+)"',
    # permission outcomes, read only from tool results (a transcript quoting these words elsewhere doesn't count)
    "refused": rb'"toolUseResult":"(?:User rejected tool use|Error: The user doesn\'t want to proceed)',
    "blocked": rb'"toolUseResult":"Error: Permission for this action was denied by the Claude Code auto mode classifier(?:\. Reason: \[([^\]"]+)\])?',
    "ruled": rb'"toolUseResult":"Error: Permission denied for this action',
    "iserr": rb'"is_error":\s*true'}.items()}


_TSL = re.compile(rb'"timestamp":"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)')


def _by_day(b):
    """Tool calls, errors and refusals per local day, each counted on the day it happened (a session can run for days)."""
    import calendar
    out, last = {}, None
    for line in b.split(b"\n"):
        m = _TSL.search(line)
        if m: last = time.strftime("%Y-%m-%d", time.localtime(calendar.timegm(time.strptime(m.group(1).decode(), "%Y-%m-%dT%H:%M:%S"))))
        if not last: continue
        c = len(_RX["tool"].findall(line)); e = len(_RX["iserr"].findall(line))
        r = len(_RX["refused"].findall(line)) + len(_RX["blocked"].findall(line)) + len(_RX["ruled"].findall(line))
        if c or e or r:
            d = out.setdefault(last, [0, 0, 0]); d[0] += c; d[1] += e; d[2] += r
    return out


def _claude_session(path):
    """Metadata only from one Claude Code transcript: times, folder, models, tool counts, tokens, permission mode. No prompt or answer text."""
    b = path.read_bytes()
    ts = _RX["ts"].findall(b)
    if not ts: return None
    tools = {}
    for t in _RX["tool"].findall(b): t = t.decode(); tools[t] = tools.get(t, 0) + 1
    models = {}
    for m in _RX["model"].findall(b):
        m = m.decode()
        if m.startswith(("claude", "gpt", "gemini", "o1", "o3", "o4")): models[m] = models.get(m, 0) + 1
    cwd = (_RX["cwd"].search(b) or [None, b""])[1].decode(errors="replace")
    perms = sorted({x.decode() for x in _RX["perm"].findall(b)})
    entry = (_RX["entry"].search(b) or [None, b""])[1].decode()
    auto = "/var/folders/" in cwd or "/private/tmp/" in cwd or entry in ("sdk-cli", "sdk-py", "sdk-ts")
    import datetime as _dt
    secs, prev = 0, None
    for t in ts:   # active time: gaps over 5 minutes (idle, or a resumed session days later) don't count
        try: x = _dt.datetime.strptime(t.decode()[:19], "%Y-%m-%dT%H:%M:%S").timestamp()
        except ValueError: continue
        if prev is not None and 0 < x - prev <= 300: secs += x - prev
        prev = x
    return {"agent": "Claude Code", "id": path.stem, "start": ts[0].decode()[:19] + "Z", "end": ts[-1].decode()[:19] + "Z", "active_s": int(secs),
            "folder": cwd, "models": models, "tools": dict(sorted(tools.items(), key=lambda kv: -kv[1])[:8]), "tool_calls": sum(tools.values()),
            "prompts": len(_RX["user"].findall(b)), "tokens_in": sum(map(int, _RX["in"].findall(b))), "tokens_out": sum(map(int, _RX["out"].findall(b))),
            "perms": perms, "branch": (_RX["branch"].search(b) or [None, b""])[1].decode(), "auto": auto, "subagents": 0,
            "tool_errors": len(_RX["iserr"].findall(b)), "refused": len(_RX["refused"].findall(b)), "by_day": _by_day(b), "blocked": len(_RX["blocked"].findall(b)), "ruled": len(_RX["ruled"].findall(b)),
            "reasons": {r.decode(errors="replace"): n for r, n in __import__("collections").Counter(x for x in _RX["blocked"].findall(b) if x).items()}}


def agent_sessions(days=7):
    """Sessions of AI agents and local model apps on this computer in the last `days`, metadata only, cached by file size and time.
    Claude Code (~/.claude/projects), LM Studio chats (~/.lmstudio/conversations). Nothing is sent anywhere."""
    since = time.time() - days * 86400
    try: cache = json.loads(AGCACHE.read_text())
    except (OSError, ValueError): cache = {}
    out, seen, subs = [], {}, {}
    root = Path.home() / ".claude/projects"
    for f in (root.glob("*/*.jsonl") if root.is_dir() else []):
        try: st = f.stat()
        except OSError: continue
        if st.st_mtime < since: continue
        k = f"v4|{f}|{st.st_size}|{int(st.st_mtime)}"
        if k not in cache:
            try: cache[k] = _claude_session(f)
            except OSError: cache[k] = None
        if cache[k]: seen[k] = 1; out.append(dict(cache[k]))
    for f in (root.glob("*/*/subagents/*.jsonl") if root.is_dir() else []):
        try:
            if f.stat().st_mtime >= since: subs[f.parent.parent.name] = subs.get(f.parent.parent.name, 0) + 1
        except OSError: pass
    for s in out: s["subagents"] = subs.get(s["id"], 0)
    lm = Path.home() / ".lmstudio/conversations"
    for f in (lm.glob("*.json") if lm.is_dir() else []):
        try:
            st = f.stat()
            if st.st_mtime < since: continue
            d = json.loads(f.read_text())
            msgs = d.get("messages") or []
            mid = ((d.get("lastUsedModel") or {}).get("identifier")) or "local model"
            out.append({"agent": "LM Studio", "id": f.stem, "start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime((d.get("createdAt") or st.st_mtime * 1000) / 1000)),
                        "end": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(st.st_mtime)), "active_s": 0, "folder": "LM Studio chat", "models": {mid: len(msgs)},
                        "tools": {}, "tool_calls": 0, "prompts": sum(1 for m in msgs if m.get("versions") and (m["versions"][0].get("role") == "user")),
                        "tokens_in": int(d.get("tokenCount") or 0), "tokens_out": 0, "perms": [], "branch": "", "auto": False, "subagents": 0, "local": True})
        except (OSError, ValueError, AttributeError, IndexError): pass
    try: AGCACHE.write_text(json.dumps({k: v for k, v in cache.items() if k in seen}))
    except OSError: pass
    return sorted(out, key=lambda x: x["start"])


_EDC = {"day": "", "files": {}}
_ED_RX = re.compile(rb'"name":"(Edit|Write|MultiEdit|NotebookEdit)","input"')
_ED_TS = re.compile(rb'"timestamp":"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)')
_ED_CWD = re.compile(rb'"cwd":"([^"]+)"')
_ED_FP = re.compile(rb'"(?:file_path|notebook_path)":"([^"]{1,600})"')
# 12-31 operator: "why isn't this accurate": most edits go through the shell (python - <<EOF ... write_text, sed -i, cat >, tee, cp/mv, git commit),
# which the Edit/Write count never saw. A Bash call counts as one edit when its command writes a file.
_ED_SH = re.compile(rb'"name":"Bash","input":\{"command":"((?:[^"\\]|\\.){1,20000})"')
_ED_SHW = re.compile(rb'sed -i|\.write_text\(|open\([^)]*[\'\\"]w[\'\\"]|\bcat >|\btee |\bcp |\bmv |\bgit (?:commit|apply|revert)|\bpatch -p|>\s*[~/.\w-]+\.(?:py|js|ts|html|css|json|md|sh|swift|plist|txt|yml|yaml|toml)\b')


def edits_today():
    """Today's code edits by Claude Code agents: Edit / Write / MultiEdit / NotebookEdit tool calls per local hour, per workspace (the session's
    folder). Each session file is read only from where the last read stopped, so a refresh costs only the new lines. Counts and folder names only."""
    import calendar
    today = time.strftime("%Y-%m-%d")
    if _EDC["day"] != today: _EDC.update(day=today, files={})
    root = Path.home() / ".claude" / "projects"
    start = time.mktime(time.strptime(today, "%Y-%m-%d"))
    for f in root.glob("*/*.jsonl") if root.is_dir() else []:
        try: st = f.stat()
        except OSError: continue
        if st.st_mtime < start: continue
        e = _EDC["files"].setdefault(str(f), {"off": 0, "cwd": "", "h": {}, "last": None, "n": 0})
        e["seen"] = st.st_mtime
        if st.st_size <= e["off"]: continue
        try:
            with open(f, "rb") as fh:
                fh.seek(e["off"]); b = fh.read(st.st_size - e["off"])
        except OSError: continue
        cut = b.rfind(b"\n")
        if cut < 0: continue
        e["off"] += cut + 1
        for line in b[:cut].split(b"\n"):
            m = _ED_CWD.findall(line)
            if m: e["cwd"] = m[-1].decode("utf-8", "replace")
            n = len(_ED_RX.findall(line)) if b'"tool_use"' in line else 0
            if b'"tool_use"' in line: n += sum(1 for c in _ED_SH.findall(line) if _ED_SHW.search(c))
            if not n: continue
            t = _ED_TS.findall(line)
            if not t: continue
            lt = time.localtime(calendar.timegm(time.strptime(t[-1].decode(), "%Y-%m-%dT%H:%M:%S")))
            if time.strftime("%Y-%m-%d", lt) != today: continue
            hh = e["h"].setdefault(e["cwd"] or "?", [0] * 24); hh[lt.tm_hour] += n; e["n"] = e.get("n", 0) + n
            fp = _ED_FP.findall(line)   # the last file this session edited: its name only, for the agent card
            if fp: e["last"] = {"at": calendar.timegm(time.strptime(t[-1].decode(), "%Y-%m-%dT%H:%M:%S")), "file": fp[-1].decode("utf-8", "replace").rsplit("/", 1)[-1][:80]}
    ws = {}
    for e in _EDC["files"].values():
        for cwd, hh in e["h"].items():
            w = ws.setdefault(cwd, [0] * 24)
            for i in range(24): w[i] += hh[i]
    home = str(Path.home())   # the same "~/..." form the live agent cards use, so the colours match
    out = sorted(({"cwd": "~" + k[len(home):] if k == home or k.startswith(home + "/") else k, "h": v, "n": sum(v)} for k, v in ws.items() if sum(v)), key=lambda x: -x["n"])
    sh = lambda k: "~" + k[len(home):] if k == home or k.startswith(home + "/") else k
    sess = sorted(({"id": Path(k).stem[:8], "cwd": sh(e["cwd"]) if e["cwd"] else "", "seen": e.get("seen", 0), "n": e.get("n", 0), "last": e.get("last")}
                   for k, e in _EDC["files"].items() if e.get("cwd")), key=lambda x: -x["seen"])[:12]   # Claude Code sessions active today, newest first
    return {"day": today, "ws": out, "total": sum(x["n"] for x in out), "at": time.time(), "sess": sess}


def guardrails():
    """What governs the agents on this computer: Claude Code permission mode, allow/deny/ask rules (counted by tool), the auto-mode
    classifier setting, hooks (event, matcher, script name), project-level settings, MCP servers, Codex approval/sandbox. Counts and names only."""
    H = Path.home(); out = {"claude": None, "projects": [], "mcp": [], "codex": None}
    def load(f):
        try: return json.loads(Path(f).read_text())
        except (OSError, ValueError): return None
    def tool(r): return re.split(r"[(:]", r, 1)[0] if isinstance(r, str) else "?"
    def hooks(d):
        hs = []
        for ev, lst in ((d or {}).get("hooks") or {}).items():
            for m in lst if isinstance(lst, list) else []:
                for h in m.get("hooks") or []:
                    cmd = str(h.get("command") or ""); parts = cmd.split()
                    script = next((Path(x).name for x in parts if x.endswith((".py", ".sh", ".js", ".mjs"))), (Path(parts[0]).name if parts else h.get("type", "")))
                    hs.append({"event": ev, "matcher": m.get("matcher") or "any", "script": script[:40]})
        return hs
    user = [d for d in (load(H / ".claude/settings.json"), load(H / ".claude/settings.local.json")) if d]
    if user:
        rules = {"allow": [], "deny": [], "ask": []}; mode = None; auto = None; hk = []
        for d in user:
            pm = d.get("permissions") or {}
            for k in rules: rules[k] += [r for r in pm.get(k) or [] if isinstance(r, str)]
            mode = pm.get("defaultMode") or mode
            if isinstance(d.get("autoMode"), dict): auto = {k: (len(v) if isinstance(v, (list, dict)) else 1) for k, v in d["autoMode"].items()}
            hk += hooks(d)
        by = lambda L: dict(sorted(((t, sum(1 for r in L if tool(r) == t)) for t in {tool(r) for r in L}), key=lambda kv: -kv[1])[:6])
        out["claude"] = {"mode": mode or "default", "auto": auto, "hooks": hk, **{k: len(v) for k, v in rules.items()}, **{k + "_by": by(v) for k, v in rules.items()},
                         "sandbox": any((d.get("sandbox") or {}).get("enabled") for d in user if isinstance(d.get("sandbox"), dict))}
    seen = set()
    for f in sorted(H.glob("Projects/*/.claude/settings*.json")) + sorted(H.glob("Projects/*/*/.claude/settings*.json")):
        d = load(f); proj = f.parent.parent
        if not d or proj in seen: continue
        seen.add(proj); pm = d.get("permissions") or {}; hk = hooks(d)
        if hk or pm: out["projects"].append({"name": proj.name, "hooks": len(hk), "rules": sum(len(pm.get(k) or []) for k in ("allow", "deny", "ask")), "events": sorted({h["event"] for h in hk})})
    cj = load(H / ".claude.json") or {}
    out["mcp"] = sorted((cj.get("mcpServers") or {}).keys())[:20]
    # 2. .env files agents could read: names only, in folders agents worked in this week (temp folders skipped); never opened
    envs = {}
    for a in agent_sessions():
        f = a.get("folder") or ""
        if not f.startswith(str(H)) or f in envs or "/var/folders/" in f or f == str(H): continue
        try: names = sorted({x.name for x in Path(f).glob(".env*") if x.is_file()} | {str(x.relative_to(f)) for x in Path(f).glob("*/.env*") if x.is_file()})
        except OSError: names = []
        if names: envs[f] = names[:8]
    out["envs"] = [{"folder": k.replace(str(H), "~"), "files": v} for k, v in sorted(envs.items())][:12]
    # other agents' own settings, when they keep any
    gs = load(H / ".gemini/settings.json")
    if gs is not None:
        tools = gs.get("tools") or {}
        out["gemini"] = {"approval": str(gs.get("approvalMode") or tools.get("approvalMode") or ("auto" if gs.get("autoAccept") else "default")),
                         "sandbox": str(gs.get("sandbox") if gs.get("sandbox") is not None else tools.get("sandbox", "default")),
                         "excluded": len(gs.get("excludeTools") or tools.get("exclude") or []), "mcp": len(gs.get("mcpServers") or {})}
    if (H / ".cursor").is_dir():
        cm = load(H / ".cursor/mcp.json") or {}
        out["cursor"] = {"mcp": len(cm.get("mcpServers") or {}), "permissions": (H / ".cursor/cli-config.json").exists() or (H / ".cursor/permissions.json").exists()}
    # 4. rule changes: one snapshot a day (rule fingerprints, hooks, mode) in ~/iolin/guard-history.jsonl; compare with a week ago, else the oldest
    import hashlib
    c = out["claude"] or {}
    snap = {"day": time.strftime("%Y-%m-%d"), "mode": c.get("mode"), "auto": bool(c.get("auto")),
            "rules": sorted(hashlib.sha1((k + ":" + r).encode()).hexdigest()[:10] for k in ("allow", "deny", "ask") for d in user for r in (d.get("permissions") or {}).get(k) or [] if isinstance(r, str)) if user else [],
            "hooks": sorted({f"{h['event']}|{h['matcher']}|{h['script']}" for h in c.get("hooks") or []}), "counts": {k: c.get(k, 0) for k in ("allow", "deny", "ask")}}
    gh = BOARD_HOME / "guard-history.jsonl"
    try: hist = [json.loads(l) for l in gh.read_text().splitlines() if l.strip()]
    except (OSError, ValueError): hist = []
    hist = [h for h in hist if h.get("day") != snap["day"]] + [snap]
    try: BOARD_HOME.mkdir(parents=True, exist_ok=True); gh.write_text("".join(json.dumps(h) + "\n" for h in hist[-60:]))
    except OSError: pass
    week = time.strftime("%Y-%m-%d", time.localtime(time.time() - 7 * 86400))
    base = next((h for h in reversed(hist[:-1]) if h["day"] <= week), hist[0] if len(hist) > 1 else None)
    if base:
        r0, r1, h0, h1 = set(base["rules"]), set(snap["rules"]), set(base["hooks"]), set(snap["hooks"])
        out["changes"] = {"since": base["day"], "rules_added": len(r1 - r0), "rules_removed": len(r0 - r1), "hooks_added": sorted(h1 - h0), "hooks_removed": sorted(h0 - h1),
                          "mode": [base.get("mode"), snap["mode"]] if base.get("mode") != snap["mode"] else None, "counts": [base.get("counts"), snap["counts"]]}
    else: out["changes"] = {"since": None}
    ct = H / ".codex/config.toml"
    if ct.exists():
        t = ct.read_text(errors="replace"); g = lambda k: (re.search(rf'^{k}\s*=\s*"?([^"\n]+)', t, re.M) or [None, None])[1]
        out["codex"] = {"approval_policy": g("approval_policy") or "default", "sandbox_mode": g("sandbox_mode") or "default"}
    return out


APISTAT = BOARD_HOME / "api.json"


def api_status():
    """GET /v1/health (public, no key, not counted), read at most every 10 min so a run never waits on it."""
    try:
        d = json.loads(APISTAT.read_text())
        if time.time() - d.get("_t", 0) < 600: return d
    except (OSError, ValueError): d = None
    try:
        code, h, _, ms = term().http("GET", "/v1/health")
        d = {"ok": code == 200 and bool(h.get("ok")), "version": h.get("version"), "ms": ms, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "_t": time.time()}
    except Exception: d = {"ok": False, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "_t": time.time()}
    try: APISTAT.write_text(json.dumps(d))
    except OSError: pass
    return d


# ---- the Live watcher: coding agents running here, the terminal each is in, and the ports they (or anything local) listen on ----
AGENTS = {"claude": "Claude Code", "codex": "Codex CLI", "aider": "Aider", "gemini": "Gemini CLI", "cursor-agent": "Cursor agent",
          "goose": "Goose", "opencode": "opencode", "amp": "Amp"}
TERMS = {"Terminal": "Terminal", "iTerm2": "iTerm", "iTerm": "iTerm", "Warp": "Warp", "stable": "Warp", "ghostty": "Ghostty",
         "kitty": "kitty", "alacritty": "Alacritty", "wezterm-gui": "WezTerm", "Hyper": "Hyper", "Code Helper": "VS Code",
         "Code": "VS Code", "Cursor": "Cursor", "Cursor Helper": "Cursor", "tmux": "tmux", "Zed": "Zed", "Claude": "Claude app"}
APPS = {"ChatGPT": "ChatGPT", "Claude": "Claude app", "LM Studio": "LM Studio", "Ollama": "Ollama", "ollama": "Ollama", "Jan": "Jan",
        "Msty": "Msty", "GPT4All": "GPT4All", "llama-server": "llama.cpp server", "Cursor": "Cursor", "Windsurf": "Windsurf"}


def _models(app, ports):
    """Models a local model server says are loaded. Read-only list calls on 127.0.0.1 (they never load a model); 1 s timeout."""
    import urllib.request
    def get(u):
        try:
            with urllib.request.urlopen(u, timeout=1) as r: return json.loads(r.read() or b"{}")
        except Exception: return None
    if app == "LM Studio":
        for pt in sorted({e["port"] for e in ports} | {1234}):
            d = get(f"http://127.0.0.1:{pt}/api/v0/models")
            if d and isinstance(d.get("data"), list):
                return [{"id": m.get("id"), "type": m.get("type")} for m in d["data"] if m.get("state") == "loaded"]
    if app == "Ollama":
        d = get("http://127.0.0.1:11434/api/ps")
        if d and isinstance(d.get("models"), list): return [{"id": m.get("name"), "type": "llm"} for m in d["models"]]
    return None


DEV = ("node", "python", "Python", "python3", "ruby", "java", "deno", "bun", "php", "go", "uvicorn", "gunicorn", "vite",
       "next-server", "docker", "com.docker", "postgres", "redis-server", "rails", "hugo", "caddy", "nginx", "beam.smp", "dotnet")


def _sh(argv, timeout=4):
    try: return subprocess.run(argv, capture_output=True, text=True, timeout=timeout).stdout
    except Exception: return ""


def _secs(et):   # ps etime: [[dd-]hh:]mm:ss
    d, _, rest = et.strip().rpartition("-"); parts = [int(x) for x in rest.split(":")]
    while len(parts) < 3: parts.insert(0, 0)
    return (int(d) if d else 0) * 86400 + parts[0] * 3600 + parts[1] * 60 + parts[2]


_CWD, _LSN, _WATCHC = {}, {"k": None, "at": 0.0, "out": ""}, {"at": 0.0, "v": None}


def watch_cached(ttl=15):
    """watch() at most every ttl seconds (the ps/lsof scan was the bridge's heaviest work on every 3 s poll); runs stay live."""
    if _WATCHC["v"] is not None and time.time() - _WATCHC["at"] < ttl: return dict(_WATCHC["v"], runs=live_list())
    _WATCHC["v"] = watch(); _WATCHC["at"] = time.time()
    return _WATCHC["v"]


KG_DIR = Path(os.environ.get("IOLIN_KG_DIR", str(Path.home() / ".iothreads")))


def kg_summary():
    """Your local knowledge base, if you run one: freshness problems and the newest proposals waiting on the review desk.
    Read-only; None when those files don't exist (most installs)."""
    fr, desk = KG_DIR / "drop-intake" / "freshness.json", KG_DIR / "review-desk" / "items.json"
    if not fr.exists() and not desk.exists(): return None
    out = {"problems": [], "proposals": [], "at": None}
    try:
        f = json.loads(fr.read_text()); out["problems"] = [str(x)[:160] for x in (f.get("problems") or [])][:8]; out["at"] = f.get("at")
        out["rows"] = [{k: str(r.get(k, ""))[:90] for k in ("sev", "name", "badge", "detail")} for r in (f.get("problems_s") or [])[:10] if isinstance(r, dict)]
        g = f.get("graph") or {}
        if isinstance(g.get("nodes"), list) and isinstance(g.get("edges"), list):
            out["graph"] = {"nodes": [{k: (str(n.get(k))[:120] if k in ("n", "t", "id") else str(n.get(k, ""))[:12]) for k in ("k", "n", "t", "v", "id") if n.get(k) is not None}
                                      for n in g["nodes"][:80] if isinstance(n, dict)],
                            "edges": [[int(e[0]), int(e[1])] + ([1] if len(e) > 2 and e[2] else []) for e in g["edges"][:200] if isinstance(e, list) and len(e) >= 2],
                            "day24": int(g.get("day24") or 0)}
    except (OSError, ValueError): pass
    try:
        d = json.loads(desk.read_text())
        ps = [dict(id=k, title=str(v.get("title", ""))[:140], status=v.get("status"), found=re.sub(r"\s*\[iot gate:[^\]]*\]", "", str(v.get("found", "")))[:260])
              for k, v in d.items() if k.startswith("kgp-") and isinstance(v, dict)]
        ps.sort(key=lambda x: (x["status"] != "open", x["id"]))
        out["proposals"] = ps[:6]; out["open"] = sum(x["status"] == "open" for x in ps); out["can_start"] = bool(_kg_cfg())
    except (OSError, ValueError, AttributeError): pass
    return out


def watch():
    """What is live on this computer right now. Read-only: ps and lsof for this user's processes. Nothing is sent anywhere."""
    if os.name == "nt": return {"ok": False, "why": "The live watcher reads ps and lsof, so it runs on Mac and Linux for now.", "agents": [], "ports": [], "runs": live_list()}
    rows = {}
    for line in _sh(["ps", "-axo", "pid=,ppid=,etime=,comm="]).splitlines():
        p = line.split(None, 3)
        if len(p) == 4 and p[0].isdigit(): rows[int(p[0])] = (int(p[1]), p[2], os.path.basename(p[3].strip()))
    def chain(pid):
        out, seen = [], set()
        while pid in rows and pid not in seen and pid > 1: seen.add(pid); out.append(pid); pid = rows[pid][0]
        return out
    agents = {}
    for pid, (ppid, et, name) in rows.items():
        if name in AGENTS and not (ppid in rows and rows[ppid][2] == name):      # the top process of each agent session
            term = next((TERMS[rows[q][2]] for q in chain(ppid) if rows[q][2] in TERMS), "terminal")
            cwd = _CWD.get(pid)
            if cwd is None: cwd = _CWD[pid] = next((l[1:] for l in _sh(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"]).splitlines() if l.startswith("n")), "")
            home = str(Path.home())
            agents[pid] = {"pid": pid, "name": AGENTS[name], "term": term, "secs": _secs(et),
                           "folder": ("~" + cwd[len(home):]) if cwd.startswith(home) else cwd, "ports": []}
    apps = {}
    for pid, (ppid, et, name) in rows.items():
        if name in APPS and not (ppid in rows and rows[ppid][2] == name) and APPS[name] not in [a["name"] for a in apps.values()]:
            apps[pid] = {"pid": pid, "name": APPS[name], "secs": _secs(et), "ports": [], "models": None}
    for q in [q for q in _CWD if q not in rows]: _CWD.pop(q, None)
    ports, seenp = [], set()
    pk = frozenset(rows)
    if _LSN["k"] != pk or time.time() - _LSN["at"] > 60:   # the same processes as last time: their listening ports rarely change
        _LSN["k"], _LSN["at"], _LSN["out"] = pk, time.time(), _sh(["lsof", "-nP", "-iTCP", "-sTCP:LISTEN", "-Fpcn"])
    for l in _LSN["out"].splitlines():
        if l.startswith("p"): cur = int(l[1:])
        elif l.startswith("c"): cname = l[1:].replace("\\x20", " ")
        elif l.startswith("n"):
            addr = l[1:]; host, _, port = addr.rpartition(":")
            if not port.isdigit() or (cur, port) in seenp: continue
            seenp.add((cur, port))
            owner = next((agents[q] for q in chain(cur) if q in agents), None) or next((apps[q] for q in chain(cur) if q in apps), None)
            dev = any(cname.startswith(d) for d in DEV)
            if not (owner or dev or cur == os.getpid()): continue          # system listeners (AirPlay, VPN, ...) stay hidden
            e = {"port": int(port), "proc": cname, "pid": cur, "local": host in ("127.0.0.1", "[::1]", "localhost"),
                 "agent": owner["name"] if owner else None}
            (owner["ports"] if owner else ports).append(e)
    for a in list(agents.values()) + list(apps.values()): a["ports"].sort(key=lambda e: e["port"])
    for a in apps.values(): a["models"] = _models(a["name"], a["ports"])
    ports.sort(key=lambda e: e["port"])
    return {"ok": True, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "agents": sorted(agents.values(), key=lambda a: a["secs"]), "apps": sorted(apps.values(), key=lambda a: a["name"]),
            "ports": ports[:40], "runs": live_list()}


LMS_BASE = os.environ.get("IOLIN_LMS_BASE", "http://127.0.0.1:1234")       # LM Studio's OpenAI-style server
OLLAMA_BASE = os.environ.get("IOLIN_OLLAMA_BASE", "http://127.0.0.1:11434")


PROVFILE = BOARD_HOME / "providers.json"   # providers you added: names, kinds, URLs and models; keys live in the Keychain (or a mode-600 file)
PRESETS = {"claude": ("Claude", "anthropic", "https://api.anthropic.com"), "openai": ("OpenAI", "openai", "https://api.openai.com/v1"),
           "gemini": ("Gemini", "openai", "https://generativelanguage.googleapis.com/v1beta/openai"), "openrouter": ("OpenRouter", "openai", "https://openrouter.ai/api/v1"),
           "local": ("Local server", "openai", "")}


def _is_local(url):
    import ipaddress, urllib.parse
    h = urllib.parse.urlparse(url).hostname or ""
    if h in ("localhost",) or h.endswith((".local", ".ts.net", ".localhost")): return True
    try: ip = ipaddress.ip_address(h); return ip.is_private or ip.is_loopback or ip in ipaddress.ip_network("100.64.0.0/10")
    except ValueError: return False


def _pkey(pid, value=None, delete=False):
    """A provider's key: macOS Keychain (iolin-provider-<id>), else ~/iolin/.provider-keys.json (mode 600). Never sent to the page."""
    svc = "iolin-provider-" + pid
    if sys.platform == "darwin" and not os.environ.get("IOLIN_NO_KEYCHAIN"):
        if delete: subprocess.run(["security", "delete-generic-password", "-s", svc], capture_output=True); return ""
        if value is not None: return "" if subprocess.run(["security", "add-generic-password", "-U", "-s", svc, "-a", "iolin", "-w", value], capture_output=True).returncode else value
        r = subprocess.run(["security", "find-generic-password", "-s", svc, "-w"], capture_output=True, text=True); return r.stdout.strip()
    kf = BOARD_HOME / ".provider-keys.json"
    try: d = json.loads(kf.read_text())
    except (OSError, ValueError): d = {}
    if value is None and not delete: return d.get(pid, "")
    if delete: d.pop(pid, None)
    else: d[pid] = value
    fd = os.open(kf, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: json.dump(d, f)
    return value or ""


def saved_providers():
    try: return [p for p in json.loads(PROVFILE.read_text()) if isinstance(p, dict) and p.get("id")]
    except (OSError, ValueError): return []


def add_provider(req):
    preset = str(req.get("preset", ""))
    if preset not in PRESETS: return 400, {"error": "Pick one of: " + ", ".join(PRESETS)}
    name, kind, base = PRESETS[preset]
    base = os.environ.get("IOLIN_PRESET_BASE_" + preset.upper(), base)   # tests point a preset at a fake server
    model = str(req.get("model", "")).strip()[:120]
    if not model: return 400, {"error": "Which model? For example the name your provider lists."}
    if preset == "local":
        base = str(req.get("base", "")).strip().rstrip("/")
        if not re.match(r"^https?://[^\s/]+", base): return 400, {"error": "The server's address, like http://192.168.1.20:1234/v1"}
        name = str(req.get("name") or "").strip()[:40] or "Local server"
    key = str(req.get("key", "")).strip()[:500]
    if preset != "local" and not key: return 400, {"error": "Paste the API key for " + name + "."}
    pid = re.sub(r"[^a-z0-9]+", "-", (preset + "-" + name + "-" + model).lower()).strip("-")[:60]
    rows = [p for p in saved_providers() if p["id"] != pid] + [{"id": pid, "name": name, "kind": kind, "base": base, "model": model,
            "where": "local" if (preset == "local" and _is_local(base)) else "cloud"}]
    if key and not _pkey(pid, key): return 500, {"error": "Couldn't save the key in the Keychain."}
    BOARD_HOME.mkdir(parents=True, exist_ok=True); PROVFILE.write_text(json.dumps(rows, indent=1))
    return 200, {"ok": True, "id": pid}


def remove_provider(req):
    pid = str(req.get("id", ""))
    rows = saved_providers()
    if pid not in {p["id"] for p in rows}: return 404, {"error": "No such provider."}
    PROVFILE.write_text(json.dumps([p for p in rows if p["id"] != pid], indent=1)); _pkey(pid, delete=True)
    return 200, {"ok": True}


def providers():
    """Who can answer in Ask iolin, like the iolin CLI's backends. Local servers only with a model already loaded (this never loads one);
    cloud only when its key is set in this terminal. Keys stay here: the page only ever sees names."""
    out = [{"id": "board", "name": "Bridge (offline)", "where": "local", "models": [""]}]
    def get(u):
        try:
            import urllib.request
            with urllib.request.urlopen(u, timeout=1) as r: return json.loads(r.read() or b"{}")
        except Exception: return None
    d = get(LMS_BASE + "/api/v0/models")
    lm = [m.get("id") for m in (d or {}).get("data") or [] if m.get("state") == "loaded" and m.get("type") in ("llm", "vlm", None)]
    if lm: out.append({"id": "lmstudio", "name": "LM Studio", "where": "local", "models": lm})
    d = get(OLLAMA_BASE + "/api/ps")
    ol = [m.get("name") for m in (d or {}).get("models") or []]
    if ol: out.append({"id": "ollama", "name": "Ollama", "where": "local", "models": ol})
    if os.environ.get("ANTHROPIC_API_KEY"): out.append({"id": "anthropic", "name": "Claude", "where": "cloud", "models": [os.environ.get("IOLIN_CLAUDE_MODEL", "claude-haiku-5-5")]})
    if os.environ.get("OPENAI_API_KEY") and os.environ.get("IOLIN_OPENAI_MODEL"): out.append({"id": "openai", "name": "OpenAI", "where": "cloud", "models": [os.environ["IOLIN_OPENAI_MODEL"]]})
    for p in saved_providers(): out.append({"id": p["id"], "name": p["name"], "where": p["where"], "models": [p["model"]], "added": True})
    return out


def chat_relay(req):
    """Send one Ask iolin question to the chosen provider with the bridge summary. Only listed providers and models; short inputs."""
    import urllib.request
    pid, model = str(req.get("provider", "")), str(req.get("model", ""))
    have = {p["id"]: p for p in providers()}
    if pid not in have or pid == "board" or model not in have[pid]["models"]: return 400, {"error": "That provider or model isn't available here (local models must already be loaded)."}
    msgs = [{"role": "user" if m.get("role") != "assistant" else "assistant", "content": str(m.get("content", ""))[:4000]} for m in (req.get("messages") or [])[-12:]]
    system = ("You are the assistant on the iolin bridge, a local page showing signed checks (PASS / FAIL / ABSTAIN), agent sessions and plan limits. "
              "Answer from the bridge summary below. Be brief. When a command helps, give the exact iolin command (iolin call <check> --example, iolin verify, "
              "iolin login, iolin export). Never invent results.\n\nBoard summary:\n" + str(req.get("context", ""))[:6000])
    saved = {p["id"]: p for p in saved_providers()}
    try:
        if pid in saved:
            sp = saved[pid]; key = _pkey(pid)
            if sp["kind"] == "anthropic":
                hd = {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"}
                r = urllib.request.Request(sp["base"] + "/v1/messages", data=json.dumps({"model": model, "system": system, "messages": msgs, "max_tokens": 600}).encode(), headers=hd)
                with urllib.request.urlopen(r, timeout=45) as x: d = json.loads(x.read())
                return 200, {"text": "".join(b.get("text", "") for b in d.get("content") or []), "provider": sp["name"], "model": model}
            hd = {"Content-Type": "application/json", **({"Authorization": "Bearer " + key} if key else {})}
            r = urllib.request.Request(sp["base"] + "/chat/completions", data=json.dumps({"model": model, "messages": [{"role": "system", "content": system}] + msgs, "max_tokens": 600, "temperature": 0.3}).encode(), headers=hd)
            with urllib.request.urlopen(r, timeout=45) as x: d = json.loads(x.read())
            return 200, {"text": d["choices"][0]["message"]["content"], "provider": sp["name"], "model": model}
        if pid in ("lmstudio", "ollama", "openai"):
            base = {"lmstudio": LMS_BASE + "/v1", "ollama": OLLAMA_BASE + "/v1", "openai": "https://api.openai.com/v1"}[pid]
            hd = {"Content-Type": "application/json"}
            if pid == "openai": hd["Authorization"] = "Bearer " + os.environ["OPENAI_API_KEY"]
            body = {"model": model, "messages": [{"role": "system", "content": system}] + msgs, "max_tokens": 600, "temperature": 0.3}
            r = urllib.request.Request(base + "/chat/completions", data=json.dumps(body).encode(), headers=hd)
            with urllib.request.urlopen(r, timeout=45) as x: d = json.loads(x.read())
            return 200, {"text": d["choices"][0]["message"]["content"], "provider": have[pid]["name"], "model": model}
        hd = {"Content-Type": "application/json", "x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"}
        body = {"model": model, "system": system, "messages": msgs, "max_tokens": 600}
        r = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers=hd)
        with urllib.request.urlopen(r, timeout=45) as x: d = json.loads(x.read())
        return 200, {"text": "".join(b.get("text", "") for b in d.get("content") or []), "provider": "Claude", "model": model}
    except Exception as e:
        why = "took longer than 45 s" if isinstance(e, TimeoutError) or "timed out" in str(e) else type(e).__name__
        try:   # the provider's own short reason (an old model name, a bad key, a quota), never the request or the key
            body = json.loads(e.read() or b"{}"); err = body[0] if isinstance(body, list) else body
            msg = (err.get("error") or {}).get("message") if isinstance(err.get("error"), dict) else err.get("error")
            if msg: why = f"{getattr(e, 'code', '')} {str(msg)[:160]}".strip()
        except Exception: pass
        return 502, {"error": f"{have[pid]['name']} didn't answer ({why})."}


def serve_board(bg=False):
    """iolin bridge: the bridge on 127.0.0.1 with a one-time token; the Live column refreshes every 3 s and new runs redraw it.
    Ctrl-C stops it. Started by a run (--bg), it stops by itself 30 min after its window was closed."""
    import http.server, secrets, socket, threading
    tf = BOARD_HOME / ".board-token"   # the same link across restarts, so an open tab picks up again by itself
    try: tok = tf.read_text().strip() or None
    except OSError: tok = None
    if not tok:
        tok = secrets.token_urlsafe(18)
        try:
            BOARD_HOME.mkdir(parents=True, exist_ok=True); fd = os.open(tf, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f: f.write(tok)
        except OSError: pass
    seen = [time.time()]; spool_at = [0]; spool_busy = [False]; ran_at = [0, [], False, False, None]; host_at = [0, False]; edit_at = [0, None, False]; guard_at = [0, None]; kg_at = [0, None]   # edit_at: last read, result, read running; guard_at: when the guardrails were last read, and what they were
    page = lambda: BOARD_PAGE.replace("__DATA__", json.dumps({"sessions": all_sessions(), "live": live_list(), "account": account(True), "api": api_status(), "sample": sample_receipt(), "agents": agent_sessions(), "guard": guardrails(),
                                                               "watch": watch(), "serve": True, "v": hist_v(), "kg": kg_summary()}, ensure_ascii=False).replace("</", "<\\/"))
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _ok(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            return host in ("127.0.0.1", "localhost") and (f"t={tok}" in self.path or self.headers.get("X-Iolin-Token") == tok)
        def do_GET(self):
            if not self._ok(): self.send_response(403); self.end_headers(); return
            if self.path.startswith("/api/providers"): body, ct = json.dumps(providers()).encode(), "application/json"
            elif self.path.startswith("/api/kg/desk"):
                m = re.search(r"[?&]id=([a-z0-9-]{1,40})", self.path); u = kg_desk_url(m.group(1)) if m else None
                if u: self.send_response(302); self.send_header("Location", u); self.send_header("Referrer-Policy", "no-referrer"); self.end_headers(); return
                body, ct = b"The review desk isn't running, or that card doesn't exist.", "text/plain; charset=utf-8"
            elif self.path.startswith("/api/ping"): body, ct = json.dumps({"seen": round(time.time() - seen[0], 1)}).encode(), "application/json"
            elif self.path.startswith("/api/live"):
                gap = time.time() - seen[0]; seen[0] = time.time()
                m = 6 if gap > 30 else 1   # a hidden tab polls about once a minute: read everything 6x less often then
                if time.time() - spool_at[0] > 30 and not spool_busy[0]:   # in the background: recounting the day and signing a check can take seconds under load
                    spool_at[0] = time.time(); spool_busy[0] = True
                    def _sp():
                        try: process_spool(); board_day_checks()
                        except Exception: pass
                        spool_busy[0] = False
                    threading.Thread(target=_sp, daemon=True).start()
                if time.time() - guard_at[0] > 30 * m:
                    try: guard_at[1] = guardrails(); guard_at[0] = time.time()
                    except Exception: pass
                if time.time() - edit_at[0] > 30 * m and not edit_at[2]:
                    edit_at[0] = time.time(); edit_at[2] = True
                    def _ed():
                        try: edit_at[1] = edits_today()
                        except Exception: pass
                        edit_at[2] = False
                    threading.Thread(target=_ed, daemon=True).start()
                today = {}
                for df in CHECKED.glob("day-*-" + time.strftime("%Y-%m-%d") + ".json"):
                    try: dd = json.loads(df.read_text()); today[dd["agent"]] = {"calls": dd.get("calls", 0), "sessions": len(dd.get("sessions") or []), "verdict": dd.get("last_verdict")}
                    except (OSError, ValueError, KeyError): pass
                if time.time() - host_at[0] > (8 if (_HOSTC["v"] is None or _HOSTC["v"].get("up")) else 60) * m and not host_at[1]:   # back off while the host is down   # read the host in the background: a slow health check never holds up the live poll
                    host_at[0] = time.time(); host_at[1] = True
                    def _hs():
                        try: host_status(fresh=True)
                        except Exception: pass
                        host_at[1] = False
                    threading.Thread(target=_hs, daemon=True).start()
                hst = _HOSTC["v"] or {"up": False, "checking": True}
                if time.time() - ran_at[0] > (2 if time.time() - _SEND_AT[0] < 120 else 15 * m) and not ran_at[2]:   # every 2 s for two minutes after a Send
                    ran_at[0] = time.time(); ran_at[2] = True
                    def _rn():
                        try:
                            new = ran_today(); old = {(r["ep"], r["at"]) for r in ran_at[1]}
                            if ran_at[3]:
                                for r in new:
                                    if (r["ep"], r["at"]) not in old: notify("iolin bridge", f"{NAMES.get(r['ep'], r['ep'])} {r.get('v') or ''} · receipt saved".strip())
                            ran_at[1] = new; ran_at[3] = True; ran_at[4] = ran_week()
                        except Exception: pass
                        ran_at[2] = False
                    threading.Thread(target=_rn, daemon=True).start()
                if time.time() - kg_at[0] > (5 if time.time() - _SEND_AT[0] < 120 else 60 * m):   # right after a Send, pick up the new check fast
                    try: kg_at[1] = kg_summary(); kg_at[0] = time.time()
                    except Exception: pass
                body, ct = json.dumps(dict(watch_cached(15 * m), v=hist_v(), kg=kg_at[1], guard=guard_at[1], edits=edit_at[1], today=today, host=hst, ran=ran_at[1], week=ran_at[4])).encode(), "application/json"
            else: body, ct = page().encode(), "text/html; charset=utf-8"
            self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer"); self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        if not self._ok() or not self.path.startswith(("/api/chat", "/api/providers/add", "/api/providers/remove", "/api/host/probe", "/api/host/guest", "/api/run", "/api/kg/start")): self.send_response(403); self.end_headers(); return
        n = int(self.headers.get("Content-Length") or 0)
        if n > 64000:
            if n <= 1_000_000: self.rfile.read(n)   # read it so the caller gets a clean 413, not a reset
            self.send_response(413); self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True; return
        try: req = json.loads(self.rfile.read(n) or b"{}")
        except ValueError: req = None
        if not isinstance(req, dict): self.send_response(400); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b'{"error":"That request isn\'t JSON."}'); return
        code, out = (add_provider(req) if self.path.startswith("/api/providers/add") else remove_provider(req) if self.path.startswith("/api/providers/remove") else host_probe(req) if self.path.startswith("/api/host/probe") else host_guest(req) if self.path.startswith("/api/host/guest") else run_in_terminal(req) if self.path.startswith("/api/run") else kg_start(req) if self.path.startswith("/api/kg/start") else chat_relay(req))
        raw = json.dumps(out).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(raw)
    H.do_POST = do_POST
    for port in range(8873, 8893):
        try: srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), H); break
        except OSError: continue
    else: print("No free port between 8873 and 8892."); return 2
    url = f"http://127.0.0.1:{port}/?t={tok}"
    try:
        BOARD_HOME.mkdir(parents=True, exist_ok=True)
        fd = os.open(SERVE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump({"port": port, "tok": tok, "pid": os.getpid()}, f)
    except OSError: pass
    def gone():
        try:
            if json.loads(SERVE.read_text()).get("pid") == os.getpid(): SERVE.unlink()
        except (OSError, ValueError): pass
    import atexit; atexit.register(gone)
    import signal; signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    if bg:
        def idle():
            while time.time() - seen[0] < 1800: time.sleep(30)   # an open tab pings at least once a minute, hidden or not; this ends a closed one
            srv.shutdown()
        threading.Thread(target=idle, daemon=True).start()
    print(c(TERRA, "  ◯") + c(BOLD, " iolin") + c(DIM, " · live, on this computer only"))
    print(f"  {url}\n" + c(DIM, "  The link works only here and only while this runs. Ctrl-C stops it. Later runs update this window."))
    webbrowser.open(url)
    try: srv.serve_forever()
    except KeyboardInterrupt: print()
    return 0


def sample_receipt():
    try: return json.loads((HERE / "receipt/sample-answer.json").read_text())["receipt"]
    except (OSError, ValueError, KeyError): return None


def report(rs=None, fetch=False):
    """Write the bridge (every session so far) to ~/iolin/board.html and return its path."""
    try: sync_days()
    except Exception: pass
    data = json.dumps({"sessions": all_sessions(), "live": live_list(), "account": account(fetch), "api": api_status(), "watch": watch(), "sample": sample_receipt(), "agents": agent_sessions(), "guard": guardrails()}, ensure_ascii=False).replace("</", "<\\/")
    try:
        BOARD_HOME.mkdir(parents=True, exist_ok=True); out = BOARD
        out.write_text(BOARD_PAGE.replace("__DATA__", data), encoding="utf-8")
    except OSError:
        out = Path(tempfile.gettempdir()) / "iolin-board.html"; out.write_text(BOARD_PAGE.replace("__DATA__", data), encoding="utf-8")
    return out


def term():
    """The terminal CLI shipped in cli/ (loaded as a module, so iolin call shares its http and rendering)."""
    spec = importlib.util.spec_from_file_location("iot_term", HERE / "cli/iot_term.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def verify_file(path, request=None):
    argv = [str(HERE / "receipt/verify_receipt.py"), str(Path(path).resolve())] + (["--request", str(Path(request).resolve())] if request else [])
    code, lines = run(Path.cwd(), argv)
    r = {"title": "Signed receipt", "what": Path(path).name, "ok": code == 0, "code": code, "lines": lines,
         "cmd": "python3 iolin.py verify " + os.path.relpath(path) + (" --request " + os.path.relpath(request) if request else "")}
    return r


def call(a):
    """iolin call <stage> <json|@file|->: the CLI's own call, then the answer saved and its receipt checked offline."""
    t = term()
    if not a or a[0] not in t.CALLS:
        print("Which check? One of: " + ", ".join(sorted(t.CALLS)) + ".  Example: python3 iolin.py call gates --example"); return 64
    if not t.KEY or "…" in t.KEY or t.KEY in ("iot_", "iot_..."):
        print("Sign in once first: iolin login  (it asks for your key and keeps it in your Keychain; keys at https://io-threads.com/app.html)."
              "\nOffline checks need no key: python3 iolin.py"); return 64
    example = len(a) < 2 or a[1] == "--example"
    if example:
        name = a[0] + (f"-{a[2]}" if len(a) > 2 else "")
        f = HERE / "examples" / f"{name}.json"
        if not f.exists():
            have = sorted(x.stem for x in (HERE / "examples").glob("*.json")) if (HERE / "examples").is_dir() else []
            print(f"There's no example called {name}. Examples in the kit: {', '.join(have) or 'none'}. Or pass your own: python3 iolin.py call {a[0]} @body.json"); return 64
        src = "@" + str(f)
        print(c(DIM, f"  using the kit's example: examples/{f.name} (made-up data)"))
    else: src = a[1]
    try:
        body = json.loads(sys.stdin.read() if src == "-" else open(src[1:]).read() if src.startswith("@") else src)
    except FileNotFoundError:
        print(f"{src[1:]} isn't in {Path.cwd()}. Run this in the folder that has it, or try python3 iolin.py call gates --example"); return 2
    except ValueError as e:
        print(f"That isn't JSON ({e}). Pass a file with @name.json, or try python3 iolin.py call gates --example"); return 2
    if example: body["nonce"] = f"iolin-example-{int(time.time() * 1000)}"   # the API takes a nonce once per account, so each example run gets a new one
    code, data, hd, ms = t.http("POST", t.CALLS[a[0]], body, key=t.KEY)
    print(c(DIM, f"POST {t.CALLS[a[0]]} · {ms} ms · {data.get('request_id', '')}"))
    rc = t.render_result(code, data, hd)
    rid = data.get("request_id") or (data.get("error") or {}).get("request_id") or hd.get("x-request-id") or ""
    hint = {0: "Couldn't reach the API. Check your connection; offline checks still work: iolin verify",
            401: "Your key was refused. Sign in again with a current key: iolin login --again",
            403: "Your plan doesn't include this check. Plans: https://io-threads.com/join.html#h-api",
            429: "Too many calls for now: wait as above, then run it again."}.get(code)
    if code >= 500: hint = "The API had a problem. Run it again; if it repeats, quote this request id: " + (rid or "(none sent)")
    if hint: print(c(DIM, "  " + hint)); return 3
    if code == 200 and isinstance(data.get("receipt"), dict):
        out = BOARD_HOME / "answers"; out.mkdir(parents=True, exist_ok=True)
        stem = out / (str(data.get("request_id") or time.strftime("%Y%m%dT%H%M%S")))
        ans, req = stem.with_suffix(".answer.json"), stem.with_suffix(".request.json")
        ans.write_text(json.dumps(data, indent=1, ensure_ascii=False)); req.write_text(json.dumps(body, ensure_ascii=False))
        r = verify_file(ans, req)
        record([r], "iolin.py call " + " ".join(a), "live", {"title": f"Live {a[0]}: {data.get('verdict', '?')}", "receipt": data["receipt"], "reads": reads_for([r], endpoint="POST " + t.CALLS[a[0]] + ("  ·  example: " + Path(src[1:]).name if example else ""))})
        print(); terminal([r], banner=False)
        print(c(DIM, f"  saved {ans} and {req}: check them again any time with python3 iolin.py verify {ans} --request {req}"))
        open_board()
        if not r["ok"]: return 1
    return rc


def export(a):
    """iolin export [DIR]: one zip of the bridge history, saved live answers (answers/ here) and this kit's verifiers."""
    import zipfile
    out = Path(a[0] if a else ".").resolve() / time.strftime("iolin-evidence-%Y%m%d-%H%M%S.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        # for handing to someone else: the checks only. Home paths become ~, and the bridge copy leaves out the Account panel,
        # agent sessions and the Live column (folders, ports, plan), which describe this computer, not the evidence.
        home = str(Path.home())
        rows = [json.loads(json.dumps(r).replace(home, "~")) for r in history(100000)]
        z.writestr("iolin-evidence/history.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        data = json.dumps({"sessions": rows, "live": [], "account": {"connected": False, "me": None}, "api": {}, "watch": None,
                           "sample": sample_receipt(), "agents": []}, ensure_ascii=False).replace("</", "<\\/")
        z.writestr("iolin-evidence/board.html", BOARD_PAGE.replace("__DATA__", data))
        ans = BOARD_HOME / "answers"
        for f in sorted(ans.glob("*.json")) if ans.is_dir() else []: z.write(f, f"iolin-evidence/answers/{f.name}")
        for f in sorted(HERE.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts: z.write(f, f"iolin-evidence/kit/{f.relative_to(HERE)}")
        z.writestr("iolin-evidence/README.txt", "iolin evidence\n\nhistory.jsonl: every check run on that computer (home folder shown as ~). board.html: the same checks; open it in a browser.\n"
                   "answers/: live API answers with their signed receipts. Re-check one, with no account:\n"
                   "  python3 kit/iolin.py verify answers/<id>.answer.json --request answers/<id>.request.json\n")
    print(f"  saved {out}"); return 0


KC_SERVICE = "iolin-api-key"   # macOS Keychain item made by `iolin login`
KEYFILE = BOARD_HOME / ".key"   # elsewhere: a file only you can read (mode 600)


def stored_key():
    """The key saved by `iolin login`: the macOS Keychain, else ~/iolin/.key. Never printed. IOLIN_NO_KEYCHAIN=1 skips the Keychain (tests)."""
    if sys.platform == "darwin" and not os.environ.get("IOLIN_NO_KEYCHAIN"):
        try:
            k = subprocess.run(["security", "find-generic-password", "-s", KC_SERVICE, "-w"], capture_output=True, text=True, timeout=5).stdout.strip()
            if k: return k
        except (OSError, subprocess.SubprocessError): pass
    try: return KEYFILE.read_text().strip()
    except OSError: return ""


def login(a):
    """iolin login: check your key with GET /v1/me (not counted), then save it so every command and the bridge use it."""
    import getpass
    key = os.environ.get("IOT_KEY", "").strip() if "--from-env" in a else ""
    old = stored_key()
    if not key and old and "--again" not in a:
        code, d, _, _ = term().http("GET", "/v1/me", key=old)
        if code == 200:
            print(c(OK, "  ✓") + f" Already signed in ({d.get('plan')}, key {d.get('key_prefix', '')}…). To use another key: iolin login --again"); return 0
    if not key:
        print("Paste your iolin API key (from https://io-threads.com/app.html). It won't show as you type.")
        try: key = getpass.getpass("  key: ").strip()
        except (EOFError, KeyboardInterrupt): print(); return 1
    if not key.startswith("iot_"): print("That doesn't look like an iolin key (they start with iot_)."); return 2
    os.environ["IOT_KEY"] = key
    t = term(); code, d, _, _ = t.http("GET", "/v1/me", key=key)
    if code != 200: print(f"The API didn't accept that key ({code}). Nothing was saved. Make one at https://io-threads.com/app.html"); return 3
    saved = ""
    if sys.platform == "darwin":
        r = subprocess.run(["security", "add-generic-password", "-U", "-s", KC_SERVICE, "-a", os.environ.get("USER", "iolin"), "-w", key], capture_output=True, timeout=10)
        if r.returncode == 0: saved = "your macOS Keychain"
    if not saved:
        BOARD_HOME.mkdir(parents=True, exist_ok=True)
        fd = os.open(KEYFILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: f.write(key)
        saved = str(KEYFILE) + " (only you can read it)"
    account(True)
    names = {"Reader": "No API plan", "Builder": "Starter", "Buyer": "Pro", "Partner": "Scale", "Lifetime": "Lifetime"}
    print(c(OK, "  ✓") + f" Signed in: {names.get(d.get('plan'), d.get('plan'))}, key {d.get('key_prefix', '')}… saved in {saved}.")
    print(c(DIM, "  Every iolin command and the bridge use it now. Try: iolin call gates --example"))
    if BOARD.exists(): report()
    return 0


def logout(a):
    if sys.platform == "darwin": subprocess.run(["security", "delete-generic-password", "-s", KC_SERVICE], capture_output=True)
    try: KEYFILE.unlink()
    except OSError: pass
    try: ACCOUNT.unlink()
    except OSError: pass
    if BOARD.exists(): report()
    print("Signed out: the saved key is removed from this computer."); return 0


# ---- checks on every agent call: hooks call `iolin hook <agent>`; local receipts always, a signed API check when there's a plan ----
CONFIG = BOARD_HOME / "config.json"
AGLOG = BOARD_HOME / "agent-log"
CHECKED = BOARD_HOME / "checked"
DEFAULTS = {"receipts": "every_call", "api_check": "auto", "api_max_per_min": 30}


def config():
    try: c = {**DEFAULTS, **json.loads(CONFIG.read_text())}
    except (OSError, ValueError): c = dict(DEFAULTS)
    return c


def config_cmd(a):
    """iolin config [receipts=every_call|session_end|off] [api_check=auto|every_call|session_end|off] [api_max_per_min=N]"""
    c = config(); ok = {"receipts": ("every_call", "session_end", "off"), "api_check": ("auto", "every_call", "session_end", "off")}
    for kv in a:
        k, _, v = kv.partition("=")
        if k in ok and v in ok[k]: c[k] = v
        elif k == "api_max_per_min" and v.isdigit(): c[k] = int(v)
        else: print(f"Not a setting: {kv}. Settings: receipts={'|'.join(ok['receipts'])}, api_check={'|'.join(ok['api_check'])}, api_max_per_min=N"); return 64
    BOARD_HOME.mkdir(parents=True, exist_ok=True); CONFIG.write_text(json.dumps(c, indent=1))
    plan = (account(False).get("me") or {}).get("plan")
    eff = c["api_check"] if c["api_check"] != "auto" else ("every_call" if plan and plan != "Reader" else "off")
    print(f"  receipts: {c['receipts']} (local, free)\n  signed API check: {c['api_check']}" + (f" -> {eff} ({'plan ' + plan if plan else 'no plan on this key'})" if c["api_check"] == "auto" else "") + f"\n  at most {c['api_max_per_min']} API checks a minute")
    return 0


def _mkey():
    """This machine's receipt key (random, mode 600): local receipts are an HMAC-SHA256 chain, tamper-evident on this machine."""
    import secrets
    f = AGLOG / ".key"
    try: return f.read_bytes()
    except OSError: pass
    AGLOG.mkdir(parents=True, exist_ok=True); k = secrets.token_bytes(32)
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as h: h.write(k)
    return k


SPOOL = BOARD_HOME / "spool"
AGENT_NAMES = {"claude": "Claude Code", "codex": "Codex", "cursor": "Cursor", "gemini": "Gemini CLI"}


def _receipt(agent, ev, now=None):
    """One call into the keyed receipt chain and its session's counts (and today's counts for the agent). Returns the day file."""
    import hashlib, hmac
    now = now or time.time()
    sid = str(ev.get("session_id") or ev.get("conversation_id") or ev.get("thread-id") or ev.get("turn-id") or "session")[:64]
    name = AGENT_NAMES.get(agent, agent)
    event = str(ev.get("hook_event_name") or ev.get("type") or ev.get("hook") or "call")
    tool = str(ev.get("tool_name") or (ev.get("command") and "shell") or ("turn" if agent == "codex" else "session" if agent == "gemini" else "call"))
    args = json.dumps(ev.get("tool_input") or ev.get("command") or ev.get("input-messages") or ev.get("argv") or "", sort_keys=True, default=str)
    resp = ev.get("tool_response"); resp_s = json.dumps(resp, default=str)[:4000] if resp is not None else ""
    err = bool(isinstance(resp, dict) and (resp.get("is_error") or resp.get("error"))) or resp_s.startswith('"Error') or (ev.get("exit") not in (None, 0))
    denied = "denied" in resp_s.lower() or "doesn't want to proceed" in resp_s
    end = event.lower() in ("stop", "subagentstop", "agent-turn-complete", "stop_hook", "end") or agent == "codex"
    CHECKED.mkdir(parents=True, exist_ok=True); AGLOG.mkdir(parents=True, exist_ok=True)
    sf = CHECKED / f"{agent}-{re.sub(r'[^A-Za-z0-9_-]', '', sid)[:40]}.json"
    try: st = json.loads(sf.read_text())
    except (OSError, ValueError): st = {"agent": name, "session": sid, "first": now, "calls": 0, "errors": 0, "denials": 0, "head": "0" * 64, "api": {}, "request_ids": [], "tools": {}}
    st["cwd"] = _short(ev.get("cwd") or ev.get("pwd") or os.getcwd()); st["last"] = now
    tp = ev.get("transcript_path")
    if end and tp and st["calls"] == 0:   # one hook per session: take the session's counts from its own transcript (metadata only)
        try:
            m = _claude_session(Path(tp))
            if m: st["calls"], st["errors"], st["denials"], st["tools"] = m["tool_calls"], m.get("ruled", 0), m.get("refused", 0) + m.get("blocked", 0), m.get("tools") or {}
        except OSError: pass
    counted = (not end) or agent in ("codex", "gemini")
    if counted:
        st["calls"] += 1; st["errors"] += int(err); st["denials"] += int(denied); st["tools"][tool] = st["tools"].get(tool, 0) + 1
    line = {"seq": st["calls"], "at": now, "agent": name, "event": event, "tool": tool, "args_sha256": hashlib.sha256(args.encode()).hexdigest(),
            "error": err, "denied": denied, "prev": st["head"]}
    body = json.dumps(line, sort_keys=True, separators=(",", ":"))
    line["mac"] = hmac.new(_mkey(), body.encode(), hashlib.sha256).hexdigest(); st["head"] = hashlib.sha256((body + line["mac"]).encode()).hexdigest()
    with open(AGLOG / (sf.stem + ".jsonl"), "a") as f: f.write(json.dumps(line) + "\n")
    sf.write_text(json.dumps(st))
    df = CHECKED / f"day-{agent}-{time.strftime('%Y-%m-%d', time.localtime(now))}.json"
    try: dd = json.loads(df.read_text())
    except (OSError, ValueError): dd = {"agent": name, "date": time.strftime("%Y-%m-%d", time.localtime(now)), "calls": 0, "errors": 0, "denials": 0, "sessions": [], "api": {}, "request_ids": []}
    if counted: dd["calls"] += 1; dd["errors"] += int(err); dd["denials"] += int(denied)
    if sid not in dd["sessions"]: dd["sessions"] = (dd["sessions"] + [sid])[-500:]
    dd["last"] = now; dd["end"] = dd.get("end") or end; df.write_text(json.dumps(dd))
    return df, end


def _api_mode():
    c = config(); mode = c["api_check"]
    if mode == "auto":
        me = account(False).get("me") or {}
        mode = "every_call" if me.get("ok") and me.get("plan") not in (None, "Reader") else "off"
    return mode, c


def _day_check(df):
    """One signed release-gate check on an agent's totals for the day (tool errors, permission denials out of calls): hundreds of calls, so
    the verdict can decide where a short session would ABSTAIN. Capped per minute."""
    mode, c = _api_mode()
    if mode == "off": return
    rate = CHECKED / ".rate"; now = time.time()
    try: r = json.loads(rate.read_text())
    except (OSError, ValueError): r = {"m": 0, "n": 0}
    m = int(now // 60)
    if r.get("m") == m and r.get("n", 0) >= c["api_max_per_min"]: return
    rate.write_text(json.dumps({"m": m, "n": (r.get("n", 0) + 1) if r.get("m") == m else 1}))
    hook_api([str(df)])


def process_spool():
    """Turn the spool (one line per agent call, written by the shell hook) into receipts, then one signed check per agent per day touched."""
    if not SPOOL.is_dir(): return 0
    days, ends, n = {}, set(), 0
    for f in sorted(SPOOL.glob("*.jsonl")):
        work = f.with_suffix(".work")
        try: f.rename(work)
        except OSError: continue
        agent = f.stem
        for l in work.read_text(errors="replace").splitlines():
            l = l.strip()
            if not l: continue
            try: ev = json.loads(l)
            except ValueError:
                try: ev = json.loads(json.loads(l))   # Codex's argument, quoted
                except (ValueError, TypeError): ev = {"raw": l[:200]}
            if not isinstance(ev, dict): ev = {"raw": str(ev)[:200]}
            df, end = _receipt(agent, ev, ev.get("_at")); days[str(df)] = df; n += 1
            if end: ends.add(str(df))
        work.unlink()
    mode, _ = _api_mode()
    if os.environ.get("IOLIN_DEBUG"):
        with open(BOARD_HOME / "spool-debug.log", "a") as f: f.write(json.dumps({"n": n, "mode": mode, "days": list(days), "ends": list(ends), "key": bool(os.environ.get("IOT_KEY"))}) + "\n")
    for k, df in days.items():
        if mode in ("every_call", "auto") or (mode == "session_end" and k in ends): _day_check(df)
    return n


def hook(a):
    """Direct hook (one process per call): a receipt, then the day's signed check when one is due. The shell hook (iolin-hook) spools instead."""
    agent = (a[0] if a else "claude").lower()
    raw = sys.stdin.read() if not sys.stdin.isatty() else ""
    if agent == "codex" and len(a) > 1: raw = a[-1]
    try: ev = json.loads(raw or "{}")
    except ValueError: ev = {}
    c = config()
    if c["receipts"] == "off": return 0
    df, end = _receipt(agent, ev)
    mode, _ = _api_mode()
    if mode == "every_call" or (mode == "session_end" and end):
        try: subprocess.Popen([sys.executable, str(HERE / "iolin.py"), "hook-api", str(df)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError: pass
    return 0


def hook_api(a):
    """Background: one signed release-gate check on the session's running counts (tool errors and permission denials out of tool calls)."""
    sf = Path(a[0])
    try: st = json.loads(sf.read_text())
    except (OSError, ValueError): return 0
    n = max(1, st["calls"])
    label = f"{st['agent']} {st['date']}" if "date" in st else f"{st['agent']} session {str(st.get('session'))[:8]}"
    body = {"candidate": label, "gates": {"tool_errors_max": 0.2, "permission_denials_max": 0.05},
            "metrics": {"tool_errors": {"k": st["errors"], "n": n}, "permission_denials": {"k": st["denials"], "n": n}}, "nonce": f"iolin-hook-{int(time.time() * 1000)}"}
    key = os.environ.get("IOT_KEY", "").strip() or stored_key()
    if not key: return 0
    try: code, d, _, _ = term().http("POST", "/v1/forwardtrain/gates", body, key=key)
    except Exception: return 0
    if code != 200: return 0
    try: st = json.loads(sf.read_text())
    except (OSError, ValueError): pass
    v = str(d.get("verdict") or "ABSTAIN"); st["api"][v] = st["api"].get(v, 0) + 1; st["last_verdict"] = v
    st["request_ids"] = (st.get("request_ids") or [])[-500:] + [d.get("request_id")]; sf.write_text(json.dumps(st))
    return 0


AGENT_KEYS = {"Claude Code": "claude", "Codex": "codex", "Cursor": "cursor", "Gemini CLI": "gemini"}


def sync_days(days=7):
    """Each agent's calls per day from its own session files (the same scan as the Agents view; no hooks needed). Keeps any signed results."""
    groups = {}
    for a in agent_sessions(days):
        key = AGENT_KEYS.get(a.get("agent"))
        if not key or a.get("local"): continue
        try: ts = _ts(a["start"]); te = _ts(a.get("end") or a["start"])
        except (ValueError, KeyError): continue
        per = a.get("by_day") or {time.strftime("%Y-%m-%d", time.localtime(ts)): [int(a.get("tool_calls") or 0), int(a.get("tool_errors") or 0),
                                                                          int(a.get("refused") or 0) + int(a.get("blocked") or 0) + int(a.get("ruled") or 0)]}
        for d, (c, e, r) in per.items():
            g = groups.setdefault((key, d), {"agent": a["agent"], "date": d, "calls": 0, "errors": 0, "denials": 0, "sessions": [], "last": 0})
            g["calls"] += c; g["errors"] += e; g["denials"] += r
            if str(a.get("id"))[:12] not in g["sessions"]: g["sessions"].append(str(a.get("id"))[:12])
            g["last"] = max(g["last"], te if d == time.strftime("%Y-%m-%d", time.localtime(te)) else g["last"] or ts)
    CHECKED.mkdir(parents=True, exist_ok=True)
    for (key, d), g in groups.items():
        df = CHECKED / f"day-{key}-{d}.json"
        try: old = json.loads(df.read_text())
        except (OSError, ValueError): old = {}
        g.update({k: old[k] for k in ("api", "request_ids", "last_verdict", "checked_at") if k in old}); g.setdefault("api", {}); g.setdefault("request_ids", [])
        g["source"] = "session files"
        new = json.dumps(g)
        if new != json.dumps(old): df.write_text(new)   # unchanged counts leave the file (and the bridge version) alone
    return groups


def board_day_checks(every=600):
    """While the bridge is open: refresh today's counts from the session files and sign one check per agent every 10 minutes (plan permitting)."""
    sync_days(1)
    mode, _ = _api_mode()
    if mode == "off": return
    today = time.strftime("%Y-%m-%d")
    for df in CHECKED.glob(f"day-*-{today}.json"):
        try: dd = json.loads(df.read_text())
        except (OSError, ValueError): continue
        if dd.get("calls", 0) and time.time() - dd.get("checked_at", 0) > every:
            dd["checked_at"] = time.time(); df.write_text(json.dumps(dd)); _day_check(df)


def checked_sessions(days=7):
    """Agent sessions checked by the hooks, one report each: calls checked, the local chain, and the signed API verdicts."""
    import hashlib, hmac
    out, since = [], time.time() - days * 86400
    mode, _ = _api_mode(); today = time.strftime("%Y-%m-%d")
    for df in sorted(CHECKED.glob("day-*.json")) if CHECKED.is_dir() else []:
        try: dd = json.loads(df.read_text())
        except (OSError, ValueError): continue
        if dd.get("last", 0) < since or not dd.get("calls"): continue
        api = dd.get("api") or {}; lv = dd.get("last_verdict"); n = len(dd.get("sessions") or [])
        day = "today" if dd["date"] == today else time.strftime("%b %-d", time.strptime(dd["date"], "%Y-%m-%d"))
        if lv: line = [lv, "latest signed verdict on the day's counts"]
        elif mode == "off": line = ["PENDING", "signed checks are off (iolin config api_check=auto to turn them on)"]
        else: line = ["PENDING", "not checked yet: while the bridge is open it signs one check every 10 minutes (needs a plan on your key)"]
        out.append({"at": dd["date"] + "T23:59:00.000Z" if dd["date"] < today else time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(dd.get("last", time.time()))) + ".500Z",
                    "kind": "checked", "cmd": f"{dd['agent']} · {dd['calls']} calls in {n} sessions", "title": f"{dd['agent']} {day}: {dd['calls']:,} calls in {n} session{'s' if n != 1 else ''}",
                    "request_ids": dd.get("request_ids") or [],
                    "reads": {"where": "session files", "what": [f"{dd.get('errors', 0)} tool errors, {dd.get('denials', 0)} refused or blocked", "counted from the agent's own session files; no hooks needed"]},
                    "checks": [{"title": "Signed day check", "what": "the day's tool errors and refusals against your bar, signed on your key", "ok": lv == "PASS", "v": lv or "PENDING", "tamper": False,
                                "lines": [line] + [[v, f"{k} {v}"] for v, k in sorted(api.items())]}]})
    for sf in sorted(CHECKED.glob("*.json")) if CHECKED.is_dir() else []:
        if sf.name.startswith("day-"): continue
        try: st = json.loads(sf.read_text())
        except (OSError, ValueError): continue
        if st.get("last", 0) < since: continue
        ok, prev, n = True, "0" * 64, 0
        try:
            k = _mkey()
            for l in (AGLOG / (sf.stem + ".jsonl")).read_text().splitlines():
                x = json.loads(l); mac = x.pop("mac", ""); body = json.dumps(x, sort_keys=True, separators=(",", ":"))
                if x.get("prev") != prev or not hmac.compare_digest(mac, hmac.new(k, body.encode(), hashlib.sha256).hexdigest()): ok = False; break
                prev = hashlib.sha256((body + mac).encode()).hexdigest(); n += 1
        except (OSError, ValueError): ok = n > 0
        api = st.get("api") or {}; worst = "FAIL" if api.get("FAIL") else "ABSTAIN" if api.get("ABSTAIN") else "PASS" if api.get("PASS") else None
        t = st.get("last", time.time())
        rows = [{"title": "Tool calls checked", "what": "each call is a line in a keyed chain on this machine", "ok": ok, "v": "PASS" if ok else "FAIL", "tamper": False,
                 "lines": [["PASS" if ok else "FAIL", f"{n} receipts, chain {'intact' if ok else 'broken'}"], ["", f"{st.get('errors', 0)} tool errors, {st.get('denials', 0)} permission denials"]]}]
        if worst: rows.append({"title": "Signed API checks", "what": "tool errors and denials against your bar, signed on your key", "ok": worst == "PASS", "v": worst, "tamper": False,
                               "lines": [[v, f"{c} {v}"] for v, c in sorted(api.items())]})
        out.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(st.get("first", t))) + ".000Z", "kind": "checked", "cmd": f"{st.get('agent')} · {n} calls",
                    "title": f"{st.get('agent')}: {n} calls checked", "request_ids": st.get("request_ids") or [], "live_at": t,
                    "reads": {"where": st.get("cwd") or "", "what": [f"{st.get('agent')} session {str(st.get('session'))[:8]}"] + [f"{k} \u00D7{v}" for k, v in sorted((st.get("tools") or {}).items(), key=lambda kv: -kv[1])[:4]]},
                    "checks": rows})
    return out


HOOKS_MARK = re.compile(r"iolin(?:\.py)?[\"']? hook (?:claude|codex|cursor)|iolin-hook (?:claude|codex|cursor)")
HOOK_SH = """#!/bin/sh
# iolin's agent hook: one line per call into the spool (no Python per call); receipts and checks are made in batches
d="${IOLIN_HOME:-$HOME/iolin}/spool"; mkdir -p "$d"; a="${1:-claude}"; shift 2>/dev/null
if [ "$a" = codex ]; then printf '%s\\n' "$*" >> "$d/$a.jsonl"; else { tr -d '\\n'; echo; } >> "$d/$a.jsonl"; fi
case "$(tail -n 1 "$d/$a.jsonl")" in *'"Stop"'*|*agent-turn-complete*|*'"stop"'*|*'"end"'*) nohup "${IOLIN_HOME:-$HOME/iolin}/bin/iolin" spool >/dev/null 2>&1 & ;; esac
exit 0
"""


def setup(a):
    """iolin setup [--undo] [--dry-run]: add the iolin hook to Claude Code, Codex and Cursor (each settings file backed up first)."""
    undo, dry = "--undo" in a, "--dry-run" in a
    hk_sh = BOARD_HOME / "bin" / "iolin-hook"
    if not undo and not dry:
        hk_sh.parent.mkdir(parents=True, exist_ok=True); hk_sh.write_text(HOOK_SH); hk_sh.chmod(0o755)
        if not (BOARD_HOME / "bin" / "iolin").exists():
            (BOARD_HOME / "bin" / "iolin").write_text(f'#!/bin/sh\nexec "{sys.executable}" "{HERE / "iolin.py"}" "$@"\n'); (BOARD_HOME / "bin" / "iolin").chmod(0o755)
    exe = str(hk_sh)
    H = Path.home(); done = []
    def backup(f):
        if f.exists() and not dry: shutil.copy2(f, f.with_name(f.name + ".iolin-backup"))
    # Claude Code: PostToolUse (every tool) and Stop
    cf = H / ".claude" / "settings.json"
    if cf.parent.is_dir():
        try: d = json.loads(cf.read_text()) if cf.exists() else {}
        except ValueError: d = None
        if d is not None:
            hk = d.setdefault("hooks", {})
            for ev in (("Stop",) if config()["receipts"] == "session_end" else ("PostToolUse", "Stop")) if not undo else ("PostToolUse", "Stop"):
                lst = [m for m in hk.get(ev, []) if not any(HOOKS_MARK.search(str(h.get("command", ""))) for h in m.get("hooks", []))]
                if ev == "Stop" and not undo:   # session_end: also clear a PostToolUse hook from an earlier per-call setup
                    pt = [m for m in hk.get("PostToolUse", []) if not any(HOOKS_MARK.search(str(h.get("command", ""))) for h in m.get("hooks", []))]
                    if config()["receipts"] == "session_end":
                        if pt: hk["PostToolUse"] = pt
                        else: hk.pop("PostToolUse", None)
                if not undo: lst.append({"matcher": "*", "hooks": [{"type": "command", "command": f"{exe} claude"}]} if ev == "PostToolUse" else {"hooks": [{"type": "command", "command": f"{exe} claude"}]})
                if lst: hk[ev] = lst
                else: hk.pop(ev, None)
            if not dry: backup(cf); cf.write_text(json.dumps(d, indent=2) + "\n")
            done.append(f"Claude Code: {'removed' if undo else ('Stop (one run per session)' if config()['receipts'] == 'session_end' else 'PostToolUse (every tool) and Stop')} in {_short(cf)}")
    # Codex: one notify program; a wrapper runs the one already set, then iolin
    xf = H / ".codex" / "config.toml"
    if xf.exists():
        t = xf.read_text(); w = BOARD_HOME / "bin" / "codex-notify"
        m = re.search(r'^notify\s*=\s*(\[.*?\])\s*$', t, re.M)
        if undo:
            orig = (BOARD_HOME / "bin" / ".codex-notify-orig").read_text().strip() if (BOARD_HOME / "bin" / ".codex-notify-orig").exists() else None
            if m and str(w) in m.group(1):
                t2 = t.replace(m.group(0), f"notify = {orig}" if orig else "")
                if not dry: backup(xf); xf.write_text(t2)
                done.append(f"Codex: notify restored in {_short(xf)}")
        elif not (m and str(w) in m.group(1)):
            orig = m.group(1) if m else ""
            if not dry:
                w.parent.mkdir(parents=True, exist_ok=True); (BOARD_HOME / "bin" / ".codex-notify-orig").write_text(orig)
                prev = " ".join(f'"{x}"' for x in json.loads(orig)) if orig else ""
                w.write_text("#!/bin/sh\n# runs Codex's earlier notify program (if any), then the iolin hook\n" + (f'{prev} "$@" &\n' if prev else "") + f'{exe} codex "$@"\n'); w.chmod(0o755)
                backup(xf); xf.write_text(t.replace(m.group(0), f'notify = ["{w}"]') if m else t.rstrip() + f'\nnotify = ["{w}"]\n')
            done.append(f"Codex: notify -> {_short(w)} (keeps the earlier notify program) in {_short(xf)}")
    # Cursor: hooks.json (afterShellExecution, afterFileEdit, stop)
    rf = H / ".cursor" / "hooks.json"
    if rf.parent.is_dir():
        try: d = json.loads(rf.read_text()) if rf.exists() else {"version": 1, "hooks": {}}
        except ValueError: d = None
        if d is not None:
            hk = d.setdefault("hooks", {})
            for ev in (("stop",) if config()["receipts"] == "session_end" else ("afterShellExecution", "afterFileEdit", "stop")) if not undo else ("afterShellExecution", "afterFileEdit", "stop"):
                lst = [h for h in hk.get(ev, []) if not HOOKS_MARK.search(str(h.get("command", "")))]
                if not undo: lst.append({"command": f"{exe} cursor"})
                if lst: hk[ev] = lst
                else: hk.pop(ev, None)
            if not dry: backup(rf); rf.write_text(json.dumps(d, indent=2) + "\n")
            done.append(f"Cursor: {'removed' if undo else ('stop (one run per session)' if config()['receipts'] == 'session_end' else 'afterShellExecution, afterFileEdit, stop')} in {_short(rf)}")
    # Gemini CLI has no hooks: a small `gemini` wrapper earlier on PATH records each session's start and end, then runs the real one
    import shutil as _sh
    gw = H / ".local" / "bin" / "gemini"
    real = next((p for p in (os.environ.get("PATH", "").split(os.pathsep)) if (Path(p) / "gemini").exists() and Path(p) != gw.parent), None)
    mine = gw.exists() and "iolin" in gw.read_text(errors="replace")
    if undo and mine:
        if not dry: gw.unlink()
        done.append("Gemini CLI: wrapper removed")
    elif not undo and real and (not gw.exists() or mine) and gw.parent.is_dir():
        if not dry:
            gw.write_text(f"""#!/bin/sh
# iolin: records this Gemini CLI session (start, end, folder, exit code) as receipts, then runs the real gemini
d="${{IOLIN_HOME:-$HOME/iolin}}/spool"; mkdir -p "$d"; s="g$$-$(date +%s)"
printf '{{"session_id":"%s","hook_event_name":"start","pwd":"%s"}}\\n' "$s" "$PWD" >> "$d/gemini.jsonl"
"{Path(real) / 'gemini'}" "$@"; e=$?
printf '{{"session_id":"%s","hook_event_name":"end","exit":%s,"pwd":"%s"}}\\n' "$s" "$e" "$PWD" >> "$d/gemini.jsonl"
nohup "${{IOLIN_HOME:-$HOME/iolin}}/bin/iolin" spool >/dev/null 2>&1 &
exit $e
"""); gw.chmod(0o755)
        done.append(f"Gemini CLI: session wrapper {_short(gw)} (runs {_short(Path(real) / 'gemini')})")
    print(("  would change (dry run):" if dry else "  changed:") + "".join("\n   - " + x for x in done) + ("\n  backups: each file's copy ends in .iolin-backup" if done and not dry else ""))
    if not undo and not dry: print(c(DIM, ("  each agent session gets receipts when it ends (its calls read from its own transcript)" if config()["receipts"] == "session_end" else "  every agent call gets a local receipt")
                                    + "; with a plan on your key, one signed check per agent per day. Change it: iolin config"))
    return 0


def main(a):
    if a[:1] == ["bridge"]: a = ["board"] + list(a[1:])   # 12-30 operator: the bridge is now "iolin bridge"; `bridge` still works
    if "--bridge" in a: a = ["--board" if x == "--bridge" else x for x in a]
    if "-h" in a or "--help" in a or a[:1] == ["help"]: print(__doc__); return 0
    if a[:1] == ["login"]: return login(a[1:])
    if a[:1] == ["hook"]:
        if not os.environ.get("IOT_KEY", "").strip():
            k = stored_key()
            if k: os.environ["IOT_KEY"] = k
        return hook(a[1:])
    if a[:1] == ["hook-api"]: return hook_api(a[1:])
    if a[:1] == ["spool"]:
        if not os.environ.get("IOT_KEY", "").strip():
            k = stored_key()
            if k: os.environ["IOT_KEY"] = k
        n = process_spool(); print(f"  {n} agent calls turned into receipts") if sys.stdout.isatty() else None; return 0
    if a[:1] == ["setup"]: return setup(a[1:])
    if a[:1] == ["config"]: return config_cmd(a[1:])
    if a[:1] == ["logout"]: return logout(a[1:])
    if not os.environ.get("IOT_KEY", "").strip():
        k = stored_key()
        if k: os.environ["IOT_KEY"] = k   # this process only
    if a[:1] == ["export"]: return export(a[1:])
    if a[:1] != ["board"]:
        import atexit
        live_set(True, ("iolin.py " + " ".join(a)).strip())
        atexit.register(lambda: (live_set(False), BOARD.exists() and report()))
        import signal
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))   # stopped from outside: still leave the Live column
        if BOARD.exists(): report()          # the bridge shows this run as live while it works
    if a[:1] == ["call"]: return call(a[1:])
    if a[:1] == ["board"] and "--static" not in a:
        w = board_window()
        if w and "--bg" not in a:
            webbrowser.open(w["url"]); print(c(DIM, f"  The bridge is already running: {w['url']}")); return 0
        return serve_board("--bg" in a)
    if a[:1] == ["board"]:
        p = report(fetch=True); print(c(DIM, f"  bridge: {p}")); webbrowser.open(p.as_uri()); return 0
    if a[:1] in (["status"], ["bench"], ["agents"]):
        rest = a[1:] if a[0] == "status" else a
        return term().main(rest)
    only = a[0] if a[:1] in (["receipt"], ["agent"], ["replay"]) else None
    if only: a = a[1:]
    elif a[:1] == ["verify"]: a = a[1:]
    elif a and not a[0].startswith("-"): print(f"unknown command {a[0]!r}\n" + __doc__); return 64
    files = [x for x in a if not x.startswith("-") and x.endswith(".json")]
    if files:
        req = a[a.index("--request") + 1] if "--request" in a else None
        missing = [f for f in dict.fromkeys(files + ([req] if req else [])) if not Path(f).exists()]
        if missing:
            print(f"{' and '.join(missing)} {'is' if len(missing) == 1 else 'are'}n't in {Path.cwd()}.\nThis checks a receipt someone sent you: run it in the folder with their files."
                  "\nEvery live call saves its answer and request in answers/, so you can re-check those too."); return 2
        rs = [verify_file(f, req) for f in files if f != req]
    else:
        rs = results("--tamper" in a, only)
    if not rs: print("No verifiers found next to this file. Unzip the whole kit and run it from there."); return 2
    record(rs, ("iolin.py " + " ".join(sys.argv[1:])).strip(), extra={"reads": reads_for(rs, files=[f for f in files if f != req] if files else None)})
    terminal(rs)
    if "--open" in a or "--board" in a:
        report(rs, fetch=True); open_board()
    return 0 if all(r["ok"] for r in rs) else 1


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
