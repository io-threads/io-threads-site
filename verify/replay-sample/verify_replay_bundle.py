#!/usr/bin/env python3
"""Check an iostem replay bundle with the Python standard library alone (no account, no network).

    python3 verify_replay_bundle.py BUNDLE_DIR --key replay.pub.json|FINGERPRINT [--expect-head HEX] [--min-steps N]

Checks: every part's sha256 against manifest.json; the hash chain over steps.json; the ed25519 signature over
manifest.json; and that the signature was made by the key you pass. Get that key from a channel you trust, not from
the bundle: a bundle carries its own public key, so anyone could re-sign an edited one with theirs. The key's
64-hex fingerprint is enough: it is short enough to read from a DNS record, a contract or a call.
--expect-head fails unless a chain head you saved earlier is in this bundle; --min-steps fails a shorter bundle.
Exit 0 = everything passed; 1 = a check failed; 2 = the bundle or key could not be read.

What a pass shows: the bundle is unchanged since it was signed by that key. It does not show who ran the agent,
that the steps were complete, or that a check was right.
"""
import argparse, base64, hashlib, json, sys
from pathlib import Path

FORMAT = "iostem-replay-bundle/1"
PARTS = ("steps.json", "edges.json", "files.json", "fedges.json", "security.json", "chain.json")


def canonical(obj) -> bytes:   # byte for byte iostem_replay_sec.canonical
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def key_id(pub: bytes) -> str: return hashlib.sha256(pub).hexdigest()[:16]


def hash_chain(steps):
    prev, rows = "0" * 64, []
    for s in sorted(steps, key=lambda s: (s["t"], s["id"])):
        h = hashlib.sha256(bytes.fromhex(prev) + canonical(s)).hexdigest()
        rows.append([s["id"], h]); prev = h
    return rows, prev


# ---- Ed25519 verify (RFC 8032); the cryptography package is used when installed ----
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


_G = _decompress((4 * pow(5, _P - 2, _P) % _P).to_bytes(32, "little"))


def ed25519_verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
        try: Ed25519PublicKey.from_public_bytes(pub).verify(sig, msg); return True
        except (InvalidSignature, ValueError): return False
    except ImportError:
        pass
    if len(sig) != 64: return False
    A, R = _decompress(pub), _decompress(sig[:32])
    if A is None or R is None: return False
    s = int.from_bytes(sig[32:], "little")
    if s >= _L: return False
    h = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % _L
    return _eq(_mul(s, _G), _add(R, _mul(h, A)))


def load_key(arg, bundle) -> str:
    """The pinned key's fingerprint: a 64-hex sha256 fingerprint, a replay key file, or base64."""
    a = str(arg).strip()
    if len(a.removeprefix("sha256:")) == 64 and all(c in "0123456789abcdefABCDEF" for c in a.removeprefix("sha256:")):
        return a.removeprefix("sha256:").lower()
    p = Path(arg).expanduser()
    if p.is_file() and Path(bundle).resolve() in p.resolve().parents:
        raise ValueError("the key file is inside the bundle; take the signer's key from somewhere else")
    txt = p.read_text().strip() if p.is_file() else str(arg).strip()
    if txt.startswith("{"):
        kj = json.loads(txt)
        if not isinstance(kj, dict) or kj.get("version") != "iostem-replay-key/1":
            raise ValueError("not a replay key file (want version iostem-replay-key/1)")
        txt = str(kj["public_key"])
    pub = base64.b64decode(txt, validate=True)
    if len(pub) != 32: raise ValueError("an ed25519 public key is 32 bytes")
    return hashlib.sha256(pub).hexdigest()


def check(bundle, pin, expect_head=None, min_steps=None):
    """[(PASS|FAIL, line)] for one bundle."""
    d, rows = Path(bundle), []
    mb = (d / "manifest.json").read_bytes(); man = json.loads(mb)
    if not isinstance(man, dict): raise ValueError("manifest.json is not an object")
    sig = base64.b64decode((d / "manifest.sig").read_text().strip(), validate=True)
    pub = base64.b64decode(str(man["public_key"]), validate=True)
    rows.append(("PASS" if man.get("format") == FORMAT else "FAIL", f"format {man.get('format')}"))
    rows.append(("PASS" if canonical(man) == mb else "FAIL", "manifest.json in canonical form"))
    rows.append(("PASS" if ed25519_verify(pub, mb, sig) else "FAIL", f"signature over manifest.json (key {key_id(pub)})"))
    fp = hashlib.sha256(pub).hexdigest()
    rows.append(("PASS" if pin == fp else "FAIL", f"signed by the key you passed ({pin[:16]})" if pin == fp
                 else f"signed by {key_id(pub)}, not the key you passed ({pin[:16]})"))
    for name in PARTS:
        try: got = hashlib.sha256((d / name).read_bytes()).hexdigest()
        except OSError: rows.append(("FAIL", f"{name} missing")); continue
        rows.append(("PASS" if got == (man.get("parts") or {}).get(name) else "FAIL", f"{name} sha256 matches the manifest"))
    if any(v == "FAIL" for v, _ in rows):
        rows.append(("FAIL", "hash chain not checked: a part or the signature already failed")); return rows
    try:
        steps = json.loads((d / "steps.json").read_bytes()); ch = json.loads((d / "chain.json").read_bytes())
        links, head = hash_chain(steps)
        if not isinstance(ch, dict): raise ValueError("chain.json is not an object")
    except Exception as e:      # signed but malformed: a failed check, not a crash
        rows.append(("FAIL", f"hash chain unreadable: {type(e).__name__}")); return rows
    rows.append(("PASS" if links == ch.get("links") and head == ch.get("head") == man.get("chain_head") else "FAIL",
                 f"hash chain over {len(steps)} steps, head {head[:16]}"))
    if expect_head is not None:
        pos = next((i for i, (_, h) in enumerate(links, 1) if h == expect_head.strip().lower()), None)
        rows.append(("PASS", f"expect-head: saved head is step {pos} of {len(steps)}") if pos
                    else ("FAIL", "expect-head: saved head is not in this chain; steps were cut or replaced"))
    if min_steps is not None:
        rows.append(("PASS" if len(steps) >= min_steps else "FAIL", f"min-steps: {len(steps)} >= {min_steps}"))
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="verify_replay_bundle.py", description="Check an iostem replay bundle offline.")
    ap.add_argument("bundle", help="the bundle folder (holds manifest.json and manifest.sig)")
    ap.add_argument("--key", required=True, help="the signer's public key file (replay.pub.json), base64, or its 64-hex fingerprint, from a channel you trust")
    ap.add_argument("--expect-head", help="a chain head you saved earlier")
    ap.add_argument("--min-steps", type=int)
    a = ap.parse_args(argv)
    try:
        rows = check(a.bundle, load_key(a.key, a.bundle), a.expect_head, a.min_steps)
    except Exception as e:      # the bundle or key couldn't be read at all
        print(f"could not read the bundle or key: {type(e).__name__}: {e}"); return 2
    for v, line in rows: print(f"{v}  {line}")
    bad = sum(v == "FAIL" for v, _ in rows)
    print("verified: the bundle is unchanged since that key signed it" if not bad else f"NOT verified: {bad} check(s) failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
