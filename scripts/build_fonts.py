"""Build the static Bold Noto fonts committed under hooklab_core/assets/fonts (reproducible).

Google Fonts now ships Noto Sans only as variable fonts (2 MB for Latin). FFmpeg drawtext renders a
variable font at its default (Regular) instance, and the file is too big for our large-file hook,
so we pin the upstream commit, verify checksums and cut a static Bold instance with fontTools.

Run: uv run --with fonttools python scripts/build_fonts.py
The fonts are licensed under the SIL Open Font License 1.1 (hooklab_core/assets/fonts/OFL.txt).
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
import urllib.request
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "packages" / "hooklab_core" / "src" / "hooklab_core" / "assets" / "fonts"
COMMIT = "1179807583d55291a13604e30b6affd988d08bb4"  # google/fonts main, checked 2026-12-09
BASE = f"https://raw.githubusercontent.com/google/fonts/{COMMIT}/ofl"
SOURCES = {
    "NotoSans-Bold.ttf": (
        f"{BASE}/notosans/NotoSans%5Bwdth,wght%5D.ttf",
        "bfb7bb691513f12e734dc346c03a03f784912432d7e3fa8e56efcf906fe86b3d",
    ),
    "NotoSansDevanagari-Bold.ttf": (
        f"{BASE}/notosansdevanagari/NotoSansDevanagari%5Bwdth,wght%5D.ttf",
        "14ec4af41f27482216d1c2229f417ff9b1425e1babb014e57d1d40d03229853e",
    ),
}
LICENSE_URL = f"{BASE}/notosans/OFL.txt"


def fetch(url: str, dest: Path) -> Path:
    if not url.startswith("https://raw.githubusercontent.com/"):
        raise ValueError(f"unexpected font source: {url}")
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310 (https host checked)
        dest.write_bytes(response.read())
    return dest


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, (url, sha256) in SOURCES.items():
            source = fetch(url, Path(tmp) / f"{name}.vf")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            if digest != sha256:
                print(f"checksum mismatch for {url}: {digest}", file=sys.stderr)
                return 1
            font = TTFont(source)
            static = instantiateVariableFont(font, {"wght": 700, "wdth": 100}, updateFontNames=True)
            static.save(OUT / name)
            print(f"wrote {name}: {(OUT / name).stat().st_size} bytes")
        fetch(LICENSE_URL, OUT / "OFL.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
