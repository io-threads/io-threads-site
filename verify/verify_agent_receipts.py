#!/usr/bin/env python3
# Copyright 2026 io threads
#
# Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except in compliance with
# the License. You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software distributed under the License is distributed on
# an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the License for the
# specific language governing permissions and limitations under the License.
"""Check io threads agent receipts (Receipt Protocol iot-receipt/0.1) on your own machine.

    python3 verify_agent_receipts.py receipts.jsonl --key signer.pub.json [--expect-head HEX] [--min-count N]

Published at https://io-threads.com/verify/verify_agent_receipts.py. One file, Python 3.9+, standard library only, no
account, no network: it never calls io threads. Uses the `cryptography` package for Ed25519 when it is installed,
else a small pure-Python Ed25519 check (RFC 8032). It only checks; it cannot sign receipts or make keys.

A receipt is a small signed JSON record of one decision about one tool call: who acted, which tool, a hash of the
arguments, what the policy decided and why, optionally a hash of the result, and the hash of the receipt before it.

Checks, the same as the reference library iot_receipts 0.1.1 (byte for byte the same canonical JSON and results):
each receipt's shape (whole-string patterns, no unknown fields, no non-integer numbers), alg, key_id against the full
public key (first 16 hex of sha256 of the raw key), sig as canonical base64 and a valid Ed25519 signature over the
canonical JSON of the receipt without sig; then the chain (first prev null, each prev = sha256 of the canonical JSON
of the receipt before it, sig included; no repeated receipt_id). It prints PASS or FAIL per line, the chain status,
the head (hash of the last receipt), the count, and each point where decision.policy_sha256 changes.
--expect-head fails unless a head you saved earlier is still in the log; --min-count fails a shorter log.
Exit 0 = everything passed; 1 = a receipt failed, the chain is broken, or --expect-head / --min-count failed;
2 = bad input (unreadable file, bad key file, a key file holding a private key).

What a passing receipt shows (Receipt Protocol SPEC section 9):

A receipt that passes verification shows that the holder of the key named by `key_id` signed this record, and
that the record is unchanged since signing. A passing chain also shows that no receipt was removed, inserted or
reordered between the first and the last one checked.

It does not show:

- that the action was correct, safe or wise, or that the policy was a good one;
- that the tool call happened, or happened as described: the issuer reports what it saw;
- that the log is complete: an issuer can skip writing receipts, drop the end of a log, or sign a whole new chain
  with the same key;
- who controls the key, beyond what the key's publisher states;
- when it was signed: `issued_at` is the signer's clock, not an independent time source.
"""
import argparse
import base64
import hashlib
import json
import re
import sys
from datetime import datetime, timedelta, timezone

VERSION = "iot-receipt/0.1"
LEGACY_SCHEMA = "iothreads.receipt/0.1"          # iostem API and iolin host records (field "signature")
ALGS = ("ed25519",)
PLANNED_ALGS = ("ecdsa-p256", "ml-dsa-65")       # reserved names; not verified by v0.1
EFFECTS = ("allow", "deny", "ask")
ACTOR_KINDS = ("agent", "human", "service")
PHASES = ("pre", "post", "single")
# Whole-string patterns (fullmatch), [0-9] not \d (which also matches non-ASCII digits).
_HEX64 = re.compile(r"[0-9a-f]{64}")
_HEX16 = re.compile(r"[0-9a-f]{16}")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z")


# ---------------------------------------------------------------- Ed25519 verify (RFC 8032)
# Pure Python, used only when the cryptography package isn't installed. Same code as io-threads.com/verify/verify_receipt.py.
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


try:
    from cryptography.exceptions import InvalidSignature as _InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey as _Ed25519PublicKey
    ED25519_BACKEND = "cryptography"
except ImportError:
    _Ed25519PublicKey = None
    ED25519_BACKEND = "pure-python"


def ed25519_verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    if _Ed25519PublicKey is None:
        return _ed25519_verify(pub, msg, sig)
    try:
        _Ed25519PublicKey.from_public_bytes(pub).verify(sig, msg)
        return True
    except (_InvalidSignature, ValueError):
        return False


