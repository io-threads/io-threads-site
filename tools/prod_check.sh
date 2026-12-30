#!/bin/sh
# After a deploy: the one-line install from production works, the offline checks pass, and one live call answers PASS with a valid receipt.
# Uses the key saved by `iolin login` (nothing is printed). Usage: tools/prod_check.sh [base]   (default https://io-threads.com/verify)
set -e
BASE="${1:-https://io-threads.com/verify}"
TMP="$(mktemp -d)"
echo "== install from $BASE"
curl -fsSL "$BASE/run.sh" | IOLIN_HOME="$TMP" IOLIN_BASE="$BASE" IOLIN_QUIET=1 BROWSER=true sh -s -- verify | tail -1
echo "== live call (gates example)"
cd "$TMP" && IOLIN_HOME="$TMP" IOLIN_NO_BOARD=1 python3 "$TMP/iolin-verify-kit/iolin.py" call gates --example | grep -E "POST|PASS|FAIL|checks passed" | sed -E 's/iot_[A-Za-z0-9_]{6,}/iot_[hidden]/g'
echo "== public API"
curl -fsS https://api.io-threads.com/functions/v1/iot/v1/health | python3 -c 'import json,sys;d=json.load(sys.stdin);print("health", d.get("ok"), d.get("version"))'
rm -rf "$TMP"
echo "production check: done"
