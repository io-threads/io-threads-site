"""iolin host on the board (iopearl folded in), against a fake host: no Docker, no model, no network.
The fake serves the host's real routes (/v1/health services, /v1/health/model-probe, /v1/host/pubkey, /v1/admin/events,
/v1/admin/receipts, /v1/templates, /v1/console/tenants, /v1/agents), checks the console token like the host does, and
signs its admin events with Ed25519 (pure Python, the kit's own curve code). Checks: the Live poll carries the host;
the probe and guest actions go through the board; signed events land as a PASS day report; a tampered event turns it
FAIL; the console token and the tenant key never reach the page or the API answers.
Run: python3 tools/host_test.py"""
import base64, hashlib, http.server, importlib.util, json, os, subprocess, sys, tempfile, threading, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "verify" / "kit" / "iolin.py"
sp = importlib.util.spec_from_file_location("vr", ROOT / "verify" / "verify_receipt.py"); VR = importlib.util.module_from_spec(sp); sp.loader.exec_module(VR)
CONSOLE = "fake-console-token-SECRET-9"
TENANT_KEY = "fake-tenant-key-SECRET-7"


def _enc(pt):
    x, y, z, _ = pt; zi = pow(z, VR._P - 2, VR._P); x, y = x * zi % VR._P, y * zi % VR._P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def keypair(seed):
    h = hashlib.sha512(seed).digest(); a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8; a |= 1 << 254
    return a, h[32:], _enc(VR._mul(a, VR._G))


def sign(key, msg):
    a, pre, pub = key
    r = int.from_bytes(hashlib.sha512(pre + msg).digest(), "little") % VR._L
    R = _enc(VR._mul(r, VR._G))
    k = int.from_bytes(hashlib.sha512(R + pub + msg).digest(), "little") % VR._L
    return R + ((r + k * a) % VR._L).to_bytes(32, "little")


def canon(o): return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


KEY = keypair(b"iolin-fake-host")
PUB = base64.b64encode(KEY[2]).decode()


def events(n=3, tamper=False):
    out, prev, today = [], None, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for i in range(1, n + 1):
        r = {"seq": i, "event": ["pair", "egress_allow", "model_accept"][(i - 1) % 3], "actor": "console", "details": {}, "host_id": "h1",
             "at": today, "prev_event_digest": prev, "schema": "iothreads.admin_event/0.1", "receipt_type": "host-signed", "key_id": "k1"}
        r["signature"] = base64.b64encode(sign(KEY, canon(r))).decode()
        if tamper and i == 2: r["actor"] = "someone-else"   # changed after signing
        prev = "sha256:" + hashlib.sha256(canon(r)).hexdigest()
        out.append({"seq": i, "record": r})
    return out


STATE = {"tamper": False, "probes": 0, "agents": [], "seen_console": 0, "seen_bearer": 0}