# ---------------------------------------------------------------- canonical form and hashes
def canonical(obj) -> bytes:
    """Canonical JSON: keys sorted, no whitespace, UTF-8 (non-ASCII written as-is), no NaN/Infinity."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def receipt_hash(receipt) -> str:
    """The value the next receipt carries in `prev`: SHA-256 of the whole signed receipt (sig included)."""
    return hashlib.sha256(canonical(receipt)).hexdigest()


def _safe_hash(r):
    try:
        return receipt_hash(r)
    except (ValueError, TypeError):
        return None


def _hex64(v) -> bool:
    return isinstance(v, str) and _HEX64.fullmatch(v) is not None


def _parse_time(v):
    """datetime for a valid issued_at string, else None (shape and calendar both checked)."""
    if not isinstance(v, str) or not _TIME.fullmatch(v):
        return None
    try:
        return datetime.strptime(v[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc) + (
            timedelta(microseconds=int((v[20:-1] + "000000")[:6])) if "." in v else timedelta(0))
    except ValueError:
        return None


def b64decode_canonical(s) -> bytes:
    """Strict base64 (standard alphabet, padded); ValueError unless re-encoding gives the same string."""
    if not isinstance(s, str):
        raise ValueError("not a string")
    raw = base64.b64decode(s, validate=True)
    if base64.b64encode(raw).decode("ascii") != s:
        raise ValueError("not canonical base64")
    return raw


# ---------------------------------------------------------------- public keys
def key_id_for(raw_public_key: bytes) -> str:
    """key_id = first 16 hex characters of SHA-256 of the raw 32-byte public key."""
    return hashlib.sha256(raw_public_key).hexdigest()[:16]


class PublicKey:
    def __init__(self, raw: bytes, alg: str = "ed25519"):
        if alg != "ed25519":
            raise ValueError(f"alg {alg!r} is not supported by v0.1 (planned: {', '.join(PLANNED_ALGS)})")
        if len(raw) != 32:
            raise ValueError("an ed25519 public key is 32 raw bytes")
        if _Ed25519PublicKey is not None:
            _Ed25519PublicKey.from_public_bytes(raw)     # same load-time check as the reference library
        self.raw, self.alg, self.key_id = raw, alg, key_id_for(raw)

    def verify(self, sig: bytes, data: bytes) -> bool:
        return ed25519_verify(self.raw, data, sig)


def _key_from_dict(d):
    if not isinstance(d, dict):
        raise ValueError("key entry is not a JSON object")
    if d.get("private_key"):
        raise ValueError("this key file holds a private key; pass the signer's public key file (.pub.json) only, "
                         "and keep the private key off anything you share")
    alg = d.get("alg", "ed25519")
    pub_b64 = d.get("public_key") or d.get("pubkey")
    if not pub_b64:
        raise ValueError("key entry has no public_key")
    pk = PublicKey(base64.b64decode(pub_b64, validate=True), alg)
    if d.get("key_id") and d["key_id"] != pk.key_id:
        raise ValueError(f"key file says key_id {d['key_id']} but the public key's key_id is {pk.key_id}")
    return pk


def load_keyring(path: str) -> list:
    """Key file {version, alg, key_id, public_key}; iolin's {pubkey, key_id}; GET /v1/keys {keys: [...]}; or a list."""
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    entries = doc.get("keys") if isinstance(doc, dict) and isinstance(doc.get("keys"), list) else (
        doc if isinstance(doc, list) else [doc])
    return [_key_from_dict(e) for e in entries]


# ---------------------------------------------------------------- shape checks (schema/receipt.v0.1.schema.json)
_TOP = {"version", "receipt_id", "issued_at", "actor", "subject", "decision", "result_sha256", "prev", "phase", "ref",
        "alg", "key_id", "sig", "ext"}
_ACTOR_KEYS = {"kind", "id"}
_SUBJECT_KEYS = {"tool", "args_sha256", "target", "call_id"}
_DECISION_KEYS = {"effect", "policy_id", "reason", "rule_id", "policy_sha256"}
_REQUIRED = ("version", "receipt_id", "issued_at", "actor", "subject", "decision", "prev", "alg", "key_id", "sig")


def _no_floats(v) -> bool:
    """True when v holds no non-integer numbers and no integer outside +-(2**53 - 1)."""
    if isinstance(v, float):
        return False
    if isinstance(v, int) and not isinstance(v, bool) and abs(v) > 2 ** 53 - 1:
        return False
    if isinstance(v, dict):
        return all(_no_floats(x) for x in v.values())
    if isinstance(v, list):
        return all(_no_floats(x) for x in v)
    return True


