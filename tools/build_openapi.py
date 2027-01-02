#!/usr/bin/env python3
"""openapi.json for the iolin API, generated from api.html (operator 01-02: "write the spec").
Paths, methods, keys and MCP tools come from the Endpoints table; request fields from each endpoint's "field | type |
what it is" table; error codes from the Errors table; verdicts from the Verdicts table; the version is the newest dated
release in Versions and changes. The docs are the source: rerun after editing them.
    python3 tools/build_openapi.py          # writes openapi.json
    python3 tools/build_openapi.py --check  # fails if openapi.json is out of step with api.html
"""
import html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
S = (ROOT / "api.html").read_text()
T = lambda x: html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x))).strip()
rows = lambda t: [[T(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)] for r in re.findall(r"<tr>(.*?)</tr>", t, re.S)]


def section(sid):
    i = S.index(f'id="{sid}"'); n = S.find("<h2", i + 10); return S[i: n if n > 0 else len(S)]


def table_after(sid, head):
    for t in re.findall(r"<table.*?</table>", section(sid), re.S):
        r = rows(t)
        if r and r[0][:len(head)] == head: return r[1:]
    return []


TYPES = {"array": "array", "object": "object", "string": "string", "number": "number", "integer": "integer", "boolean": "boolean", "bool": "boolean", "int": "integer"}


def body_schema(sid):
    props, req = {}, []
    for f, typ, what in [r[:3] for r in table_after(sid, ["field", "type"]) if len(r) >= 3]:
        for name in re.split(r",\s*", f.replace(" (required)", "")):
            name = name.strip()
            if not re.fullmatch(r"[A-Za-z_][\w.]*", name) or "." in name: continue
            kinds = [TYPES[k] for k in re.findall(r"[a-z]+", typ.lower()) if k in TYPES] or ["string"]
            props[name] = {"type": kinds[0], "description": what} if len(set(kinds)) == 1 else {"description": what + f" ({typ})"}
            if "(required)" in f: req.append(name)
    if not props: return None
    s = {"type": "object", "properties": props}
    if req: s["required"] = req
    return s


def find_sid(path):
    for m in re.finditer(r'<h2[^>]*id="([^"]+)"[^>]*>(.*?)</h2>', S, re.S):
        if re.search(re.escape(path) + r"(?![\w/{}])", T(m.group(2))): return m.group(1), T(m.group(2))
    return None, None


def build():
    ep = rows(S[S.index('id="endpoints"'): S.index("</table>", S.index('id="endpoints"'))])[1:]
    vers = [r[0] for r in table_after("h-versions", ["Release"]) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", r[0])]
    verdicts = [r[0] for r in table_after("verdicts", ["verdict"])]
    errors = table_after("errors", ["code", "status"])
    paths = {}
    for method, path, key, tool, cmd in [(r + [""] * 5)[:5] for r in ep]:
        sid, title = find_sid(path); op = {"summary": title or path,
                                    "operationId": (method.lower() + "_" + re.sub(r"[^a-z0-9]+", "_", path.lower())).strip("_")}
        if sid: op["externalDocs"] = {"url": f"https://io-threads.com/api.html#{sid}"}
        params = [{"name": p, "in": "path", "required": True, "schema": {"type": "string"}} for p in re.findall(r"\{(\w+)\}", path)]
        if params: op["parameters"] = params
        if key == "no": op["security"] = []
        elif key in ("optional", "per tool"): op["security"] = [{}, {"bearer": []}]
        if tool and tool != "all of them": op["x-mcp-tool"] = tool
        if cmd: op["x-iolin-command"] = "iolin " + cmd
        if method == "POST":
            sch = body_schema(sid) if sid else None
            op["requestBody"] = {"required": True, "content": {"application/json": {"schema": sch or {"type": "object", "description": "See the linked docs section."}}}}
        resp = {"200": {"description": "The answer. Check calls carry a verdict and a signed receipt.", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Answer"}}}}}
        for code, status, what in [(r + ["", "", ""])[:3] for r in errors]:
            if key == "no" and code in ("no_key", "bad_key", "no_plan"): continue
            resp[status] = {"$ref": f"#/components/responses/E{status}"}
        op["responses"] = resp
        paths.setdefault(path, {})[method.lower()] = op
    er = {}
    for code, status, what in [(r + ["", "", ""])[:3] for r in errors]:
        er.setdefault(status, {"description": "", "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}}})
        er[status]["description"] = (er[status]["description"] + f" {code}: {what}.").strip()
    spec = {"openapi": "3.1.0",
            "info": {"title": "iolin API", "version": vers[0] if vers else "v1",
                     "description": "Checks that return PASS, FAIL or ABSTAIN, each with its evidence and a signed receipt. Generated from https://io-threads.com/api.html; where they differ, the docs are right.",
                     "contact": {"email": "team@io-threads.com", "url": "https://io-threads.com/contact.html"}},
            "servers": [{"url": "https://api.io-threads.com/functions/v1/iot"}],
            "security": [{"bearer": []}],
            "paths": paths,
            "components": {"responses": {f"E{k}": v for k, v in sorted(er.items())}, "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "description": "Your iot_ key from Account."}},
                           "schemas": {"Verdict": {"type": "string", "enum": verdicts or ["PASS", "FAIL", "ABSTAIN"], "description": "ABSTAIN means the evidence can't decide. Never read it as a PASS."},
                                       "Answer": {"type": "object", "description": "Check calls return a verdict with the reason for each check, the release that judged it and a signed receipt; other calls return their data. See the docs section for each path.",
                                                  "properties": {"verdict": {"$ref": "#/components/schemas/Verdict"}, "api_version": {"type": "string"}, "receipt": {"type": "object", "description": "Ed25519-signed receipt: hashes of the request and answer, the verdict, the time and its place in the chain."}, "chain": {"type": "object", "properties": {"id": {"type": "string"}, "seq": {"type": "integer"}, "prev_receipt_digest": {"type": "string"}}}},
                                                  "additionalProperties": True},
                                       "Error": {"type": "object", "properties": {"error": {"type": "object", "properties": {"code": {"type": "string", "enum": [r[0] for r in errors]}, "message": {"type": "string"}, "reason_code": {"type": "string"}}}}}}}}
    return json.dumps(spec, indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    out = build(); f = ROOT / "openapi.json"
    if "--check" in sys.argv:
        ok = f.exists() and f.read_text() == out; print("openapi.json " + ("in step with api.html" if ok else "is OUT OF STEP: run python3 tools/build_openapi.py")); sys.exit(0 if ok else 1)
    f.write_text(out); d = json.loads(out); print(f"openapi.json: {sum(len(v) for v in d['paths'].values())} operations, version {d['info']['version']}")
