---
trigger: model_decision
description: "When to write unit, integration, and end-to-end tests"
---
# Testing Rules
- Unit tests: Trust Engine pure functions (all 8 required fixtures), state machine transitions, recurrence math, hex-grid normalization.
- Integration tests: full API lifecycle (OTP/login, capture token, upload, claim, trust check, confirm/dispute, review queue, recurrence reopen, RBAC isolation, append-only event protection).
- E2E tests: Playwright flows covering report -> assign -> claim -> verify/flag -> review -> recurrence.
