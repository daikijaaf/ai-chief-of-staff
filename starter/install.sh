#!/bin/sh
# Installer for the starter core. Standard library only at runtime;
# the only build requirement is setuptools (declared in pyproject.toml).
#
# Usage:
#   ./install.sh              # pip install --user . (or into $VIRTUAL_ENV)
#   ./install.sh --editable   # editable install, for hacking on chief/
#   ./install.sh --check      # no install: run doctor --full from source
#
# Nothing here needs network beyond pip fetching the build backend
# (setuptools) if it is not already present; with setuptools installed,
# `pip install --no-build-isolation .` works fully offline.
set -eu
cd "$(dirname "$0")"
PYTHON="${PYTHON:-python3}"

case "${1:-}" in
  --check)
    tmp_db="$(mktemp -u)/chief.db"
    mkdir -p "$(dirname "$tmp_db")"
    "$PYTHON" -m chief --db "$tmp_db" init
    "$PYTHON" -m chief --db "$tmp_db" doctor --full
    echo "check ok (throwaway register at $tmp_db)"
    exit 0
    ;;
  --editable) EDITABLE="-e" ;;
  "") EDITABLE="" ;;
  *) echo "unknown option: $1 (use --editable or --check)" >&2; exit 2 ;;
esac

if [ -n "${VIRTUAL_ENV:-}" ]; then
  "$PYTHON" -m pip install $EDITABLE .
else
  "$PYTHON" -m pip install --user $EDITABLE .
fi

echo
echo "installed. Next:"
echo "  chief --db chief.db init"
echo "  chief --db chief.db doctor --full"
echo "  chief --db chief.db dashboard        # http://127.0.0.1:8792 (read-only)"
echo "  chief --db chief.db metrics-export   # Prometheus text"
echo "Note: 'chief demo' needs the demo/ data next to the source tree;"
echo "run it from a checkout (cd starter && python3 -m chief demo)."
