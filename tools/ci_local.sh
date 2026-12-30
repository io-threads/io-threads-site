#!/bin/sh
# Local CI for the site and the iolin kit: every check that doesn't need GitHub, in order, stopping at the first failure.
# Browser-free steps always run; the visual check runs only when CME is closed (or with VISUAL=force).
# Usage: tools/ci_local.sh            (run from the repo root; JSDOM=/path/to/node_modules/jsdom enables the jsdom suites)
set -e
cd "$(dirname "$0")/.."
step() { printf '\n== %s\n' "$1"; }
step "site checks";        python3 .ci/check.py | tail -1
step "launch gates";       python3 .ci/launch_gates.py | tail -1
step "links";              python3 .ci/links.py | tail -1
step "verifier note";      python3 .ci/verify_point_test.py | tail -1
step "kit build + guards"  # text guard, terminal matrix, relay test, board matrix (runs inside the build)
python3 tools/build_verify_kits.py | grep -E "guard|matrix|relay|KB"
step "break test";         python3 tools/break_test.py
step "watcher test";       python3 tools/watch_test.py
step "host test";          python3 tools/host_test.py
step "hook test";          python3 tools/hook_test.py
step "ui integration";     node tools/ui_integration_test.js
step "visual check"
if [ "$VISUAL" = "force" ]; then python3 tools/visual_check.py --force; else python3 tools/visual_check.py; fi
step "zips match the source"
git diff --quiet -- verify/*.zip || { echo "  the kit zips changed: commit them with the source"; git status --short -- verify/*.zip; }
printf '\nlocal CI: all steps passed\n'
