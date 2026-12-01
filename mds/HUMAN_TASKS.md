# Halika — Human Tasks

Things only a person can do. The agent keeps this file up to date: it adds details, and the human ticks the boxes (or tells the agent "done"). The agent must not tick a box that depends on an external account until the human confirms.

Legend: **Blocks** = what cannot be fully verified until this is done.

## Before Step 0 — Project basics

- [ ] **H0.1 Decide event details.** Event name, date, venue. Put them in `.env` (`EVENT_NAME`, `EVENT_DATE`, `EVENT_VENUE`). *Blocks: Step 1 footer, Step 3 email text.*
- [ ] **H0.2 Install Python 3.11+ and Git** on your machine. Check with `python --version` and `git --version`.
- [ ] **H0.3 Create `.env`.** Copy `.env.example` to `.env`. Generate `SECRET_KEY` with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Choose a `CHECKIN_PIN` (6+ digits). *Blocks: Step 2.*
- [ ] **H0.4 Set admin login credentials.** In `.env`, set `ADMIN_EMAIL` and `ADMIN_PASSWORD` for organizer access (`/admin/login`). *Blocks: multi-event admin setup.*

## Step 3 — Email (MVP route)

- [ ] **H3.1** Use (or create) a Gmail account for the event.
- [ ] **H3.2** Turn on 2-Step Verification: Google Account → Security → 2-Step Verification.
- [ ] **H3.3** Create an App Password: Google Account → Security → App passwords. Name it "Halika". Copy the 16-character password.
- [ ] **H3.4** In `.env` set `EMAIL_MODE=smtp`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM` (same Gmail address).

- [ ] **H3.5 Have a real test inbox ready** (ideally one Gmail and one Outlook/Yahoo) to confirm the QR displays correctly and the email does not land in spam. *Blocks: Step 3 verification.*

## Step 2 — QR decode quick check

- [ ] **H2.1 Confirm camera decode once.** Open a generated `/qr/<id>.png` on screen and scan with a phone camera. Confirm decoded text starts with `HALIKA:` and contains `<id>.<sig>`. *Why:* local CLI decoder is not installed here. *Blocks:* Step 2 full decode verification.

Optional after MVP:
- [ ] **H3.O1 (Optional)** Set up SendGrid for higher deliverability/volume. Add `SENDGRID_API_KEY`, verify sender/domain, and switch `EMAIL_MODE` only after SMTP baseline is proven.

## Step 4 — Check-in devices

- [ ] **H4.1 Pick check-in devices.** Phones or tablets with a working rear camera, or a USB barcode scanner that can read QR codes (2D scanner, keyboard mode) plus a laptop.
- [ ] **H4.2 Make sure scanning is on HTTPS.** Phone cameras only work on `https://` pages. Deploy first (see H5.1) or use a tunnel for testing.
- [ ] **H4.3 Test on a real phone.** Open `<BASE_URL>/checkin`, enter the PIN, allow camera permission, scan a test ticket.
- [ ] **H4.4 Print 2 backup lists** (from a CSV/export file generated before event day) in case of no internet at the venue.

## Step 5 — Deploy and event day

- [ ] **H5.1 Choose hosting with HTTPS and a persistent disk** (SQLite and QR files must survive restarts). Options: Render (with disk), Railway (with volume), Fly.io (with volume), or a small VPS with Caddy/Nginx. Set all `.env` values as environment variables there.
- [ ] **H5.2 Set `BASE_URL`** to the final public URL.
- [ ] **H5.3 Run the full test on production** with 3 real people/emails.
- [ ] **H5.4 Brief the door staff.** Share the `/checkin` URL and PIN. Explain the three results: Checked In, Already Checked In, Invalid.
- [ ] **H5.5 Back up the database** before the event and again right after (`halika.db` and a CSV attendee export file, if available).
- [ ] **H5.6 Charge devices and bring power banks.**
