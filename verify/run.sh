#!/bin/sh
# iolin, in one line:  curl -fsSL https://io-threads.com/verify/run.sh | sh -s -- [iolin args]
# Downloads the iolin CLI kit into ~/iolin (refreshed each run, 69 KB) and runs it from where you are.
# No args: check every signed sample offline and open the bridge. Also installs an `iolin` command; then `iolin login` once.
set -e
BASE="${IOLIN_BASE:-https://io-threads.com/verify}"
DIR="${IOLIN_HOME:-$HOME/iolin}"
PY="$(command -v python3 || command -v python || true)"
[ -n "$PY" ] || { echo "iolin needs Python 3: https://www.python.org/downloads/"; exit 2; }
mkdir -p "$DIR"
TMP="$DIR/.kit.$$.zip"
curl -fsSL "$BASE/iolin-verify-kit.zip" -o "$TMP"
rm -rf "$DIR/iolin-verify-kit.new"
mkdir "$DIR/iolin-verify-kit.new"
unzip -oq "$TMP" -d "$DIR/iolin-verify-kit.new"
rm -f "$TMP"
rm -rf "$DIR/iolin-verify-kit"
mv "$DIR/iolin-verify-kit.new/iolin-verify-kit" "$DIR/iolin-verify-kit"
rmdir "$DIR/iolin-verify-kit.new"
# a real `iolin` command, so lines copied from the bridge or the site work in any new terminal
mkdir -p "$DIR/bin"
printf '#!/bin/sh\nexec "%s" "%s/iolin-verify-kit/iolin.py" "$@"\n' "$PY" "$DIR" > "$DIR/bin/iolin"
chmod +x "$DIR/bin/iolin"
LINKED=""
for d in "$HOME/.local/bin" /opt/homebrew/bin /usr/local/bin "$HOME/bin"; do
  case ":$PATH:" in *":$d:"*) ;; *) continue ;; esac
  [ -d "$d" ] && [ -w "$d" ] || continue
  if [ -e "$d/iolin" ] && [ "$(readlink "$d/iolin" 2>/dev/null)" != "$DIR/bin/iolin" ]; then
    grep -q "$DIR/bin/iolin\|HOME/iolin/bin/iolin" "$d/iolin" 2>/dev/null && { LINKED="$d"; break; }   # a dispatcher that already hands kit commands to us
    continue
  fi
  ln -sf "$DIR/bin/iolin" "$d/iolin" && LINKED="$d" && break
done
if [ -n "$LINKED" ]; then [ -n "$IOLIN_QUIET" ] || echo "  iolin is installed ($LINKED/iolin). Next: iolin login"
else echo "  To run iolin from any folder, add this to your shell profile: export PATH=\"$DIR/bin:\$PATH\""; fi
[ $# -eq 0 ] && set -- --open
exec "$PY" "$DIR/iolin-verify-kit/iolin.py" "$@"
