"""Fake model providers for tests (no real model, no real key). One server answers like LM Studio (GET /api/v0/models,
POST /v1/chat/completions, OpenAI style) and like Anthropic (POST /v1/messages). The model name picks the behavior:
  *-slow   waits 3 s        *-bad   returns broken JSON      *-err   answers 500      anything else answers normally
Run: python3 tools/fake_providers.py PORT   (prints "ready" when listening)"""
import http.server, json, sys, time


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, raw, ct="application/json"):
        self.send_response(code); self.send_header("Content-Type", ct); self.end_headers(); self.wfile.write(raw)
    def do_GET(self):
        if self.path.startswith("/api/v0/models"):
            self._send(200, json.dumps({"data": [{"id": m, "type": "llm", "state": "loaded"} for m in ("local-7b", "local-slow", "local-bad", "local-err")]
                                        + [{"id": "cold-13b", "type": "llm", "state": "not-loaded"}, {"id": "embed-1", "type": "embeddings", "state": "loaded"}]}).encode())
        else: self._send(404, b"{}")
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        model = req.get("model", "")
        if model.endswith("-slow"): time.sleep(3)
        if model.endswith("-err"): return self._send(500, b'{"error":"boom"}')
        if model.endswith("-bad"): return self._send(200, b"{not json")
        auth = self.headers.get("Authorization") or self.headers.get("x-api-key") or ""
        last = (req.get("messages") or [{}])[-1].get("content", "")
        text = f"fake {model} answer to {last!r} (auth {'yes' if auth else 'no'})"
        if self.path.startswith("/v1/messages"):
            ok = bool(req.get("system")) and self.headers.get("anthropic-version")
            return self._send(200 if ok else 400, json.dumps({"content": [{"type": "text", "text": text}]}).encode())
        self._send(200, json.dumps({"choices": [{"message": {"content": text}}]}).encode())


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H)
    print("ready", flush=True); srv.serve_forever()
