# Deploying Bill Decoder

The app ships as **one container**: FastAPI serves the API and the built React UI on port 8000. All state (bills, images,
answers) is in one database, so a deployment is *one container + one volume* (SQLite) or *one container + a managed
PostgreSQL*.

## 1. Before you go live: checklist

- [ ] **Rotate any API key that has ever been in a zip, chat or repo.** The original upload contained a real-looking key
      in `.env` and `.env.example`. Treat it as leaked: revoke it at your provider and create a new one.
- [ ] Put the new key in `.env` (or your host's secret manager). Never in git.
- [ ] Set a **spend limit / quota** on the key at the provider. `DAILY_ANALYSIS_CAP` limits uploads, the provider
      quota is your real backstop.
- [ ] Serve over **HTTPS** (the Caddy profile or your host's TLS). The session cookie is marked `Secure` automatically on HTTPS.
- [ ] Confirm the volume is mounted at `/data` and is **backed up**.
- [ ] Open `/api/health`: it must show `"configured": true`.
- [ ] Upload one real bill end to end and ask one question.

## 2. Option A: any server with Docker (recommended)

```bash
git clone <your repo> && cd bill-decoder
cp .env.example .env && nano .env                 # API_KEY, MODEL_PROVIDER, MODEL_NAME
DOMAIN=bills.example.com docker compose --profile https up -d --build
docker compose logs -f app
```

Point the domain's A record at the server first so Caddy can obtain a certificate. Without a domain, run
`docker compose up -d --build` and use `http://localhost:8000` (the port is bound to localhost on purpose).

Update: `git pull && docker compose up -d --build`. Data survives because it lives in the `bill-data` volume.

## 3. Option B: Render

1. Push the repo to GitHub. In Render choose **New → Blueprint** and select it (`render.yaml` is read automatically).
2. Enter `API_KEY` when prompted. The blueprint attaches a 1 GB disk at `/data`; persistent disks need a paid instance.
3. Render health-checks `/api/health` and provides HTTPS.

## 4. Option C: other container hosts (Fly.io, Railway, Cloud Run, ...)

Any host that runs a Dockerfile works. Requirements: expose `$PORT` (default 8000), mount a persistent volume at `/data`
(or set `DATABASE_URL` to a managed PostgreSQL), set the environment variables from `.env.example`, health-check
`/api/health`. **Run a single instance** (see Scaling).

## 5. Configuration reference

All settings are environment variables; `.env.example` documents each one. The ones you will most likely change:

| Variable | Default | Meaning |
|---|---|---|
| `API_KEY`, `MODEL_PROVIDER`, `MODEL_NAME` | none | Model access (required) |
| `DATABASE_URL` | SQLite in `/data` | `postgresql+psycopg://...` for Postgres (build with `WITH_POSTGRES=1`) |
| `RETENTION_DAYS` | 30 | Auto-delete bills after this many days (0 = never) |
| `DAILY_ANALYSIS_CAP` | 300 | Site-wide uploads per rolling 24 h |
| `RATE_LIMIT_PER_MINUTE` | 8 | Uploads + questions per visitor |
| `MAX_BILLS_PER_VISITOR` | 25 | Saved bills per browser |
| `MIN_SECONDS_BETWEEN_CALLS` | 0 | Set ~4.5 on the free Gemini tier, 0 on paid tiers |
| `JOB_WORKERS` | 2 | Bills analysed in parallel |

## 6. Operations

* **Logs:** `docker compose logs -f app`. Provider errors are logged in full on the server; visitors only see a friendly message.
  API keys are scrubbed from error text.
* **Backups (SQLite):** `docker compose exec app python -c "import sqlite3; s=sqlite3.connect('/data/billdecoder.db'); d=sqlite3.connect('/data/backup.db'); s.backup(d)"`
  then copy `backup.db` off the server. For Postgres use your provider's snapshots.
* **Rotating the key:** edit `.env`, then `docker compose up -d`.
* **Stuck analyses:** a bill still `processing` after `STALE_JOB_MINUTES` (10) is marked failed automatically.
* **Deleting a user's data:** they can delete bills in the UI; you can also delete rows from `bills` (images and answers cascade).

## 7. Scaling and known limits

The job queue (a thread pool) and the rate limiter are **in memory**, so run exactly one app process or instance. One
instance comfortably serves a small public site because the real work happens at the model provider. To scale out
you would add a shared queue (Redis/RQ or similar) and a shared rate-limit store, and move to PostgreSQL. That is
deliberately not built yet.

There are no user accounts: a visitor's bills are tied to a browser cookie. Clearing cookies, or switching browsers,
means losing access to earlier bills (they are still deleted after the retention period). Add real sign-in if you need
bills to follow people across devices.
