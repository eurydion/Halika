# Halika

Halika is a lightweight multi-event registration + QR ticket + check-in web app (FastAPI + SQLite + vanilla HTML/CSS/JS) with a polished organizer UX.

## 1) Local setup

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Fill `.env`:

- `BASE_URL` (local: `http://localhost:8000`)
- `SECRET_KEY` (long random string)
- `EMAIL_MODE` (`console` for local, `smtp` for real sending)
- `EMAIL_FROM`, `EMAIL_FROM_NAME`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`
- `DB_PATH` (default `halika.db`)
- `ADMIN_EMAIL`, `ADMIN_PASSWORD` (for organizer login)

Optional legacy fallback fields (`EVENT_NAME`, `EVENT_DATE`, `EVENT_VENUE`, `CHECKIN_PIN`) seed a default event if DB is empty.

## 2) Run

```bash
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open:

- Landing: `http://localhost:8000/`
- Login / Sign up: `http://localhost:8000/login`
- Organizer tabs: `http://localhost:8000/events/mine` (also `/events/upcoming`, `/events/past`, `/events/drafts`)
- Create event: `http://localhost:8000/events/new`
- Event registration: `http://localhost:8000/e/<event-slug>`
- Event check-in: `http://localhost:8000/e/<event-slug>/checkin`
- Health: `http://localhost:8000/health`

## 3) Core flow

1. Organizer signs in/up and creates an event with live preview.
2. Event can be saved as draft or published.
3. Attendee submits registration form at `/e/<slug>`.
4. Server stores attendee under that event, generates signed QR image in `qrcodes/`.
5. Email ticket is sent automatically:
   - `EMAIL_MODE=console`: writes `.eml` + `.html` to `outbox/`
   - `EMAIL_MODE=smtp`: sends through SMTP
6. Staff scans QR on `/e/<slug>/checkin`; API returns `ok`, `already`, or `invalid`.

## 4) Deploy basics

- Use HTTPS hosting with persistent disk/volume.
- Persist these paths across restarts: `halika.db`, `qrcodes/`, and optionally `outbox/`.
- Set all `.env` values as platform environment variables.
- Configure health check path: `/health`.

Example start command:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 5) Event-day checklist

- Verify check-in devices and camera permissions.
- Confirm each event's `/e/<slug>/checkin` PIN with staff.
- Keep backup attendee export/printout ready.
- Back up `halika.db` before and after the event.
