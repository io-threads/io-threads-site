#!/usr/bin/env python3
"""The published verifier (verify/verify_receipt.py) flags gates decided on one number (summary evidence "point"),
   prints receipt_digest, chain place and model_chain, verifies the published samples (real signatures, pinned key)
   and a thread use, and reads NOT VALID on one edited byte.
   python3 .ci/verify_point_test.py   (no network; the stubbed part checks output only)"""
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

def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out): code = v.main([str(x) for x in args])
    return code, out.getvalue()

# Real signatures first (before the stub below): every published sample, a thread use, an older receipt, one edited byte.
S = pathlib.Path(v.__file__).parent / "samples" / "2026-12-05"
for n in ("pretrain", "intra", "gate", "pct", "otel"):
    code, txt = run(S / f"{n}.answer.json", "--request", S / f"{n}.request.json")
    t(f"sample {n}: VALID with receipt_digest and chain place", code == 0 and txt.startswith("VALID") and " - receipt_digest sha256:" in txt and " - chain kc_" in txt)
code, txt = run(S / "thread.answer.json", "--request", S / "thread.request.json")
t("thread use: VALID, receipt_hash recomputed, thread place printed", code == 0 and txt.startswith("VALID") and "receipt_hash matches the use record" in txt and " - thread th_" in txt)
code, txt = run(pathlib.Path(v.__file__).parent / "sample-answer.json", "--request", pathlib.Path(v.__file__).parent / "sample-request.json")
t("older receipt (api_version 2026-11-26, no chain) still VALID", code == 0 and txt.startswith("VALID") and " - chain " not in txt)
with tempfile.TemporaryDirectory() as d:
    for n, a, b in (("gate", "0.912", "0.913"), ("thread", '"gpu_ms": 0', '"gpu_ms": 1')):
        e = pathlib.Path(d) / f"{n}.json"; e.write_text((S / f"{n}.answer.json").read_text().replace(a, b, 1))
        code, txt = run(e, "--request", S / f"{n}.request.json")
        t(f"{n}: one edited byte reads NOT VALID", code == 1 and txt.startswith("NOT VALID"))
    th = json.load(open(S / "thread.answer.json")); g = json.load(open(S / "gate.answer.json"))
    e = pathlib.Path(d) / "swap.json"; e.write_text(json.dumps({**{k: x for k, x in th.items() if k != "signed"}, "receipt": th["signed"]}))
    t("a thread-use receipt in the receipt field is NOT VALID", run(e)[0] == 1)
    e.write_text(json.dumps({**{k: x for k, x in g.items() if k != "receipt"}, "signed": g["receipt"]}))
    t("a verdict receipt in the signed field is NOT VALID", run(e)[0] == 1)

v.verify_receipt = lambda receipt, pub, rtype=v.RECEIPT_TYPE: (True, ["signature valid for this key (ed25519)"])   # stub: only the output is under test
with tempfile.TemporaryDirectory() as d:
    p = pathlib.Path(d) / "r.json"; p.write_text(json.dumps(R))
    out = io.StringIO()
    with contextlib.redirect_stdout(out): code = v.main([str(p)])
    txt = out.getvalue()
    t("output carries the visible note 'decided on one number, no interval' for that gate only", "NOTE p95_ms_max: decided on one number, no interval" in txt and "NOTE accuracy_min" not in txt)
    t("the note doesn't change the exit code (0, valid)", code == 0 and txt.startswith("VALID"))
    R2 = {**R, "summary": {**R["summary"], "chain": {"id": "kc_x", "seq": 7, "prev_receipt_digest": "sha256:" + "a" * 64},
          "model_chain": {"model_identity_digest": "sha256:" + "b" * 64, "seq": 3, "prev_receipt_digest": None}}}
    p.write_text(json.dumps(R2)); code, txt = run(p)
    t("chain and model_chain printed when the summary carries them", " - chain kc_x seq 7, previous receipt sha256:" + "a" * 64 in txt
      and " - model_chain sha256:" + "b" * 64 + " seq 3, previous receipt none (first answer for this model)" in txt and " - receipt_digest sha256:" in txt)
if fails: sys.exit(f"{len(fails)} failed")
print("verifier point-value note: all passed")
