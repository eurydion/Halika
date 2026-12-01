# Halika — Agent Instructions (MVP)

> *Halika* (Tagalog): "come." A lightweight registration + QR ticket + check-in web app.

Read this file first, every session. Then read `DESIGN.md` and `ARCHITECTURE.md`, then execute step files **in order**.

## MVP Goal (must ship first)

1. Attendees submit a registration form (Full Name, Email Address, Organization, Contact Number).
2. Backend stores the entry and generates a unique signed QR image.
3. System automatically emails a confirmation with that QR ticket.
4. Staff scan QR codes at check-in and attendee is marked "Checked In".

## Scope guard (important)

Build the MVP above first. The following are **optional after MVP passes verification**:

- Admin dashboard UX polish
- CSV export and advanced reporting
- Multiple email providers beyond the chosen route
- Resend endpoints, manual override endpoints, load-test tooling
- Docker and deployment automation extras

## Files

| File | Purpose |
|---|---|
| `AGENTS.md` | This file (rules + workflow) |
| `DESIGN.md` | Visual rules (black/white minimalist UI) |
| `ARCHITECTURE.md` | Stack, data model, endpoints, env vars |
| `HUMAN_TASKS.md` | Human-only tasks checklist |
| `STEP-00-setup.md` | Bootstrap the app |
| `STEP-01-registration-form.md` | Registration UI + DB insert |
| `STEP-02-qr-generation.md` | Signed QR generation |
| `STEP-03-email-delivery.md` | Automated email with QR |
| `STEP-04-checkin-scanner.md` | Scanner/check-in flow |
| `STEP-05-end-to-end-test.md` | Final verification + handoff |

## Rules

- **One step at a time.** Do not start a step until the previous step's verification passes.
- **Keep it lightweight.** Python 3.11+, FastAPI, SQLite, plain HTML/CSS/vanilla JS. No frontend framework, no build step, no ORM.
- **Do only what this step needs.** Avoid adding features early.
- **Never hardcode secrets.** Sensitive values stay in `.env`. Commit `.env.example`, never `.env`.
- **Never trust the client.** Validate all inputs on the server.
- **Small commits, clear messages.** One commit per completed step.
- **No invented values.** Event details and sender info come from `.env`.

## Human-in-the-loop protocol

When blocked by external accounts/devices:

1. Continue non-blocked work using safe fallbacks (`EMAIL_MODE=console` etc.).
2. Add/update the item in `HUMAN_TASKS.md` with: what to do, why, exact steps, required `.env` keys, and blocked step.
3. Report clearly: **"Human task needed: <item>"**.
4. Tick a human task only after user confirmation, then run its verification.

## Step workflow

For each step file:

1. Read the file fully.
2. Build from the Tasks checklist.
3. Implement only current-step scope.
4. Run verification and show real outputs.
5. Commit and report: built items, verification results, pending human tasks, next step.

## MVP done criteria

- Test registration creates a DB row.
- QR PNG is generated and decodes to a valid signed payload.
- Confirmation email includes visible QR ticket.
- Check-in scan returns **Checked In** first time, **Already Checked In** on repeat.
- Tampered QR is rejected.
- UI is usable on phone and follows `DESIGN.md`.
