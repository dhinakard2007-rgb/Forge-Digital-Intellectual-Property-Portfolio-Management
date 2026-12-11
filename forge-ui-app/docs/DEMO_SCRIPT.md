# Live Demonstration Script

Target length: ~10–12 minutes. Have two browser windows ready: one
logged in as a regular ("client") account, one as an admin.

## 1. Intro (30s)
"Forge is a full-stack Digital IP Portfolio Management System — Django
REST API backend, React/Vite frontend — for tracking patents,
trademarks, copyrights, and similar assets through their lifecycle."

## 2. Registration & login (1 min)
- Register a new account live.
- Log in. Point out the role-based dashboard (client view: only their own assets).

## 3. Two-factor authentication (1.5 min)
- Open Security page, start 2FA setup, show the QR/secret.
- Verify with a live code from an authenticator app.
- Log out, log back in — show the OTP challenge step.
- Mention: TOTP is implemented with pure stdlib (no third-party 2FA service dependency).

## 4. Asset lifecycle (2 min)
- Create a new asset (e.g. a Trademark) with a document attached.
- Show it appears immediately, with status/expiry fields.
- Attempt to edit/delete as this non-admin account — show it's blocked.
- Open the document — mention it's served through a signed, 60-second
  token, never a direct file URL, and the file is encrypted at rest.

## 5. Switch to the admin account (2 min)
- Show the dashboard now lists every user's assets.
- Edit and delete an asset to show admin-only permissions.
- Bulk-select several assets → Archive.
- Trigger "send expiry reminders" manually.
- Open the document access audit log — show every token issuance/view/denial is recorded — then export it to Excel.

## 6. Comments & notifications (1 min)
- Post a comment on the client's asset as admin.
- Switch back to the client account, show the notification appeared.

## 7. Data rights (1 min)
- From Security, request a data export (download the JSON) and a deletion request (show it's flagged, not auto-deleted).

## 8. Forge Assistant (1 min)
- Ask the assistant a question about the account's own assets or how to use a feature — show the answer is grounded in real data / real features, not invented.

## 9. Engineering quality, briefly (1 min)
- Mention the test suite (unit/API/security/performance/UI/E2E — see `docs/TEST_REPORT.md`), the Git branching workflow (`docs/GIT_WORKFLOW.md`), and point to the ER diagram / API docs / deployment guide for anyone who wants the details.

## 10. Close (30s)
- Recap: full CRUD + RBAC + 2FA + audit logging + expiry automation + GDPR-style data rights, backed by a documented test suite and deployment path.

## Fallback if live demo breaks

Keep a short screen recording of the same flow as backup, and keep the
`docs/API_DOCUMENTATION.md` open in a tab to answer any endpoint-level
question that comes up.
