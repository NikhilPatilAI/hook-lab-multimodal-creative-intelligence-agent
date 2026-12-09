"""Regenerate the locked dependency table inside docs/VERSIONS.md from uv.lock.

Only the block between the GENERATED markers is rewritten; the hand maintained sections
(system tools, models, images, CI actions) are left alone.
"""

from __future__ import annotations

import datetime as dt
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BEGIN = "<!-- BEGIN GENERATED: python -->"
END = "<!-- END GENERATED: python -->"
MANIFESTS = [
    ROOT / "pyproject.toml",
    ROOT / "packages" / "hooklab_core" / "pyproject.toml",
    ROOT / "apps" / "api" / "pyproject.toml",
]


def _name(requirement: str) -> str:
    for stop in ("[", ">", "<", "=", "!", "~", ";", " "):
        requirement = requirement.split(stop, 1)[0]
    return requirement.strip().lower().replace("_", "-")


def direct_requirements() -> dict[str, set[str]]:
    """Map each direct requirement to the manifests that declare it."""
    found: dict[str, set[str]] = {}
    for manifest in MANIFESTS:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
        project = data.get("project", {})
        owner = project.get("name", manifest.parent.name)
        requirements = list(project.get("dependencies", []))
        for extra in project.get("optional-dependencies", {}).values():
            requirements.extend(extra)
        for group in data.get("dependency-groups", {}).values():
            requirements.extend(r for r in group if isinstance(r, str))
        for requirement in requirements:
            name = _name(requirement)
            if not name.startswith("hooklab"):
                found.setdefault(name, set()).add(owner)
    return found


def locked_versions() -> dict[str, str]:
    lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    return {pkg["name"]: pkg.get("version", "?") for pkg in lock.get("package", [])}


def render() -> str:
    locked = locked_versions()
    rows = [
        f"| {name} | {locked.get(name, 'not locked')} | {', '.join(sorted(owners))} |"
        for name, owners in sorted(direct_requirements().items())
    ]
    header = [
        f"Locked by `uv.lock`, regenerated {dt.date.today().isoformat()} with `make versions`.",
        "",
        "| Package | Locked version | Declared by |",
        "| --- | --- | --- |",
    ]
    return "\n".join([BEGIN, *header, *rows, END])


def main() -> int:
    target = ROOT / "docs" / "VERSIONS.md"
    text = target.read_text(encoding="utf-8")
    if BEGIN not in text or END not in text:
        print(f"markers missing in {target}", file=sys.stderr)
        return 1
    before, rest = text.split(BEGIN, 1)
    _, after = rest.split(END, 1)
    # Always LF, also on Windows, so the file matches .gitattributes and pre-commit.
    target.write_text(before + render() + after, encoding="utf-8", newline="\n")
    print(f"updated {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
