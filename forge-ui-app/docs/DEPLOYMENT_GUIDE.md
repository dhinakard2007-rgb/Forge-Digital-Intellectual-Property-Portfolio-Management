# Deployment Guide

This app is two independently-deployable pieces:
- **forge-backend** — Django + DRF API (SQLite by default; swap to Postgres for production)
- **forge-ui** — React/Vite static frontend

## 1. Environment variables (backend)

Create `forge-backend/.env` (never commit this file) from the template:

```bash
cp forge-backend/.env.example forge-backend/.env
```

| Variable | Purpose | Production guidance |
|---|---|---|
| `SECRET_KEY` | Django signing key | generate a real random value; never reuse the demo default |
| `DEBUG` | Django debug mode | `False` in production |
| `ALLOWED_HOSTS` | comma-separated | your real domain(s) |
| `CORS_ALLOW_ALL` | wide-open CORS | `False` in production |
| `CORS_ALLOWED_ORIGINS` | comma-separated | your real frontend origin(s) |
| `DOCUMENT_ENCRYPTION_KEY` | Fernet key for documents at rest | generate with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and never rotate without a migration plan — rotating invalidates previously-encrypted files |
| `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` | HTTPS enforcement | turn on once serving over HTTPS |
| `EMAIL_BACKEND`, `EMAIL_HOST*` | expiry-reminder emails | point at real SMTP (SES/SendGrid/Mailgun) |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Forge Assistant dock | optional — app works without it |
| `INACTIVITY_TIMEOUT_MINUTES` | forced re-login after N idle minutes | `0` disables (default) |

## 2. Database

Ships with SQLite for zero-setup local dev. For any real deployment, switch to Postgres:

```python
# backend/settings.py
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': os.environ['DB_NAME'],
        'USER': os.environ['DB_USER'],
        'PASSWORD': os.environ['DB_PASSWORD'],
        'HOST': os.environ['DB_HOST'],
        'PORT': os.environ.get('DB_PORT', '5432'),
    }
}
```
Then: `pip install psycopg[binary]`, add it to `requirements.txt`, run `python manage.py migrate`.

## 3. Local development

```bash
# Backend
cd forge-backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver

# Frontend (separate terminal)
cd forge-ui
npm install
npm run dev
```
Frontend defaults to calling `http://localhost:8000` — confirm/adjust via `forge-ui/.env` (see `.env.example` if present, or `src/api/client.js`'s base URL).

## 4. Production build (frontend)

```bash
cd forge-ui
npm install
npm run build       # outputs static files to forge-ui/dist/
```
`dist/` is a static site — serve it from any static host (see options below) or from the Django app itself via `whitenoise` if you'd rather ship one deployable unit.

## 5. Platform options

### Option A — Render / Railway / Fly.io (simplest, recommended for a course/demo deployment)
1. Push the repo to GitHub.
2. Create a **Web Service** from `forge-backend/`, using the included `Procfile` (`gunicorn backend.wsgi`).
3. Set the environment variables from step 1 in the platform's dashboard.
4. Add a managed Postgres addon; set `DB_*` env vars accordingly.
5. Create a **Static Site** from `forge-ui/`, build command `npm run build`, publish directory `dist`.
6. Set `CORS_ALLOWED_ORIGINS` on the backend to the static site's URL, and point the frontend's API base URL at the backend's URL.

### Option B — Docker Compose (self-hosted / any VPS)
```yaml
# docker-compose.yml (repo root)
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: forge
      POSTGRES_USER: forge
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes: [pgdata:/var/lib/postgresql/data]

  backend:
    build: ./forge-backend
    env_file: ./forge-backend/.env
    depends_on: [db]
    command: >
      sh -c "python manage.py migrate &&
             gunicorn backend.wsgi:application --bind 0.0.0.0:8000"
    ports: ["8000:8000"]

  frontend:
    build: ./forge-ui
    ports: ["80:80"]

volumes:
  pgdata:
```
Add a simple `Dockerfile` to each folder (Python slim + `pip install -r requirements.txt` for the backend; `node:20 as build` → `npm run build` → `nginx:alpine` serving `dist/` for the frontend).

### Option C — AWS (EC2 + RDS + S3/CloudFront)
- Backend: EC2 (or Elastic Beanstalk) running gunicorn behind nginx, or containerized on ECS.
- Database: RDS Postgres.
- Frontend: build artifacts uploaded to S3, served via CloudFront.
- Uploaded documents: point `DEFAULT_FILE_STORAGE` at `django-storages` + S3 instead of local `MEDIA_ROOT` for multi-instance deployments (local disk storage doesn't survive autoscaling / redeploys).

## 6. Static & media files in production

- `python manage.py collectstatic` before deploying, and serve `STATIC_ROOT` via nginx/whitenoise/CDN.
- `MEDIA_ROOT` (encrypted IP documents) should move to object storage (S3, GCS, etc.) once running more than one backend instance, since local disk isn't shared across instances and isn't durable across redeploys.

## 7. Scheduled jobs

The expiry-reminder email logic also needs to run daily in production
(it currently runs on-demand via the admin-only API action, or manually):
```bash
python manage.py send_expiry_reminders
```
Schedule it with cron, a platform's built-in scheduled-job feature (Render Cron Jobs, Railway Cron, etc.), or Celery beat if you introduce a task queue later.

## 8. Health checks / smoke test after deploying

1. `GET /api/me/` with no token → expect `401` (confirms the API is up and auth is enforced).
2. Register a test account, log in, confirm a JWT comes back.
3. Create an asset, confirm it appears in `GET /api/assets/`.
4. Load the frontend, confirm it can reach the backend (no CORS errors in the browser console).
5. Confirm `Content-Security-Policy` and other security headers are present (`curl -I`).

## 9. Rollback

Keep the previous build/image tagged and ready to redeploy; run
`python manage.py migrate <app> <previous_migration_name>` only if a
rolled-back release also needs its schema reverted — most releases here
are additive and don't require this.
