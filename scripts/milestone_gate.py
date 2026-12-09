"""Fail loudly for a make target whose milestone has not been built yet.

An unbuilt target must never exit 0: CI or a script calling it would think it worked.
"""

from __future__ import annotations

import sys

EXIT_NOT_BUILT = 2


def main(argv: list[str]) -> int:
    milestone, target = [*argv, "M?", "this target"][:2]
    print(
        f"'make {target}' is not built yet: it lands in milestone {milestone}. "
        "See PLAN.md for the current state.",
        file=sys.stderr,
    )
    return EXIT_NOT_BUILT


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
