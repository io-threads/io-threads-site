"""Ask iolin relay test (no browser, no real model, no real key): the board server's providers, add / remove and chat relay against
fake local servers. Checks: only loaded local models are listed; unknown or unloaded models are refused; a token is required;
an added provider's key is kept server-side (never in /api/providers or the page) and used on its calls; removing deletes the key.
Run: python3 tools/relay_test.py"""
import http.server, json, os, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "verify" / "kit" / "iolin.py"
SEEN = {}


class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _j(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith("/api/v0/models"): self._j({"data": [{"id": "loaded-7b", "type": "llm", "state": "loaded"}, {"id": "cold-13b", "type": "llm", "state": "not-loaded"}]})
        else: self.send_response(404); self.end_headers()
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
        SEEN["auth"] = self.headers.get("Authorization"); SEEN["system"] = req["messages"][0]["content"]
        self._j({"choices": [{"message": {"content": "fake answer for " + req["model"]}}]})


def main():
    fake = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=fake.serve_forever, daemon=True).start()
    fb = f"http://127.0.0.1:{fake.server_address[1]}"
    ok = bad = 0; fails = []
    def check(c, n):
        nonlocal ok, bad
        if c: ok += 1
        else: bad += 1; fails.append(n)
    with tempfile.TemporaryDirectory() as home:
        env = {**os.environ, "HOME": home, "IOLIN_HOME": home + "/iolin", "IOLIN_LMS_BASE": fb, "IOLIN_OLLAMA_BASE": "http://127.0.0.1:9",
               "IOLIN_NO_KEYCHAIN": "1", "BROWSER": "true", "IOT_KEY": "", "ANTHROPIC_API_KEY": "", "OPENAI_API_KEY": ""}
        srv = subprocess.Popen([sys.executable, str(KIT), "board", "--bg"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            sj = Path(home) / "iolin" / "serve.json"
            for _ in range(60):
                if sj.exists(): break
                time.sleep(.1)
            d = json.loads(sj.read_text()); base = f"http://127.0.0.1:{d['port']}"; tok = d["tok"]
            def call(path, body=None, token=True):
                r = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                           headers={"Content-Type": "application/json", **({"X-Iolin-Token": tok} if token else {})})
                try:
                    with urllib.request.urlopen(r, timeout=20) as x: return x.status, json.loads(x.read())
                except urllib.error.HTTPError as e: return e.code, (json.loads(e.read() or b"{}") if e.code != 403 else {})
            st, prov = call("/api/providers")
            ids = {p["id"]: p for p in prov}
            check(st == 200 and "board" in ids and ids.get("lmstudio", {}).get("models") == ["loaded-7b"], "providers: board plus LM Studio with only the loaded model")
            check("anthropic" not in ids and "openai" not in ids, "providers: no cloud without a key in the environment")
            st, _ = call("/api/chat", {"provider": "lmstudio", "model": "loaded-7b", "messages": [{"role": "user", "content": "hi"}]}, token=False)
            check(st == 403, "chat: refused without the board token")
            st, out = call("/api/chat", {"provider": "lmstudio", "model": "cold-13b", "messages": [{"role": "user", "content": "hi"}]})
            check(st == 400 and "loaded" in out.get("error", ""), "chat: a model that isn't loaded is refused (nothing is loaded for you)")
            st, out = call("/api/chat", {"provider": "lmstudio", "model": "loaded-7b", "messages": [{"role": "user", "content": "what failed?"}], "context": "Checks: 3 of 3 passed."})
            check(st == 200 and out.get("text") == "fake answer for loaded-7b" and "Checks: 3 of 3 passed." in SEEN.get("system", ""), "chat: answer relayed, with the board summary")
            st, out = call("/api/chat", {"provider": "openai", "model": "x", "messages": []})
            check(st == 400, "chat: a provider that isn't listed is refused")
            # add a provider: a 'local' server on this computer with a key, then use and remove it
            st, out = call("/api/providers/add", {"preset": "local", "base": fb + "/v1", "name": "Studio", "model": "loaded-7b", "key": "fake-test-key-SECRET-123"})
            check(st == 200 and out.get("ok"), "add: local server saved")
            st, out = call("/api/providers/add", {"preset": "claude", "model": "claude-x"})
            check(st == 400 and "key" in out.get("error", "").lower(), "add: a cloud provider without a key is refused")
            st, out = call("/api/providers/add", {"preset": "local", "base": "ftp://x", "model": "m"})
            check(st == 400, "add: a bad server address is refused")
            st, out = call("/api/providers/add", {"preset": "nope", "model": "m"})
            check(st == 400, "add: an unknown kind is refused")
            st, prov = call("/api/providers")
            added = [p for p in prov if p.get("added")]
            check(len(added) == 1 and added[0]["where"] == "local" and added[0]["name"] == "Studio", "add: listed as a local provider")
            check("SECRET" not in json.dumps(prov), "add: the key never appears in /api/providers")
            pf = Path(home) / "iolin" / "providers.json"
            check(pf.exists() and "SECRET" not in pf.read_text(), "add: providers.json keeps no key")
            kf = Path(home) / "iolin" / ".provider-keys.json"
            check(kf.exists() and oct(kf.stat().st_mode & 0o777) == "0o600", "add: the key file is readable only by you")
            st, out = call("/api/chat", {"provider": added[0]["id"], "model": "loaded-7b", "messages": [{"role": "user", "content": "hi"}]})
            check(st == 200 and SEEN.get("auth") == "Bearer fake-test-key-SECRET-123", "chat: the added provider's key is used on its calls")
            st, page = 0, ""
            with urllib.request.urlopen(f"{base}/?t={tok}", timeout=20) as x: page = x.read().decode()
            check("SECRET" not in page, "page: the key is not in the board page")
            st, out = call("/api/providers/remove", {"id": added[0]["id"]})
            check(st == 200 and "fake-test-key" not in kf.read_text(), "remove: provider and key deleted")
        finally:
            srv.terminate(); srv.wait(timeout=10)
    fake.shutdown()
    total = ok + bad
    if bad: print(f"relay test: {bad} of {total} failed"); [print("  x " + f) for f in fails]; sys.exit(1)
    print(f"relay test: {total} of {total} passed (providers, refusals, add / remove, keys kept server-side)")


if __name__ == "__main__": main()
