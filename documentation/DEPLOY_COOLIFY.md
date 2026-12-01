# Deploying on existing Coolify (do not reinstall Coolify)
1. Push this repo to Git. In Coolify: New Resource -> Docker Compose -> select the repo.
2. Set env vars from `.env.example` in Coolify (generate real secrets; never commit).
3. Assign your domain to `backend` only (port 8000). Leave postgres/redis without domains or ports.
4. Deploy, then run migrations once from the backend container:
   `DATABASE_URL=<owner url> alembic upgrade head`
5. Create a separate low-privilege app role (no BYPASSRLS, not table owner) and use it as DATABASE_URL.
6. Verify: GET /health returns ok; GET /metrics without token returns 401.
