# Halika — Decisions Log

## 2026-12-02 — Step 0 bootstrap approach

- **Decision:** Use FastAPI static serving + lightweight string replacement rendering for static HTML pages.
- **Reason:** Meets Step 0 quickly with zero template dependency and no build step.
- **Alternatives rejected:**
  - Jinja templates now: adds complexity before needed.
  - Frontend framework: conflicts with MVP lightweight scope.

## 2026-12-02 — Test dependency placement

- **Decision:** Include `pytest` in `requirements.txt`.
- **Reason:** Step verifications require runnable tests in local/dev environment.
- **Alternatives rejected:**
  - Separate dev requirements file now: extra setup overhead for MVP.

## 2026-12-02 — Add httpx2 for FastAPI TestClient

- **Decision:** Add `httpx2` to `requirements.txt`.
- **Reason:** `starlette.testclient` in this environment requires `httpx2` for tests to run.
- **Alternatives rejected:**
  - Writing custom integration client without TestClient: unnecessary overhead.

## 2026-12-02 — QR decode verification fallback

- **Decision:** Add human task `H2.1` for one camera-based QR decode check.
- **Reason:** No local QR decode CLI/tool is installed in this environment.
- **Alternatives rejected:**
  - Adding a new decoder dependency just for verification: extra complexity outside MVP core.

## 2026-12-02 — Deployment artifact choice

- **Decision:** Add a simple `Dockerfile` in Step 5.
- **Reason:** Satisfies deploy/start requirement with a portable default.
- **Alternatives rejected:**
  - Only documenting a start command: less reproducible than containerized startup.

## 2026-12-02 — Multi-event architecture upgrade

- **Decision:** Move event identity and event details to DB (`events` table) and route by path (`/e/{slug}`).
- **Reason:** Required for one-app multi-event operation (Luma-style behavior).
- **Alternatives rejected:**
  - One deployment per event using only `.env`: simpler but not centralized.

## 2026-12-02 — Organizer auth model

- **Decision:** Implement email/password organizer auth with signed HttpOnly cookie session.
- **Reason:** Matches requested option and avoids third-party auth dependency.
- **Alternatives rejected:**
  - Magic link login: depends heavily on mail delivery for sign-in.
  - OAuth-only: adds external provider setup overhead.

## 2026-12-02 — Event-scoped QR payload

- **Decision:** Change QR payload format to `HALIKA:<event_id>:<attendee_id>.<sig>`.
- **Reason:** Prevents cross-event ticket reuse and enables strict event validation.
- **Alternatives rejected:**
  - Keep attendee-only payload: cannot safely separate events at check-in.

## 2026-12-03 — Luma-style UX refresh

- **Decision:** Shift UI from strict monochrome MVP styling to a clean, minimal, rounded, soft-card interface inspired by Luma.
- **Reason:** Explicit user request to prioritize modern UX polish and focused flows.
- **Alternatives rejected:**
  - Keep old black/white MVP style: does not satisfy current UX goal.

## 2026-12-03 — Auth flow assumptions

- **Decision:** Implement email/password login + sign-up now, with optional Google sign-in shown as disabled "coming soon" control.
- **Reason:** Meets "email plus optional Google sign-in" while avoiding external OAuth setup blockers.
- **Alternatives rejected:**
  - Blocking release on OAuth integration: adds external config requirements immediately.

## 2026-12-03 — Cover image handling

- **Decision:** Use cover image URL input (no file upload pipeline).
- **Reason:** Keeps implementation lightweight while enabling visual event cards and preview.
- **Alternatives rejected:**
  - Direct file uploads/storage service: heavier backend/storage scope.

## 2026-12-03 — Per-event check-in PIN in create flow

- **Decision:** Keep per-event PIN requirement; auto-generate a 6-digit PIN if not provided by create payload.
- **Reason:** Preserves secure check-in behavior without increasing form complexity.
- **Alternatives rejected:**
  - Removing PIN from event model: weakens check-in protection.

## 2026-12-03 — UX rework: one page per event, instant ticket, manage page

- **Decision:** Registration moves inline onto `/e/<slug>`. A successful registration opens an on-screen ticket (`/e/<slug>/ticket/<id>`). Each event gets an organizer **Manage** page (`/manage/<slug>`) with Overview (share link, stats, check-in PIN), Guests (search, manual check-in, CSV) and Edit. Check-in verifies the PIN up front, skips it for the signed-in host, and adds a search-by-name fallback.
- **Reason:** The old flow had three pages for guests, never showed the ticket, hid the check-in PIN from organizers, and had no guest list.
- **Also:** Capacity is enforced on the server. The attendees API checks ownership. PIN storage is per event. The visual system was replaced (see root `DESIGN.md`; `mds/DESIGN.md` is superseded).
- **Alternatives rejected:** A separate registration page (an extra click with no benefit). Email-only tickets (they fail when mail is slow or lands in spam).
