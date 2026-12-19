---
trigger: glob
glob: "web/**"
---
# Frontend Rules
- Consume the API through the generated OpenAPI client in `web/src/api/`.
- Mobile-first design: citizen capture flow must work cleanly on mid-range phones and tolerate offline queues.
- Reject gallery uploads on evidence capture screens; use in-app camera capture with server-issued capture tokens.
- Accessibility: WCAG AA contrast, visible focus states, screen-reader labels on camera/capture controls.
- Never show officer-level public rankings or label disputed claims as "fraud".
