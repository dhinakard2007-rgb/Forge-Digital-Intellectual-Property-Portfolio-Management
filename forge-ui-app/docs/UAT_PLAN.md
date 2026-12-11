# User Acceptance Testing (UAT) Plan

Audience: a non-technical stakeholder (or the instructor/reviewer)
walking through the app as a real user would, confirming it satisfies the
requirement sheet from the user's point of view.

## How to run this

1. Start the backend and frontend per `docs/DEPLOYMENT_GUIDE.md` (local dev section).
2. Work through each scenario below in order — several build on state from earlier ones.
3. Record Pass/Fail and any notes in the sign-off table at the end.

## Scenario 1 — Registration & login

| Step | Expected result |
|---|---|
| Go to the Register page, fill in a new username/email/password, accept Terms, submit | Account is created; redirected to log in |
| Log in with the new credentials | Redirected to the Dashboard |
| Log out, then try logging in with a wrong password | Clear error message, no access granted |

## Scenario 2 — Two-factor authentication

| Step | Expected result |
|---|---|
| From Security page, start 2FA setup | QR code / secret shown |
| Scan with an authenticator app, enter the 6-digit code to verify | 2FA marked as enabled |
| Log out, log back in with username/password only | Prompted for an authenticator code, not logged in yet |
| Enter the current code from the app | Login succeeds |
| Return to Security, disable 2FA (re-enter password) | 2FA marked as disabled; next login needs no code |

## Scenario 3 — IP asset lifecycle (regular account)

| Step | Expected result |
|---|---|
| Create a new asset (e.g. a Trademark) with a document attached | Asset appears in "my assets" list |
| Try to edit or delete that asset | Both are blocked — only an admin can edit/delete |
| View the attached document | Opens successfully |
| Add a comment on the asset | Comment appears in the thread |

## Scenario 4 — Admin functions

| Step | Expected result |
|---|---|
| Log in as an admin account | Dashboard shows assets from *all* users, not just the admin's own |
| Edit and then delete another user's asset | Both succeed |
| Use bulk-select to archive several assets, then reassign one to another user | Both actions succeed and reflect immediately in the list |
| Trigger "send expiry reminders" manually | Confirmation shown; any due assets get an email + notification |
| Open the document access audit log | Shows a row for every document view/token-issue/denied event, across all users |
| Export the audit log to Excel | Downloads a valid `.xlsx` file |

## Scenario 5 — Notifications

| Step | Expected result |
|---|---|
| As the non-admin user from Scenario 3, have an admin comment on their asset | A notification appears for the asset owner |
| Open the bell icon | Notification is visible and can be marked read |

## Scenario 6 — Account data rights

| Step | Expected result |
|---|---|
| From Security page, request a data export | Downloads a JSON file containing only that account's own assets/comments/notifications |
| Request account deletion | Confirmation shown; account is *not* immediately deleted (an admin must action it) |

## Scenario 7 — Forge Assistant

| Step | Expected result |
|---|---|
| Open the assistant dock, ask "how do I set up 2FA?" | Answer references the real Security page flow, not an invented feature |
| Ask about a specific asset's expiry | Answer reflects that account's real asset data |

## Sign-off

| Scenario | Pass / Fail | Notes |
|---|---|---|
| 1. Registration & login | | |
| 2. 2FA | | |
| 3. Asset lifecycle | | |
| 4. Admin functions | | |
| 5. Notifications | | |
| 6. Data rights | | |
| 7. Assistant | | |

Tester: ______________________  Date: ______________________
