# Halika — Architecture

## Stack

| Layer | Choice | Why |
|---|---|---|
| Backend | Python 3.11+, FastAPI, Uvicorn | Small, fast, one process |
| Database | SQLite (`halika.db`) | Zero setup, now supports multiple events in one app |
| QR | `qrcode[pil]` | Simple PNG generation |
| Email | `console` (dev) + `smtp` (production) | Minimal and reliable for MVP |
| Frontend | Plain HTML, CSS, vanilla JS served by FastAPI | No build step |
| Scanner | `html5-qrcode` in browser + keyboard scanner input fallback | No app install needed |

Dependencies (`requirements.txt`): `fastapi`, `uvicorn[standard]`, `qrcode[pil]`, `python-dotenv`, `email-validator`.

## Folder layout

```
halika/
  AGENTS.md  DESIGN.md  ARCHITECTURE.md  HUMAN_TASKS.md  STEP-*.md
  README.md
  .env.example
  .gitignore            # .env, halika.db, qrcodes/, outbox/
  requirements.txt
  app/
    main.py             # FastAPI app, routes
    auth.py             # password hashing + session token helpers
    config.py           # loads .env
    db.py               # sqlite connection + schema init
    models.py           # pydantic schemas
    qr.py               # token signing + PNG generation
    mailer.py           # console / smtp sender
    templates/          # email.html
  static/
    index.html          # registration form
    success.html
    checkin.html        # scanner page (PIN protected)
    admin-login.html
    admin-events.html
    admin-attendees.html
    css/halika.css
    js/register.js  js/checkin.js  js/admin-*.js
  qrcodes/              # generated PNGs (gitignored)
  outbox/               # dev emails (gitignored)
  tests/
```

## Data model

Table `events`:

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `uuid4` hex |
| `slug` | TEXT UNIQUE | path key, used in `/e/{slug}` |
| `name` | TEXT NOT NULL | |
| `event_date` | TEXT NOT NULL | |
| `venue` | TEXT NOT NULL | |
| `checkin_pin` | TEXT NOT NULL | per-event check-in PIN |
| `is_published` | INTEGER | 1/0 |
| `created_at` | TEXT | ISO 8601 UTC |

Table `organizers`:

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `uuid4` hex |
| `email` | TEXT UNIQUE | login email |
| `password_hash` | TEXT | PBKDF2 hash |
| `created_at` | TEXT | ISO 8601 UTC |

Table `attendees`:

| Column | Type | Notes |
|---|---|---|
| `id` | TEXT PK | `uuid4` hex, the unique ID |
| `event_id` | TEXT NOT NULL | FK to `events.id` |
| `full_name` | TEXT NOT NULL | |
| `email` | TEXT NOT NULL | lowercase, trimmed |
| `organization` | TEXT NOT NULL | |
| `contact_number` | TEXT NOT NULL | digits, spaces, `+`, `-`, parentheses; 7–20 chars |
| `qr_path` | TEXT | `qrcodes/<id>.png` |
| `email_status` | TEXT | `pending`, `sent`, `failed` |
| `email_error` | TEXT | last error message |
| `created_at` | TEXT | ISO 8601 UTC |
| `checked_in_at` | TEXT NULL | ISO 8601 UTC |
| `checked_in_by` | TEXT NULL | optional device label |

Unique index: `(event_id, email)`.

## QR payload

Format: `HALIKA:<event_id>:<attendee_id>.<sig>` where `sig` = first 16 hex chars of `HMAC-SHA256(SECRET_KEY, event_id + ':' + attendee_id)`.

- The server recomputes the signature on scan. A mismatch means **invalid** (forged or edited QR).
- Never put personal data (name, email, phone) inside the QR.
- Use `hmac.compare_digest` for comparison.

## Endpoints

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/` | none | Redirect to default published event |
| GET | `/e/{slug}` | none | Event registration form |
| POST | `/api/e/{slug}/register` | none | Validate, save, generate QR, queue email |
| GET | `/e/{slug}/success` | none | Event thank-you page |
| GET | `/qr/{id}.png` | none (id is unguessable) | QR image |
| GET | `/e/{slug}/checkin` | PIN prompt in page | Event scanner page |
| POST | `/api/e/{slug}/checkin` | header `X-Halika-Pin` | Body `{payload, device?}`. Returns `{status: ok|already|invalid, ...}` |
| GET | `/admin/login` | none | Organizer login page |
| POST | `/api/admin/login` | none | Organizer login |
| GET | `/admin/events` | cookie session | Create/list events UI |
| POST | `/api/admin/events` | cookie session | Create event |
| GET | `/api/admin/events` | cookie session | List events |
| GET | `/admin/e/{slug}/attendees` | cookie session | Event attendees UI |
| GET | `/api/admin/events/{slug}/attendees` | cookie session | Event attendees JSON |
| GET | `/health` | none | `{ok: true}` |

Registration must not block on email: save and generate the QR first, send the email in a `BackgroundTasks` job, and record `email_status`.

## Environment variables (`.env.example`)

```
BASE_URL=http://localhost:8000
SECRET_KEY=            # long random string; used to sign QR + sessions
EMAIL_MODE=console     # console | smtp
EMAIL_FROM=
EMAIL_FROM_NAME=Halika
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=         # Gmail app password, not the account password
DB_PATH=halika.db
ADMIN_EMAIL=
ADMIN_PASSWORD=

# legacy fallback values for first/default seeded event
EVENT_NAME=
EVENT_DATE=
EVENT_VENUE=
CHECKIN_PIN=
```

## Security basics

- Parameterized SQL only.
- Rate-limit `/api/register` and `/api/checkin` (simple in-memory limiter is fine).
- Escape all user content rendered into HTML or email.
- Reject duplicate emails within the same event with a friendly message.
- Camera access requires **HTTPS** (except on `localhost`). Deployment must provide HTTPS.

## Optional after MVP

- Admin list and CSV export
- Resend endpoint
- SendGrid integration
- QR regenerate CLI for redeploy scenarios
