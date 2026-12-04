#!/usr/bin/env bash
# Start command for Render's native Python runtime. Picks up the vendored
# Tesseract paths written by scripts/install_tesseract.sh when the build
# managed to install them.
set -euo pipefail

TESSERACT_HOME="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.tesseract"

if [ -f "$TESSERACT_HOME/env.sh" ]; then
    # shellcheck disable=SC1091
    . "$TESSERACT_HOME/env.sh"
fi

if [ ! -x "$TESSERACT_HOME/usr/bin/tesseract" ]; then
    # Build output is not always retrievable, so surface the install log here.
    echo "WARNING: Tesseract is not available; scanned invoices will need manual entry." >&2
    if [ -f "$TESSERACT_HOME/install.log" ]; then
        echo "--- install_tesseract.sh log ---" >&2
        cat "$TESSERACT_HOME/install.log" >&2
        echo "--- end log ---" >&2
    fi
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
