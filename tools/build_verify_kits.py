#!/usr/bin/env python3
"""Build the three download kits on /verify/ from the files already published there.

    python3 tools/build_verify_kits.py        # writes verify/iolin-verify-kit.zip, agent-kit.zip, replay-kit.zip

Zips are deterministic (fixed timestamps, sorted entries), so a rebuild with unchanged files changes nothing.
Rerun after any change to a verifier or sample under verify/.
"""
import zipfile
from pathlib import Path

V = Path(__file__).resolve().parent.parent / "verify"
STAMP = (2026, 12, 2, 0, 0, 0)

README = """iolin, the io threads CLI

Python 3.9 or newer, standard library only.

No account needed (offline: nothing is sent anywhere):
  python3 iolin.py                   check every signed sample in this kit
  python3 iolin.py verify --tamper   also change one signed count and watch that check fail
  python3 iolin.py verify --open     also open the result as a page in your browser
  python3 iolin.py verify FILE --request REQ   check a receipt you were sent

With an account (export IOT_KEY=iot_...; keys at https://io-threads.com/app.html):
  python3 iolin.py status            the live API, your plan and usage
  python3 iolin.py call gates @release.json   run a check; the answer is saved to answers/ and
                                              its receipt is checked offline straight away
  python3 iolin.py bench | agents --sample    the rest of the terminal CLI (cli/iot_term.py)

Exit 0 means every check passed. 1 means one failed.
receipt/sample-answer.json is a real production answer and receipt, signed 2 Dec 2026, for made-up numbers.
The public key d1f8f0d08e9124a1 is built into receipt/verify_receipt.py. It can check signatures, not make them.
agent/ and replay/ use demo keys: fine for trying the check, they prove nothing about a signer.

More: https://io-threads.com/verify/
"""

PARTS = {
    "receipt": {"verify_receipt.py": "verify_receipt.py", "sample-answer.json": "sample-answer.json",
                "sample-request.json": "sample-request.json", "sample-gatefile.json": "sample-gatefile.json"},
    "agent": {"verify_agent_receipts.py": "verify_agent_receipts.py", "receipts.jsonl": "agent-sample/receipts.jsonl",
              "signer.pub.json": "agent-sample/signer.pub.json"},
    "replay": {"verify_replay_bundle.py": "replay-sample/verify_replay_bundle.py", "replay.pub.json": "replay-sample/replay.pub.json",
               "ABOUT.md": "replay-sample/ABOUT.md",
               **{f"bundle/{p.name}": f"replay-sample/bundle/{p.name}" for p in sorted((V / "replay-sample/bundle").iterdir())}},
}
# every kit has the styled checker at the top and its parts in their own folders
KITS = {"iolin-verify-kit": ("receipt", "agent", "replay"), "agent-kit": ("agent",), "replay-kit": ("replay",)}


def build(name, parts):
    out = V / f"{name}.zip"
    entries = {"README.txt": README.encode(), **{f"{x}": (V / "kit" / x).read_bytes() for x in ("iolin.py", "cli/iot_term.py", "vocab/iot.json")},
               **{f"examples/{p.name}": p.read_bytes() for p in sorted((V / "kit/examples").glob("*.json"))}}
    for part in parts:
        entries.update({f"{part}/{arc}": (V / src).read_bytes() for arc, src in PARTS[part].items()})
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for arc in sorted(entries):
            info = zipfile.ZipInfo(f"{name}/{arc}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if arc.endswith(".py") else 0o644) << 16
            z.writestr(info, entries[arc])
    return out


if __name__ == "__main__":
    # the board text guard runs first (node, no browser): a raw temp path or an unbreakable line stops the build
    import shutil, subprocess, sys
    if shutil.which("node"):
        r = subprocess.run(["node", str(Path(__file__).with_name("board_text_test.js"))])
        if r.returncode: sys.exit("board text guard failed: zips not rebuilt")
    else: print("node not found: board text guard skipped")
    for n, f in KITS.items():
        p = build(n, f)
        print(f"{p.relative_to(V.parent)}  {p.stat().st_size // 1024 + 1} KB")
    # then the two matrices against what was just built: the terminal (fake API, every answer and mistake) and the board (jsdom, if installed)
    if subprocess.run([sys.executable, str(Path(__file__).with_name("cli_matrix_test.py"))]).returncode: sys.exit("cli matrix failed")
    if subprocess.run([sys.executable, str(Path(__file__).with_name("relay_test.py"))]).returncode: sys.exit("relay test failed")
    if subprocess.run([sys.executable, str(Path(__file__).with_name("bridge_light_test.py"))]).returncode: sys.exit("bridge light test failed")
    if shutil.which("node") and subprocess.run(["node", str(Path(__file__).with_name("board_matrix_test.js"))]).returncode: sys.exit("board matrix failed")
