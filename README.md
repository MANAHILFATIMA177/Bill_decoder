# Utility Bill Decoder

Electricity bills in Pakistan are hard to read: tariff slabs, taxes, fuel adjustments and a different layout for every
provider. **Utility Bill Decoder** reads a photo or screenshot of a **K-Electric, LESCO or IESCO** bill, pulls out the
details as clean structured data, and explains the bill in plain English. You can then ask questions such as
*"Why is this bill higher than last month?"* or *"What happens if I pay late?"*

Built for the WTQ Build Track challenge, and deployable as a small web service on its own.

## What it does

* **Reads the bill:** provider, tariff, dates, meter readings, every charge and tax line, arrears and the amounts payable
  before and after the due date. Names, addresses and ID numbers are never returned.
* **Checks its own work:** charge lines are compared with the printed subtotal, taxes with the tax subtotal, and charges
  plus taxes with the current bill. A mismatch triggers one corrective retry; anything still doubtful is shown as a warning.
* **Explains in plain language:** answers use only what is printed on the bill. Estimates are labelled as estimates.
* **Does the maths in code, not in the model:** averages, counts, seasonal totals and forecasts come from a sandboxed
  evaluator; the model only explains the results.
* **Two ways to use it:** a web app with a REST API, and a batch CLI that fills the competition CSVs.

## Architecture

```
 Browser (React + TypeScript)
    │  same-origin /api, session cookie
    ▼
 FastAPI ── rate limit ── session scoping ──► SQLite / PostgreSQL (bills, answers, images)
    │
    └─► background worker threads ─► billdecoder library ─► Anthropic / Google / OpenAI
                                      extract → normalise → validate → retry once
                                      transcribe history → plan → compute in code → answer → redact
```

* Uploading a bill returns immediately (`202`, `status: "processing"`); a worker analyses it and the browser polls until
  it is `done` or `failed`. A slow model never hits a proxy timeout.
* Each browser gets an anonymous, unguessable session cookie. Bills are only visible to the browser that uploaded them.
* Bills are deleted automatically after `RETENTION_DAYS` (default 30). Visitors can delete a bill at any time.
* A per-visitor rate limit, a per-visitor bill cap and a site-wide **daily cap** keep a public deployment from running up
  your model bill.

## Run it locally

You need Python 3.12 (3.11+ works) and Node.js 22.

```bash
cp .env.example .env            # put your real key in API_KEY
make install
make api                        # terminal 1: API on :8000   (docs at /docs)
make web                        # terminal 2: UI on :5173
```

## Deploy it

```bash
cp .env.example .env            # set API_KEY, MODEL_PROVIDER, MODEL_NAME
docker compose up -d --build    # http://localhost:8000

# public HTTPS with automatic certificates (point your domain's DNS at the server first):
DOMAIN=bills.example.com docker compose --profile https up -d --build
```

Also included: a Render blueprint (`render.yaml`) and notes for any other Docker host. See **[docs/DEPLOY.md](docs/DEPLOY.md)**
for configuration, backups, scaling limits and a go-live checklist.

## Batch CLI (competition CSVs)

```bash
cd backend && source .venv/bin/activate
python run.py --bills ../data/test/bills \
  --level1-template ../data/test/csv/level1.csv \
  --level2-template ../data/test/csv/level2.csv \
  --out-dir ../output
python make_submission.py        # from the project root: builds and verifies submission.zip
```

Results are cached per bill in `backend/.cache/`, keyed by model and prompt version, so a crash or rate limit can be resumed
by running the same command again.

## API

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Status, version, model in use, whether a key is configured (`503` if the database is down) |
| `GET /api/questions` | The 12 standard questions shown as suggestions |
| `POST /api/bills` | Upload PNG/JPG/WebP (≤ `MAX_UPLOAD_MB`). Returns `202` with `status: "processing"` |
| `GET /api/bills`, `GET /api/bills/{id}` | List / fetch your bills (`status`: `processing`, `done`, `failed`) |
| `GET /api/bills/{id}/image` | The stored, normalised bill image |
| `POST /api/bills/{id}/questions` | `{"question": "..."}` → answer (stored) |
| `DELETE /api/bills/{id}` | Remove a bill, its image and answers |
| `GET /api/export/level1.csv`, `level2.csv` | Your analysed bills in the competition CSV format |

Errors: `409` too many bills / bill not ready, `413` too large, `415` wrong type, `422` unreadable image, `429` slow down,
`502` model call failed, `503` model not configured or daily cap reached.

## Project structure

```
.
├── backend/
│   ├── billdecoder/   core library: LLM wrapper, extraction, normalisation, validation, Q&A, safe calculator, redaction
│   ├── server/        FastAPI app: settings, database, sessions, rate limiting, background jobs, routes
│   ├── tests/         pytest suite (no network or API key needed)
│   ├── run.py         batch CLI
│   └── make_submission.py
├── frontend/          React + TypeScript + Vite
├── data/              training bills, test templates, sample outputs
├── deploy/Caddyfile   HTTPS reverse proxy config
├── Dockerfile  docker-compose.yml  render.yaml  .github/workflows/ci.yml  Makefile
└── docs/DEPLOY.md
```

## Supported models

Only the models allowed by the challenge are accepted; anything else is rejected at start-up: `claude-haiku-4-5`,
`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gpt-4.1-mini`, `gpt-5-mini`. Switching is a change to `.env` only.
To allow other models for a non-competition deployment, edit `ALLOWED_MODELS` in `backend/billdecoder/config.py`.

## Tests

```bash
make test        # 44 backend tests, 3 frontend tests, TypeScript check and production build
```

## Known interpretation choices

* Multi-register bills (peak/off-peak): first/main register for readings; `units_consumed` is the headline units figure.
* LESCO/IESCO print only a summary breakdown: `charges` = energy + negative subsidy, `total_charges` = Net Electricity
  Charges; the combined tax goes to `total_taxes` with `taxes: []`.
* A printed "NOT TO BE PAID" is not a number, so the affected field is `null`.

## Limitations

* Accuracy depends on image quality. Blurry or heavily cropped photos may come back with warnings or `null` fields.
* Estimates (such as next month's usage) use only the history printed on the bill, not published tariff rates.
* One server instance only for now: the job queue and rate limiter are in memory (details in `docs/DEPLOY.md`).

## Privacy

Bill images are sent to the model provider you configure. Personal identifiers are masked on the bills this was built for,
and the app additionally strips ID-like numbers from its output. Images and results are stored in the app's database for
`RETENTION_DAYS`, visible only to the browser that uploaded them, and deletable from the UI. Never commit your `.env`.

## AI usage

* **Models used by the solution:** the model named in `.env` (default `gemini-3.5-flash-lite` via the Google AI Studio
  API). The Anthropic (`claude-haiku-4-5`) and OpenAI (`gpt-4.1-mini`, `gpt-5-mini`) paths are supported, but only one
  provider is used per run.
* **Services:** Google AI Studio (Gemini API), or Anthropic / OpenAI APIs if selected. No OCR or invoice-extraction services.
* **AI tools used to write the code:** Claude (Anthropic chat assistant).

Runtime: Python 3.12, Node.js 22 (build only).
