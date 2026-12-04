#!/usr/bin/env bash
# Installs Tesseract for a rootless host (Render's native Python runtime).
#
# `apt-get install` needs root, which the build environment does not grant.
# Downloading the distribution packages and unpacking them into a project-local
# directory works instead: every file the binary needs lands in one place, so no
# system state changes.
#
# Failure is not fatal. Without Tesseract the API still runs; scanned PDFs and
# images fall back to manual entry, and /api/health reports ocr_configured: false.
# Every step is logged to $DEST/install.log, which start.sh prints when the
# binary is missing, because build output is not always retrievable.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Inside the project, not $HOME: the build and the runtime do not share a home
# directory on Render, so a binary in $HOME is invisible once the app starts.
DEST="$(cd "$SCRIPT_DIR/.." && pwd)/.tesseract"
LOG="$DEST/install.log"
PACKAGES=(liblept5 libtesseract4 tesseract-ocr tesseract-ocr-eng)

mkdir -p "$DEST"
: > "$LOG"
log() {
    echo "$@" | tee -a "$LOG"
}

if [ -x "$DEST/usr/bin/tesseract" ]; then
    log "Tesseract already vendored at $DEST"
    exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

APT_OPTS=(
    -o "Dir::State::Lists=$TMP/lists"
    -o "Dir::Cache=$TMP/cache"
    -o "Dir::Cache::archives=$TMP/archives"
    -o "Acquire::Retries=3"
)

log "Host: $(uname -a)"
log "apt-get: $(command -v apt-get || echo missing) | dpkg-deb: $(command -v dpkg-deb || echo missing)"

mkdir -p "$TMP/lists/partial" "$TMP/cache/archives/partial" "$TMP/downloads"
log "Refreshing package lists"
if ! apt-get "${APT_OPTS[@]}" -qq update >>"$LOG" 2>&1; then
    log "WARNING: package list refresh failed; OCR will be unavailable"
    exit 0
fi

# Library package names differ between releases (libtesseract4 on Ubuntu jammy,
# libtesseract5 on Debian bookworm), so ask apt to resolve the dependency tree
# instead of hard-coding names.
RESOLVED=$(apt-get "${APT_OPTS[@]}" -s install tesseract-ocr tesseract-ocr-eng 2>/dev/null \
    | awk '/^Inst / {print $2}' | cut -d: -f1 | sort -u)
if [ -n "$RESOLVED" ]; then
    PACKAGES=($RESOLVED)
fi

cd "$TMP/downloads" || exit 0
log "Downloading ${PACKAGES[*]}"
if ! apt-get "${APT_OPTS[@]}" download "${PACKAGES[@]}" >>"$LOG" 2>&1; then
    log "WARNING: package download failed; OCR will be unavailable"
    exit 0
fi
log "Downloaded: $(ls -1 "$TMP"/downloads/*.deb 2>/dev/null | wc -l) package(s)"

for package in "$TMP"/downloads/*.deb; do
    [ -e "$package" ] || continue
    log "Unpacking $(basename "$package")"
    if command -v dpkg-deb >/dev/null 2>&1; then
        dpkg-deb -x "$package" "$DEST" >>"$LOG" 2>&1 || log "WARNING: dpkg-deb failed on $(basename "$package")"
    else
        python3 "$SCRIPT_DIR/unpack_deb.py" "$package" "$DEST" >>"$LOG" 2>&1 \
            || log "WARNING: could not unpack $(basename "$package")"
    fi
done

if [ ! -x "$DEST/usr/bin/tesseract" ]; then
    log "WARNING: tesseract binary missing after unpacking; OCR will be unavailable"
    exit 0
fi

TESSDATA_DIR="$(dirname "$(find "$DEST/usr/share" -name eng.traineddata -print -quit 2>/dev/null)")"
LIB_DIR="$DEST/usr/lib/x86_64-linux-gnu"

cat > "$DEST/env.sh" <<EOF
export PATH="$DEST/usr/bin:\$PATH"
export LD_LIBRARY_PATH="$LIB_DIR:\${LD_LIBRARY_PATH:-}"
export TESSERACT_CMD="$DEST/usr/bin/tesseract"
export TESSDATA_PREFIX="$TESSDATA_DIR"
EOF

# shellcheck disable=SC1091
if . "$DEST/env.sh" && tesseract --version >>"$LOG" 2>&1; then
    log "Tesseract installed: $(tesseract --version 2>&1 | head -1)"
else
    log "WARNING: vendored tesseract did not start; OCR will be unavailable"
fi

exit 0