def check_shape(r) -> list:
    """Problems with a v0.1 receipt's structure (empty list = fine). Does not check the signature."""
    if not isinstance(r, dict):
        return ["receipt is not a JSON object"]
    p = [f"missing {k}" for k in _REQUIRED if k not in r]
    p += [f"unknown field {k}" for k in r if k not in _TOP]
    if r.get("version") != VERSION:
        p.append(f"version is {r.get('version')!r}, expected {VERSION!r}")
    if not isinstance(r.get("receipt_id"), str) or not (1 <= len(r.get("receipt_id") or "") <= 128):
        p.append("receipt_id must be a string of 1-128 characters")
    if _parse_time(r.get("issued_at")) is None:
        p.append("issued_at must be a valid RFC 3339 UTC time ending in Z")
    a = r.get("actor")
    if not isinstance(a, dict) or a.get("kind") not in ACTOR_KINDS or not isinstance(a.get("id"), str) or not a["id"]:
        p.append("actor must be {kind: agent|human|service, id: string}")
    s = r.get("subject")
    if not isinstance(s, dict) or not isinstance(s.get("tool"), str) or not s.get("tool") \
            or not _hex64(s.get("args_sha256")):
        p.append("subject must have tool (string) and args_sha256 (64 lowercase hex)")
    elif "target" in s and not isinstance(s["target"], str):
        p.append("subject.target must be a string")
    d = r.get("decision")
    if not isinstance(d, dict) or d.get("effect") not in EFFECTS or not isinstance(d.get("policy_id"), str) \
            or not isinstance(d.get("reason"), str):
        p.append("decision must be {effect: allow|deny|ask, policy_id: string, reason: string}")
    for name, allowed in (("actor", _ACTOR_KEYS), ("subject", _SUBJECT_KEYS), ("decision", _DECISION_KEYS)):
        if isinstance(r.get(name), dict):
            p += [f"unknown field {name}.{k}" for k in r[name] if k not in allowed]
    if isinstance(d, dict):
        if "rule_id" in d and not isinstance(d["rule_id"], str):
            p.append("decision.rule_id must be a string")
        if "policy_sha256" in d and not _hex64(d["policy_sha256"]):
            p.append("decision.policy_sha256 must be 64 lowercase hex")
    if isinstance(s, dict) and "call_id" in s and not isinstance(s["call_id"], str):
        p.append("subject.call_id must be a string")
    if "result_sha256" in r and not _hex64(r["result_sha256"]):
        p.append("result_sha256 must be 64 lowercase hex")
    if "prev" in r and r["prev"] is not None and not _hex64(r["prev"]):
        p.append("prev must be null or 64 lowercase hex")
    if "phase" in r and r["phase"] not in PHASES:
        p.append("phase must be pre, post or single")
    if "ref" in r and not isinstance(r["ref"], str):
        p.append("ref must be a receipt_id string")
    if "ext" in r and not isinstance(r["ext"], dict):
        p.append("ext must be an object")
    if r.get("alg") not in ALGS + PLANNED_ALGS:
        p.append(f"unknown alg {r.get('alg')!r}")
    if not isinstance(r.get("key_id"), str) or not _HEX16.fullmatch(r["key_id"]):
        p.append("key_id must be 16 lowercase hex")
    if not isinstance(r.get("sig"), str):
        p.append("sig must be a base64 string")
    if not _no_floats(r):
        p.append("non-integer numbers (or integers beyond 2^53-1) are not allowed in a v0.1 receipt")
    return p


# ---------------------------------------------------------------- verification
def is_legacy(r) -> bool:
    """An iothreads.receipt/0.1 record (iostem API answer receipt or iolin host receipt): signed field 'signature'."""
    return isinstance(r, dict) and "signature" in r and "sig" not in r and r.get("schema") == LEGACY_SCHEMA


def _pick_key(r, keys):
    for k in keys:
        if k.key_id == r.get("key_id"):
            return k
    return keys[0] if keys else None


