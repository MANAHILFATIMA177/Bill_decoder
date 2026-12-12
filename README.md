<div align="center">

# Utility Bill Decoder

**Snap a photo of your electricity bill. Get every charge explained in plain language, checked for mistakes, and ready to question.**

K-Electric · LESCO · IESCO  ·  React + TypeScript  ·  FastAPI  ·  Gemini / Claude / GPT

[Try it in 60 seconds](#try-it-in-60-seconds-no-api-key) · [Features](#features) · [How it works](#how-it-works) · [Deploy](#deploy) · [API](#api)

<img src="docs/screenshots/overview.png" alt="Bill overview: meter reading, amount to pay, insights, charges and usage chart" width="860">

</div>

---

## Why this exists

Pakistani electricity bills are dense: tariff slabs, fuel adjustments, quarterly adjustments, several taxes, a usage history table, and a different layout for every provider. Most people only look at the big number.

**Utility Bill Decoder** reads the bill image, turns it into clean structured data, and answers the questions people actually have: *Why is this higher than last month? What happens if I pay late? How much of this is tax?*

## Features

| Feature | What it does |
|---|---|
| **Reads the bill** | Provider, tariff, dates, meter readings, every charge and tax line, arrears, and the amounts payable before and after the due date. Names, addresses and ID numbers are never returned. |
| **Checks its own work** | Charge lines are compared with the printed subtotal, taxes with the tax subtotal, and charges plus taxes with the current bill. A mismatch triggers one corrective retry; anything still doubtful is shown as a warning. |
| **What stands out** | Plain-language observations computed from the bill: usage against your average, cost per unit, subsidies, late-payment cost, unpaid months, net-metering, and a clearly labelled next-month estimate. |
| **Ask anything** | Free-form questions answered only from what is printed on the bill. Maths (averages, seasonal totals, forecasts) runs in a sandboxed evaluator, never in the model. |
| **Usage and payments** | Interactive 12-month usage chart, billing and payment history, and a bar showing where your money goes. |
| **Compare bills** | Put every bill you added side by side: amount, units and cost per unit. |
| **Share** | Copy a summary, send it on WhatsApp, or print / save as PDF. |
| **Light, dark, system** | Theme toggle that remembers your choice; fully responsive down to phone width; keyboard and screen-reader friendly. |
| **Demo mode** | Runs with **no API key**: three sample bills with real stats, and the standard questions answered from them. |
| **Private by design** | Anonymous per-browser session, bills visible only to their uploader, auto-deleted after 30 days, deletable any time. |

## Screenshots

<table>
<tr>
<td width="50%"><img src="docs/screenshots/landing-dark.png" alt="Landing page"><br><sub><b>Landing</b>: drop a bill or try a sample</sub></td>
<td width="50%"><img src="docs/screenshots/ask-dark.png" alt="Ask a question"><br><sub><b>Ask</b>: tap a suggested question or write your own</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/compare-dark.png" alt="Compare bills"><br><sub><b>Compare</b>: amount, units and cost per unit</sub></td>
<td align="center"><img src="docs/screenshots/mobile-light.png" alt="Mobile, light theme" width="260"><br><sub><b>Mobile</b>, light theme</sub></td>
</tr>
</table>

## Try it in 60 seconds (no API key)

You need Python 3.11+ and Node.js 22.

```bash
git clone <your-repo-url> && cd Bill_decoder
make install                      # backend venv + frontend deps
cd frontend && npm run build && cd ..
cd backend && . .venv/bin/activate
DEMO_MODE=true uvicorn --factory server.main:create_default_app --port 8000
```

Open <http://localhost:8000> and press **Try a sample bill**. Everything works except uploading your own image, which needs a model.

## Run it with your own bills

```bash
cp .env.example .env              # set API_KEY, MODEL_PROVIDER, MODEL_NAME
make install
make api                          # terminal 1: API on :8000 (docs at /docs)
make web                          # terminal 2: UI on :5173
```

The default is `gemini-3.5-flash-lite` via Google AI Studio, which has a free tier. Switching provider is a `.env` change only.

## How it works

```
 Browser (React + TypeScript)
    │  same-origin /api, anonymous session cookie
    ▼
 FastAPI ── rate limit ── session scoping ──► SQLite / PostgreSQL (bills, answers, images)
    │
    └─► background workers ─► billdecoder library ─► Anthropic / Google / OpenAI
                               extract → normalise → validate → retry once
                               transcribe history → plan → compute in code → answer → redact
```

1. **Upload** returns immediately (`202`, `status: "processing"`). A worker analyses the bill and the browser polls until it is `done` or `failed`, so a slow model never hits a proxy timeout.
2. **Extraction** reads the figures *as printed*, normalises them, then validates the arithmetic. One corrective retry on mismatch.
3. **Transcription** reads the usage and billing history tables; statistics (average, peak, trend, forecast inputs, late fee, tax share) are computed in code.
4. **Questions** are planned by the model, calculated by a safe evaluator, and written up from the computed results. Estimates are labelled as estimates.
5. **Redaction** strips ID-like numbers from everything returned.

Cost controls: per-visitor rate limit, per-visitor bill cap, and a site-wide daily cap.

## Configuration

All settings are environment variables (see [`.env.example`](.env.example)).

| Variable | Default | Purpose |
|---|---|---|
| `MODEL_PROVIDER`, `MODEL_NAME`, `API_KEY` | google, `gemini-3.5-flash-lite` | Which model reads the bills |
| `DEMO_MODE` | `false` | Report ready without a key; sample bills answer from stored stats |
| `APP_ENV` | `development` | `production` hides `/docs` and enables HSTS |
| `DATABASE_URL` | SQLite in `APP_DATA_DIR` | Use `postgresql+psycopg://…` to scale storage |
| `MAX_UPLOAD_MB` | `10` | Largest accepted image |
| `RETENTION_DAYS` | `30` | Bills older than this are deleted (`0` keeps forever) |
| `MAX_BILLS_PER_VISITOR` | `25` | Cap per browser |
| `RATE_LIMIT_PER_MINUTE` | `8` | Uploads and questions per visitor |
| `DAILY_ANALYSIS_CAP` | `300` | Site-wide ceiling on uploads per day: your cost limit |
| `JOB_WORKERS` | `2` | Bills analysed at the same time |

## Deploy

The backend runs analyses in background threads, keeps its job queue in memory and stores data in one database, so it needs a **long-running server or container**. Docker hosts such as Render, Railway, Fly.io or a plain VPS work. Serverless platforms such as Vercel or Netlify Functions are not a fit for the backend as it is written.

```bash
cp .env.example .env            # set API_KEY, MODEL_PROVIDER, MODEL_NAME
docker compose up -d --build    # http://localhost:8000

# public HTTPS with automatic certificates (point your domain's DNS at the server first):
DOMAIN=bills.example.com docker compose --profile https up -d --build
```

A Render blueprint (`render.yaml`) is included. To host a public showcase **without paying for a model**, set `DEMO_MODE=true` and leave `API_KEY` empty. See **[docs/DEPLOY.md](docs/DEPLOY.md)** for backups, scaling limits and a go-live checklist.

## API

Interactive docs at `/docs` when not in production.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Status, version, model in use, whether a key is configured (`503` if the database is down) |
| `GET /api/questions` | The 12 standard questions shown as suggestions |
| `POST /api/bills` | Upload PNG/JPG/WebP (≤ `MAX_UPLOAD_MB`). Returns `202` with `status: "processing"` |
| `POST /api/samples` | Add the three bundled sample bills to your list (no model call) |
| `GET /api/bills`, `GET /api/bills/{id}` | List / fetch your bills (`status`: `processing`, `done`, `failed`) |
| `GET /api/bills/{id}/image` | The stored, normalised bill image |
| `POST /api/bills/{id}/questions` | `{"question": "..."}` → answer (stored) |
| `DELETE /api/bills/{id}` | Remove a bill, its image and answers |
| `GET /api/export/level1.csv`, `level2.csv` | Your analysed bills in the competition CSV format |

Errors: `409` too many bills / bill not ready, `413` too large, `415` wrong type, `422` unreadable image, `429` slow down, `502` model call failed, `503` model not configured or daily cap reached.

## Tests

```bash
make test    # 48 backend tests (no network or key needed), frontend tests, TypeScript check, production build
```

## Project structure

```
.
├── backend/
│   ├── billdecoder/   core library: LLM wrapper, extraction, normalisation, validation, Q&A, safe calculator, redaction
│   ├── server/        FastAPI app: settings, database, sessions, rate limiting, background jobs, routes
│   ├── demo/          sample bills + the script that rebuilds them (build_samples.py)
│   ├── tests/         pytest suite
│   ├── run.py         batch CLI
│   └── make_submission.py
├── frontend/          React + TypeScript + Vite
├── data/              training bills, test templates, sample outputs
├── docs/              DEPLOY.md and screenshots
├── deploy/Caddyfile   HTTPS reverse proxy config
└── Dockerfile  docker-compose.yml  render.yaml  .github/workflows/ci.yml  Makefile
```

## Batch CLI (competition CSVs)

```bash
cd backend && source .venv/bin/activate
python run.py --bills ../data/test/bills \
  --level1-template ../data/test/csv/level1.csv \
  --level2-template ../data/test/csv/level2.csv \
  --out-dir ../output
python make_submission.py        # from the project root: builds and verifies submission.zip
```

Results are cached per bill in `backend/.cache/`, keyed by model and prompt version, so a crash or rate limit can be resumed by running the same command again.

## Supported models

Only the models allowed by the challenge are accepted; anything else is rejected at start-up: `claude-haiku-4-5`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gpt-4.1-mini`, `gpt-5-mini`. To allow others for a non-competition deployment, edit `ALLOWED_MODELS` in `backend/billdecoder/config.py`.

## Interpretation choices and limitations

* Multi-register bills (peak/off-peak): first/main register for readings; `units_consumed` is the headline units figure.
* LESCO/IESCO print only a summary breakdown: `charges` = energy + negative subsidy, `total_charges` = Net Electricity Charges; the combined tax goes to `total_taxes` with `taxes: []`.
* A printed "NOT TO BE PAID" is not a number, so the affected field is `null`.
* Accuracy depends on image quality. Blurry or heavily cropped photos may come back with warnings or `null` fields.
* "What stands out" estimates (such as next month's bill) use this month's cost per unit and your average usage, not published tariff rates.
* Sample-bill answers in demo mode cover the numeric standard questions; anything else needs a model.
* One server instance only for now: the job queue and rate limiter are in memory (details in `docs/DEPLOY.md`).

## Privacy

Bill images are sent to the model provider you configure. Personal identifiers are masked on the bills this was built for, and the app additionally strips ID-like numbers from its output. Images and results are stored in the app's database for `RETENTION_DAYS`, visible only to the browser that uploaded them, and deletable from the UI. Never commit your `.env`.

## Roadmap ideas

Urdu answers · more providers (PESCO, GEPCO, MEPCO) · bill-to-bill "why did it change" explanations · reminders before the due date · PDF bill input.

## AI usage

* **Models used by the solution:** the model named in `.env` (default `gemini-3.5-flash-lite` via the Google AI Studio API). The Anthropic (`claude-haiku-4-5`) and OpenAI (`gpt-4.1-mini`, `gpt-5-mini`) paths are supported, but only one provider is used per run.
* **Services:** Google AI Studio (Gemini API), or Anthropic / OpenAI APIs if selected. No OCR or invoice-extraction services.
* **AI tools used to write the code:** Claude (Anthropic).

Runtime: Python 3.12, Node.js 22 (build only).
