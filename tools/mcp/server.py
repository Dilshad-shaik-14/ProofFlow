"""Custom `proofflow-dev` MCP server (stdio JSON-RPC, zero external deps required).

Exposes the exact 5 allowlisted tools specified in the ProofFlow architecture PDF:
  1. list_transitions  (read-only)
  2. run_trust_fixture (no DB access, calls pure app.trust)
  3. explain_verdict   (read-only, dev DB)
  4. check_recurrence  (read-only dry run)
  5. seed_dev_db       (refuses unless APP_ENV=dev and DB name ends in _dev or _dev.db)
"""
from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.database import get_session_factory  # noqa: E402
from app.core.settings import get_settings  # noqa: E402
from app.issues.recurrence import find_matching_issue  # noqa: E402
from app.issues.state_machine import list_legal_transitions  # noqa: E402
from app.models.entities import Verification  # noqa: E402
from app.trust import TRUST_FIXTURES, run_named_fixture  # noqa: E402
from sqlalchemy import select  # noqa: E402

TOOLS = [
    {
        "name": "list_transitions",
        "description": "Returns the legal ProofFlow issue state transitions (read-only).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "run_trust_fixture",
        "description": "Runs a named fixture through the pure Trust Engine with no DB access.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fixture_name": {
                    "type": "string",
                    "enum": sorted(TRUST_FIXTURES.keys()),
                }
            },
            "required": ["fixture_name"],
        },
    },
    {
        "name": "explain_verdict",
        "description": "Shows the stored signals, thresholds, and reasons behind a verification ID (read-only).",
        "inputSchema": {
            "type": "object",
            "properties": {"verification_id": {"type": "string"}},
            "required": ["verification_id"],
        },
    },
    {
        "name": "check_recurrence",
        "description": "Dry run: checks which existing issue a new report would link to or reopen.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "latitude": {"type": "number"},
                "longitude": {"type": "number"},
            },
            "required": ["category", "latitude", "longitude"],
        },
    },
    {
        "name": "seed_dev_db",
        "description": "Loads a named seed profile. Refuses unless APP_ENV=dev and DB name ends in _dev / _dev.db.",
        "inputSchema": {
            "type": "object",
            "properties": {"profile": {"type": "string", "enum": ["minimal", "demo"]}},
            "required": ["profile"],
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "list_transitions":
        return {"transitions": list_legal_transitions()}

    if name == "run_trust_fixture":
        return run_named_fixture(str(args["fixture_name"]))

    if name == "explain_verdict":
        vid = str(args["verification_id"])
        with get_session_factory()() as db:
            ver = db.execute(select(Verification).where(Verification.id == vid)).scalar_one_or_none()
            if not ver:
                return {"error": f"Verification '{vid}' not found"}
            return {
                "id": ver.id,
                "claim_id": ver.claim_id,
                "verdict": ver.verdict,
                "verified_subtype": ver.verified_subtype,
                "reasons": ver.reasons,
                "signals": ver.signals,
                "thresholds": ver.thresholds,
                "code_version": ver.code_version,
                "decided_by": ver.decided_by,
            }

    if name == "check_recurrence":
        with get_session_factory()() as db:
            match = find_matching_issue(
                db,
                category=str(args["category"]),
                latitude=float(args["latitude"]),
                longitude=float(args["longitude"]),
                now=datetime.now(UTC),
            )
            if not match:
                return {"matched": False}
            return {
                "matched": True,
                "issue_id": match.issue_id,
                "reference_code": match.reference_code,
                "status": match.status,
                "distance_m": match.distance_m,
                "radius_m": match.radius_m,
                "within_warranty": match.within_warranty,
                "reopen_count": match.reopen_count,
            }

    if name == "seed_dev_db":
        app_env = os.environ.get("APP_ENV", get_settings().app_env)
        db_url = get_settings().database_url
        if app_env != "dev" or not (db_url.endswith("_dev") or db_url.endswith("_dev.db")):
            return {
                "refused": True,
                "reason": "seed_dev_db only runs when APP_ENV=dev and DATABASE_URL ends in _dev or _dev.db",
            }
        from seeds.seed import seed

        return {"seeded": True, **seed(str(args["profile"]))}

    raise ValueError(f"Unknown tool: {name}")


def main() -> None:
    """Minimal MCP stdio JSON-RPC 2.0 server loop."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        req_id = msg.get("id")
        method = msg.get("method")

        if method == "initialize":
            result = {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "proofflow-dev", "version": "0.1.0"},
            }
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "tools/call":
            params = msg.get("params", {})
            tool_name = params.get("name", "")
            tool_args = params.get("arguments", {})
            try:
                output = _call_tool(tool_name, tool_args)
                result = {"content": [{"type": "text", "text": json.dumps(output, indent=2)}]}
            except Exception as exc:
                result = {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                    "isError": True,
                }
        elif method == "notifications/initialized":
            continue
        else:
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue

        if req_id is not None:
            sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result}) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
