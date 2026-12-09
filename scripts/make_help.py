"""Print the Makefile targets and their ``##`` descriptions (works on every OS)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

TARGET = re.compile(r"^([a-zA-Z0-9_-]+):.*?## (.*)$")


def main(makefile: str) -> int:
    for line in Path(makefile).read_text(encoding="utf-8").splitlines():
        match = TARGET.match(line)
        if match:
            print(f"  {match.group(1):<18} {match.group(2)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "Makefile"))
