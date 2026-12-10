"""Write the API's OpenAPI schema to apps/web/openapi.json for the typed web client.

Run it after changing any route or response model: `make openapi`, then `npm run gen:api` in
apps/web. tests/api/test_openapi_export.py fails when the committed file is stale.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from hooklab_api.main import create_app
from hooklab_core.config import Settings

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "apps" / "web" / "openapi.json"


def schema() -> dict[str, Any]:
    app = create_app(Settings(database_url=None, auto_migrate=False))
    return app.openapi()


def render() -> str:
    return json.dumps(schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> int:
    TARGET.write_text(render(), encoding="utf-8", newline="\n")
    print(f"wrote {TARGET.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
