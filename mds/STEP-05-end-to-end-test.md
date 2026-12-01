# Step 5 — End-to-End Test, Deploy, Handoff

**Goal:** prove the whole flow works in production, and leave the organizer with a one-page guide.
**Needs human:** H5.1–H5.6.

## Tasks

- [ ] Write the final `README.md` (under one page): what Halika is, local setup, `.env` variables, how to run, deploy basics, and event-day checklist.
- [ ] Add either a `Dockerfile` **or** a documented start command for the chosen host. Ensure `halika.db` and `qrcodes/` live on persistent disk.
- [ ] Add `GET /health` check to the host config.
- [ ] Review all pages once against `DESIGN.md`: only black/white/gray, Inter body, Fredoka One headings, no shadows, mobile friendly. Fix any drift.
- [ ] Light smoke test: register 10 fake attendees and confirm all get QR files and `email_status`. Delete fake rows afterwards.
- [ ] Update `HUMAN_TASKS.md` so every item reflects its true status.

> Optional after MVP: QR regeneration startup hook, 50-attendee load test, reset helper scripts, admin/export/resend hardening.

## Verification (production URL)

1. Register 3 people with real inboxes.
2. All 3 emails arrive with a visible QR.
3. Scan each QR on `/checkin` using a real phone: **CHECKED IN**.
4. Scan one again: **ALREADY CHECKED IN**.
5. Restart or redeploy the app; data and QR images are still there.
6. Delete the test rows.

## Final report to the user

Give: production URL, what was verified (with evidence), unticked human tasks, and known limits (SQLite single-instance, SMTP sending limits).
