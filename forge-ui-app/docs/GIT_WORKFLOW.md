# Git Workflow & Branching Strategy

## Branch model

```
main                 always deployable; tagged releases (v1.0.0, ...)
  └── develop        integration branch; where feature branches merge first
        ├── feature/testing         (unit/API/security/performance/E2E test suite)
        └── feature/documentation   (ER diagram, API docs, deployment guide, etc.)
```

- **main** — production-ready only. Never commit directly; only merge from `develop` via a reviewed PR, then tag a release.
- **develop** — integration branch. Feature branches merge here first so they're tested together before a release.
- **feature/&lt;short-name&gt;** — one branch per feature/task, branched from `develop`, merged back via PR, then deleted.
- **hotfix/&lt;short-name&gt;** — branched from `main` for urgent production fixes; merged back into both `main` and `develop`.

This repo's actual history follows exactly this model — see `git log --graph --oneline --all`.

## Commit conventions

Conventional Commits, so history and (optionally) changelog generation stay consistent:

```
<type>(<scope>): <short summary>

<optional longer body>
```

| Type | Use for |
|---|---|
| `feat` | a new feature |
| `fix` | a bug fix |
| `test` | adding/updating tests only |
| `docs` | documentation only |
| `refactor` | code change that isn't a fix or a feature |
| `chore` | tooling, dependencies, config |

Examples:
```
feat(assets): add bulk archive/reassign action
test(security): cover forged document-token rejection
docs(deployment): add Docker Compose option
```

## Pull request checklist

Before requesting review:
- [ ] Branch is up to date with `develop` (`git pull --rebase origin develop`)
- [ ] Relevant tests added/updated and passing locally
- [ ] No secrets, `.env` files, or credentials committed
- [ ] `python manage.py migrate --check` has no pending, un-committed migrations
- [ ] Lint/format clean (frontend: `npm run build` succeeds with no new warnings)
- [ ] PR description explains *what* changed and *why*, and links the relevant requirement/task

## Code review checklist (reviewer)

- [ ] Does the change match its stated intent — no unrelated scope creep?
- [ ] Are RBAC/permission checks preserved for any touched endpoint?
- [ ] Are new endpoints/fields reflected in `docs/API_DOCUMENTATION.md`?
- [ ] Is user input validated server-side (never trust client-supplied ownership/role fields)?
- [ ] Are new dependencies actually necessary, and pinned in `requirements.txt` / `package.json`?
- [ ] Do new tests actually assert something meaningful (not just "it returns 200")?

## Release process

1. Merge all target feature branches into `develop`; confirm the full test suite passes.
2. Open a PR from `develop` → `main`.
3. On merge, tag the release: `git tag -a v1.x.0 -m "Release v1.x.0" && git push origin v1.x.0`.
4. Deploy `main` per `docs/DEPLOYMENT_GUIDE.md`.

## Handling merge conflicts

1. `git checkout feature/your-branch`
2. `git fetch origin && git rebase origin/develop`
3. Resolve conflicts file by file, `git add <file>`, `git rebase --continue`
4. Re-run the test suite locally before force-pushing the rebased branch (`git push --force-with-lease`)
