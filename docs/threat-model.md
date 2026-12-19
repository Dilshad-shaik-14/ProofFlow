# ProofFlow Threat Model & Security Controls

## Key threats & mitigations
1. **Abuse of capture tokens** (replay, sharing, hoarding):
   - Tokens are server-issued, cryptographically random, single-use (`used_at` atomically stamped), bound to `user_id`, `purpose`, and `issue_id`, and expire quickly (`CAPTURE_TOKEN_TTL_SECONDS`, default 600s).
   - Missing, expired, mismatched, or reused tokens immediately yield a `suspicious` verdict with reason.
2. **OTP SMS pumping & brute force**:
   - Rate limiting on OTP requests per phone and per client IP.
   - OTP codes stored hashed (HMAC-SHA256), 5-minute TTL, max 5 verification attempts.
   - Monthly cost cap documented for SMS provider prior to production.
3. **Fake/malicious file uploads**:
   - Strict MIME allowlist (`image/jpeg`, `image/png`, `image/webp`) + magic-byte validation.
   - Size cap (default 10 MB) and decoded pixel dimension cap (`MAX_IMAGE_PIXELS` decompression bomb protection).
   - Uploaded bytes re-encoded via Pillow into privacy-processed display copies (strips EXIF GPS, camera serials, and any embedded payloads).
4. **Cross-role & cross-department access**:
   - RBAC checked on every route (`citizen`, `officer`, `admin`).
   - Officers are restricted strictly to their assigned `department_id`.
   - Citizens can only confirm/dispute issues they reported and view non-sensitive status timelines.
5. **Cookie CSRF & CORS**:
   - Auth JWT stored in `httpOnly`, `SameSite=Lax` cookie (`Secure` in staging/prod).
   - State-changing requests require a matching CSRF token (`X-CSRF-Token` header vs `pf_csrf` cookie) when authenticated via cookie.
   - Strict CORS allowlist configured via `ALLOWED_ORIGINS`.
6. **Stolen officer accounts**:
   - Short-lived JWTs, Argon2id password hashes, accountable actor ID on every event, appeal path for disputed `suspicious` verdicts.
7. **Tampering with evidence history**:
   - `events` table enforces append-only via database triggers (`BEFORE UPDATE`, `BEFORE DELETE` raise errors) and application role grants (`INSERT, SELECT` only in PostgreSQL).
   - Corrections are always appended as new events.
8. **Privacy & DPDP Act 2023 considerations (confirm with counsel before pilot)**:
   - Explicit consent notice shown before OTP sign-in and report submission.
   - Retention period stored in `policies` (configurable per category/department).
   - Display photos have EXIF GPS stripped; raw originals are kept in private storage separately from public-facing copies.
   - Data residency: configure S3 bucket in an India region (`ap-south-1` / `ap-south-2`) for production.
   - Note: Confirm DPDP consent text, takedown route, and retention schedule with legal counsel prior to public pilot.
9. **Secret rotation procedure**:
   - Rotate `JWT_SECRET` (triggers re-login), `S3_ACCESS_KEY`/`S3_SECRET_KEY`, and GitHub tokens every 90 days or immediately on suspected exposure.
