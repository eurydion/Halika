# Halika

Halika is a lightweight event registration + QR ticket + check-in web app (FastAPI + SQLite + vanilla HTML/CSS/JS).

## 1) Local setup

```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
```

Fill `.env`:

- `EVENT_NAME`, `EVENT_DATE`, `EVENT_VENUE`
- `BASE_URL` (local: `http://localhost:8000`)
- `SECRET_KEY` (long random string)
- `CHECKIN_PIN` (6+ digits)
- `EMAIL_MODE` (`console` for local, `smtp` for real sending)
- `EMAIL_FROM`, `EMAIL_FROM_NAME`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`
- `DB_PATH` (default `halika.db`)

## 2) Run

```bash
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Open:

- Registration: `http://localhost:8000/`
- Check-in: `http://localhost:8000/checkin`
- Health: `http://localhost:8000/health`

## 3) Core flow

1. Attendee submits registration form.
2. Server stores attendee, generates signed QR image in `qrcodes/`.
3. Email ticket is sent automatically:
   - `EMAIL_MODE=console`: writes `.eml` + `.html` to `outbox/`
   - `EMAIL_MODE=smtp`: sends through SMTP
4. Staff scans QR on `/checkin`; API returns `ok`, `already`, or `invalid`.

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
- Confirm `/checkin` PIN with staff.
- Keep backup attendee export/printout ready.
- Back up `halika.db` before and after the event.
