# Step 2 — Database and QR Code Generation (Backend)

**Goal:** every new registration automatically gets a unique, tamper-proof QR code image.
**Needs human:** H0.3 (`SECRET_KEY` set in `.env`).
**Trigger:** inside `POST /api/register`, right after the row is inserted (no polling or external trigger needed, since the backend is the entry point).

## Tasks

- [ ] `app/qr.py`:
  - `sign(id) -> str`: first 16 hex chars of `HMAC-SHA256(SECRET_KEY, id)`.
  - `make_payload(id) -> str`: `HALIKA:<id>.<sig>`.
  - `parse_payload(text) -> id | None`: strips whitespace, checks prefix and format, verifies signature with `hmac.compare_digest`. Returns `None` if invalid.
  - `generate_png(id) -> path`: build the QR with `qrcode` (error correction `M`, `box_size=10`, `border=4`, black on white), save to `qrcodes/<id>.png`, return the path.
- [ ] Call `generate_png` in `/api/register`, store `qr_path` on the row. If generation fails, roll back the insert and return 500 (never leave a registrant without a QR).
- [ ] `GET /qr/{id}.png`: serve the file, 404 if missing. Validate that `id` is 32 hex chars to prevent path traversal.
- [ ] `tests/test_qr.py`: signature round trip, tampered id fails, tampered sig fails, wrong prefix fails, PNG exists and is a valid image, two registrations give two different files.

> Optional after MVP: add `python -m app.qr regenerate` to rebuild missing files after redeploy.

## Verification

1. Run a test submission through the form.
2. Confirm `qrcodes/<id>.png` exists and `ls qrcodes` shows one file per attendee.
3. Open `/qr/<id>.png` in the browser: a black and white QR with a clear margin.
4. Decode it with any phone camera or `python -c "..."` using a decoder if available (otherwise the human scans it: add to `HUMAN_TASKS.md` as a quick check). The decoded text must equal `HALIKA:<id>.<sig>` and `parse_payload` must return the id.
5. Edit one character of the payload and confirm `parse_payload` returns `None`.
6. Submit two different attendees and confirm two different QR files and different payloads.
7. `pytest` passes.

Report the file listing and test output.
