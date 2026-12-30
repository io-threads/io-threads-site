"""Try to break the iolin kit and its board server (no browser, no real model, no real key).
- history: damaged lines, wrong shapes, missing fields, 5,000 runs: the board still draws every good run
- board server: no token, a spoofed Host, path tricks, oversized and broken bodies, unknown routes
- providers: slow, broken and failing model servers, an embeddings model, a model that isn't loaded
Run: python3 tools/break_test.py"""
import json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error, http.client
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "verify" / "kit" / "iolin.py"
ok = bad = 0; fails = []


def check(c, n):
    global ok, bad
    if c: ok += 1
    else: bad += 1; fails.append(n)


def main():
    with tempfile.TemporaryDirectory() as home:
        ih = Path(home) / "iolin"; ih.mkdir()
        good = lambda i: {"at": f"2026-12-2{i % 7}T10:{i % 60:02d}:00.{i % 1000:03d}Z", "cmd": f"iolin.py verify run{i}", "kind": "offline",
                          "checks": [{"title": "Signed receipt", "what": "x", "ok": True, "tamper": False, "lines": [["PASS", "valid"]]}]}
        lines = [json.dumps(good(i)) for i in range(5000)]
        lines[10] = "{damaged line"; lines[20] = "[1, 2, 3]"; lines[30] = json.dumps({"at": "2026-12-25T00:00:00Z"}); lines[40] = ""; lines[50] = json.dumps({"checks": "nope"})
        (ih / "history.jsonl").write_text("\n".join(lines) + "\n")
        fp = subprocess.Popen([sys.executable, str(ROOT / "tools" / "fake_providers.py"), "0"], stdout=subprocess.PIPE, text=True)
        # port 0 isn't printable from the fake; use a fixed free port instead
        fp.terminate()
        import socket
        s = socket.socket(); s.bind(("127.0.0.1", 0)); fport = s.getsockname()[1]; s.close()
        fp = subprocess.Popen([sys.executable, str(ROOT / "tools" / "fake_providers.py"), str(fport)], stdout=subprocess.PIPE, text=True); fp.stdout.readline()
        env = {**os.environ, "HOME": home, "IOLIN_HOME": str(ih), "IOLIN_NO_KEYCHAIN": "1", "BROWSER": "true", "IOT_KEY": "", "ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": "",
               "IOLIN_LMS_BASE": f"http://127.0.0.1:{fport}", "IOLIN_OLLAMA_BASE": "http://127.0.0.1:9"}
        # history: damaged lines don't wipe the board
        t0 = time.time()
        r = subprocess.run([sys.executable, str(KIT), "board", "--static"], env=env, capture_output=True, text=True, timeout=120)
        page = (ih / "board.html").read_text() if (ih / "board.html").exists() else ""
        data = json.loads(page.split('<script id="data" type="application/json">', 1)[1].split("</script>", 1)[0].replace("<\\/", "</")) if page else {}
        check(r.returncode == 0 and "Traceback" not in r.stdout + r.stderr, "history: board draws with damaged lines (no traceback)")
        check(len(data.get("sessions", [])) == 60 and all(isinstance(x.get("checks"), list) for x in data["sessions"]), "history: the newest 60 good runs are kept, bad lines skipped")
        check(time.time() - t0 < 60, f"history: 5,000 runs draw in under a minute ({time.time() - t0:.1f} s)")
        r = subprocess.run([sys.executable, str(KIT), "verify"], env=env, capture_output=True, text=True, timeout=120, cwd=str(ROOT / "verify" / "kit"))
        check("Traceback" not in r.stdout + r.stderr, "history: a new run still records after damaged lines")
        # board server
        srv = subprocess.Popen([sys.executable, str(KIT), "board", "--bg"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(80):
                if (ih / "serve.json").exists(): break
                time.sleep(.1)
            d = json.loads((ih / "serve.json").read_text()); port, tok = d["port"], d["tok"]
            def raw(method, path, body=None, headers=None):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
                try: c.request(method, path, body=body, headers=headers or {}); r = c.getresponse(); out = r.read(); return r.status, out
                except (ConnectionResetError, BrokenPipeError): return 413, b""   # the server hung up on it: refused
                finally: c.close()
            T = {"X-Iolin-Token": tok}
            check(raw("GET", "/")[0] == 403, "server: no token -> 403")
            check(raw("GET", f"/?t={tok}", headers={"Host": "evil.example"})[0] == 403, "server: spoofed Host -> 403 (DNS rebinding)")
            st, out = raw("GET", f"/../../../../etc/passwd?t={tok}")
            check(st == 200 and b"root:*:0:0" not in out and b"nobody:" not in out and b"<!doctype html>" in out, "server: path tricks only ever return the board page")
            check(raw("POST", "/api/chat", body=b"x" * 70000, headers={**T, "Content-Length": "70000"})[0] == 413, "server: oversized body -> 413")
            st, out = raw("POST", "/api/chat", body=b"{not json", headers={**T, "Content-Type": "application/json"})
            check(st == 400, "server: broken JSON -> 400, not a crash")
            check(raw("POST", "/api/shell", body=b"{}", headers=T)[0] == 403, "server: unknown POST route -> 403")
            check(raw("GET", "/api/ping", headers={"X-Iolin-Token": "wrong"})[0] == 403, "server: wrong token -> 403")
            st, out = raw("GET", "/api/providers", headers=T); prov = json.loads(out)
            lm = next((p for p in prov if p["id"] == "lmstudio"), {})
            check("cold-13b" not in lm.get("models", []) and "embed-1" not in lm.get("models", []), "providers: not-loaded and embeddings models are not offered")
            def chat(model):
                b = json.dumps({"provider": "lmstudio", "model": model, "messages": [{"role": "user", "content": "hi"}], "context": "x"}).encode()
                st, out = raw("POST", "/api/chat", body=b, headers={**T, "Content-Type": "application/json"}); return st, json.loads(out or b"{}")
            st, out = chat("local-7b"); check(st == 200 and "fake local-7b answer" in out.get("text", ""), "providers: a loaded model answers")
            st, out = chat("local-slow"); check(st == 200, "providers: a slow model (3 s) still answers")
            st, out = chat("local-bad"); check(st == 502 and "didn't answer" in out.get("error", ""), "providers: broken JSON from the model -> plain 502")
            st, out = chat("local-err"); check(st == 502, "providers: a model server error -> plain 502")
            st, out = chat("cold-13b"); check(st == 400, "providers: a model that isn't loaded is refused")
            st, out = raw("GET", "/api/ping", headers=T); check(st == 200, "server: still up after every attack")
        finally:
            srv.terminate(); srv.wait(timeout=10); fp.terminate()
    total = ok + bad
    if bad: print(f"break test: {bad} of {total} failed"); [print("  x " + f) for f in fails]; sys.exit(1)
    print(f"break test: {total} of {total} passed (damaged history, 5,000 runs, server attacks, failing providers)")


if __name__ == "__main__": main()
