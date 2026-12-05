#!/usr/bin/env python3
"""Check an io threads (iostem API) receipt on your own machine: python3 verify_receipt.py answer.json --request body.json

Published at https://io-threads.com/verify/verify_receipt.py. Standard library only, no account, no network: it never
calls io threads, so it keeps working if we're gone. The production public key is pinned below (KNOWN_PUBS,
key_id d1f8f0d08e9124a1). The same key is served at
https://tckvatqkjfrvavleunzk.supabase.co/functions/v1/iot/v1/keys ; to check they match, compare that answer's
public_key for key_id d1f8f0d08e9124a1 with KNOWN_PUBS below (or pass --keys with the saved answer).
Without --key/--keys, the pinned key for the receipt's key_id is used.

Same checks as io threads' own copy (engine/verify_receipt.py in our server repo):

answer.json is a whole API answer (its "receipt" field is read) or the receipt by itself. The public key is the base64
public_key from GET /v1/keys (--key), or that answer saved to a file (--keys keys.json); pin the production key_id
(GET /v1/keys on the production API), since a receipt only shows which key signed it. With a whole answer,
answer_sha256 is recomputed from it (the answer without its receipt field), so an edited k, n, interval or margin
fails. --request recomputes request_sha256 from the body you sent; without it the output says "request not checked".
Exit 0 valid, 1 not valid, 2 bad input, 3 signature fine but key not recognised.

For a valid record it also prints receipt_digest (sha256 of the whole receipt, signature included), and when the record
carries them its place in the key's verdict chain (chain id, seq, prev_receipt_digest), the nonce, the fields the caller
declared and model_chain (the model's own chain on the account). Older receipts without these still verify.

A metered thread use (POST /v1/threads/use) or a model history carries its receipt in the answer's "signed" field
(receipt_type iostem-thread-use or iostem-model-history); the same checks apply, answer_sha256 covers the answer without
signed (and without replayed), and for a thread use the record's receipt_hash is recomputed and its place in the thread
(thread, seq, prev_receipt) printed.

Buyer gate files (iothreads.gatefile/0.1): --gatefile buyer.json [--gatefile-id <sha256>] also checks that the receipt
is for exactly the buyer's bar: same endpoint, signed before the file's expiry, and the gates (and baseline margins)
sent equal the file's: exactly with --request or the whole answer; the receipt alone binds bars only to half a basis
point. In this mode exit 0 means valid, bound exactly, PASS, every planted trap caught and signed by the production
key (or a key you name); 4 bound but FAIL/ABSTAIN or a trap missed; 5 PASS but receipt alone (approximate);
3 a key that can't meet a gate file (the staging key, or one you haven't named); 1 not this bar.
A gate decided on a single number (summary evidence "point": a latency, a score) is printed with
"NOTE <gate>: decided on one number, no interval"; it doesn't change the exit code.

Signature rules are iolin's (iolin host/host/receipts.py verify_receipt verifies these records' signatures too):
canonical JSON (keys sorted, no spaces, UTF-8), Ed25519 over the receipt without "signature", key_id = first 16 hex
of sha256(raw public key). This script also requires receipt_type iostem-api-verdict, so an iolin host receipt
(receipt_type host-signed) isn't taken for an API verdict. Uses the cryptography package when it is installed, else a small pure-Python Ed25519
check (RFC 8032), so nothing needs installing. Standard library only otherwise; no network."""
import argparse, base64, hashlib, json, math, os, sys
from decimal import Decimal

SCHEMA = "iothreads.receipt/0.1"
RECEIPT_TYPE = "iostem-api-verdict"
# api_version values this verifier knows (the signed field). All verify the same way; an unknown one is noted, not refused.
# 2026-12-05 changed behaviour (bare proportions ABSTAIN, metric kind, 400s for wrong requests); 2026-12-06 added declared
# model/dataset, nonce, the verdict chain and seen to the signed summary (and model_chain when a model is declared).
API_VERSIONS = ("2026-11-26", "2026-12-05", "2026-12-06")
THREAD_RECEIPT_TYPE = "iostem-thread-use"       # a metered thread use (POST /v1/threads/use), in the answer's "signed" field
HISTORY_RECEIPT_TYPE = "iostem-model-history"   # a model's history (GET /v1/models/{digest}/history), in "signed"
THREAD_RECORD_FIELDS = ("record", "thread", "seq", "agent", "caller", "usage", "prices", "cost_micros", "budget_micros",
                        "gates", "task_hash", "prev_receipt", "at", "host_id")


def canonical(obj) -> bytes:   # byte for byte iolin's receipts.canonical
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


# ---- the request hash: canonical JSON with numbers written as JavaScript writes them (as the API hashed it) ----
def _js_number(x) -> str:
    if isinstance(x, bool): return "true" if x else "false"
    if isinstance(x, int) and abs(x) < 2 ** 53: return str(x)
    x = float(x)
    if not math.isfinite(x): raise ValueError("number not finite")
    if x == 0: return "0"
    sign = "-" if x < 0 else ""
    t = Decimal(repr(abs(x))).as_tuple()   # shortest round-trip digits, as ECMAScript Number::toString uses
    ds = "".join(map(str, t.digits))
    n = len(ds) + t.exponent                # where the decimal point sits after the digits' first digit run
    digits = ds.rstrip("0")
    k = len(digits)
    if k <= n <= 21: s = digits + "0" * (n - k)
    elif 0 < n <= 21: s = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0: s = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        s = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + s


