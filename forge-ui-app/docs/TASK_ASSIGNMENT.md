# Task Assignment Breakdown

Suggested split for a 4–5 person team, mapped to the requirement sheet's
sections. Adjust names/counts to your actual team.

| Area | Owner (assign) | Deliverables |
|---|---|---|
| **Backend core** | Person A | Models, serializers, services, permissions, middleware, business rules (already implemented — review & maintain) |
| **Frontend core** | Person B | React pages/components, routing, state/context, Tailwind styling (already implemented — review & maintain) |
| **Testing — backend** | Person C | `api/tests/` (unit, API/integration, security, performance); `docs/TEST_PLAN.md`, `docs/TEST_REPORT.md` |
| **Testing — frontend & UAT** | Person D | Vitest component tests, Playwright E2E, `docs/UAT_PLAN.md`; coordinates the UAT sign-off session |
| **Version control & deployment** | Person E (or rotate) | Git branching strategy execution, PR reviews, `docs/GIT_WORKFLOW.md`, `docs/DEPLOYMENT_GUIDE.md`, actual deployment |
| **Documentation & presentation** | Shared / Person E | `docs/ER_DIAGRAM.md`, `docs/API_DOCUMENTATION.md`, `docs/DEMO_SCRIPT.md`, `docs/AI_INTEGRATION_OPPORTUNITIES.md`, final slide deck |

## Suggested timeline (2-week sprint example)

| Days | Focus |
|---|---|
| 1–2 | Confirm backend/frontend feature-complete; set up `develop` branch and CI expectations |
| 3–6 | Testing sprint: unit → API/integration → security → performance → UI/E2E, each on its own `feature/` branch |
| 7–8 | Fix issues found by tests; UAT dry run |
| 9 | Documentation pass: ER diagram, API docs, deployment guide finalized |
| 10 | Deploy to a real environment; run the deployment smoke test in `DEPLOYMENT_GUIDE.md` |
| 11 | Formal UAT session using `docs/UAT_PLAN.md`; sign-off |
| 12–13 | Build presentation deck + rehearse demo script |
| 14 | Live demonstration / submission |

## Definition of done (per task)

- [ ] Code merged to `develop` via reviewed PR
- [ ] Relevant automated tests added and passing
- [ ] Relevant doc updated (API doc for endpoint changes, ER diagram for schema changes)
- [ ] No secrets committed
