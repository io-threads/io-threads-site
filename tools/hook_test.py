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
        env = {**os.environ, "HOME": home, "IOLIN_HOME": str(ih), "IOLIN_NO_KEYCHAIN": "1", "BROWSER": "true", "IOT_KEY": "", "IOT_BASE": f"http://127.0.0.1:{srv.server_address[1]}"}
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
        r2 = run(["setup"]); cs2 = json.loads((H / ".claude" / "settings.json").read_text())
        check(sum("iolin" in str(h) for h in cs2["hooks"]["PostToolUse"]) == 1, "setup: running it twice doesn't add a second hook")
        # no plan: local receipts only
        ev = lambda i, resp="ok": json.dumps({"session_id": "s-123", "hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": f"ls {i}"}, "tool_response": resp, "cwd": home})
        t0 = time.time()
        for i in range(5): run(["hook", "claude"], ev(i))
        per = (time.time() - t0) / 5
        check(per < 0.6, f"hook: fast per call ({per:.2f} s including Python start)")
        log = ih / "agent-log" / "claude-s-123.jsonl"
        check(log.exists() and len(log.read_text().splitlines()) == 5, "hook: five calls, five receipts")
        check(not Fake.calls, "hook: no plan on the key -> no API calls")
        # with a plan: each call gets a signed check in the background
        (ih / "account.json").write_text(json.dumps({"ok": True, "plan": "Builder", "status": "active"}))
        env["IOT_KEY"] = "iot_TESTKEY000000000000000000"
        run(["hook", "claude"], ev(9, "Error: Permission for this action was denied"))
        for _ in range(50):
            st = json.loads((ih / "checked" / "claude-s-123.json").read_text())
            if st.get("api"): break
            time.sleep(.1)
        check(Fake.calls and Fake.calls[-1]["metrics"]["permission_denials"] == {"k": 1, "n": 6}, "hook: with a plan, the session's counts go to the API (1 denial of 6 calls)")
        check(st.get("api", {}).get("FAIL") == 1 and st.get("request_ids") == ["rq-1"], "hook: the signed verdict is kept with the session")
        check("iot_TESTKEY" not in log.read_text() + json.dumps(st), "hook: the key is never written")
        # board: one report for the session; a tampered chain shows as broken
        r = run(["board", "--static"]); page = (ih / "board.html").read_text()
        data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0].replace("<\\/", "</"))
        ck = [x for x in data["sessions"] if x.get("kind") == "checked"]
        check(len(ck) == 1 and "6 calls checked" in ck[0]["title"] and ck[0]["checks"][0]["v"] == "PASS", "board: one report, 6 calls checked, chain intact")
        check(any(c["title"] == "Signed API checks" and c["v"] == "FAIL" for c in ck[0]["checks"]), "board: the signed FAIL shows on the report")
        lines = log.read_text().splitlines(); x = json.loads(lines[2]); x["tool"] = "Write"; lines[2] = json.dumps(x); log.write_text("\n".join(lines) + "\n")
        run(["board", "--static"]); page = (ih / "board.html").read_text()
        data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0].replace("<\\/", "</"))
        ck = [x for x in data["sessions"] if x.get("kind") == "checked"]
        check(ck and ck[0]["checks"][0]["v"] == "FAIL" and "broken" in json.dumps(ck[0]["checks"][0]["lines"]), "board: an edited receipt breaks the chain and the report says so")
        # config and undo
        r = run(["config", "api_check=off", "receipts=session_end"]); c = json.loads((ih / "config.json").read_text())
        check(c["api_check"] == "off" and c["receipts"] == "session_end", "config: settings saved")
        check(run(["config", "bogus=1"]).returncode == 64, "config: a wrong setting is refused")
        run(["setup", "--undo"])
        cs3 = json.loads((H / ".claude" / "settings.json").read_text()); t3 = (H / ".codex" / "config.toml").read_text()
        check(not any("iolin" in str(h) for e in cs3.get("hooks", {}).values() for h in e) and any("mine.py" in str(h) for h in cs3["hooks"]["Stop"]), "undo: iolin hooks removed, your own hook kept")
        check('notify = ["/Apps/Helper", "turn-ended"]' in t3, "undo: Codex notify restored")
    srv.shutdown()
    total = ok + bad
    if bad: print(f"hook test: {bad} of {total} failed"); [print("  x " + f) for f in fails]; sys.exit(1)
    print(f"hook test: {total} of {total} passed (setup for 3 agents, receipts, plan / no plan, signed checks, tamper, config, undo)")

if __name__ == "__main__": main()
