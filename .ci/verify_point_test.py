#!/usr/bin/env python3
"""The published verifier (verify/verify_receipt.py) flags gates decided on one number (summary evidence "point").
   python3 .ci/verify_point_test.py   (no network; the signature check is stubbed, the rest runs as published)"""
import contextlib, io, json, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "verify"))
import verify_receipt as v

fails = []
def t(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok: fails.append(name)

R = {"schema": v.SCHEMA, "receipt_type": v.RECEIPT_TYPE, "alg": "ed25519", "key_id": "d1f8f0d08e9124a1", "endpoint": "/v1/forwardtrain/gates", "verdict": "PASS",
     "signed_at": "2026-12-06T00:00:00Z", "host_id": "iostem-api:test", "signature": "x",
     "summary": {"gates": {"p95_ms_max": {"verdict": "PASS", "evidence": "point", "kind_used": "quantity"}, "accuracy_min": {"verdict": "PASS", "n": 1000, "k": 940}}}}
t("point_gates names the gate decided on one number, not the one with counts", v.point_gates(R) == ["p95_ms_max"])
t("point_gates reads a traces answer's groups", v.point_gates({"summary": {"groups": {"gpt-4o / chat": {"gates": {"latency_p95_ms_max": {"verdict": "PASS", "evidence": "point"}, "success_min": {"verdict": "PASS", "n": 60}}}}}}) == ["gpt-4o / chat: latency_p95_ms_max"])
t("point_gates: none on a counts-only receipt (the published sample)", v.point_gates(json.load(open(pathlib.Path(v.__file__).parent / "sample-answer.json"))["receipt"]) == [])
t("point_gates tolerates a missing or odd summary", v.point_gates({}) == [] and v.point_gates({"summary": {"gates": {"a": "PASS"}, "groups": []}}) == [])

v.verify_receipt = lambda receipt, pub: (True, ["signature valid for this key (ed25519)"])   # stub: only the output is under test
with tempfile.TemporaryDirectory() as d:
    p = pathlib.Path(d) / "r.json"; p.write_text(json.dumps(R))
    out = io.StringIO()
    with contextlib.redirect_stdout(out): code = v.main([str(p)])
    txt = out.getvalue()
    t("output carries the visible note 'decided on one number, no interval' for that gate only", "NOTE p95_ms_max: decided on one number, no interval" in txt and "NOTE accuracy_min" not in txt)
    t("the note doesn't change the exit code (0, valid)", code == 0 and txt.startswith("VALID"))
if fails: sys.exit(f"{len(fails)} failed")
print("verifier point-value note: all passed")
