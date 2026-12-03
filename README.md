<div align="center">

# halika

**Event pages, QR tickets and door check-in in one small, self-hosted web app.**

*Halika* means “come” in Tagalog.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Vanilla JS](https://img.shields.io/badge/Frontend-HTML%20%2B%20CSS%20%2B%20vanilla%20JS-F7DF1E)
![Tests](https://img.shields.io/badge/tests-26%20passing-2ea44f)

</div>

![Halika landing page](docs/screenshots/p01-landing.png)

An organizer creates an event, shares one link, and watches registrations come in. Guests register in under a minute, with no account, and get a signed QR ticket right away on screen and by email. On event day, any phone becomes the door scanner.

The flow is inspired by [Luma](https://luma.com) and kept simple on purpose: **one event page, one form, one ticket, one scanner.**

---

## Contents

- [Features](#features)
- [How it works](#how-it-works)
- [Screenshots](#screenshots)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Pages and API](#pages-and-api)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Deployment](#deployment)
- [Security notes](#security-notes)
- [Author](#author)

## Features

### For participants
- **One page per event:** cover, date, place, spots left and the registration form, all in one place.
- **No account needed:** four fields (full name, email, organization, contact number).
- **Instant ticket:** the QR ticket appears right after registering, with *Add to calendar* (`.ics`) and *Save or print*.
- **Email backup:** the same QR is emailed with an *Open ticket* link.
- **Clear limits:** duplicate emails, full events and past events get friendly messages instead of errors.

### For organizers
- **Email and password account** with a timeline dashboard (Upcoming, Drafts, Past).
- **Create an event** with a live cover preview, six cover colors or your own image link, an optional capacity, and publish or save as draft.
- **Manage page per event:**
  - **Overview:** share link with a Copy button, registered and checked-in counts, and the door **check-in PIN**.
  - **Guests:** search, manual check-in or undo, and **CSV export**.
  - **Edit event:** change details, publish or unpublish, archive, delete.

### At the door
- **Works on any phone browser** with the camera; nothing to install.
- **Full-screen results** you can read at arm's length: **Checked in** (green), **Already checked in** (amber, with time and station), **Not a valid ticket** (red).
- **PIN for volunteers:** the signed-in host skips the PIN.
- **Fallbacks:** search guests by name, or use a USB scanner in keyboard mode.
- **Live counter** (`12 / 40 in`) and an optional station name per device.

## How it works

![Process flow](docs/screenshots/x00-flow.png)

1. The organizer creates and publishes an event. Halika generates a link (`/e/<slug>`) and a 6-digit check-in PIN.
2. A participant registers. The server validates the data, checks capacity and duplicates, saves the attendee, and generates a QR code.
3. The QR contains `HALIKA:<event_id>:<attendee_id>.<signature>`, where the signature is an **HMAC-SHA256** made with the server's secret key. No personal data is stored in the code.
4. The ticket email is sent by a **background task** (one retry), so registration never waits on the mail server.
5. At the door, the scanner sends the code and PIN to the API. The server checks the signature and the event, then marks the attendee with an **atomic update**, so two phones scanning the same ticket can't both get “Checked in”.

## Screenshots

| Event page (mobile) | Instant ticket | Door scanner result |
|---|---|---|
| ![Event page](docs/screenshots/p04-event-page-mobile.png) | ![Ticket](docs/screenshots/p07-ticket-mobile.png) | ![Checked in](docs/screenshots/d03-checked-in.png) |

| Organizer overview | Guest list |
|---|---|
| ![Overview](docs/screenshots/o07-overview.png) | ![Guests](docs/screenshots/o08-guests.png) |

More in [`docs/screenshots`](docs/screenshots).

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11+, [FastAPI](https://fastapi.tiangolo.com), Uvicorn |
| Database | SQLite (no ORM, parameterized SQL) |
| Auth | PBKDF2-SHA256 password hashes, HMAC-signed HttpOnly session cookie |
| Tickets | `qrcode` + Pillow, HMAC-SHA256 signed payloads |
| Email | SMTP (e.g. Gmail app password) or `console` mode that writes `.eml` files |
| Scanner | [`html5-qrcode`](https://github.com/mebjas/html5-qrcode) in the browser |
| Frontend | Plain HTML, CSS and vanilla JS; no build step. Self-hosted fonts (Bricolage Grotesque, Hanken Grotesk) |
| Tests | pytest + FastAPI `TestClient` |

## Getting started

**Requirements:** Python 3.11 or newer.

```bash
git clone https://github.com/eurydion/Halika.git
cd Halika

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Generate a secret key and put it in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Run the app:

```bash
uvicorn app.main:app --reload
```

Open <http://localhost:8000>, click **Create event**, and sign up. With `EMAIL_MODE=console` (the default), ticket emails are written to `outbox/` instead of being sent.

> Phone cameras only work on **HTTPS** pages (or `localhost`). To test the scanner on a real phone, deploy it or use a tunnel such as `ngrok` or `cloudflared`.

## Configuration

All settings come from environment variables (or `.env`):

| Variable | Default | Description |
|---|---|---|
| `BASE_URL` | `http://localhost:8000` | Public URL, used in share links and emails. Use `https://…` in production (also enables secure cookies). |
| `SECRET_KEY` | *(required)* | Long random string. Signs QR tickets and sessions. **Changing it makes existing tickets invalid.** |
| `EMAIL_MODE` | `console` | `console` writes emails to `outbox/`, `smtp` sends them. |
| `EMAIL_FROM`, `EMAIL_FROM_NAME` | | Sender address and display name. |
| `SMTP_HOST`, `SMTP_PORT` | `smtp.gmail.com`, `587` | SMTP server (STARTTLS). |
| `SMTP_USER`, `SMTP_PASSWORD` | | SMTP login. For Gmail, use an [App Password](https://myaccount.google.com/apppasswords). |
| `DB_PATH` | `halika.db` | SQLite file location. |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | | Optional: creates an organizer account on startup. |
| `EVENT_NAME`, `EVENT_DATE`, `EVENT_VENUE`, `CHECKIN_PIN` | | Optional legacy values used to seed a default event in an empty database. |

## Pages and API

<details>
<summary><b>Pages</b></summary>

| Path | Who | Purpose |
|---|---|---|
| `/` | Everyone | Landing page with upcoming events |
| `/discover` | Everyone | All upcoming public events |
| `/e/{slug}` | Everyone | Event page and registration form |
| `/e/{slug}/ticket/{attendee_id}` | Guest | QR ticket |
| `/e/{slug}/calendar.ics` | Guest | Calendar file |
| `/e/{slug}/checkin` | Host and door staff | Scanner (PIN, or host session) |
| `/login` | Organizer | Sign in / create account |
| `/events/{upcoming,drafts,past}` | Organizer | Dashboard |
| `/events/new` | Organizer | Create event |
| `/manage/{slug}` | Organizer (owner) | Overview, Guests, Edit |
| `/health` | Ops | Health check |

</details>

<details>
<summary><b>JSON API</b></summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/discover` | none | Upcoming published events |
| `POST` | `/api/e/{slug}/register` | none | Register; returns `ticket_url` |
| `POST` | `/api/e/{slug}/checkin/verify` | PIN or owner | Check PIN, get counts |
| `POST` | `/api/e/{slug}/checkin` | PIN or owner | Body `{payload}` or `{attendee_id}`; returns `ok`, `already` or `invalid` |
| `GET` | `/api/e/{slug}/checkin/guests?q=` | PIN or owner | Search guests at the door |
| `POST` | `/api/auth/signup`, `/api/auth/login`, `/api/auth/logout` | none | Organizer auth |
| `GET` | `/api/events?tab=` | session | Organizer's events and tab counts |
| `POST` | `/api/events` | session | Create event |
| `GET` | `/api/events/{slug}/manage` | owner | Event, stats, PIN, share URL |
| `PATCH` | `/api/events/{slug}` | owner | Update details or status |
| `POST` | `/api/events/{slug}/archive` | owner | Archive |
| `DELETE` | `/api/events/{slug}` | owner | Delete event and registrations |
| `GET` | `/api/events/{slug}/guests` | owner | Guest list |
| `GET` | `/api/events/{slug}/guests.csv` | owner | CSV export |
| `POST` / `DELETE` | `/api/events/{slug}/guests/{id}/checkin` | owner | Manual check-in / undo |

The PIN is sent in the `X-Halika-Pin` header.

</details>

## Project structure

```
app/
  main.py            routes, pages and API
  db.py              SQLite schema and migrations
  auth.py            password hashing and session tokens
  qr.py              QR payload signing and PNG generation
  mailer.py          console / SMTP email
  models.py          registration validation (Pydantic)
  rate_limit.py      in-memory rate limiter
  templates/email.html
static/
  *.html             pages (server fills {{PLACEHOLDERS}})
  css/halika.css     design system
  js/                page scripts (halika.js = shared helpers)
  fonts/ img/        self-hosted fonts, icon sprite
tests/               pytest suite
docs/screenshots/    screenshots used in this README
mds/                 original build plan, architecture and decisions log
PRODUCT.md           product brief
DESIGN.md            design system
```

## Testing

```bash
pytest -q
```

The suite covers registration validation, duplicates and capacity, QR signing and tamper detection, check-in (first scan, repeat scan, forged and cross-event codes, wrong PIN, concurrent double scans), organizer ownership checks, door PIN and search, manual check-in and undo, CSV export, and draft visibility.

## Deployment

- Use **HTTPS** (required for phone cameras) and set `BASE_URL` to the public URL.
- Keep `halika.db` and `qrcodes/` on a **persistent disk**.
- Health check: `GET /health`.
- A `Dockerfile` is included:

```bash
docker build -t halika .
docker run -p 8000:8000 --env-file .env \
  -v halika-data:/app/data -e DB_PATH=/app/data/halika.db \
  -v halika-qr:/app/qrcodes \
  halika
```

**Event-day checklist:** test one ticket on the real door phone, share the scanner link and PIN with staff, export the guest list as a backup, and back up `halika.db` before and after.

## Security notes

- QR codes are signed with HMAC-SHA256 and checked with constant-time comparison. Edited or forged codes, and tickets from other events, are rejected.
- QR codes contain only IDs, never names, emails or phone numbers.
- Passwords are hashed with PBKDF2-SHA256 (120k iterations, per-user salt).
- Guest data endpoints check event ownership.
- Registration, login and wrong-PIN attempts are rate-limited.
- All SQL is parameterized, and all user content is escaped in HTML and email.
- `.env`, the database, generated QR codes and the email outbox are git-ignored.

## Author

**Kirby P. David** · BSIT 3-4
Built as a project for **System Integration**.
