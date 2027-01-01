"""Bridge stays light (no browser, safe in CME hours): history() is parsed once per file change and hands out copies,
watch_cached() reuses a scan inside its window but keeps runs live, the chain cache is 5 minutes except right after a Send,
the hidden-tab pace and host back-off are wired, and kg_summary() reads a local knowledge base only when it exists.
Run: python3 tools/bridge_light_test.py"""
import importlib.util, json, os, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ok = bad = 0
def check(c, name):
    global ok, bad
    if c: ok += 1
    else: bad += 1; print("  x " + name)

with tempfile.TemporaryDirectory() as home:
    os.environ.update(HOME=home, IOLIN_HOME=home + "/iolin", IOLIN_KG_DIR=home + "/kg", IOLIN_NO_KEYCHAIN="1")
    sp = importlib.util.spec_from_file_location("k", ROOT / "verify" / "kit" / "iolin.py"); k = importlib.util.module_from_spec(sp); sp.loader.exec_module(k)
    k.HISTORY.parent.mkdir(parents=True, exist_ok=True)
    k.HISTORY.write_text(json.dumps({"at": "2026-12-31T00:00:00Z", "checks": [{"title": "a"}]}) + "\n")
    a = k.history(); a[0]["checks"].append({"title": "mutated"}); b = k.history()
    check(len(b[0]["checks"]) == 1, "history(): callers get copies, the cache isn't changed")
    with k.HISTORY.open("a") as f: f.write(json.dumps({"at": "2026-12-31T00:01:00Z", "checks": []}) + "\n")
    check(len(k.history()) == 2, "history(): a changed file is read again")
    calls = [0]
    real = k.watch
    k.watch = lambda: (calls.__setitem__(0, calls[0] + 1), {"ok": True, "agents": [], "apps": [], "ports": [], "runs": []})[1]
    k.live_list = lambda: ["fresh"]
    k._WATCHC.update(at=0.0, v=None)
    k.watch_cached(15); w = k.watch_cached(15)
    check(calls[0] == 1, "watch_cached(): one scan inside the window")
    check(w["runs"] == ["fresh"], "watch_cached(): runs stay live from cache")
    k._WATCHC["at"] = time.time() - 20; k.watch_cached(15)
    check(calls[0] == 2, "watch_cached(): scans again after the window")
    k.watch = real
    check(k.kg_summary() is None, "kg_summary(): None when there is no local knowledge base")
    os.environ["IOLIN_SEND_DRY"] = "1"
    code, ans = k.run_in_terminal({"cmd": "kg"})
    check(code == 404, "Send kg: refused when there is no local knowledge base")
    kg = Path(home, "kg"); (kg / "drop-intake").mkdir(parents=True); (kg / "review-desk").mkdir(parents=True)
    (kg / "drop-intake" / "freshness.json").write_text(json.dumps({"at": "x", "problems": ["source a: broken"],
        "graph": {"nodes": [{"k": "H", "n": "Knowledge base", "t": "hub"}, {"k": "S", "n": "<script>", "t": "x", "v": "broken"}], "edges": [[0, 1], [0, 1, 1], ["bad"]], "day24": 12}}))
    (kg / "review-desk" / "items.json").write_text(json.dumps({"kgp-ui-1": {"title": "UI: odometer", "status": "open"}, "pr-x": {"title": "no"}}))
    (kg / "drop-intake" / "kg_freshness.py").write_text("print('ok')\n")
    code, ans = k.run_in_terminal({"cmd": "kg", "path": "/etc/passwd"})
    check(code == 200 and (ans.get("dry") or sys.platform != "darwin") and "kg_freshness.py" in json.dumps(ans) and "passwd" not in json.dumps(ans), "Send kg: runs only the fixed freshness script")
    ws = Path(home, "ws"); ws.mkdir(); (kg / "drop-intake" / "tasks").mkdir()
    (kg / "drop-intake" / "tasks" / "kgp-ui-0123456789.md").write_text("# task\n")
    (kg / "drop-intake" / "bridge.json").write_text(json.dumps({"desk_py": str(kg / "nodesk.py"), "tasks": str(kg / "drop-intake" / "tasks"), "workspaces": {"ui": str(ws)}}))
    code, _ = k.kg_start({"id": "../../etc/passwd"}); check(code == 400, "Start: a bad id is refused")
    code, _ = k.kg_start({"id": "kgp-infra-0123456789"}); check(code == 404, "Start: no task or workspace -> refused")
    code, ans = k.kg_start({"id": "kgp-ui-0123456789"})
    check(code == 200 and ans.get("dry") and str(ws) in ans["ran"] and "kgp-ui-0123456789.md" in ans["ran"] and ans["ran"].split(" && ")[1].startswith("claude "), "Start: claude in the department workspace on the card's task file")
    s = k.kg_summary()
    g = s.get("graph") or {}
    check(len(g.get("nodes", [])) == 2 and g.get("edges") == [[0, 1], [0, 1, 1]] and g.get("day24") == 12, "kg_summary(): graph passes through, bad edges dropped")
    check(s and s["problems"] == ["source a: broken"] and [p["id"] for p in s["proposals"]] == ["kgp-ui-1"] and s["open"] == 1, "kg_summary(): problems + kgp- proposals only")
    check(s.get("can_start") is True, "kg_summary(): can_start when bridge.json exists")
src = (ROOT / "verify" / "kit" / "iolin.py").read_text()
check(src.count("max_age=(10 if time.time() - _SEND_AT[0] < 120 else 300)") == 2, "chain cache: 5 min, 10 s after a Send")
check("m = 6 if gap > 30 else 1" in src and "watch_cached(15 * m)" in src, "hidden tab: 6x slower pace")
check('else 60) * m and not host_at[1]' in src, "host: backs off while down")
check("function kgGraph(G0)" in src and "svg.innerHTML=s;" in src and "tip.textContent=n.n" in src, "page: KG graph renderer, labels via textContent")
check("try{fillKg(W&&W.kg)}catch(e){window.__kgErr" in src and "kcol.hidden=!K" in src and "lgrid.appendChild(kcol)" in src, "page: knowledge base panel, hidden when absent")
print(f"bridge light test: {ok} of {ok + bad} passed" if not bad else f"bridge light test: {bad} of {ok + bad} failed")
sys.exit(1 if bad else 0)
