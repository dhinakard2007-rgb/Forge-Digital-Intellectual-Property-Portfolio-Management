# Test Report

## Summary

| Layer | File(s) | Test count | Status |
|---|---|---|---|
| Unit — models | `api/tests/test_models.py` | 11 | Written, syntax-verified, not executed (see note below) |
| Unit — permissions | `api/tests/test_permissions.py` | 14 | Written, syntax-verified, not executed |
| API — auth/2FA | `api/tests/test_auth_api.py` | 9 | Written, syntax-verified, not executed |
| API — assets/RBAC | `api/tests/test_assets_api.py` | 20 | Written, syntax-verified, not executed |
| Security | `api/tests/test_security.py` | 10 | Written, syntax-verified, not executed |
| Performance (in-suite) | `api/tests/test_performance.py` | 3 | Written, syntax-verified, not executed |
| Performance (load) | `locustfile.py` | — | Written; separate optional tool, needs `pip install locust` |
| UI — components | `forge-ui/src/tests/*.test.jsx` | 11 | Written; needs `npm install` to run |
| UI — E2E | `forge-ui/e2e/*.spec.js` | 6 (2 gated behind `RUN_AUTH_E2E=1`) | Written; needs `npx playwright install` to run |
| **Total** | | **84 automated test cases** | |

## Why "not executed" instead of a pass/fail count

This test suite was produced in a sandboxed environment with **no network
access**. `pip install django djangorestframework djangorestframework-simplejwt
django-cors-headers` failed (`No matching distribution found`), so
`manage.py test` could not actually be run here — there is no Django
installed to run it with. The same applies to Playwright's browser
binaries and Chrome for the Mermaid CLI.

Rather than claim a pass rate that wasn't actually measured, this report
is honest about that limitation. Every test file was written by reading
the real `models.py`, `views.py`, `permissions.py`, `serializers.py`, and
`totp.py` source directly (field names, status codes, and response
shapes were taken from the actual code, not assumed), and passed a
Python syntax check (`python -m py_compile`). What's missing is an actual
run.

## How to get a real pass/fail count

```bash
cd forge-backend
pip install -r requirements.txt
python manage.py test api.tests -v 2
```
This produces standard Django test output — a `.`/`F`/`E` per test and a
final `OK` or a list of failures/tracebacks. Paste that output at the
bottom of this file once run, or attach it as `test_output.txt`.

```bash
cd forge-ui
npm install
npm test               # component tests
npx playwright install
npm run test:e2e       # E2E tests
```

## Known risk areas to watch on first real run

- **Cache-backed throttling** (`test_security.py::LoginThrottleTests`) —
  Django's default local-memory cache is process-local; if tests run
  with `--parallel`, throttle counters may not behave as a single test
  expects. The test calls `cache.clear()` in `setUp`/`tearDown` to reduce
  cross-test interference, but throttle-related tests are the most
  likely to need a tweak on first run.
- **`test_assets_api.py::AssetCreateUpdateDeleteTests::test_authenticated_user_can_create_asset`**
  reads the created asset back via `resp.data['id']` — confirm this
  matches `IPAssetSerializer`'s actual output key (it does, per
  `serializers.py`, but re-verify after any serializer changes).
- **Email-backed reminder tests** rely on Django's console `EMAIL_BACKEND`
  default; if `EMAIL_BACKEND` is overridden in the real environment's
  `.env`, `send_expiry_reminder_email` may behave differently under test.

## Test run log

_(Paste the output of `python manage.py test api.tests -v 2` here after
running it in an environment with the dependencies installed.)_
