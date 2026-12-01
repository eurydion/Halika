# Halika — Decisions Log

## 2026-12-02 — Step 0 bootstrap approach

- **Decision:** Use FastAPI static serving + minimal server-rendered placeholder via `FileResponse` for `/`.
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
