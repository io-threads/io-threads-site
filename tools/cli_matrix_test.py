"""Terminal matrix for the iolin kit (no browser, no real API calls): every `iolin call` against a local fake API that answers
PASS / FAIL / ABSTAIN (unsigned, so the receipt check must refuse it), 401, 403, 429, 500, or nothing at all; plus the input
mistakes people make (no key, placeholder key, unknown check, missing file, bad JSON, unknown example).
Each case asserts the message, the exit code, no traceback, and whether a session lands on the board (only answers that came back).
Run: python3 tools/cli_matrix_test.py"""
import http.server, json, os, subprocess, sys, tempfile, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = None   # set in main(): the built kit zip, unpacked
STAGES = ["pretrain --example", "intratrain --example", "gates --example", "gates --example per-provider", "otel --example"]
REPLY = {}   # what the fake API answers next: (status, body, headers)


class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self):
        st, body, hd = REPLY["now"]
        raw = json.dumps(body).encode()
        self.send_response(st); self.send_header("Content-Type", "application/json")
        for k, v in hd.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(raw)
    def do_POST(self): self.rfile.read(int(self.headers.get("Content-Length") or 0)); self._send()
    do_GET = _send


def answer(verdict):
    return {"request_id": "fake-0001", "verdict": verdict, "plan": "Builder", "checks": [{"check": "x", "verdict": verdict, "result": "fixture"}],
            "receipt": {"endpoint": "/v1/x", "verdict": verdict, "key_id": "d1f8f0d08e9124a1", "signature": "AAAA", "request_sha256": "0" * 64, "answer_sha256": "0" * 64}}


SCENARIOS = {   # name: (reply, exit codes accepted, text that must appear, session recorded?)
    "PASS (forged receipt)": ((200, answer("PASS"), {}), {1}, "0 of 1 checks passed", True),
    "FAIL": ((200, answer("FAIL"), {}), {1}, "FAIL", True),
    "ABSTAIN": ((200, answer("ABSTAIN"), {}), {1, 2}, "ABSTAIN", True),
    "401 bad key": ((401, {"error": {"code": "bad_key", "message": "Unknown or revoked key"}}, {}), {3}, "iolin login --again", False),
    "403 plan": ((403, {"error": {"code": "plan", "message": "This route needs Scale"}}, {}), {3}, "join.html", False),
    "429 slow down": ((429, {"error": {"code": "slow_down", "message": "Too many calls"}}, {"Retry-After": "30"}), {3}, "30 s", False),
    "500 server": ((500, {"error": {"code": "internal", "message": "retry"}, "request_id": "rq-500"}, {}), {3}, "rq-500", False),
}


def run(args, env):
    p = subprocess.run([sys.executable, str(KIT / "iolin.py")] + args, capture_output=True, text=True, env=env, timeout=60)
    return p.returncode, p.stdout + p.stderr


def main():
    global KIT
    import zipfile
    tmpkit = tempfile.mkdtemp(); zipfile.ZipFile(ROOT / "verify" / "iolin-verify-kit.zip").extractall(tmpkit)
    for f in ("iolin.py", "cli/iot_term.py"): (Path(tmpkit) / "iolin-verify-kit" / f).write_bytes((ROOT / "verify" / "kit" / f).read_bytes())   # this tree's code
    KIT = Path(tmpkit) / "iolin-verify-kit"
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake); threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    ok = bad = 0; fails = []
    def check(cond, name):
        nonlocal ok, bad
        if cond: ok += 1
        else: bad += 1; fails.append(name)
    with tempfile.TemporaryDirectory() as home:
        env = {**os.environ, "HOME": home, "IOLIN_HOME": str(Path(home) / "iolin"), "IOT_BASE": base, "IOT_KEY": "iot_TESTKEY0000000000000000",
               "BROWSER": "true", "IOLIN_NO_KEYCHAIN": "1", "IOLIN_NO_BOARD": "1", "NO_COLOR": "1"}
        hist = Path(home) / "iolin" / "history.jsonl"
        count = lambda: len(hist.read_text().splitlines()) if hist.exists() else 0
        for name, (reply, codes, must, records) in SCENARIOS.items():
            for st in STAGES:
                REPLY["now"] = reply; before = count()
                code, out = run(["call"] + st.split(), env)
                n = f"{name} / call {st}"
                check(code in codes, f"{n}: exit {code}, expected {sorted(codes)}")
                check(must.lower() in out.lower(), f"{n}: says '{must}'")
                check("Traceback" not in out, f"{n}: no traceback")
                check((count() > before) == records, f"{n}: board session {'recorded' if records else 'not recorded'}")
                check("iot_TESTKEY" not in out, f"{n}: key never printed")
        # API unreachable
        code, out = run(["call", "gates", "--example"], {**env, "IOT_BASE": "http://127.0.0.1:9"})
        check(code == 3 and "couldn't reach" in out.lower() and "Traceback" not in out, "offline: plain message, exit 3")
        # input mistakes
        cases = [
            (["call", "gates", "--example"], {"IOT_KEY": ""}, 64, "iolin login"),
            (["call", "gates", "--example"], {"IOT_KEY": "iot_…"}, 64, "iolin login"),
            (["call", "vibes"], {}, 64, "Which check?"),
            (["call", "gates", "@missing.json"], {}, 2, "isn't in"),
            (["call", "gates", "{not json"], {}, 2, "isn't JSON"),
            (["call", "gates", "--example", "nope"], {}, 64, "no example called"),
            (["verify", "nothere.json"], {}, 2, "isn't in"),
        ]
        for args, extra, want, must in cases:
            code, out = run(args, {**env, **extra})
            n = "input: iolin " + " ".join(args) + (" (no key)" if extra.get("IOT_KEY") == "" else " (placeholder key)" if extra.get("IOT_KEY") else "")
            check(code == want, f"{n}: exit {code}, expected {want}")
            check(must.lower() in out.lower(), f"{n}: says '{must}'")
            check("Traceback" not in out, f"{n}: no traceback")
        # offline checks still pass with no network and no key
        code, out = run(["verify"], {**env, "IOT_KEY": "", "IOT_BASE": "http://127.0.0.1:9"})
        check(code == 0 and "checks passed" in out, "offline verify: passes with no key and no network")
        code, out = run(["verify", "--tamper"], {**env, "IOT_KEY": ""})
        check(code == 0 and "not valid" in out, "tamper: the edited receipt is refused")
    srv.shutdown()
    total = ok + bad
    if bad:
        print(f"cli matrix: {bad} of {total} failed"); [print("  x " + f) for f in fails[:25]]; sys.exit(1)
    print(f"cli matrix: {total} of {total} passed ({len(SCENARIOS)} API answers x {len(STAGES)} checks, offline, {len(cases)} input mistakes)")


if __name__ == "__main__": main()
