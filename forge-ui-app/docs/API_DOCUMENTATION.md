# Forge IP Portfolio — API Documentation

Base URL (local dev): `http://localhost:8000/api/`
All request/response bodies are JSON unless noted otherwise.

## Authentication

Every endpoint except those explicitly marked **Public** requires a JWT
access token in the `Authorization` header:

```
Authorization: Bearer <access_token>
```

Access tokens are obtained from `POST /api/token/` and are short-lived;
use `POST /api/token/refresh/` with the refresh token to get a new one
without forcing a re-login.

### `POST /api/register/` — Public
Creates a regular (non-admin) client account.

Request:
```json
{ "username": "jane", "password": "StrongPass!123", "email": "jane@example.com" }
```
Response `201`: `{ "id": 4, "username": "jane" }`

### `POST /api/token/` — Public
Login. Drop-in replacement for a standard JWT login endpoint, with a
built-in TOTP 2FA challenge.

Request: `{ "username": "jane", "password": "...", "otp": "123456" }` (`otp` omitted unless 2FA is enabled)

Responses:
- `200`: `{ "access": "...", "refresh": "..." }`
- `401` with `{ "detail": "...", "twoFactorRequired": true }` — account has 2FA enabled and no/invalid code was supplied
- `401` — wrong username/password
- Throttled at `5/min` per IP (`LOGIN_THROTTLE_RATE`) against brute-force guessing.

### `POST /api/token/refresh/` — Public
Request: `{ "refresh": "..." }` → Response: `{ "access": "..." }`

### `POST /api/2fa/setup/`
Generates a new TOTP secret (not yet enabled). Response:
`{ "secret": "BASE32SECRET", "provisioningUri": "otpauth://..." }`
Render `provisioningUri` as a QR code for an authenticator app.

### `POST /api/2fa/verify/`
Request: `{ "otp": "123456" }`. Confirms the code against the pending
secret and flips 2FA on. Response: `{ "is2FAEnabled": true }`

### `POST /api/2fa/disable/`
Request: `{ "password": "..." }` (re-confirms identity). Response:
`{ "is2FAEnabled": false }`

### `GET /api/me/`
Returns the logged-in account's identity/role so the frontend can
show/hide admin-only controls.

---

## IP assets

`IPAsset` fields (as returned by the API — camelCase, matching the
frontend's data shape):

| Field | Type | Notes |
|---|---|---|
| `id` | string | Public asset id, e.g. `IP-1001` |
| `title` | string | |
| `type` | string | `Patent`, `Trademark`, `Copyright`, `Trade Secret`, `Design`, `Driving Licence`, `Domain Name` |
| `status` | string | `Granted`, `Registered`, `Pending`, `Under Review`, `Expired`, `Abandoned` |
| `jurisdiction` | string | |
| `applicationNumber` | string | optional |
| `owner` | string | free-text owner label |
| `uploadedBy` | string, read-only | username of the uploading account |
| `filingDate` / `registrationDate` / `expiryDate` | date (`YYYY-MM-DD`), nullable | |
| `description` | string | |
| `document` | file, write-only | accepted on upload; never echoed back — see document tokens below |
| `hasDocument` | bool, read-only | |
| `expiryReminderSentAt` | datetime, read-only | |

### `GET /api/assets/`
List. Admin accounts see every asset; other accounts see only assets
they uploaded.

### `POST /api/assets/`
Create (upload). `owner_user` is always set server-side to the caller —
it cannot be set via the request body. Accepts `multipart/form-data` if
a `document` file is attached.

### `GET /api/assets/{id}/`
Retrieve one asset (`{id}` is the `IP-xxxx` asset id, not the numeric
PK). Returns `404` (not `403`) if the asset exists but isn't visible to
the caller, to avoid confirming which ids exist.

### `PUT` / `PATCH /api/assets/{id}/`
Admin-only. Non-admin accounts get `403`, including on their own
uploads.

### `DELETE /api/assets/{id}/`
Admin-only.

### `GET /api/assets/{id}/document-token/`
Issues a signed, 60-second token for viewing this asset's attached
document. Response: `{ "token": "...", "expiresIn": 60 }`. The frontend
opens `GET /api/assets/{id}/document/?token=...` directly (no auth
header needed — the token itself is the credential, and it's
re-validated against current ownership on redemption).

### `GET /api/assets/{id}/comments/`
Thread of comments for one asset (owner or admin only).

### `POST /api/assets/{id}/comments/`
Body: `{ "body": "..." }`. Notifies the other party (owner → admins, or
admin → owner).

### `POST /api/assets/bulk/`
Body: `{ "action": "archive" | "reassign", "ids": ["IP-1001", ...], "value": <userId for reassign> }`
- `archive`: sets status to `Abandoned` on the caller's own assets (or any asset, if admin).
- `reassign`: admin-only — sets `owner_user` to the given user id.

### `POST /api/assets/send-expiry-reminders/`
Admin-only manual trigger for the 3-day expiry email reminder (the same
logic also runs daily via the `send_expiry_reminders` management
command). Response: `{ "sentCount": N, "sentAssets": [...] }`

---

## Notifications

- `GET /api/notifications/` — the caller's notification feed.
- `POST /api/notifications/` — (see view for exact body; used for mark-all-read style actions)
- `GET/PATCH/DELETE /api/notifications/{id}/` — single notification.

## Document access audit log (admin only)

- `GET /api/document-access-logs/` — most recent 200 access events across all accounts.
- `GET /api/document-access-logs/export/` — same data as a downloadable Excel file.

## Account data (GDPR-style)

- `GET /api/account/data-export/` — downloads a JSON file of the caller's own assets, comments, and notifications.
- `POST /api/account/request-deletion/` — flags the account for deletion review (does not delete anything automatically); notifies every admin.

## Forge Assistant

- `POST /api/assistant/` — Body: `{ "question": "...", "history": [...] }`. Answers are grounded in the caller's own visible assets/notifications. Returns `configured: false` gracefully if `ANTHROPIC_API_KEY` isn't set, rather than erroring. Throttled at `20/min` per account.

## Contact form

- `POST /api/contact/` — Public. Body: `{ "name": "...", "email": "...", "message": "..." }`
- `GET /api/contact/` — Admin-only, lists all submissions.

---

## Error format

DRF's default error shape is used throughout: `{ "detail": "..." }` for
single errors, or `{ "field_name": ["message"] }` for validation errors.
Standard HTTP status codes apply: `400` validation, `401` not
authenticated / bad credentials, `403` authenticated but not permitted,
`404` not found (or not visible to the caller), `429` throttled.

## Rate limits

| Scope | Rate | Purpose |
|---|---|---|
| Anonymous requests | 100/hour | general abuse prevention |
| Authenticated requests | 1000/hour | general abuse prevention |
| Login (`/api/token/`) | 5/min per IP | brute-force protection |
| Assistant (`/api/assistant/`) | 20/min per account | cost/abuse control |

## Pagination, filtering, sorting

The current `IPAssetViewSet` returns the full (RBAC-scoped) list without
server-side pagination — the frontend paginates/sorts/filters client-side
over that list. If the number of assets per account grows large enough
to matter, add DRF's `PageNumberPagination` to `IPAssetViewSet` and
`django_filter`'s `DjangoFilterBackend` for server-side `?type=` /
`?status=` / `?jurisdiction=` filtering — the serializer's field names
already match what the frontend expects, so this is additive.
