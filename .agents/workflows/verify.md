# /verify
1. Run `make check` (backend lint, types, unit/integration tests, migrations check, OpenAPI drift check, web typecheck, lint, build).
2. Run `make e2e` against the running stack with `demo` seed data.
3. Report any failures clearly with root causes.
