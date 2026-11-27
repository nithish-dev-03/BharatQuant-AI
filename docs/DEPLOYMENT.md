# Deployment, Security & Backup Guide

## Full Stack Docker Compose

```bash
cp .env.example .env
# Edit .env for your environment (set APP_ACCESS_TOKEN if exposing remotely)
docker compose up --build -d
docker compose exec backend uv run alembic upgrade head
```

## Security Checklist for Remote Access

1. **Do not expose PostgreSQL (`5433`) or Redis (`6379`) publicly.** Bind only to `127.0.0.1` (already configured in `docker-compose.yml`).
2. **Place a TLS reverse proxy (Nginx / Caddy / Cloudflare Tunnel)** in front of the frontend and backend using HTTPS.
3. **Set `APP_ACCESS_TOKEN`** in `.env` for single-owner Bearer authentication on mutating/admin routes.
4. **Never commit `.env`** or put provider keys inside `VITE_*` variables.

## Database Backup & Restore

### Backup PostgreSQL
```bash
docker compose exec -T postgres pg_dump -U market_ai -d market_ai > backup_$(date +%Y%m%d_%H%M%S).sql
```

### Restore PostgreSQL
```bash
cat backup_YYYYMMDD_HHMMSS.sql | docker compose exec -T postgres psql -U market_ai -d market_ai
```
