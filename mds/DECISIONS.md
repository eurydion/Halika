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
