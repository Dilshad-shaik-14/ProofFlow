# ProofFlow Concept

ProofFlow treats **“closed”** as a claim to verify, not an outcome: it checks that a civic repair was actually done, that the evidence is trustworthy, and whether the repair lasted.

## The four questions ProofFlow answers
1. Was the repair actually completed?
2. Can we trust the evidence?
3. Did the repair last?
4. Is the same problem repeating, here or nearby?

## Users
| Role | Needs | Main screens |
|---|---|---|
| Citizen | Report with proof, see progress, confirm or dispute a repair | `/report`, `/my-issues`, `/issues/[id]` |
| Field officer | Receive assignments, upload repair evidence | `/officer`, `/issues/[id]` |
| Department admin | Review flagged claims, see overdue work and recurrences | `/admin`, `/dashboard`, `/hotspots` |
| Public viewer | See verified, disputed and recurring repairs in an area | `/transparency` |

## Principles
- **Provenance over AI forensics.** Trust comes from how evidence was captured (in-app, geotagged, time-checked), not from guessing whether a photo is fake.
- **AI triages, humans decide.** The system never auto-rejects a repair claim; it flags it with reasons for a reviewer.
- **Everything is an event.** Every state change is written to an append-only log, which is the evidence timeline.
- **Estimates are labeled as estimates.** Costs are authority-reported or configured, never presented as audited spending.
- **No public rankings of individual officers.** Show department-level, contextualized metrics only.
- **Policy is configuration.** Deadlines, warranty windows and thresholds are settings, not hard-coded rules.

## Pilot scope
One ward in India (seeded as Indiranagar Ward 80, Bengaluru), three categories (`pothole`, `drain_blockage`, `streetlight`), one primary launch department (plus a secondary department to verify RBAC isolation).

## Success measures
- Share of repair claims verified by an independent signal.
- Recurrence rate inside the warranty window.
- Dispute rate and median time to resolve a dispute.
- Median time from report to verified closure.

## Product limits (stated openly in the UI)
- A web app cannot prove a photo came from the camera, and GPS can be spoofed. Verdicts say **"consistent with"**, not **"proves"**.
- Closing that gap needs device attestation in a native app later (Play Integrity on Android, App Attest on iOS).
