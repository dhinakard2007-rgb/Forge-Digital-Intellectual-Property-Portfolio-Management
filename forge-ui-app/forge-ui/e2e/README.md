# E2E tests — setup notes

Most of `public-pages.spec.js` runs against the app with no setup beyond
`npm install` + `npx playwright install` (downloads the browser binaries).

`authenticated-workflow.spec.js` is skipped by default because it needs a
real account to log into. To run it:

1. Start the backend: `python manage.py runserver` (from `forge-backend/`).
2. Seed an admin account once:
   ```bash
   python manage.py createsuperuser --username e2e_admin --email e2e_admin@example.com
   # then set its password when prompted, e.g. ChangeMe!12345
   ```
3. Start the frontend: `npm run dev` (from `forge-ui/`).
4. Run the suite with the flag on:
   ```bash
   RUN_AUTH_E2E=1 E2E_ADMIN_USERNAME=e2e_admin E2E_ADMIN_PASSWORD=ChangeMe!12345 npm run test:e2e
   ```

Kept as an explicit opt-in (rather than auto-seeding from the test file)
so E2E runs never depend on mutating a real database as a side effect of
just running `npm run test:e2e`.
