# Step 4 — On-Site Check-in Scanner (Event Day)

**Goal:** staff scan a QR code and the attendee is marked "Checked In".
**Needs human:** H4.1–H4.4 (devices, HTTPS, real phone test, backup list).
**Approach:** a PIN-protected web page, no app install required.

Input methods:
1. **Camera** (phone/tablet) via `html5-qrcode`.
2. **USB/Bluetooth scanner** in keyboard mode (paste/enter payload).

## Tasks

- [ ] `POST /api/checkin` (header `X-Halika-Pin` using `hmac.compare_digest`): body `{payload, device}`.
  - Parse and verify with `parse_payload`. If invalid, return `{status: "invalid"}`.
  - Look up attendee by id. If not found, return `{status: "invalid"}`.
  - If `checked_in_at` is empty: set UTC timestamp and `checked_in_by`, return `{status: "ok", name, organization, checked_in_at}`.
  - If already checked in: return `{status: "already", name, checked_in_at}` and do not update timestamp.
  - Make update atomic (`UPDATE ... WHERE id=? AND checked_in_at IS NULL`) to prevent double-success race.
- [ ] `static/checkin.html` + `static/js/checkin.js`:
  - PIN screen first; store PIN in `sessionStorage` only.
  - Camera start/stop controls (rear camera default).
  - Always-focused text input for keyboard scanners.
  - Result card styles per `DESIGN.md`: **CHECKED IN**, **ALREADY CHECKED IN**, **INVALID TICKET**.
  - Pause ~2 seconds after result, then resume; dedupe repeated reads within pause window.
  - Optional device label field (e.g., "Door 1").
- [ ] Rate limit wrong-PIN attempts.
- [ ] `tests/test_checkin.py`: success, already checked in, forged payload, unknown id, wrong PIN, concurrent double-scan.

> Optional after MVP: admin list page, CSV export, manual check-in button.

## Verification

1. Register a test attendee (Steps 1–3).
2. Open `/checkin`, enter PIN, scan test QR from email/screen. Must return **CHECKED IN** with correct name.
3. Scan same QR again. Must return **ALREADY CHECKED IN** with unchanged timestamp.
4. Scan altered payload and random QR (e.g., URL QR). Both must return **INVALID TICKET**.
5. Keyboard scanner path: paste payload + Enter, same behavior as camera path.
6. Wrong PIN is rejected.
7. `pytest` passes.
8. **Human:** repeat #2 on a real phone over HTTPS (H4.3), then tick in `HUMAN_TASKS.md`.

Report real results for each check.