def verify(receipt, keys) -> tuple:
    """(ok, reason): structure, alg, key_id against the public key, Ed25519 signature over the canonical JSON of the
    receipt without its signature field. iothreads.receipt/0.1 records (field 'signature') use the same rule."""
    if not isinstance(receipt, dict):
        return False, "not a JSON object"
    legacy = is_legacy(receipt)
    sig_field = "signature" if legacy else "sig"
    if legacy:
        alg = receipt.get("alg", "ed25519")
    else:
        problems = check_shape(receipt)
        if problems:
            return False, "bad shape: " + "; ".join(problems)
        alg = receipt["alg"]
    if alg in PLANNED_ALGS:
        return False, f"alg {alg} is planned, not supported by v0.1 verifiers"
    if alg not in ALGS:
        return False, f"unsupported alg {alg!r}"
    pub = _pick_key(receipt, keys)
    if pub is None:
        return False, "no public key given"
    if receipt.get("key_id") != pub.key_id:
        return False, f"key_id {receipt.get('key_id')} does not match the public key ({pub.key_id}): wrong key"
    try:
        sig = b64decode_canonical(receipt.get(sig_field, ""))
    except (ValueError, TypeError):
        return False, f"{sig_field} is not canonical base64 (standard alphabet, padded, unused bits zero)"
    body = {k: v for k, v in receipt.items() if k != sig_field}
    try:
        msg = canonical(body)
    except (ValueError, TypeError, UnicodeError):
        return False, "receipt cannot be written as canonical JSON"
    if len(sig) != 64 or not pub.verify(sig, msg):
        return False, "signature does not match: receipt changed since signing, or signed by another key"
    return True, ("signature ok (iothreads.receipt/0.1 record)" if legacy else "signature ok")


def policy_changes(receipts: list) -> list:
    """[{index, policy_id, policy_sha256}] for the first receipt and every receipt whose decision.policy_sha256
    differs from the one before it (a receipt without it counts as None)."""
    out, last = [], object()
    for i, r in enumerate(receipts, 1):
        d = r.get("decision") if isinstance(r, dict) and isinstance(r.get("decision"), dict) else {}
        sha = d.get("policy_sha256")
        if sha != last:
            out.append({"index": i, "policy_id": d.get("policy_id"), "policy_sha256": sha})
            last = sha
    return out


def verify_chain(receipts: list, keys, start_prev=None) -> tuple:
    """(ok, [(ok, reason)] per receipt, note). Each receipt must verify and carry prev = hash of the one before it
    (the first: start_prev, null for a log read from its beginning); receipt_ids must be unique."""
    results, prev, seen, chain_ok = [], start_prev, set(), True
    last_time = None
    notes = []
    for i, r in enumerate(receipts, 1):
        ok, why = verify(r, keys)
        if ok and is_legacy(r):
            ok, why = False, "iothreads.receipt/0.1 records carry no prev; verify them one by one, not as a chain"
        if ok and r.get("prev") != prev:
            ok, chain_ok = False, False
            why = ("prev does not match the hash of the receipt before it: a receipt was removed, inserted or "
                   "reordered" if i > 1 else "first receipt's prev is not the expected start (log truncated at the front?)")
        if ok and r["receipt_id"] in seen:
            ok, chain_ok, why = False, False, f"receipt_id {r['receipt_id']} repeats"
        t = _parse_time(r.get("issued_at")) if isinstance(r, dict) else None
        if ok and last_time and t and t < last_time:
            notes.append(f"receipt {i}: issued_at goes backwards")
        if not ok:
            chain_ok = False
        results.append((ok, why))
        if isinstance(r, dict):
            prev = _safe_hash(r)
            seen.add(r.get("receipt_id"))
            last_time = t or last_time
    if not receipts:
        return True, [], "empty log"
    head = prev
    note = f"chain ok: {len(receipts)} receipts, head {head}" if chain_ok else "chain broken"
    changes = policy_changes(receipts)
    if len(changes) > 1:
        notes.append("policy changed at receipt " + ", ".join(str(c["index"]) for c in changes[1:]))
    if notes:
        note += " (" + "; ".join(notes) + ")"
    return chain_ok, results, note


