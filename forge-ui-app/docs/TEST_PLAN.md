# Test Plan

## Scope

Covers every testing type in the requirement sheet: Unit, API/Integration,
UI, Security, Performance, and User Acceptance.

## 1. Unit testing (backend)

**Location:** `forge-backend/api/tests/test_models.py`, `test_permissions.py`
**Tool:** Django's built-in `TestCase` (unittest-based) — no extra dependency.
**Covers:** `IPAsset` auto-id generation, expiry-reminder-flag reset logic,
model `__str__` methods, ordering; RBAC helper functions (`has_role`,
`get_profile`, `can_view_asset_document`) and the `IsAdminOrOwnerReadOnly`
permission matrix, tested directly against mocked requests/views.
**Run:** `python manage.py test api.tests.test_models api.tests.test_permissions`

## 2. API / integration testing (backend)

**Location:** `test_auth_api.py`, `test_assets_api.py`
**Tool:** DRF's `APIClient`, real HTTP requests against real URLs — including
a real `/api/token/` login rather than a hand-forged JWT, so the actual
auth code path is exercised.
**Covers:** registration, login (with and without 2FA), full TOTP
setup→verify→login-required→disable cycle, asset CRUD + RBAC-scoped
visibility, document-token issuance/logging, comments, bulk archive/reassign.
**Run:** `python manage.py test api.tests.test_auth_api api.tests.test_assets_api`

## 3. UI testing (frontend)

**Component tests — `forge-ui/src/tests/*.test.jsx`**
**Tool:** Vitest + React Testing Library + `@testing-library/user-event`.
**Covers:** `LoginForm` (field rendering, 2FA field appears conditionally,
disabled state during 2FA challenge, error display, submit handling) and
`RegisterForm` (field rendering, Terms/Privacy links, submitting state,
checkbox toggling).
**Run:** `npm test` (from `forge-ui/`, after `npm install`)

**End-to-end tests — `forge-ui/e2e/*.spec.js`**
**Tool:** Playwright.
**Covers:** public page load/navigation (`public-pages.spec.js`, runs with
no setup); authenticated admin workflow — login → dashboard → new-asset
form (`authenticated-workflow.spec.js`, opt-in via `RUN_AUTH_E2E=1` once a
seed account exists — see `e2e/README.md`).
**Run:** `npm run test:e2e` (after `npx playwright install`)

## 4. Security testing (backend)

**Location:** `test_security.py`
**Covers:**
- Ownership escalation attempts (client tries to set `owner_user` on create) — rejected server-side.
- ID enumeration returns `404` (not `403`) for another account's asset, to avoid confirming which ids exist.
- Forged/tampered document tokens rejected.
- A token issued for asset A can't be replayed against asset B.
- Repeated failed logins are throttled (`429`) — brute-force protection.
- Security headers present on every response (`Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`).
- GDPR data export only contains the caller's own data; deletion request is recorded, not auto-executed.

**Run:** `python manage.py test api.tests.test_security`

## 5. Performance testing (backend)

**In-suite checks — `test_performance.py`** (no extra tooling, runs with `manage.py test`):
asset list response time and query-count sanity check for 50 rows;
bulk-archive timing for 30 rows.

**Load testing — `forge-backend/locustfile.py`** (separate, optional tool,
needs `pip install locust` and a running server): simulates concurrent
users registering, logging in, listing assets, and creating assets, to
measure throughput/latency under load. Not run automatically as part of
`manage.py test` — see the file's docstring for usage.

## 6. User Acceptance Testing (UAT)

See `docs/UAT_PLAN.md` for the scripted scenarios and sign-off checklist
covering the requirement sheet's user-facing flows end to end
(registration → login → 2FA → asset lifecycle → document access →
comments → notifications → admin functions → data export/deletion).

## Environment limitation encountered while producing this suite

This sandbox has no network access, so Django/DRF/simplejwt could not be
`pip install`ed here to actually execute `manage.py test`, and Chrome
could not be installed for Playwright or for pre-rendering the Mermaid ER
diagram to a static image. Every test file was written against the real
model/view/serializer/permission code (read directly from source, not
guessed) and syntax-checked with `python -m py_compile`, but has not been
run in this environment. See `docs/TEST_REPORT.md` for exact run
instructions and what to expect once run in an environment with
internet access (e.g. your own machine or CI).
