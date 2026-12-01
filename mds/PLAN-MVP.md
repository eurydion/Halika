# Halika MVP Plan (Lightweight)

This plan focuses strictly on the required flow:

1. Registration form
2. QR generation per registration
3. Automated confirmation email with QR
4. On-site QR check-in

## Scope (MVP)

- FastAPI + SQLite + vanilla HTML/CSS/JS
- Single process, no frontend build tooling
- Minimal dependencies and minimal pages

## Out of scope until MVP passes

- Admin dashboard UX, CSV reporting UI
- Multiple email providers
- Advanced operational tooling and load testing

## Milestones

### M0 — Setup
- Bootstrap app, DB schema, health endpoint, base CSS, env loading.
- Exit criteria: app runs; `/health` works; table exists.

### M1 — Registration Form
- Build form with required fields and validations.
- Server validates and stores attendee row; handles duplicate email cleanly.
- Exit criteria: test entry is saved accurately.

### M2 — QR Generation
- Sign attendee ID with HMAC and generate QR PNG.
- Save QR path and expose `/qr/{id}.png`.
- Exit criteria: unique QR file created per attendee; tampering is rejected.

### M3 — Email Delivery
- Send HTML + text confirmation with inline CID QR image.
- `console` mode for local dev; SMTP for real delivery.
- Exit criteria: test inbox receives readable email with visible QR.

### M4 — Check-in Scanner
- PIN-protected check-in page with camera and keyboard input fallback.
- `POST /api/checkin` returns `ok | already | invalid`.
- Exit criteria: first scan checks in attendee; second scan reports already checked in.

### M5 — End-to-End Validation
- Run full dry run from registration through check-in.
- Produce one-page README and handoff notes.
- Exit criteria: 3-person real-world verification on deployed HTTPS URL.

## Acceptance criteria

- Registration creates DB row.
- QR generated and signed; forged payload fails.
- Email includes visible QR in body.
- Check-in status transitions are correct and idempotent.
- Mobile-friendly UI, black/white design rules respected.
