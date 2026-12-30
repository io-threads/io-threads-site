"""Visual check of the iolin board in a real (headless) browser: at 1280 and 390 wide, light and dark, no card's text overflows its card,
and the Week / Day / Cards zoom levels draw (screenshots saved). Headless Chromium loads this machine, so it runs only when CME is closed
(Mon-Thu 22:00-23:00 UTC, or Fri 22:00 to Sun 23:00 UTC) unless --force. Needs: pip install playwright && playwright install chromium.
Run: python3 tools/visual_check.py [--force] [--out DIR]"""
import datetime as dt, json, os, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "verify" / "kit" / "iolin.py"


def cme_closed(now=None):
    n = now or dt.datetime.now(dt.timezone.utc); wd, h = n.weekday(), n.hour   # Mon=0
    if wd == 5: return True
    if wd == 4 and h >= 22: return True
    if wd == 6 and h < 23: return True
    return wd in (0, 1, 2, 3) and h == 22


def main():
    if "--force" not in sys.argv and not cme_closed():
        print("visual check: skipped (CME is open; runs in the 22:00-23:00 UTC break or at the weekend, or pass --force)"); return 0
    try: from playwright.sync_api import sync_playwright
    except ImportError: print("visual check: skipped (playwright not installed)"); return 0
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else Path(tempfile.mkdtemp(prefix="iolin-visual-"))
    out.mkdir(parents=True, exist_ok=True)
    home = tempfile.mkdtemp(); ih = Path(home) / "iolin"; ih.mkdir()
    src = Path.home() / "iolin" / "history.jsonl"
    if src.exists(): (ih / "history.jsonl").write_text(src.read_text())
    env = {**os.environ, "IOLIN_HOME": str(ih), "BROWSER": "true", "IOLIN_NO_KEYCHAIN": "1"}
    subprocess.run([sys.executable, str(KIT), "board", "--static"], env=env, capture_output=True, timeout=120)
    page_url = (ih / "board.html").as_uri()
    bad, shots = [], []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for w, h in ((1280, 800), (390, 844)):
            for scheme in ("light", "dark"):
                pg = b.new_page(viewport={"width": w, "height": h}, color_scheme=scheme)
                errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
                pg.goto(page_url); pg.wait_for_timeout(800)
                over = pg.evaluate("""() => [...document.querySelectorAll('.card,.dsum,.lv,.kpi,.agh,.sess')].filter(e => e.offsetParent !== null && e.scrollWidth > e.clientWidth + 1)
                                        .map(e => (e.className || '') + ' ' + (e.textContent || '').trim().slice(0, 40))""")
                bad += [f"{w}px {scheme}: overflow in {o}" for o in over[:5]] + [f"{w}px {scheme}: page error {e}" for e in errs[:3]]
                for lv in ("week", "day", "cards"):
                    pg.click(f'.zl button[data-zl="{lv}"]'); pg.wait_for_timeout(700)
                    f = out / f"board-{w}-{scheme}-{lv}.png"; pg.screenshot(path=str(f)); shots.append(f)
                    if lv == "week" and not pg.evaluate("document.querySelectorAll('.card.rpt .sq i').length > 0"): bad.append(f"{w}px {scheme}: Week shows no squares")
                pg.close()
        b.close()
    if bad: print(f"visual check: {len(bad)} problems"); [print("  x " + x) for x in bad]; return 1
    print(f"visual check: ok ({len(shots)} screenshots in {out})"); return 0


if __name__ == "__main__": sys.exit(main())
