#!/usr/bin/env bash
# Start command for Render's native Python runtime. Picks up the vendored
# Tesseract paths written by scripts/install_tesseract.sh when the build
# managed to install them.
set -euo pipefail

if [ -f "$HOME/.local/tesseract/env.sh" ]; then
    # shellcheck disable=SC1090
    . "$HOME/.local/tesseract/env.sh"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