# ---------------------------------------------------------------- reading files
def _no_dupes(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key in a JSON object")
    return dict(pairs)


def _loads(text):
    return json.loads(text, object_pairs_hook=_no_dupes)


class _BadLine(dict):
    def __init__(self, n):
        super().__init__()
        self.n = n


def read_receipts(path: str) -> list:
    """A JSON Lines log, or one JSON object (a receipt, or an API answer whose "receipt" field is read)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    stripped = text.strip()
    if stripped.startswith("{"):
        try:
            doc = _loads(stripped)
        except ValueError:
            doc = None
        if isinstance(doc, dict):
            if isinstance(doc.get("receipt"), dict):
                doc = doc["receipt"]
            return [doc]
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            out.append(_loads(line))
        except ValueError:
            out.append(_BadLine(n))
    return out


# ---------------------------------------------------------------- command line
def run(a) -> int:
    try:
        keys = [k for path in a.key for k in load_keyring(path)]
    except (OSError, ValueError, KeyError) as e:
        print(f"bad key file: {e}")
        return 2
    try:
        receipts = read_receipts(a.file)
    except (OSError, ValueError) as e:
        print(f"cannot read {a.file}: {e}")
        return 2
    if not receipts:
        print("no receipts in file")
        return 2
    bad = [r for r in receipts if isinstance(r, _BadLine)]
    if bad:
        for r in bad:
            print(f"line {r.n}: FAIL  not valid JSON")
        print("chain: FAIL  unreadable lines")
        print("RESULT: FAIL")
        return 1
    if all(is_legacy(r) for r in receipts):
        all_ok = True
        for i, r in enumerate(receipts, 1):
            ok, why = verify(r, keys)
            all_ok = all_ok and ok
            print(f"line {i}: {'PASS' if ok else 'FAIL'}  [{r.get('receipt_type')} key {r.get('key_id')}]  {why}")
        print("chain: n/a  iothreads.receipt/0.1 records are checked one by one")
        print("RESULT: " + ("PASS" if all_ok else "FAIL"))
        return 0 if all_ok else 1
    ok, results, note = verify_chain(receipts, keys, start_prev=a.start_prev)
    for i, ((rok, why), r) in enumerate(zip(results, receipts), 1):
        r = r if isinstance(r, dict) else {}
        d = r.get("decision") if isinstance(r.get("decision"), dict) else {}
        s = r.get("subject") if isinstance(r.get("subject"), dict) else {}
        print(f"line {i}: {'PASS' if rok else 'FAIL'}  [{r.get('phase', '-')} {s.get('tool')} {d.get('effect')}]  {why}")
    print(f"chain: {'PASS' if ok else 'FAIL'}  {note}")
    hashes = [_safe_hash(r) for r in receipts]
    head, count = hashes[-1], len(receipts)
    print(f"head: {head}")
    print(f"count: {count}")
    for c in policy_changes(receipts):
        what = "policy" if c["index"] == 1 else "policy CHANGED"
        print(f"{what} at line {c['index']}: policy_id {c['policy_id']} sha256 {c['policy_sha256'] or '(none recorded)'}")
    if a.expect_head:
        want = a.expect_head.strip().lower()
        if want in hashes:
            pos = hashes.index(want) + 1
            grown = len(hashes) - pos
            print(f"expect-head: PASS  saved head is line {pos}" + (f"; {grown} receipt(s) appended since" if grown
                                                                     else "; it is still the head"))
        else:
            ok = False
            print("expect-head: FAIL  saved head is not in this log: the log was cut or replaced after it was saved")
    if a.min_count is not None:
        if count >= a.min_count:
            print(f"min-count: PASS  {count} >= {a.min_count}")
        else:
            ok = False
            print(f"min-count: FAIL  {count} receipts, expected at least {a.min_count}: the log was cut")
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="verify_agent_receipts.py",
                                 description="Check io threads agent receipts (iot-receipt/0.1) offline.")
    ap.add_argument("file", help="receipt log (JSON Lines) or a single receipt (JSON)")
    ap.add_argument("--key", action="append", required=True,
                    help="the signer's public key file (repeat for several keys)")
    ap.add_argument("--expect-head", default=None, metavar="HEX",
                    help="a head printed by an earlier check and kept elsewhere; FAIL unless it is still in the log")
    ap.add_argument("--min-count", type=int, default=None, metavar="N",
                    help="FAIL if the log holds fewer than N receipts")
    ap.add_argument("--start-prev", default=None, metavar="HEX",
                    help="expected prev of the first receipt, for a log segment that does not start at the beginning")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
