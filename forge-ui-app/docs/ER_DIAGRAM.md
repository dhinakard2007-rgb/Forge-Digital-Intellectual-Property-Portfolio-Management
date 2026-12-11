# Entity–Relationship Diagram

Source: [`er_diagram.mmd`](./er_diagram.mmd) (Mermaid). Paste it into
https://mermaid.live to view/export a rendered image, or open it directly
in VS Code with the Mermaid preview extension — no local Chrome/network
access was available in this environment to pre-render a PNG/SVG.

## Entities

| Entity | Purpose |
|---|---|
| **User** (Django built-in) | Login identity: username, password hash, email, `is_staff`/`is_superuser` flags used for the admin role shortcut. |
| **UserProfile** | 1:1 extension of User — RBAC role, TOTP 2FA secret/flag, inactivity timestamp, GDPR consent/deletion fields. |
| **IPAsset** | Core record: a patent, trademark, copyright, trade secret, design, licence, or domain name, with lifecycle dates (filing/registration/expiry), status, and an optional encrypted document. |
| **DocumentAccessLog** | Audit trail — one row per token issuance/view/denial against an asset's document. |
| **Notification** | Per-user bell-icon feed item (expiry reminder, comment, document access, system message). |
| **Comment** | Threaded discussion on a single asset. |
| **ContactMessage** | Public "Contact us" form submissions — not linked to a User. |

## Relationships

- A **User** has exactly one **UserProfile** (1:1).
- A **User** owns zero or more **IPAsset** rows via `owner_user` (1:N). Ownership is set server-side at creation time and never accepted from the client.
- Every **DocumentAccessLog** row references the **IPAsset** whose document was touched and (nullable) the **User** who touched it — nullable so a log entry survives if the user is later deleted (`on_delete=SET_NULL`).
- **Notification** rows belong to a **User** and optionally reference the **IPAsset** that triggered them.
- **Comment** rows belong to both a **User** (author) and an **IPAsset** (subject).
- **ContactMessage** is standalone — no foreign keys, since the submitter isn't necessarily a registered account.

## Design notes

- `IPAsset.asset_id` is a human-facing identifier (`IP-1001`, `IP-1002`, ...), auto-assigned in `save()` and used as the API's lookup field instead of the numeric PK — kept separate from PK so it can be safely displayed/shared.
- `expiry_reminder_sent_at` is deliberately cleared whenever `expiry_date` changes, so editing an asset's expiry re-arms the reminder rather than silently suppressing a future one.
- `document` is stored encrypted at rest (see `api/crypto.py`) and is never exposed via a direct media URL — only through the short-lived signed-token flow (`AssetDocumentView`), which is why there's no FK from a "Document" entity of its own; it's a field on `IPAsset`, not a separate table.
