"""Per-call checks test (no real agent, no real API): `iolin setup` adds hooks to Claude Code, Codex and Cursor settings in a sandbox home
(backups made, the earlier Codex notify kept, --undo restores); `iolin hook` writes a keyed receipt chain fast; with no plan only local
receipts; with a plan each call gets a signed check from a fake API in the background; a tampered chain shows as broken on the board.
Run: python3 tools/hook_test.py"""
import http.server, json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "verify" / "kit" / "iolin.py"
ok = bad = 0; fails = []
def check(c, n):
    global ok, bad
    if c: ok += 1
    else: bad += 1; fails.append(n)

class Fake(http.server.BaseHTTPRequestHandler):
    calls = []
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0))); Fake.calls.append(b)
        v = "FAIL" if b["metrics"]["permission_denials"]["k"] > 0 else "PASS"
        out = json.dumps({"verdict": v, "request_id": f"rq-{len(Fake.calls)}", "plan": "Builder"}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(out)

def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as home:
        H = Path(home); ih = H / "iolin"; (H / ".claude").mkdir(); (H / ".codex").mkdir(); (H / ".cursor").mkdir()
        (H / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python3 mine.py"}]}]}}))
        (H / ".codex" / "config.toml").write_text('model = "x"\nnotify = ["/Apps/Helper", "turn-ended"]\n')
        gbin = H / "gbin"; gbin.mkdir(); (gbin / "gemini").write_text("#!/bin/sh\necho real-gemini \"$@\"\nexit 3\n"); (gbin / "gemini").chmod(0o755); (H / ".local" / "bin").mkdir(parents=True)
        env = {**os.environ, "HOME": home, "IOLIN_HOME": str(ih), "IOLIN_NO_KEYCHAIN": "1", "BROWSER": "true", "IOT_KEY": "", "IOT_BASE": f"http://127.0.0.1:{srv.server_address[1]}", "PATH": f"{H / '.local' / 'bin'}:{gbin}:" + os.environ["PATH"]}
        run = lambda args, inp="": subprocess.run([sys.executable, str(KIT)] + args, input=inp, capture_output=True, text=True, env=env, timeout=60)
        r = run(["setup"])
        cs = json.loads((H / ".claude" / "settings.json").read_text())
        check(r.returncode == 0 and any("iolin" in str(h) for h in cs["hooks"].get("PostToolUse", [])), "setup: Claude Code PostToolUse hook added")
        check(any("mine.py" in str(h) for h in cs["hooks"]["Stop"]) and any("iolin" in str(h) for h in cs["hooks"]["Stop"]), "setup: your own Stop hook is kept next to iolin's")
        check((H / ".claude" / "settings.json.iolin-backup").exists(), "setup: Claude Code settings backed up")
        t = (H / ".codex" / "config.toml").read_text(); w = ih / "bin" / "codex-notify"
        check("codex-notify" in t and w.exists() and "/Apps/Helper" in w.read_text(), "setup: Codex notify goes through a wrapper that still runs the earlier program")
        cu = json.loads((H / ".cursor" / "hooks.json").read_text())
        check(all(any("iolin" in h["command"] for h in cu["hooks"][e]) for e in ("afterShellExecution", "afterFileEdit", "stop")), "setup: Cursor hooks added")
        hs = ih / "bin" / "iolin-hook"
        check(hs.exists() and "python3" not in hs.read_text() and len(hs.read_text().splitlines()) < 8, "setup: the hook is a small shell script (no Python per call)")
        gw = H / ".local" / "bin" / "gemini"
        check(gw.exists() and str(gbin / "gemini") in gw.read_text(), "setup: Gemini CLI wrapper placed before the real gemini")
        r2 = run(["setup"]); cs2 = json.loads((H / ".claude" / "settings.json").read_text())
        check(sum("iolin" in str(h) for h in cs2["hooks"]["PostToolUse"]) == 1, "setup: running it twice doesn't add a second hook")
        # no plan: local receipts only
        ev = lambda i, resp="ok": json.dumps({"session_id": "s-123", "hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": f"ls {i}"}, "tool_response": resp, "cwd": home})
        t0 = time.time()
        for i in range(5): run(["hook", "claude"], ev(i))
        per = (time.time() - t0) / 5
        check(per < 10, f"hook: the direct Python hook finishes ({per:.2f} s per call)")
        log = ih / "agent-log" / "claude-s-123.jsonl"
        check(log.exists() and len(log.read_text().splitlines()) == 5, "hook: five calls, five receipts")
        check(not Fake.calls, "hook: no plan on the key -> no API calls")
        (ih / "account.json").write_text(json.dumps({"ok": True, "plan": "Builder", "status": "active"}))
        env["IOT_KEY"] = "iot_TESTKEY000000000000000000"
        run(["status"])   # /v1/me fails against this fake (it answers POST only): the cached plan must survive
        check(json.loads((ih / "account.json").read_text()).get("plan") == "Builder", "account: a failed /v1/me keeps the last good plan")
        # with a plan: each call gets a signed check in the background
        (ih / "account.json").write_text(json.dumps({"ok": True, "plan": "Builder", "status": "active"}))
        env["IOT_KEY"] = "iot_TESTKEY000000000000000000"
        run(["hook", "claude"], ev(9, "Error: Permission for this action was denied"))
        day = sorted((ih / "checked").glob("day-claude-*.json"))[-1]
        for _ in range(300):
            st = json.loads(day.read_text())
            if st.get("api"): break
            time.sleep(.1)
        check(Fake.calls and Fake.calls[-1]["metrics"]["permission_denials"] == {"k": 1, "n": 6}, "hook: with a plan, the day's counts go to the API (1 denial of 6 calls)")
        check(st.get("api", {}).get("FAIL", 0) >= 1 and st.get("last_verdict") == "FAIL" and st.get("request_ids"), "hook: the signed verdict is kept with the day's totals")
        check("iot_TESTKEY" not in log.read_text() + json.dumps(st), "hook: the key is never written")
        # board: one report for the session; a tampered chain shows as broken
        r = run(["board", "--static"]); page = (ih / "board.html").read_text()
        data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0].replace("<\\/", "</"))
        ck = [x for x in data["sessions"] if x.get("kind") == "checked" and "calls checked" in x["title"]]
        dy = [x for x in data["sessions"] if x.get("kind") == "checked" and "calls today" in x["title"]]
        check(len(ck) == 1 and "6 calls checked" in ck[0]["title"] and ck[0]["checks"][0]["v"] == "PASS", "board: one session report, 6 calls checked, chain intact")
        check(dy and dy[0]["checks"][0]["title"] == "Signed day check" and dy[0]["checks"][0]["v"] == "FAIL", "board: the day report carries the signed FAIL")
        lines = log.read_text().splitlines(); x = json.loads(lines[2]); x["tool"] = "Write"; lines[2] = json.dumps(x); log.write_text("\n".join(lines) + "\n")
        run(["board", "--static"]); page = (ih / "board.html").read_text()
        data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0].replace("<\\/", "</"))
        ck = [x for x in data["sessions"] if x.get("kind") == "checked" and "calls checked" in x["title"]]
        check(ck and ck[0]["checks"][0]["v"] == "FAIL" and "broken" in json.dumps(ck[0]["checks"][0]["lines"]), "board: an edited receipt breaks the chain and the report says so")
        # the shell hook spools; `iolin spool` turns it into receipts and one signed check for the day
        Fake.calls.clear()
        sh = lambda agent, payload, extra=(): subprocess.run([str(hs), agent, *extra], input=payload, capture_output=True, text=True, env=env, timeout=20)
        t0 = time.time()
        for i in range(20): sh("claude", json.dumps({"session_id": "s-sp", "hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": {"p": i}, "cwd": home}))
        per_sh = (time.time() - t0) / 20
        check(per_sh < per, f"spool: the shell hook is lighter than the Python hook ({per_sh * 1000:.0f} ms vs {per * 1000:.0f} ms per call)")
        check(len((ih / "spool" / "claude.jsonl").read_text().splitlines()) == 20 and not Fake.calls, "spool: 20 calls spooled, nothing processed yet")
        sh("claude", json.dumps({"session_id": "s-sp", "hook_event_name": "Stop", "cwd": home}))
        for _ in range(300):
            if not (ih / "spool" / "claude.jsonl").exists() and Fake.calls: break
            time.sleep(.1)
        check(not (ih / "spool" / "claude.jsonl").exists(), "spool: Stop turns the spool into receipts")
        check(len((ih / "agent-log" / "claude-s-sp.jsonl").read_text().splitlines()) == 21, "spool: one receipt per spooled line")
        check(Fake.calls and Fake.calls[-1]["candidate"].startswith("Claude Code 20") and Fake.calls[-1]["metrics"]["tool_errors"]["n"] >= 26, "spool: one signed check on the day's totals")
        sh("codex", "", ('{"type":"agent-turn-complete","thread-id":"t1","turn-id":"u1"}',))
        for _ in range(300):
            if (ih / "agent-log" / "codex-t1.jsonl").exists(): break
            time.sleep(.1)
        check((ih / "agent-log" / "codex-t1.jsonl").exists(), "spool: a Codex turn from its notify argument")
        g = subprocess.run(["gemini", "hello"], capture_output=True, text=True, env=env, timeout=20, cwd=home)
        check(g.returncode == 3 and "real-gemini hello" in g.stdout, "gemini: the wrapper runs the real gemini and keeps its exit code")
        run(["spool"])
        gl = list((ih / "agent-log").glob("gemini-*.jsonl"))
        check(gl and len(gl[0].read_text().splitlines()) == 2, "gemini: start and end of the session recorded")
        # config and undo
        r = run(["config", "api_check=off", "receipts=session_end"]); c = json.loads((ih / "config.json").read_text())
        check(c["api_check"] == "off" and c["receipts"] == "session_end", "config: settings saved")
        check(run(["config", "bogus=1"]).returncode == 64, "config: a wrong setting is refused")
        # one hook per session: Stop only, and the counts come from the session's transcript
        run(["config", "receipts=session_end", "api_check=off"]); run(["setup"])
        cs4 = json.loads((H / ".claude" / "settings.json").read_text())
        check(not any("iolin" in str(m) for m in cs4["hooks"].get("PostToolUse", [])) and any("iolin" in str(m) for m in cs4["hooks"]["Stop"]), "session_end: Claude Code gets the Stop hook only")
        tr = H / "t.jsonl"; tr.write_text("\n".join(['{"timestamp":"2026-12-30T01:00:00Z","cwd":"/x"}'] + ['{"type":"tool_use","id":"t%d","name":"Bash","input":{}}' % i for i in range(7)]
              + ['{"toolUseResult":"User rejected tool use"}', '{"timestamp":"2026-12-30T01:05:00Z"}']) + "\n")
        sh("claude", json.dumps({"session_id": "s-end", "hook_event_name": "Stop", "transcript_path": str(tr), "cwd": home}))
        for _ in range(300):
            if (ih / "checked" / "claude-s-end.json").exists(): break
            time.sleep(.1)
        se = json.loads((ih / "checked" / "claude-s-end.json").read_text()) if (ih / "checked" / "claude-s-end.json").exists() else {}
        check(se.get("calls") == 7 and se.get("denials") == 1, f"session_end: 7 tool calls and 1 refusal read from the transcript (got {se.get('calls')}, {se.get('denials')})")
        run(["setup", "--undo"])
        cs3 = json.loads((H / ".claude" / "settings.json").read_text()); t3 = (H / ".codex" / "config.toml").read_text()
        check(not any("iolin" in str(h) for e in cs3.get("hooks", {}).values() for h in e) and any("mine.py" in str(h) for h in cs3["hooks"]["Stop"]), "undo: iolin hooks removed, your own hook kept")
        check('notify = ["/Apps/Helper", "turn-ended"]' in t3, "undo: Codex notify restored")
        check(not (H / ".local" / "bin" / "gemini").exists(), "undo: Gemini wrapper removed")
    srv.shutdown()
    total = ok + bad
    if bad: print(f"hook test: {bad} of {total} failed"); [print("  x " + f) for f in fails]; sys.exit(1)
    print(f"hook test: {total} of {total} passed (setup for 3 agents, receipts, plan / no plan, signed checks, tamper, config, undo)")

if __name__ == "__main__": main()
