# AI Integration, Automation & Analytics Opportunities

Per the requirement sheet's ask to "identify opportunities for AI
integration, automation, analytic." The Forge Assistant (grounded Q&A
over the account's own data) is already implemented; below are further
opportunities, roughly ordered by effort vs. value.

## Already implemented
- **Forge Assistant dock** (`/api/assistant/`) — answers questions
  grounded in the caller's own visible assets and unread notifications,
  with a fixed product-knowledge reference so it never invents features.
- **Automated expiry reminders** — daily management command + on-demand
  admin trigger, idempotent per expiry date.

## Near-term, low-effort
- **Smart asset categorization on upload** — when a document is
  attached without a `type`/`jurisdiction` filled in, send the extracted
  text to the assistant to suggest values, which the user confirms
  rather than the system auto-committing them.
- **Duplicate/near-duplicate detection** — flag when a new asset's title
  and jurisdiction closely match an existing one, to catch accidental
  re-filing.
- **Natural-language search** — let "show me trademarks expiring this
  quarter in the EU" resolve to the existing filter/search UI instead of
  requiring manual filter clicks.

## Medium-term
- **Portfolio health dashboard** — analytics on status distribution,
  upcoming expirations by jurisdiction, and average time-to-registration
  per asset type, using the data already in `IPAsset` (no new AI needed,
  just aggregation + charts — recharts is already a frontend dependency).
- **Risk scoring** — a simple weighted score (days to expiry, missing
  fields, no reminder sent yet) surfaced on the dashboard so admins
  triage without reading every row.
- **OCR + auto-fill from uploaded documents** — for scanned certificates,
  extract application/registration numbers and dates automatically,
  again as a suggestion the user confirms, not an auto-write.

## Longer-term
- **Predictive renewal workflow** — model historical time-to-renewal per
  jurisdiction/type to proactively suggest when to start a renewal
  filing, not just react to the expiry date.
- **Anomaly detection on the audit log** — flag unusual access patterns
  (e.g. a burst of document-token requests from one account) as a
  security signal, building on `DocumentAccessLog`, which already
  records every token issuance/view/denial.

## Guardrails to keep in mind for all of the above
- Any AI-suggested field value should be a *suggestion the user
  confirms*, never an automatic write — consistent with how the
  deletion-request flow already treats destructive/consequential
  actions (flag for human review, don't auto-execute).
- Reuse the existing RBAC scoping (`get_queryset` pattern already used
  throughout `views.py`) for any new AI-powered endpoint, so an
  assistant feature never surfaces another account's data.
