#!/usr/bin/env python3
"""benchmarks-data.json: a snapshot of the open benchmarks feed (GET /v1/benchmarks, no key, not counted) for the
Benchmarks directory. Pages through politely. Names and tags are third-party text: the page shows them as text only.
    python3 tools/refresh_benchmarks.py
"""
import json, time, urllib.request
from pathlib import Path
B = "https://api.io-threads.com/functions/v1/iot/v1/benchmarks"
first = json.load(urllib.request.urlopen(B + "?limit=100&offset=0", timeout=30)); items = list(first["items"]); off = 100
while off < first["total"]:
    items += json.load(urllib.request.urlopen(f"{B}?limit=100&offset={off}", timeout=30))["items"]; off += 100; time.sleep(0.4)
keep = ("source", "name", "url", "owner", "tier", "tags", "popularity", "updated_at")
out = {"polled": first.get("polled"), "note": first.get("note"), "total": len(items), "items": [{k: i.get(k) for k in keep} for i in items]}
Path(__file__).resolve().parent.parent.joinpath("benchmarks-data.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
print(f"{len(items)} benchmarks")
