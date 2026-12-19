"""ProofFlow environment doctor: verifies local toolchain, config, and MCP syntax."""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def check(label: str, ok: bool, detail: str = "") -> bool:
    status = "OK" if ok else "WARN"
    print(f"[{status}] {label}" + (f" — {detail}" if detail else ""))
    return ok


def main() -> int:
    print("ProofFlow Doctor")
    print("=" * 40)
    critical_ok = True

    py_ok = sys.version_info >= (3, 12)
    critical_ok &= check("Python >= 3.12", py_ok, f"{sys.version.split()[0]}")
    critical_ok &= check("node", shutil.which("node") is not None, shutil.which("node") or "missing")
    check("docker (for Compose stack)", shutil.which("docker") is not None, shutil.which("docker") or "not installed (local SQLite mode available)")
    check("uv", shutil.which("uv") is not None, shutil.which("uv") or "optional; pip/venv works")
    check("pnpm", shutil.which("pnpm") is not None, shutil.which("pnpm") or "optional; npm works")

    env_example = ROOT / ".env.example"
    env_file = ROOT / ".env"
    critical_ok &= check(".env.example present", env_example.exists())
    check(".env present", env_file.exists(), "copy from .env.example if missing")

    mcp_path = ROOT / ".agents" / "mcp_config.json"
    if mcp_path.exists():
        try:
            data = json.loads(mcp_path.read_text(encoding="utf-8"))
            servers = list(data.get("mcpServers", {}).keys())
            check("MCP config valid JSON", True, f"servers={servers}")
        except json.JSONDecodeError as exc:
            critical_ok &= check("MCP config valid JSON", False, str(exc))
    else:
        critical_ok &= check("MCP config present", False)

    rules_dir = ROOT / ".agents" / "rules"
    if rules_dir.exists():
        bad_rules = []
        for rule in sorted(rules_dir.glob("*.md")):
            text = rule.read_text(encoding="utf-8")
            if not (text.startswith("---") and "trigger:" in text.split("---", 2)[1]):
                bad_rules.append(rule.name)
        critical_ok &= check("Agent rules frontmatter", not bad_rules, f"invalid={bad_rules}" if bad_rules else "all valid")

    print("=" * 40)
    return 0 if critical_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
