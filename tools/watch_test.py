"""Live watcher test (Mac and Linux, no browser): starts a fake coding agent (a copy of `sleep` named `claude`, in a temp folder)
and a local web server on a free port, then checks watch() reports the agent with its folder and uptime, the server's port, and
that ending them clears them. Run: python3 tools/watch_test.py"""
import importlib.util, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent / "verify" / "kit" / "iolin.py"
ok = bad = 0; fails = []


def check(c, n):
    global ok, bad
    if c: ok += 1
    else: bad += 1; fails.append(n)


def main():
    if sys.platform not in ("darwin", "linux"): print("watch test: skipped (Mac and Linux only)"); return
    sp = importlib.util.spec_from_file_location("k", KIT); k = importlib.util.module_from_spec(sp); sp.loader.exec_module(k)
    d = tempfile.mkdtemp(prefix="iolin-watch-"); agent = Path(d) / "claude"
    # a stand-in agent: a tiny program named claude (macOS won't run a copied system binary, so build one)
    src = Path(d) / "a.c"; src.write_text("#include <unistd.h>\nint main(){sleep(120);return 0;}\n")
    if not shutil.which("cc") or subprocess.run(["cc", "-o", str(agent), str(src)], capture_output=True).returncode:
        print("watch test: skipped (no C compiler for the stand-in agent)"); return
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    pa = subprocess.Popen([str(agent), "120"], cwd=d)
    ps = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(2.5)
        w = k.watch()
        check(w.get("ok"), "watch: answers")
        mine = [a for a in w.get("agents", []) if a.get("pid") == pa.pid or (a.get("name") == "Claude Code" and str(a.get("folder", "")).endswith(Path(d).name))]
        check(len(mine) == 1, "watch: the fake claude process is seen as Claude Code")
        if mine:
            a = mine[0]
            check(Path(a.get("folder", "")).name == Path(d).name, "watch: its working folder is read")
            check(a.get("secs", -1) >= 1, "watch: its uptime is counted")
            check(isinstance(a.get("term"), str) and " in a " not in a.get("term", ""), "watch: terminal named plainly (no 'a terminal')")
        allports = w.get("ports", []) + [p for a in w.get("agents", []) + w.get("apps", []) for p in a.get("ports", [])]
        check(any(p.get("port") == port for p in allports), f"watch: the local server on :{port} is listed (on its own or under the agent that started it)")
        check(all(isinstance(p.get("port"), int) for p in w.get("ports", [])), "watch: every port is a number")
        pa.terminate(); ps.terminate(); pa.wait(5); ps.wait(5); time.sleep(1)
        w2 = k.watch()
        check(not any(a.get("pid") == pa.pid for a in w2.get("agents", [])), "watch: an agent that ended is cleared")
        allports2 = w2.get("ports", []) + [p for a in w2.get("agents", []) + w2.get("apps", []) for p in a.get("ports", [])]
        check(not any(p.get("port") == port for p in allports2), "watch: a server that stopped is cleared")
    finally:
        for p in (pa, ps):
            if p.poll() is None: p.kill()
        shutil.rmtree(d, ignore_errors=True)
    total = ok + bad
    if bad: print(f"watch test: {bad} of {total} failed"); [print("  x " + f) for f in fails]; sys.exit(1)
    print(f"watch test: {total} of {total} passed (agent process, folder, uptime, ports, cleared on exit)")


if __name__ == "__main__": main()