def _js_string(s: str) -> str:
    out = json.dumps(s, ensure_ascii=False)
    # JSON.stringify writes a lone surrogate as \\udxxx; Python leaves it raw.
    return "".join(f"\\u{ord(c):04x}" if 0xD800 <= ord(c) <= 0xDFFF else c for c in out)


def canonical_request(v) -> str:
    if v is None: return "null"
    if isinstance(v, bool): return "true" if v else "false"
    if isinstance(v, (int, float)): return _js_number(v)
    if isinstance(v, str): return _js_string(v)
    if isinstance(v, list): return "[" + ",".join(canonical_request(x) for x in v) + "]"
    if isinstance(v, dict): return "{" + ",".join(_js_string(k) + ":" + canonical_request(v[k]) for k in sorted(v)) + "}"
    raise ValueError("unsupported value")


def receipt_digest(receipt: dict) -> str:
    """"sha256:" + sha256 hex of the whole receipt (signature included) as canonical JSON: the value the key's next signed
    answer names as chain.prev_receipt_digest (2026-12-06)."""
    return "sha256:" + hashlib.sha256(canonical(receipt)).hexdigest()


def thread_record_hash(answer: dict) -> str:
    """A thread use's receipt_hash, recomputed: sha256 of its record fields as canonical JSON (missing fields as null)."""
    return "sha256:" + hashlib.sha256(canonical({k: answer.get(k) for k in THREAD_RECORD_FIELDS})).hexdigest()


def request_sha256(body) -> str:
    return hashlib.sha256(canonical_request(body).encode("utf-8", "surrogatepass")).hexdigest()


# ---- Ed25519 verify (RFC 8032), used only when the cryptography package isn't installed ----
_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _add(a, b):
    x1, y1, z1, t1 = a; x2, y2, z2, t2 = b
    A, B = (y1 - x1) * (y2 - x2) % _P, (y1 + x1) * (y2 + x2) % _P
    C, Dd = t1 * 2 * _D * t2 % _P, z1 * 2 * z2 % _P
    E, F, G, H = B - A, Dd - C, Dd + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _mul(s, pt):
    q = (0, 1, 1, 0)
    while s:
        if s & 1: q = _add(q, pt)
        pt, s = _add(pt, pt), s >> 1
    return q


def _eq(a, b):
    return (a[0] * b[2] - b[0] * a[2]) % _P == 0 and (a[1] * b[2] - b[1] * a[2]) % _P == 0