class Host(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def _j(self, o, code=200):
        b = json.dumps(o).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)

    def _admin(self):
        ok = self.headers.get("X-Iolin-Console") == CONSOLE
        if ok: STATE["seen_console"] += 1
        return ok

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/v1/health":
            time.sleep(2.2)   # like the real host: its health checks the internet and the model server, slower than a quick timeout
            svc = {n: {"status": "up", "checked_at": "2026-12-30T00:00:00Z", "detail": {"version": "0.1"}} for n in ("host", "policy", "sandbox", "receipts")}
            svc["model"] = {"status": "down", "checked_at": "2026-12-30T00:00:00Z", "detail": {"reason": "no model server"}}
            return self._j({"host": "up", "uptime_s": 3600, "policy_version": "v3", "offline_mode": False, "services": svc})
        if p == "/v1/health/model-probe":
            return self._j({"probe_set": "iopearl-probe/1", "probe": {"verdict": "PASS", "passed": 5, "answered": 5, "n": 5, "p95_ms": 840},
                            "gate": {"state": "open", "reason": "not worse than the last-known-good"}, "model": "llama3.2:3b", "kind": "ollama"})
        if p == "/v1/host/pubkey": return self._j({"host_id": "h1", "alg": "ed25519", "pubkey": PUB, "key_id": "k1"})
        if p == "/v1/templates": return self._j({"shell": {"image": "x"}, "python": {"image": "y"}})
        if p == "/v1/admin/events":
            if not self._admin(): return self._j({"detail": "console token"}, 401)
            return self._j({"host_id": "h1", "host_pubkey": PUB, "events": events(3, STATE["tamper"])})
        if p == "/v1/admin/receipts":
            if not self._admin(): return self._j({"detail": "console token"}, 401)
            return self._j({"receipts": [{"digest": "sha256:" + "ab" * 32, "kind": "host-run", "run_id": "r1", "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]})
        if p == "/v1/agents":
            if self.headers.get("Authorization") != "Bearer " + TENANT_KEY: return self._j({"detail": "tenant key"}, 401)
            STATE["seen_bearer"] += 1
            return self._j({"agents": STATE["agents"]})
        self._j({"detail": "not found"}, 404)

    def do_POST(self):
        p = self.path.split("?")[0]; n = int(self.headers.get("Content-Length") or 0); body = json.loads(self.rfile.read(n) or b"{}")
        if p == "/v1/health/model-probe":
            if not self._admin(): return self._j({"detail": "console token"}, 401)
            STATE["probes"] += 1; STATE["accepted"] = bool(body.get("accept"))
            return self._j({"probe": {"verdict": "PASS", "passed": 5, "n": 5}})
        if p == "/v1/console/tenants":
            if not self._admin(): return self._j({"detail": "console token"}, 401)
            return self._j({"tenant": {"id": "t1"}, "key": TENANT_KEY})
        if p == "/v1/agents":
            if self.headers.get("Authorization") != "Bearer " + TENANT_KEY: return self._j({"detail": "tenant key"}, 401)
            a = {"id": "agent-%d" % (len(STATE["agents"]) + 1), "template": body.get("template"), "state": "running", "size": "xs"}
            STATE["agents"].append(a); return self._j(a)
        self._j({"detail": "not found"}, 404)


def main():
    fake = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Host); threading.Thread(target=fake.serve_forever, daemon=True).start()
    ok = bad = 0; fails = []

    def check(c, name):
        nonlocal ok, bad
        if c: ok += 1
        else: bad += 1; fails.append(name)

    check(VR.ed25519_verify(KEY[2], b"hello", sign(KEY, b"hello")), "test signer: makes signatures the kit's verifier accepts")
    with tempfile.TemporaryDirectory() as home:
        hh = Path(home) / "hosthome"; hh.mkdir(); (hh / "console.token").write_text(CONSOLE)
        env = {**os.environ, "HOME": home, "IOLIN_HOME": home + "/iolin", "IOLIN_HOST_BASE": f"http://127.0.0.1:{fake.server_address[1]}", "IOLIN_HOST_HOME": str(hh),
               "IOLIN_NO_KEYCHAIN": "1", "IOLIN_SEND_DRY": "1", "BROWSER": "true", "IOT_KEY": "", "IOLIN_LMS_BASE": "http://127.0.0.1:9", "IOLIN_OLLAMA_BASE": "http://127.0.0.1:9"}
        # a saved failing gate answer and its run: the bridge must name the culprit and the next step
        ih = Path(home) / "iolin"; (ih / "answers").mkdir(parents=True)
        fa = {"verdict": "FAIL", "candidate": "bot-v6", "request_id": "req-fail-1", "gates": {"accuracy_min": {"verdict": "FAIL", "metric": "accuracy", "value": 0.81, "threshold": 0.85, "rule": "at least"}},
              "chain": {"seq": 475}, "receipt": {"request_id": "req-fail-1", "endpoint": "/v1/forwardtrain/gates", "signed_at": "2026-12-30T10:00:00Z", "key_id": "k1"}}
        (ih / "answers" / "req-fail-1.answer.json").write_text(json.dumps(fa))
        (ih / "history.jsonl").write_text(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "cmd": "iolin.py call gates @body.json", "kind": "live", "title": "Live gates: FAIL",
                                                      "receipt": fa["receipt"], "checks": [{"title": "Signed receipt", "what": "x", "ok": True, "lines": []}]}) + "\n")
        srv = subprocess.Popen([sys.executable, str(KIT), "board", "--bg"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            sj = Path(home) / "iolin" / "serve.json"
            for _ in range(100):
                if sj.exists(): break
                time.sleep(.1)
            d = json.loads(sj.read_text()); base = f"http://127.0.0.1:{d['port']}"; tok = d["tok"]

            def call(path, body=None):
                r = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json", "X-Iolin-Token": tok})
                try:
                    with urllib.request.urlopen(r, timeout=60) as x: return x.status, x.read().decode()
                except urllib.error.HTTPError as e: return e.code, e.read().decode()
            h = {}
            for _ in range(30):   # the board reads the host in the background; the first poll may say "checking"
                st, raw = call("/api/live"); h = json.loads(raw).get("host") or {}
                if h.get("up"): break
                time.sleep(.5)
            check(st == 200 and h.get("up") and set(h.get("services", {})) == {"host", "policy", "sandbox", "receipts", "model"}, "live: the host's five health rows")
            check(h.get("services", {}).get("model", {}).get("status") == "down", "live: a down service reads down")
            check((h.get("probe") or {}).get("verdict") == "PASS" and (h.get("probe") or {}).get("gate") == "open", "live: probe verdict and gate")
            check(h.get("admin") is True and h.get("templates") == ["python", "shell"], "live: admin actions offered, templates listed")
            st, raw = call("/api/host/probe", {}); check(st == 200 and STATE["probes"] == 1 and not STATE.get("accepted"), "action: run the probe now")
            st, raw = call("/api/host/probe", {"accept": True}); check(st == 200 and STATE["probes"] == 2 and STATE.get("accepted"), "action: accept as last-known-good")
            st, raw = call("/api/host/guest", {"template": "shell"}); check(st == 200 and len(STATE["agents"]) == 1, "action: add a guest (board tenant made once)")
            tf = Path(home) / "iolin" / ".host-tenant.json"
            check(tf.exists() and oct(tf.stat().st_mode & 0o777) == "0o600", "tenant key file is owner-only")
            call("/api/host/guest", {"template": "python"})
            check(len(STATE["agents"]) == 2, "action: a second guest reuses the tenant")
            g = []
            for _ in range(40):
                st, raw = call("/api/live"); g = (json.loads(raw).get("host") or {}).get("guests") or []
                if len(g) == 2: break
                time.sleep(.5)
            check([x["template"] for x in g] == ["shell", "python"], "live: guests listed from the host")
            with urllib.request.urlopen(f"{base}/?t={tok}", timeout=60) as x: page = x.read().decode()
            m = page.find('"kind": "host"'); check(m > 0 and '"v": "PASS"' in page[m:m + 4000], "day card: signed admin log checks PASS")
            check("accuracy 0.81, needs at least 0.85" in page and "Hold the release of bot-v6" in page and "seq 475" in page, "failing answer: culprit, next step and audit trail reach the page")
            st, raw2 = call("/api/run", {"cmd": "gates"}); check(st == 200 and "call gates --example" in raw2, "send: an allowed command opens Terminal (dry run)")
            st, raw3 = call("/api/run", {"cmd": "gates", "look": {"bg": "#2a1416", "fg": "#f4e9e3", "accent": "#e07a52", "theme": "dusk"}}); j3 = json.loads(raw3)
            check(st == 200 and "set background color of t to {10794, 5140, 5654}" in j3.get("paint", []) and j3.get("title") == "iolin · Release gate", "send: Terminal opens in the bridge's colours, titled")
            st, raw4 = call("/api/run", {"cmd": "gates", "look": {"bg": "red\" & do shell script \"x", "fg": "#ffffff"}}); check(st == 200 and json.loads(raw4).get("paint") == [], "send: anything but #rrggbb colours is dropped")
            st, _ = call("/api/run", {"cmd": "gates; echo injected"}); st2, _ = call("/api/run", {"cmd": "receipts"})
            check(st == 400 and st2 == 400, "send: anything but the six Monitor commands is refused")
            check("SECRET" not in page and "SECRET" not in raw, "secrets: console token and tenant key never in the page or /api/live")
        finally:
            srv.terminate(); srv.wait(timeout=10)
        # tamper: a changed event must read FAIL (fresh board, so no cache)
        STATE["tamper"] = True
        srv = subprocess.Popen([sys.executable, str(KIT), "board", "--bg"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if sj.exists() and json.loads(sj.read_text()).get("pid") == srv.pid: break
                time.sleep(.1)
            d = json.loads(sj.read_text())
            with urllib.request.urlopen(f"http://127.0.0.1:{d['port']}/?t={d['tok']}", timeout=60) as x: page = x.read().decode()
            m = page.find('"kind": "host"'); check(m > 0 and '"v": "FAIL"' in page[m:m + 4000], "day card: a tampered event turns the report FAIL")
        finally:
            srv.terminate(); srv.wait(timeout=10)
    fake.shutdown()
    total = ok + bad
    if bad: print(f"host test: {bad} of {total} failed"); [print("  x " + f) for f in fails]; sys.exit(1)
    print(f"host test: {total} of {total} passed (live host rows, probe, guests, signed day report, tamper, secrets kept server-side)")


if __name__ == "__main__": main()
