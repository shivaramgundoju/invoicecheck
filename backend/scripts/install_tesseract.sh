#!/usr/bin/env bash
# Installs Tesseract for a rootless host (Render's native Python runtime).
#
# `apt-get install` needs root, which render's build environment does not grant.
# Downloading the Ubuntu packages and unpacking them into $HOME works instead:
# every file the binary needs lands in one directory, so no system state changes.
#
# Failure here is not fatal. Without Tesseract the API still runs; scanned PDFs
# and images fall back to manual entry, and /api/health reports
# ocr_configured: false.
set -uo pipefail

DEST="$HOME/.local/tesseract"
PACKAGES=(liblept5 libtesseract4 tesseract-ocr tesseract-ocr-eng)

if [ -x "$DEST/usr/bin/tesseract" ]; then
    echo "Tesseract already vendored at $DEST"
    exit 0
fi

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

APT_OPTS=(
    -o "Dir::State::Lists=$TMP/lists"
    -o "Dir::Cache=$TMP/cache"
    -o "Dir::Cache::archives=$TMP/archives"
)

echo "Refreshing package lists into $TMP"
mkdir -p "$TMP/lists/partial" "$TMP/cache/archives/partial" "$TMP/downloads"
if ! apt-get "${APT_OPTS[@]}" -qq update; then
    echo "WARNING: could not refresh package lists; OCR will be unavailable" >&2
    exit 0
fi

cd "$TMP/downloads" || exit 0
echo "Downloading ${PACKAGES[*]}"
if ! apt-get "${APT_OPTS[@]}" download "${PACKAGES[@]}"; then
    echo "WARNING: could not download Tesseract packages; OCR will be unavailable" >&2
    exit 0
fi

mkdir -p "$DEST"
for package in "$TMP"/downloads/*.deb; do
    echo "Unpacking $(basename "$package")"
    if ! dpkg-deb -x "$package" "$DEST"; then
        echo "WARNING: failed to unpack $(basename "$package")" >&2
        exit 0
    fi
done

if [ ! -x "$DEST/usr/bin/tesseract" ]; then
    echo "WARNING: tesseract binary missing after unpacking; OCR will be unavailable" >&2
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
if . "$DEST/env.sh" && tesseract --version >/dev/null 2>&1; then
    echo "Tesseract installed: $(tesseract --version 2>&1 | head -1)"
else
    echo "WARNING: vendored tesseract did not start; OCR will be unavailable" >&2
fi

exit 0
