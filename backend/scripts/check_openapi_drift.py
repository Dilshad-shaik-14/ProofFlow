"""Fail if committed web/openapi.json drifts from current FastAPI schema (D14)."""
from __future__ import annotations

import json
from pathlib import Path

from app.main import app

SPEC_PATH = Path(__file__).resolve().parent.parent.parent / "web" / "openapi.json"


def main() -> int:
    if not SPEC_PATH.exists():
        print(f"MISSING: {SPEC_PATH}. Run backend/scripts/export_openapi.py")
        return 1
    expected = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
    actual = SPEC_PATH.read_text(encoding="utf-8")
    if actual != expected:
        print("DRIFT DETECTED: web/openapi.json is out of date. Re-export and regenerate client.")
        return 1
    print("OpenAPI spec matches FastAPI app.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
