---
trigger: always_on
---
# Security Rules
- Never commit secrets, tokens, or real credentials in code or workspace MCP config.
- Never connect to production databases or credentials from local agent sessions.
- Unit and integration tests must never make outbound network calls.
- Strip EXIF GPS from display photo copies; keep originals private with configurable retention.
- Validate uploaded image MIME type, magic bytes, file size, and decoded pixel dimensions.
- Use "consistent with" (not "proves"), "disputed" (not "fraud"), and "estimated" (not "audited spending").
