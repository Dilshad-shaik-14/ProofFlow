"""Export FastAPI OpenAPI schema to web/openapi.json (source of truth for frontend types)."""
from __future__ import annotations

import json
from pathlib import Path

from app.main import app

OUT_PATH = Path(__file__).resolve().parent.parent.parent / "web" / "openapi.json"


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    spec = app.openapi()
    OUT_PATH.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Exported OpenAPI spec to {OUT_PATH}")


if __name__ == "__main__":
    main()