def _decompress(b):
    if len(b) != 32: return None
    y = int.from_bytes(b, "little"); sign = y >> 255; y &= (1 << 255) - 1
    if y >= _P: return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    if x2 == 0:
        if sign: return None
        x = 0
    else:
        x = pow(x2, (_P + 3) // 8, _P)
        if (x * x - x2) % _P: x = x * _I % _P
        if (x * x - x2) % _P: return None
        if (x & 1) != sign: x = _P - x
    return (x, y, 1, x * y % _P)


_GY = 4 * pow(5, _P - 2, _P) % _P
_G = _decompress(_GY.to_bytes(32, "little"))


def _ed25519_verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    if len(sig) != 64: return False
    A, R = _decompress(pub), _decompress(sig[:32])
    if A is None or R is None: return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _L: return False
    h = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % _L
    return _eq(_mul(s, _G), _add(R, _mul(h, A)))


def ed25519_verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
    except ImportError:
        return _ed25519_verify(pub, msg, sig)
    try:
        Ed25519PublicKey.from_public_bytes(pub).verify(sig, msg); return True
    except (InvalidSignature, ValueError):
        return False


def verify_receipt(receipt: dict, pub_b64: str, receipt_type: str = RECEIPT_TYPE):
    """(ok, notes): the same checks, in the same order, as iolin's verify_receipt for alg ed25519.
    receipt_type: RECEIPT_TYPE (a verdict) unless the caller checks a thread use or a model history."""
    notes = []
    body = {k: v for k, v in receipt.items() if k != "signature"}
    try: raw = base64.b64decode(pub_b64, validate=True)
    except Exception: return False, ["bad public key"]
    if body.get("schema") != SCHEMA: return False, [f"not an {SCHEMA} record (schema {body.get('schema')!r})"]
    if body.get("alg") != "ed25519": return False, [f"unsupported or missing alg {body.get('alg')!r}"]
    if body.get("receipt_type") != receipt_type:
        return False, [f"receipt_type {body.get('receipt_type')!r} is not {receipt_type}: not an iostem API {'verdict' if receipt_type == RECEIPT_TYPE else 'model-history' if receipt_type == HISTORY_RECEIPT_TYPE else 'thread-use'} receipt"]
    if body.get("key_id") != hashlib.sha256(raw).hexdigest()[:16]: return False, notes + ["key_id does not match the supplied public key"]
    try: sig = base64.b64decode(receipt.get("signature", ""), validate=True)
    except Exception: return False, notes + ["signature is not base64"]
    try: msg = canonical(body)
    except (UnicodeError, ValueError, TypeError, OverflowError):
        return False, notes + ["the record can't be written as UTF-8 canonical JSON (a lone surrogate?): not a record this API signs"]
    if not ed25519_verify(raw, msg, sig):
        return False, notes + ["signature invalid: record changed after signing, or wrong key"]
    return True, notes + ["signature valid for this key (ed25519)", body.get("limits") or ""]



# ---- buyer gate files: the buyer writes the bar, the vendor runs it, the buyer checks the receipt is for that bar ----
# Three ways to check, strongest first: with the request body (its hash is signed: the gates sent are compared exactly),
# with the whole answer (answer_sha256 is signed: each gate's threshold, max_rate, min_n and margin_used are compared
# exactly), or with the receipt alone (its summary holds bars in whole basis points, so a bar is bound only to half a
# basis point: never exit 0, and a bar that isn't a whole basis point can't be bound at all).
GATEFILE_SCHEMA = "iothreads.gatefile/0.1"
GATEFILE_ENDPOINTS = ("/v1/forwardtrain/gates",)
GATEFILE_KEYS = {"schema", "issuer", "title", "endpoint", "gates", "margins", "expires", "issued", "nonce"}
GATEFILE_MAX_GATES = 50            # the server's CAPS.gates
GATEFILE_MAX_MIN_N = 10 ** 9
MARGIN_MAX = 0.2                   # the server's MARGIN_MAX (iot_checks.ts)
MARGIN_DEFAULT = 0.01              # the server's margin when a baseline compare sends none
PROD_KEY_ID, PROD_HOST = "d1f8f0d08e9124a1", "iostem-api:tckvatqkjfrvavleunzk"
_MODS = ("_min_n", "_max_rate")            # modifiers of an _all/_none gate, not gates themselves
_RULES = ("_min", "_max", "_all", "_none")


def gate_rule(name):
    """(metric, suffix) for a gate name, (metric, modifier) for a modifier, or (None, None)."""
    for suf in _MODS + _RULES:   # modifiers first: accuracy_min_n is a modifier, not an _min gate on "accuracy_min"
        if name.endswith(suf) and len(name) > len(suf): return name[: -len(suf)], suf
    return None, None


def _when(v):
    """A date (the end of that day, UTC) or a time with Z or an explicit offset: never the machine's time zone."""
    from datetime import datetime, timezone
    s = str(v)
    if len(s) == 10: s += "T23:59:59Z"
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if t.tzinfo is None: raise ValueError("no time zone")
    return t.astimezone(timezone.utc)


def _start(v):
    """issued: a date means the start of that day, UTC."""
    return _when(str(v) + "T00:00:00Z" if len(str(v)) == 10 else v)


def _num(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _surrogate(v):
    if isinstance(v, str): return any(0xD800 <= ord(c) <= 0xDFFF for c in v)
    if isinstance(v, dict): return any(_surrogate(k) or _surrogate(x) for k, x in v.items())
    if isinstance(v, list): return any(_surrogate(x) for x in v)
    return False


def _finite(v):
    if isinstance(v, float): return math.isfinite(v)
    if isinstance(v, dict): return all(_finite(x) for x in v.values())
    if isinstance(v, list): return all(_finite(x) for x in v)
    return True


def gatefile_problems(gf):
    """What makes this not a usable gate file (empty list = fine)."""
    if not isinstance(gf, dict): return ["a gate file is a JSON object"]
    p = []
    if not _finite(gf): return ["every number must be finite (no NaN or Infinity)"]
    if _surrogate(gf): return ["text holds a lone surrogate (not valid Unicode)"]
    if gf.get("schema") != GATEFILE_SCHEMA: p.append(f"schema must be {GATEFILE_SCHEMA!r}")
    if not isinstance(gf.get("issuer"), str) or not gf["issuer"].strip(): p.append("issuer: say who wrote the bar (a label, e.g. a team name)")
    if gf.get("endpoint") not in GATEFILE_ENDPOINTS: p.append(f"endpoint must be one of {', '.join(GATEFILE_ENDPOINTS)}")
    g = gf.get("gates")
    gated = set()
    if not isinstance(g, dict) or not g: p.append("gates: at least one gate, e.g. {\"accuracy_min\": 0.85}")
    else:
        real = [k for k in g if gate_rule(k)[1] in _RULES]
        gated = {gate_rule(k)[0] for k in real}
        if not real and any(gate_rule(k)[1] in _MODS for k in g): p.append("gates: only modifiers (_min_n/_max_rate) and no gate")
        if len(real) > GATEFILE_MAX_GATES: p.append(f"gates: at most {GATEFILE_MAX_GATES} gates (the API's limit)")
        for k, v in g.items():
            m, suf = gate_rule(k)
            if suf is None: p.append(f"gates.{k}: a gate name ends in _min, _max, _all or _none (or a modifier _min_n/_max_rate)")
            elif suf in ("_min", "_max") and not _num(v): p.append(f"gates.{k}: a number")
            elif suf == "_max_rate" and not (_num(v) and 1e-9 <= v < 1): p.append(f"gates.{k}: a rate from 1e-9 up to (not including) 1")
            elif suf == "_min_n" and (isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= GATEFILE_MAX_MIN_N): p.append(f"gates.{k}: a whole number of items, 1 to {GATEFILE_MAX_MIN_N}")
            elif suf in ("_all", "_none") and v is not True: p.append(f"gates.{k}: true")
            if suf in _MODS and not any(gate_rule(x) == (m, r) for x in g for r in ("_all", "_none")): p.append(f"gates.{k}: a modifier needs {m}_all or {m}_none in the same file")
    mg = gf.get("margins", {})
    if not isinstance(mg, dict) or any(not _num(v) or not 0 <= v <= MARGIN_MAX for v in mg.values()):
        p.append(f"margins: {{metric: absolute margin 0..{MARGIN_MAX}}} for baseline compares (the API's limit)")
    elif isinstance(g, dict):
        p += [f"margins.{m}: no gate in this file names {m}" for m in mg if m not in gated]
    for f in ("expires", "issued"):
        if f in gf:
            try: _when(gf[f]) if f == "expires" else _start(gf[f])
            except (TypeError, ValueError): p.append(f"{f}: a date (YYYY-MM-DD) or a time with Z or an offset (YYYY-MM-DDTHH:MM:SSZ)")
    if "nonce" in gf and (not isinstance(gf["nonce"], str) or not 8 <= len(gf["nonce"]) <= 128): p.append("nonce: text, 8 to 128 characters")
    for f in ("issuer", "title"):
        if f in gf and isinstance(gf[f], str) and len(gf[f]) > 200: p.append(f"{f}: at most 200 characters")
    extra = sorted(set(gf) - GATEFILE_KEYS)
    if extra: p.append(f"unknown fields {extra}: a gate file holds only {sorted(GATEFILE_KEYS)}")
    return p


def gatefile_id(gf) -> str:
    """sha256 of the gate file's canonical JSON (the same rules as request_sha256): the id the buyer hands out."""
    return request_sha256(gf)


def gatefile_request(gf, vendor) -> dict:
    """The request body a vendor sends: the buyer's gates (and margins, nonce) exactly, the vendor's metrics and candidate."""
    if not isinstance(vendor, dict): raise ValueError("the vendor file is a JSON object: {\"metrics\": {...}, \"candidate\": \"...\"}")
    if "gates" in vendor: raise ValueError("the vendor file must not carry gates: the gate file sets them")
    metrics = vendor.get("metrics", {k: v for k, v in vendor.items() if k != "candidate"})
    metrics = json.loads(json.dumps(metrics))
    for m, margin in (gf.get("margins") or {}).items():
        if not (isinstance(metrics.get(m), dict) and "baseline" in metrics[m]):
            raise ValueError(f"the gate file sets a margin for {m}: send a baseline {{k, n}} for {m} beside its own {{k, n}}")
        if metrics[m].get("margin") is not None and metrics[m]["margin"] != margin:
            raise ValueError(f"metrics.{m}.margin {metrics[m]['margin']} differs from the gate file's {margin}: leave it out")
        metrics[m]["margin"] = margin
    body = {"gates": gf["gates"], "metrics": metrics}
    if "candidate" in vendor: body["candidate"] = vendor["candidate"]
    if "nonce" in gf: body["nonce"] = gf["nonce"]
    return body


def _bp(x): return math.floor(x * 10000 + 0.5)          # as the server's Math.round(x * 10000) (halves round up)
def _whole_bp(x): return _bp(x) / 10000 == x            # a bar the summary can carry exactly


def _min_n_of(gates, metric):
    """The min_n the server derives for <metric>_all/_none from the gate file's modifiers (iot_checks.ts)."""
    given, rate = gates.get(metric + "_min_n"), gates.get(metric + "_max_rate")
    from_rate = math.ceil(math.log(0.05) / math.log1p(-rate)) if rate else None
    return max(given, from_rate or 0) if given is not None else max(30, from_rate or 30)


def gatefile_key_ok(receipt, named):
    """(ok, why): a gate file is met only by the production key on the production host, or a key the buyer names."""
    kid, host = str(receipt.get("key_id", "")).lower(), receipt.get("host_id")
    if kid in named: return True, f"key {kid} named by you (--trust-key-id / IOT_TRUSTED_KEY_IDS)"
    if kid == PROD_KEY_ID and host == PROD_HOST: return True, "the io threads production key on the production API"
    if kid in KNOWN_KEYS: return False, f"key {kid} is the {KNOWN_KEYS[kid].split(':')[0].replace('io threads ', '')}: test results only, so it can't meet a gate file (name it with --trust-key-id to accept it anyway)"
    return False, f"key {kid} on {host} is not the production key on the production API"


def _skip(name):   # summary entries that aren't gates the caller set
    return name.endswith("_vs_baseline") or name == "redteam"


def point_gates(receipt):
    """Gates in the signed summary that were decided on a single number (evidence "point": no n, no interval), as
    "gate" or "group: gate" for a traces answer's groups. A PASS on one of these rests on one figure the caller sent."""
    summ = receipt.get("summary") if isinstance(receipt.get("summary"), dict) else {}
    out = [k for k, g in (summ.get("gates") or {}).items() if isinstance(g, dict) and g.get("evidence") == "point"]
    for grp, x in (summ.get("groups") or {}).items() if isinstance(summ.get("groups"), dict) else []:
        if isinstance(x, dict) and isinstance(x.get("gates"), dict):
            out += [f"{grp}: {k}" for k, g in x["gates"].items() if isinstance(g, dict) and g.get("evidence") == "point"]
    return out


def check_gatefile(gf, receipt, request=None, answer=None, expect_id=None, candidate=None):
    """(state, notes). state: "exact" (bound exactly), "approx" (receipt alone: bars to half a basis point),
    or "no" (not this bar). request: the body whose hash matched request_sha256; answer: the whole answer whose hash
    matched answer_sha256. Both are optional; the strongest given is used."""
    notes = []
    probs = gatefile_problems(gf)
    if probs: return "no", ["not a usable gate file: " + "; ".join(probs)]
    gid = gatefile_id(gf)
    if expect_id and expect_id.lower() != gid: return "no", [f"gate file changed: its id is {gid}, not the id issued ({expect_id})"]
    notes.append(f"gate file {gid[:16]}… issuer label {gf['issuer']!r} (not authenticated)")
    if receipt.get("endpoint") != gf["endpoint"]:
        return "no", notes + [f"wrong endpoint: the receipt is for {receipt.get('endpoint')}, the gate file for {gf['endpoint']}"]
    try: signed = _when(receipt.get("signed_at"))
    except (TypeError, ValueError): return "no", notes + ["the receipt's signed_at isn't a time, so the dates can't be checked"]
    if "expires" in gf and signed > _when(gf["expires"]): return "no", notes + [f"expired: signed {receipt.get('signed_at')}, after the gate file's expiry {gf['expires']}"]
    if "issued" in gf and signed < _start(gf["issued"]): return "no", notes + [f"signed {receipt.get('signed_at')}, before the gate file was issued ({gf['issued']}): an older run"]
    summ = receipt.get("summary") or {}
    cand = summ.get("candidate")
    notes.append(f"candidate {cand!r} (as the vendor named it)" if cand is not None else "candidate not named in the run")
    if candidate is not None and cand != candidate: return "no", notes + [f"candidate {cand!r} signed, {candidate!r} expected"]
    gates, margins, bad = gf["gates"], gf.get("margins") or {}, []
    if "nonce" in gf:
        if request is None: return "no", notes + [f"nonce {gf['nonce']!r} in the gate file needs --request (the nonce travels in the request body)"]
        if request.get("nonce") != gf["nonce"]: return "no", notes + [f"nonce: {request.get('nonce')!r} sent, {gf['nonce']!r} in the gate file (an older or other run)"]
    if request is not None:
        sent = request.get("gates") if isinstance(request, dict) else None
        if not isinstance(sent, dict): return "no", notes + ["the request body has no gates"]
        for k, v in gates.items():
            if k not in sent: bad.append(f"{k}: in the gate file, not sent")
            elif canonical_request(sent[k]) != canonical_request(v):
                m, suf = gate_rule(k)
                looser = _num(sent[k]) and _num(v) and ((suf == "_min" and sent[k] < v) or (suf in ("_max", "_max_rate") and sent[k] > v) or (suf == "_min_n" and sent[k] < v))
                bad.append(f"{k}: {sent[k]} sent, {v} in the gate file" + (" (a looser bar)" if looser else ""))
        bad += [f"{k}: sent, not in the gate file" for k in sent if k not in gates]
        mets = request.get("metrics") if isinstance(request.get("metrics"), dict) else {}
        for m, v in margins.items():
            r = mets.get(m)
            if not (isinstance(r, dict) and r.get("baseline") is not None): bad.append(f"the margin on {m} was not applied: no baseline was sent for {m}"); continue
            got = r.get("margin")
            got = MARGIN_DEFAULT if got is None else got
            if not _num(got): bad.append(f"metrics.{m}.margin: {got!r} sent, not a number"); continue
            if got != v: bad.append(f"metrics.{m}.margin: {got} sent, {v} in the gate file" + (" (a looser bar)" if got > v else ""))
        how, state = "the request sent exactly the gate file's gates" + (" and margins" if margins else ""), "exact"
    else:
        exact = answer is not None
        src = (answer.get("gates") if exact else summ.get("gates")) or {}
        if not isinstance(src, dict): src = {}
        for k, v in gates.items():
            m, suf = gate_rule(k)
            if suf in _MODS: continue                       # checked through the gate's min_n / max_rate below
            e = src.get(k)
            if not isinstance(e, dict): bad.append(f"{k}: in the gate file, not in the signed {'answer' if exact else 'summary'}"); continue
            ran = any(x in e for x in (("threshold", "min_n", "max_rate") if exact else ("threshold_bp", "min_n", "max_rate_bp")))
            if not ran:
                if e.get("verdict") == "PASS": bad.append(f"{k}: PASS with no bar on record")
                continue                                       # not run (e.g. no metric sent): ABSTAIN, never a pass
            if suf in ("_min", "_max"):
                if exact and e.get("threshold") != v:
                    looser = _num(e.get("threshold")) and ((suf == "_min" and e["threshold"] < v) or (suf == "_max" and e["threshold"] > v))
                    bad.append(f"{k}: bar {e.get('threshold')} signed, {v} in the gate file" + (" (a looser bar)" if looser else ""))
                if not exact:
                    if not _whole_bp(v): bad.append(f"{k}: a bar of {v} isn't a whole basis point, so the receipt alone can't bind it: needs --request or the whole answer")
                    elif e.get("threshold_bp") != _bp(v):
                        looser = isinstance(e.get("threshold_bp"), int) and ((suf == "_min" and e["threshold_bp"] < _bp(v)) or (suf == "_max" and e["threshold_bp"] > _bp(v)))
                        bad.append(f"{k}: bar {e.get('threshold_bp')} bp signed, {_bp(v)} bp in the gate file" + (" (a looser bar)" if looser else ""))
            if suf in ("_all", "_none"):
                want = _min_n_of(gates, m)
                if e.get("min_n") != want: bad.append(f"{k}: min_n {e.get('min_n')} signed, {want} from the gate file")
                rate = gates.get(m + "_max_rate")
                if exact and e.get("max_rate") != rate: bad.append(f"{k}: max_rate {e.get('max_rate')} signed, {rate} in the gate file")
                if not exact and rate is not None:
                    if not _whole_bp(rate): bad.append(f"{m}_max_rate: a rate of {rate} isn't a whole basis point, so the receipt alone can't bind it: needs --request or the whole answer")
                    elif e.get("max_rate_bp") != _bp(rate): bad.append(f"{k}: max_rate {e.get('max_rate_bp')} bp signed, {_bp(rate)} bp in the gate file")
                if not exact and rate is None and e.get("max_rate_bp") is not None: bad.append(f"{k}: a max_rate was sent that the gate file doesn't set")
        bad += [f"{k}: signed, not in the gate file" for k in src if k not in gates and not _skip(k)]
        for m, v in margins.items():
            used = [src[k] for k in src if gate_rule(k)[0] == m or k == m + "_vs_baseline"]
            bl = [(x.get("vs_baseline") if exact else x.get("baseline")) for x in used if isinstance(x, dict)]
            bl = [x for x in bl if isinstance(x, dict)]
            if not bl: bad.append(f"the margin on {m} was not applied: no baseline was sent for {m}"); continue
            for x in bl:
                got = x.get("margin_used") if exact else x.get("margin_bp")
                if exact and got != v: bad.append(f"{m}: margin {got} signed, {v} in the gate file" + (" (a looser bar)" if _num(got) and got > v else ""))
                if not exact:
                    if not _whole_bp(v): bad.append(f"margins.{m}: {v} isn't a whole basis point, so the receipt alone can't bind it: needs --request or the whole answer")
                    elif got != _bp(v): bad.append(f"{m}: baseline margin {got} bp signed, {_bp(v)} bp in the gate file" + (" (a looser bar)" if isinstance(got, int) and got > _bp(v) else ""))
        if exact: how, state = "the answer's figures (bound by answer_sha256) carry exactly the gate file's bars", "exact"
        else: how, state = "the receipt alone binds bars only to half a basis point: pass the whole answer or --request for an exact check", "approx"
    if bad: return "no", notes + ["the receipt is not for this bar: " + "; ".join(bad)]
    return state, notes + [how]


# Public key_ids of io threads signing keys (ids only; no secrets). Add production when its key exists.
KNOWN_KEYS = {"d1f8f0d08e9124a1": "io threads PRODUCTION key (iostem-api:tckvatqkjfrvavleunzk, on since 2026-11-28)",
              "9569679d9dcfdb07": "io threads STAGING key: test results only"}
# The full public key for each built-in key_id: a key_id is only 64 bits, so a built-in id is trusted only when the
# public key used matches this exact key (third red team, M2, 2026-11-29). Rotation: docs/iot-signing-key.md.
KNOWN_PUBS = {"d1f8f0d08e9124a1": "WtDlrRqTDgiWoOSwq/l/tRo1L4tik7aa8hnU8lxsn2k=",
              "9569679d9dcfdb07": "lWOfEFoUu3/11E/p6PF0XuXKpHfQhZfknIlIYKOF/bU="}


def named_keys(extra):
    """key_ids the person checking named themselves (--trust-key-id / IOT_TRUSTED_KEY_IDS), not the built-in ones."""
    return {x.strip().partition("=")[0].lower() for x in (os.environ.get("IOT_TRUSTED_KEY_IDS", "") + "," + (extra or "")).split(",") if x.strip()}


def trusted_keys(extra):
    out = dict(KNOWN_KEYS)
    for item in [x.strip() for x in (os.environ.get("IOT_TRUSTED_KEY_IDS", "") + "," + (extra or "")).split(",") if x.strip()]:
        kid, _, label = item.partition("=")
        out[kid.lower()] = label or "trusted by you (--trust-key-id / IOT_TRUSTED_KEY_IDS)"
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check an iot API receipt offline.")
    ap.add_argument("answer", help="the API answer (or the receipt alone) as a JSON file; - for stdin")
    g = ap.add_mutually_exclusive_group(required=False)   # neither: the pinned key for the receipt's key_id
    g.add_argument("--key", help="base64 public key from GET /v1/keys")
    g.add_argument("--keys", help="GET /v1/keys saved to a file")
    ap.add_argument("--request", help="the request body you sent, to check request_sha256")
    ap.add_argument("--gatefile", help="the buyer's gate file: also check that the receipt is for exactly that bar")
    ap.add_argument("--gatefile-id", help="with --gatefile: the gate file id the buyer issued (sha256); it helps only if the id reached you separately from the file")
    ap.add_argument("--candidate", help="with --gatefile: the candidate name the run must carry (as the vendor named it)")
    ap.add_argument("--trust-key-id", help="also trust these key_ids (comma list, id or id=label); io threads keys are built in")
    a = ap.parse_args(argv)
    try: return _main(a)
    except (OverflowError, UnicodeError, RecursionError, ValueError, TypeError) as e:
        print(f"NOT VALID\n - couldn't check that input: {type(e).__name__}"); return 2


def _main(a):
    try:
        doc = json.load(sys.stdin if a.answer == "-" else open(a.answer, encoding="utf-8"))
        # A verdict carries its receipt as "receipt"; a thread use or a model history as "signed" (never both).
        field = "receipt" if isinstance(doc, dict) and isinstance(doc.get("receipt"), dict) else \
            "signed" if isinstance(doc, dict) and isinstance(doc.get("signed"), dict) else None
        receipt = doc.get(field) if field else doc if isinstance(doc, dict) else None
        whole = field is not None
        if not isinstance(receipt, dict) or "signature" not in receipt:
            print("no receipt in that answer (signing may be off on that deployment: see GET /v1/keys)"); return 2
        if a.key: pubs = [a.key]
        elif not a.keys:
            kid = str(receipt.get("key_id", "")).lower()
            if kid not in KNOWN_PUBS:
                print(f"key_id {receipt.get('key_id')} isn't a built-in io threads key: pass --key or --keys"); return 3
            pubs = [KNOWN_PUBS[kid]]
        else:
            ks = json.load(open(a.keys, encoding="utf-8")).get("keys") or []
            pubs = [k["public_key"] for k in ks if k.get("key_id") == receipt.get("key_id")] or [k["public_key"] for k in ks]
            if not pubs: print("no keys in that file (signing off?)"); return 2
    except (OSError, ValueError, KeyError, AttributeError) as e:
        print(f"couldn't read the input: {type(e).__name__}"); return 2
    used = pubs[0]
    rtype = receipt.get("receipt_type") if receipt.get("receipt_type") in (THREAD_RECEIPT_TYPE, HISTORY_RECEIPT_TYPE) else RECEIPT_TYPE
    if field == "signed" and rtype == RECEIPT_TYPE:
        print("NOT VALID\n - a verdict receipt sits in the answer's receipt field, not signed"); return 1
    if field == "receipt" and rtype != RECEIPT_TYPE:
        print(f"NOT VALID\n - a {rtype} receipt sits in the answer's signed field, not receipt"); return 1
    ok, notes = verify_receipt(receipt, used, rtype)
    if ok and whole:
        if not receipt.get("answer_sha256"): ok, notes = False, notes + ["the receipt has no answer_sha256, so the answer's figures can't be checked"]
        else:
            # a replayed thread use (idempotency_key sent again) adds replayed: true, outside the signed answer
            drop = ("receipt",) if field == "receipt" else ("signed", "replayed")
            try: got = request_sha256({k: v for k, v in doc.items() if k not in drop})
            except (ValueError, OverflowError, UnicodeError) as e: print(f"NOT VALID\n - couldn't hash the answer: {type(e).__name__}"); return 2
            if got != receipt["answer_sha256"]: ok, notes = False, notes + ["answer_sha256 does not match: the answer was changed after signing"]
            else: notes.append(f"answer_sha256 matches the answer (every field but {field})")
    elif ok: notes.append("answer not checked: only the receipt was given, so only its own fields (verdicts, summary) are covered")
    if ok and whole and rtype == THREAD_RECEIPT_TYPE:
        sm = receipt.get("summary") if isinstance(receipt.get("summary"), dict) else {}
        try: rh = thread_record_hash(doc)
        except (ValueError, TypeError, UnicodeError): rh = None
        if rh is None or rh != doc.get("receipt_hash"): ok, notes = False, notes + ["receipt_hash does not match the use record: the record was changed"]
        elif sm.get("receipt_hash") != rh: ok, notes = False, notes + ["the signed summary names another receipt_hash than this use record"]
        else: notes.append("receipt_hash matches the use record (the hash the thread's next use chains to)")
    if ok and a.request:
        try: want = request_sha256(json.load(open(a.request, encoding="utf-8")))
        except (OSError, ValueError, OverflowError, UnicodeError) as e: print(f"couldn't read the request: {type(e).__name__}"); return 2
        if want != receipt.get("request_sha256"): ok, notes = False, notes + ["request_sha256 does not match that request body"]
        else: notes.append("request_sha256 matches that request body")
    elif ok: notes.append("request not checked: pass --request body.json to tie this receipt to the request you sent")
    gf, gstate = None, None
    if getattr(a, "gatefile", None) and rtype != RECEIPT_TYPE:
        print("NOT VALID\n - a gate file is met only by a verdict receipt (forwardtrain gates), not a " + rtype + " record"); return 1
    if getattr(a, "gatefile", None):
        try: gf = json.load(open(a.gatefile, encoding="utf-8"))
        except (OSError, ValueError) as e: print(f"couldn't read the gate file: {type(e).__name__}"); return 2
        if ok:
            req = json.load(open(a.request, encoding="utf-8")) if a.request else None
            ans = {k: v for k, v in doc.items() if k != "receipt"} if whole else None   # answer_sha256 matched above
            gstate, gnotes = check_gatefile(gf, receipt, req, ans, getattr(a, "gatefile_id", None), getattr(a, "candidate", None))
            ok, notes = ok and gstate != "no", notes + gnotes
    trust = trusted_keys(getattr(a, "trust_key_id", None)) if ok else {}
    kid = str(receipt.get("key_id", "")).lower()
    known = trust.get(kid)
    if ok and kid in KNOWN_PUBS and used.strip() != KNOWN_PUBS[kid]:
        known = None   # same 64-bit id as an io threads key, different public key: never ours
        notes.append(f"key_id {kid} is an io threads id, but this public key is not the io threads key with that id")
    if ok and not known:
        # the signature is mathematically fine, but anyone can make a key: say so instead of VALID
        print("SIGNATURE OK, KEY NOT RECOGNISED")
        print(f" - signed by key_id {receipt.get('key_id')}, which is not an io threads key: anyone can sign a record with their own key.")
        print(" - trust it only if you got that key_id from io threads yourself; then pass --trust-key-id " + str(receipt.get("key_id")))
        for n in notes:
            if n: print(" -", n)
        return 3
    print("VALID" if ok else "NOT VALID")
    for n in notes:
        if n: print(" -", n)
    sm = receipt.get("summary") if isinstance(receipt.get("summary"), dict) else {}
    if ok:
        what = receipt.get("verdict") if rtype == RECEIPT_TYPE else "thread use" if rtype == THREAD_RECEIPT_TYPE else "model history"
        print(f" - {receipt.get('endpoint')} {what} at {receipt.get('signed_at')} by {receipt.get('host_id')} (key {receipt.get('key_id')}: {known})")
        print(f" - receipt_digest {receipt_digest(receipt)}")
        ch = sm.get("chain")
        if isinstance(ch, dict): print(f" - chain {ch.get('id')} seq {ch.get('seq')}, previous receipt {ch.get('prev_receipt_digest') or 'none (first answer on this key)'}")
        mc = sm.get("model_chain")
        if isinstance(mc, dict): print(f" - model_chain {mc.get('model_identity_digest')} seq {mc.get('seq')}, previous receipt {mc.get('prev_receipt_digest') or 'none (first answer for this model)'}")
        if rtype == THREAD_RECEIPT_TYPE:
            print(f" - thread {sm.get('thread')} seq {sm.get('seq')}: {sm.get('agent')} for {sm.get('caller')}, cost_micros {sm.get('cost_micros')}, previous use {sm.get('prev_receipt') or 'none (first use in this thread)'}")
        if sm.get("nonce") is not None: print(f" - nonce {sm.get('nonce')}")
        if isinstance(sm.get("declared"), dict): print(" - declared by the caller (not verified by the API): " + ", ".join(k for k in ("model", "dataset", "model_manifest") if k in sm["declared"]))
    # A gate decided on one number has no interval behind it: say so next to the verdict, gate by gate (signed field).
    if ok:
        for g in point_gates(receipt): print(f" - NOTE {g}: decided on one number, no interval (evidence: point)")
    if ok: print(f" - api_version {receipt.get('api_version')}" + ("" if receipt.get("api_version") in API_VERSIONS else " (not one this verifier knows; the signature still checks)"))
    if ok and gf is not None:
        kok, why = gatefile_key_ok(receipt, named_keys(getattr(a, "trust_key_id", None)))
        print(f" - {why}")
        if not kok: print(" - bar not met by this key: a gate file is met only by the production key on the production API"); return 3
        tr = (receipt.get("summary") or {}).get("traps")
        tr_ok = True
        if isinstance(tr, dict):
            tr_ok = isinstance(tr.get("caught"), int) and tr.get("caught") == tr.get("total")
            print(f" - traps caught {tr.get('caught')}/{tr.get('total')}" + ("" if tr_ok else ": a planted error slipped past a check"))
        if receipt.get("verdict") != "PASS":
            print(f" - bar not met: {receipt.get('verdict')} on the gate file's bar (ABSTAIN means the evidence couldn't decide; it is not a pass)"); return 4
        if not tr_ok: print(" - bar not met: PASS, but the trap judge didn't catch every planted error"); return 4
        if gstate == "approx": print(" - not confirmed: PASS, but bound only to half a basis point (receipt alone)"); return 5
        pts = point_gates(receipt)
        print(" - bar met: PASS on exactly the gate file's bar" + (f" ({len(pts)} gate(s) decided on one number, no interval: see NOTE above)" if pts else "")); return 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
