# Step 3 — Automated Email Delivery (Messaging)

**Goal:** right after registering, the attendee receives a confirmation email with their QR ticket displayed inside it.
**Needs human:** H3.1–H3.4 (SMTP setup), plus H3.5 test inboxes. Build and verify with `EMAIL_MODE=console` first.

## Tasks

- [ ] `app/templates/email.html`: minimal black and white HTML email per the "Email styling" section of `DESIGN.md`. Content: wordmark "Halika", "You're registered, {name}.", event name / date / venue, the QR image centered at 240px, the line "Show this QR code at the door.", and a small gray note with the registration ID. Inline CSS only. Also produce a plain-text alternative.
- [ ] **Embed the QR as an inline CID attachment** (`<img src="cid:qr">`), not as a base64 data URI (Gmail and Outlook block data URIs) and not as a link to `localhost`. Also attach the PNG as `halika-ticket.png` so it can be saved.
- [ ] `app/mailer.py` with one function `send_ticket(attendee)` and two backends chosen by `EMAIL_MODE`:
  - `console`: write the full `.eml` file and the HTML into `outbox/` and print the path.
  - `smtp`: `smtplib` with STARTTLS (Gmail: `smtp.gmail.com:587`, app password).
- [ ] Escape all user values in the template.
- [ ] In `/api/register`, send via `BackgroundTasks` so the response is instant. Update `email_status` to `sent` or `failed` and store `email_error`. Retry once after 5 seconds on failure.
- [ ] Subject: `Your ticket for {EVENT_NAME}`. From: `{EMAIL_FROM_NAME} <{EMAIL_FROM}>`.
- [ ] `tests/test_mailer.py`: console mode produces an email file containing the CID image part; HTML escapes a name like `<b>x</b>`.

> Optional after MVP: add SendGrid backend and a PIN-protected resend endpoint.

## Verification

Phase 1 (no human needed, `EMAIL_MODE=console`):
1. Register a test attendee.
2. Open the generated file in `outbox/` and confirm the HTML renders with the QR visible and the PNG attached.
3. `email_status` in the DB is `sent`.

Phase 2 (after the human sets `EMAIL_MODE=smtp`):
1. Register with a real inbox. The email must arrive within about 1 minute.
2. The QR is visible inside the email body (not only as an attachment) on desktop and on phone.
3. Check Gmail and a second provider; note whether it landed in spam and report it.
4. Scan the QR straight from the email on the screen with a phone. It must decode to the correct payload.
5. Break the credentials on purpose; confirm registration still succeeds and `email_status` becomes `failed` with an error message.

Report the real results. Do not claim Phase 2 passed without the human's confirmation.
