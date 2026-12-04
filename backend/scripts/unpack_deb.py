"""Extract a .deb archive without dpkg.

The build host may have apt (to download packages) but no dpkg-deb, so this
falls back to the .deb format itself: an `ar` archive holding control.tar.* and
data.tar.*. Pure standard library, no extra dependencies.
"""

from __future__ import annotations

import io
import sys
import tarfile
from pathlib import Path

AR_MAGIC = b"!<arch>\n"


def _members(data: bytes):
    if not data.startswith(AR_MAGIC):
        raise ValueError("not an ar archive")
    offset = len(AR_MAGIC)
    while offset + 60 <= len(data):
        header = data[offset : offset + 60]
        name = header[:16].decode("utf-8", "replace").strip().rstrip("/")
        try:
            size = int(header[48:58].decode("utf-8", "replace").strip())
        except ValueError:
            return
        body_start = offset + 60
        yield name, data[body_start : body_start + size]
        offset = body_start + size + (size % 2)


def extract(deb_path: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    payload = deb_path.read_bytes()
    for name, body in _members(payload):
        if not name.startswith("data.tar"):
            continue
        with tarfile.open(fileobj=io.BytesIO(body)) as archive:
            archive.extractall(destination, filter="data")
        return
    raise ValueError(f"no data.tar member found in {deb_path.name}")


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: unpack_deb.py <package.deb> <destination>", file=sys.stderr)
        return 2
    try:
        extract(Path(sys.argv[1]), Path(sys.argv[2]))
    except Exception as exc:  # noqa: BLE001 - surfaced to the build log
        print(f"unpack failed for {sys.argv[1]}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
