# Step 0 — Project Setup

**Goal:** a minimal but runnable Halika app skeleton.
**Needs human:** H0.1, H0.2, H0.3 (see `HUMAN_TASKS.md`).

## Tasks

- [ ] Create the folder layout from `ARCHITECTURE.md`.
- [ ] Create `requirements.txt`, `.gitignore`, and `.env.example` (MVP variables only).
- [ ] Create a virtual environment and install requirements.
- [ ] `app/config.py`: load `.env`, expose typed settings.
- [ ] `app/db.py`: create the `attendees` table on startup if it does not exist.
- [ ] `app/main.py`: FastAPI app, mount `/static`, `GET /health`, `GET /` serving a placeholder `index.html`.
- [ ] `static/css/halika.css`: implement the full design tokens, font imports, and base components from `DESIGN.md` (inputs, buttons, error, result card, table). Later steps reuse it.
- [ ] Write a short `README.md` skeleton with run command: `uvicorn app.main:app --reload`.
- [ ] `git init` and first commit.
- [ ] Add any human task you discover to `HUMAN_TASKS.md`.

## Verification

1. `uvicorn app.main:app --reload` starts without errors.
2. `curl localhost:8000/health` returns `{"ok": true}`.
3. Opening `/` shows the word **Halika** in Fredoka One on a white page, with body text in Inter. Confirm in browser dev tools (Computed → font-family).
4. `halika.db` exists and `sqlite3 halika.db ".schema attendees"` shows the table.

Report the real outputs of 2 and 4.
