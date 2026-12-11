# Forge backend

Django + Django REST Framework API for the Forge frontend. Provides JWT
login and full CRUD for IP assets, matching the data shape the React app
already expects.

## Setup

```bash
cd forge-backend
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

pip install -r requirements.txt

python manage.py makemigrations api
python manage.py migrate
python manage.py seed_assets     # creates admin/admin123 + member/member123 + 11 demo IP assets
python manage.py runserver
```

Server runs at http://localhost:8000. CORS is pre-configured to allow
requests from the Vite dev server at http://localhost:5173.

## Roles & access control

- **admin / admin123** (superuser) — can see every IP asset from every
  account, and can create, edit, and delete any of them.
- **member / member123** (regular account) — can only see the assets
  *it* uploaded (not other users' assets), and can upload new ones, but
  cannot edit or delete anything — editing/deleting is admin-only.
- Every uploaded document (patents, trademarks, driving licences, etc.)
  is private to the uploading account; an admin can see every account's
  uploads. See "Secure document viewing" below for exactly how that's
  enforced.

`GET /api/me/` (requires auth) returns `{ "username", "email", "isAdmin" }`
so the frontend knows which UI to show.

## Secure document viewing

Uploaded files are **not** served as plain static URLs — there is no
`/media/...` route at all (see `backend/urls.py`). A permanent link would
mean anyone who ever saw or intercepted that URL could open the document
forever, regardless of login state. Instead:

1. `GET /api/assets/{id}/document-token/` (JWT required) — checks the
   requesting account owns the asset (or is admin), then returns a
   cryptographically signed token valid for 60 seconds.
2. `GET /api/assets/{id}/document/?token=...` — no JWT header needed
   (this is the URL actually opened in a browser tab); the signed,
   time-limited token is itself the credential. Ownership/admin status is
   re-checked on every redemption, not just when the token was issued.

Every token issue, successful view, and denied attempt is written to the
`DocumentAccessLog` table — visible to admins at
`GET /api/document-access-logs/`.

## IP asset expiry email reminders

- Every asset owner automatically gets an email **3 days before** that
  asset's `expiry_date`, plus a matching row in the bell-icon notification
  feed. It never sends twice for the same expiry — `IPAsset.expiry_reminder_sent_at`
  tracks that, and is cleared automatically if `expiry_date` is later changed.
- `POST /api/assets/send-expiry-reminders/` — admin-only manual trigger,
  handy for testing from the UI.
- `python manage.py send_expiry_reminders` — the same logic as a
  management command, meant to be scheduled to run once a day (cron or
  Celery beat) in production.
- Email delivery is controlled by the `EMAIL_BACKEND`/`EMAIL_HOST_*`/
  `DEFAULT_FROM_EMAIL` settings in `backend/settings.py`. By default it
  uses Django's console backend, which just prints the email to the
  terminal — so the feature works with zero setup in dev. Point
  `EMAIL_BACKEND` at `django.core.mail.backends.smtp.EmailBackend` (and
  set the `EMAIL_HOST_*` env vars) to send real emails in production.

## Driving Licence asset type

`Driving Licence` is now a selectable asset `type` alongside Patent,
Trademark, Copyright, Trade Secret, and Design — same upload flow, same
private/admin-visibility rules, same secure document viewer.

## Login

```
POST /api/token/
{ "username": "admin", "password": "admin123" }

-> { "access": "<jwt>", "refresh": "<jwt>" }
```

Refresh with `POST /api/token/refresh/` and `{ "refresh": "<jwt>" }`.

Send the access token on every asset request:
```
Authorization: Bearer <access token>
```

## IP asset endpoints (all require the Authorization header above)

| Method | URL                  | Action        |
|--------|----------------------|---------------|
| GET    | /api/assets/         | List all      |
| POST   | /api/assets/         | Create        |
| GET    | /api/assets/{id}/    | Retrieve one  |
| PUT    | /api/assets/{id}/    | Full update   |
| PATCH  | /api/assets/{id}/    | Partial update|
| DELETE | /api/assets/{id}/    | Delete        |

`{id}` is the asset's public id, e.g. `IP-1001` — matches what the
frontend already uses as its `id` field.

JSON shape (matches `src/data/sampleAssets.js` on the frontend exactly):

```json
{
  "id": "IP-1001",
  "title": "Adaptive Load-Balancing Method for Distributed Caches",
  "type": "Patent",
  "status": "Granted",
  "jurisdiction": "United States (USPTO)",
  "applicationNumber": "US17/812,004",
  "owner": "Forge Technologies Inc.",
  "filingDate": "2022-03-14",
  "registrationDate": "2024-01-09",
  "expiryDate": "2038-01-01",
  "description": "..."
}
```

## Contact form endpoint (public, no auth)

```
POST /api/contact/
{ "name": "...", "email": "...", "message": "..." }
```

## Admin panel

```bash
python manage.py createsuperuser   # optional, admin/admin123 already works
```
Visit http://localhost:8000/admin/ and log in with `admin` / `admin123`
to view and edit assets through Django's built-in admin UI — handy for a
live demo alongside the React frontend.

## Connecting the React frontend

Replace the two demo-only spots in the frontend:

**1. Login** — in `src/context/AuthContext.jsx`, swap the hardcoded check for:
```js
const res = await fetch('http://localhost:8000/api/token/', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ username, password }),
});
if (res.ok) {
  const data = await res.json();
  localStorage.setItem('forge_access', data.access);
  localStorage.setItem('forge_refresh', data.refresh);
  setUser({ username });
  return true;
}
return false;
```

**2. Assets** — in `src/context/AssetsContext.jsx`, replace the
`localStorage`-backed state with `fetch` calls to `/api/assets/`,
sending `Authorization: Bearer <token>` from `localStorage.getItem('forge_access')`
on every request.

Both endpoints are already shaped to match the frontend's existing
fields one-to-one, so no data remapping should be needed.
