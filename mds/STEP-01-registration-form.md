# Step 1 — Registration Form (Frontend)

**Goal:** attendees can submit Full Name, Email, Organization, Contact Number, and the data lands in the database accurately.
**Needs human:** H0.1 (event details for the footer). Nothing else.
**Tool choice:** custom HTML/CSS/JS served by FastAPI (MVP choice; do not switch to Google Forms/Typeform).

## Tasks

- [ ] `static/index.html`: heading "Halika" (wordmark), short line with event name/date/venue from config, then the form. Fields (all required):
  - Full Name (`autocomplete="name"`)
  - Email Address (`type="email"`, `autocomplete="email"`)
  - Organization (`autocomplete="organization"`)
  - Contact Number (`type="tel"`, `autocomplete="tel"`)
- [ ] Style with `halika.css` per `DESIGN.md`. Mobile first.
- [ ] `static/js/register.js`: client-side validation (trim, required, email format, phone pattern), inline errors per field, disable the button and show "Registering…" while submitting, then redirect to `/success`.
- [ ] `app/models.py`: pydantic model with the same rules (name 2–100 chars, email valid and lowercased, organization 1–120, contact 7–20 chars of digits/space/`+`/`-`/parentheses).
- [ ] `POST /api/register`: validate, insert into `attendees` with a new `uuid4` hex id and `created_at`, return `{id, message}`. Leave a clearly marked hook for Step 2 (QR) and Step 3 (email).
- [ ] Duplicate email: return 409 with message "This email is already registered." and show it under the email field.
- [ ] Return 422 field errors in a shape the JS can map to fields.
- [ ] `static/success.html`: "You're in." (Fredoka One), one line telling them a ticket is on its way to their email, and a note to check spam.
- [ ] Add a simple rate limit on the endpoint.
- [ ] `tests/test_register.py`: happy path, missing field, bad email, duplicate email.

## Verification

1. Submit a test entry through the browser: `Test Person / test@example.com / Halika Org / +63 900 000 0000`.
2. Run `sqlite3 halika.db "select id, full_name, email, organization, contact_number, created_at from attendees;"` and confirm each field matches exactly what was typed (trimmed, email lowercased).
3. Submit again with the same email and confirm the friendly duplicate error and no second row.
4. Submit with a blank field and a malformed email; confirm errors show inline and nothing is saved.
5. View on a 375px wide viewport; no horizontal scroll, buttons at least 48px tall.
6. `pytest` passes.

Report the actual SQLite output and test results.
