<div align="center">

# 📈 Trading Journal

**A local-first trading journal with a FastAPI backend and a React web UI.**

![Python](https://img.shields.io/badge/Python-3.14+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.162+-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-pytest%20%7C%20Vitest%20%7C%20Playwright-2ea44f)

</div>

> [!NOTE]
> Trading Journal is an early-stage personal project. It runs on localhost, stores data in a local SQLite file, and has **no authentication**. Do not expose it to the internet.

---

## ✨ What it does

Record trades, plan new ones, check risk before you enter, write notes, and review your performance.

| Area | What you can do |
| --- | --- |
| 🏦 **Accounts** | Create, edit and archive accounts. Record balance snapshots. |
| 📊 **Trades** | Create, edit, close, cancel and delete trades. Filter and paginate on the server. |
| 📈 **Dashboard** | Key numbers, equity curve, drawdown, top symbols and recent trades. |
| 🔎 **Analytics** | Performance by symbol, strategy, setup, session, direction and weekday. |
| 📝 **Journal** | One note per trade, with tags. |
| 🎯 **Trading plans** | Define rules and limits. Use them in risk checks. |
| 🛡️ **Risk Check** | Check a planned trade against your account limits. |
| 🏷️ **Tags** | See the tags in use. Read-only. |
| 🔄 **Import / Export** | Export trades as CSV. Preview and import CSV files. MT5 import is "Coming Soon". |
| ⚙️ **Settings** | Theme and local preferences (browser only). |

---

## 🏗️ Architecture

```text
┌──────────────────────────────┐        ┌──────────────────────────────┐
│  Browser                     │        │  FastAPI backend             │
│  React 19 + TypeScript       │  HTTP  │  /api/v1  +  /health         │
│  TanStack Query              │───────▶│  SQLAlchemy + Alembic        │
│  Recharts + Tailwind         │  JSON  │                              │
└──────────────────────────────┘        └───────────────┬──────────────┘
                                                        │
                                                        ▼
                                             ┌──────────────────────┐
                                             │  data/               │
                                             │  trading_journal.db  │
                                             │  (SQLite)            │
                                             └──────────────────────┘
```

In development, the Vite dev server proxies `/api` and `/health` to the backend, so CORS is not needed.
In Docker, nginx serves the built web app and proxies the same paths.

---

## 📁 Project structure

```text
trading-journal/
├── src/trading_journal/
│   ├── api/          # FastAPI app, routes and dependencies
│   ├── core/         # settings, errors, logging
│   ├── db/           # engine, session, column types
│   ├── models/       # SQLAlchemy models
│   ├── schemas/      # request and response models
│   ├── services/     # business rules and persistence
│   ├── analytics/    # deterministic metric calculations
│   ├── ingest/       # pure library: MT5 HTML/XLSX parsing (no database)
│   └── utils/        # shared helpers
├── alembic/          # database migrations
├── tests/            # pytest tests (isolated temporary database)
├── data/             # local SQLite database (not committed)
├── frontend/         # React + TypeScript web app
│   ├── src/          # app, components, features, hooks, services, lib
│   ├── e2e/          # Playwright end-to-end test
│   └── nginx.conf    # production nginx config
├── Dockerfile        # backend image
├── docker-compose.yml
├── openapi.json      # generated API schema for type generation
└── .env.example
```

---

## 🚀 Quick start

### Requirements

| Tool | Version | Used for |
| --- | --- | --- |
| [uv](https://docs.astral.sh/uv/) | latest | Backend |
| Python | 3.14 or newer | Backend |
| Node.js | 22 or newer | Frontend |
| Docker | optional | Container setup |

### 1. Backend

```bash
cd trading-journal
uv sync
uv run alembic upgrade head
uv run trading-journal-api
```

- API: `http://127.0.0.1:8000`
- Docs: `http://127.0.0.1:8000/docs`
- Database: `data/trading_journal.db` by default. Set `DATABASE_URL` to use another file.

### 2. Frontend

Start the backend first. Then open a second terminal:

```bash
cd trading-journal/frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.

### Ports

| Service | URL | Notes |
| --- | --- | --- |
| Frontend dev server | `http://127.0.0.1:5173` | Proxies `/api` and `/health` |
| Frontend preview | `http://127.0.0.1:4173` | Serves the production build |
| Backend | `http://127.0.0.1:8000` | API + `/docs` |
| Docker web app | `http://127.0.0.1:8080` | nginx + API proxy |

---

## ⚙️ Configuration

Copy `.env.example` to `.env` and change what you need. All variables are optional.

### Backend

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | `data/trading_journal.db` | SQLite file path |
| `ENVIRONMENT` | `development` | Environment name |
| `LOG_LEVEL` | `INFO` | Log level |
| `CORS_ORIGINS` | empty | Browser origins for CORS. Empty disables CORS. |
| `MAX_CSV_UPLOAD_BYTES` | `10485760` | CSV upload limit (10 MiB) |
| `MAX_PAGE_SIZE` | `200` | Largest accepted page size |

### Frontend (`frontend/.env.example`)

| Variable | Default | Meaning |
| --- | --- | --- |
| `VITE_API_PROXY_TARGET` | `http://127.0.0.1:8000` | Dev/preview proxy target |
| `VITE_API_BASE_URL` | `/api/v1` | API base path in the browser |
| `VITE_HEALTH_URL` | `/health` | Health endpoint URL |

> [!WARNING]
> Vite puts `VITE_*` values into the browser bundle. Never put secrets there.

### Docker Compose ports

| Variable | Default |
| --- | --- |
| `BACKEND_PORT` | `8000` |
| `FRONTEND_PORT` | `8080` |

---

## 🐳 Docker

```bash
cp .env.example .env        # optional
docker compose up --build -d
docker compose ps           # wait until both services are healthy
```

| What | Where |
| --- | --- |
| Web app | `http://127.0.0.1:8080` |
| API docs | `http://127.0.0.1:8080/docs` |
| API directly | `http://127.0.0.1:8000` |
| Database | `./data` on the host, mounted at `/app/data` inside the container |

- The backend image installs the package, runs `alembic upgrade head` on start, and serves the API.
- The frontend image builds the app and serves it with nginx. It has an SPA fallback, proxies `/api`, `/health`, `/docs` and `/openapi.json`, and caches hashed assets.
- Both ports bind to `127.0.0.1` only.
- The existing `data/trading_journal.db` is reused. It is not copied into the image.

Stop and remove the containers:

```bash
docker compose down
```

---

## 🧪 Testing guide

### Automated checks

| # | Check | Command | Expected |
| --- | --- | --- | --- |
| 1 | Backend tests | `uv run pytest -q` (in `trading-journal/`) | All tests pass |
| 2 | TypeScript types | `npm run typecheck` (in `frontend/`) | No errors |
| 3 | Lint | `npm run lint` | No errors (3 fast-refresh warnings are known) |
| 4 | Formatting | `npm run format:check` | All files formatted |
| 5 | Unit and integration tests | `npm test` | 6 files, 21 tests pass |
| 6 | Production build | `npm run build` | `dist/` is created |
| 7 | End-to-end test | see below | 1 test passes |

### End-to-end test (real browser)

The test creates an account, adds a trade, opens its detail page and checks the trades list.
It needs a running backend on port 8000 and a **throwaway database**, so your real journal is not touched.

```bash
# Terminal 1: backend with a temporary database
cd trading-journal
export DATABASE_URL=data/e2e_tmp.db
uv run alembic upgrade head
uv run uvicorn trading_journal.api.main:app --port 8000

# Terminal 2: frontend
cd trading-journal/frontend
npx playwright install chromium          # first time only
npm run test:e2e
```

After the test, stop the backend and delete `data/e2e_tmp.db`.

| Case | What to do |
| --- | --- |
| Browser download is blocked | Use an installed browser: `E2E_CHANNEL=chrome npm run test:e2e` (or `msedge`) |
| Test against a preview build | Run `npm run preview -- --port 4173`, then `E2E_BASE_URL=http://127.0.0.1:4173 E2E_CHANNEL=chrome npm run test:e2e` |

> [!NOTE]
> Playwright starts `npm run dev` on port 5173 by default. When `E2E_BASE_URL` is set, it uses that server instead.

### Manual checklist (most important checks)

Use a temporary database, not your real journal.

**Setup**

- [ ] Backend starts and `http://127.0.0.1:8000/docs` opens.
- [ ] Frontend opens on `http://127.0.0.1:5173`. The header shows "API connected".
- [ ] With no accounts, pages show a clear empty state or ask you to create an account.

**Core flow**

- [ ] **Accounts:** create an account. It appears in the list and in the header account selector.
- [ ] **Accounts:** edit the account, record a balance snapshot, and archive it (status becomes Closed).
- [ ] **Trades:** create a planned trade. The app opens its detail page. The trade shows "Planned".
- [ ] **Trades:** edit the trade, then close it with exit price and costs. Status becomes "Closed".
- [ ] **Trades:** cancel a planned trade. Status becomes "Cancelled".
- [ ] **Trades:** filter by symbol, status and date. Check the count, then test "Rows per page" and paging.
- [ ] **Trades:** delete a trade. A confirmation dialog appears first.
- [ ] **Journal:** add a note to a closed trade. A second note for the same trade is rejected.
- [ ] **Risk Check:** run a check with contract size and "quote currency equals account currency". Risk amount, risk % and reward/risk show numbers.
- [ ] **Trading Plans:** create a plan, edit it, then delete it.
- [ ] **Analytics:** with closed trades, charts and group tables show data. Change the date range and check the update.
- [ ] **Tags:** tags from trades appear in the list.
- [ ] **Import / Export:** export CSV downloads a file. Import the same file in preview mode; nothing is written.
- [ ] **Import / Export:** MT5 cards show "Coming Soon" and have no active buttons.

**UI behavior**

- [ ] Switch the account in the header. Lists and charts reload for that account.
- [ ] Switch theme (light/dark). Reload the page: the theme is kept.
- [ ] Collapse the sidebar. Reload the page: the state is kept.
- [ ] Resize to a phone width. The sidebar becomes a drawer. Tables scroll sideways.
- [ ] Stop the backend. The health indicator shows a problem, and pages show an error state with a Retry button.
- [ ] Open an unknown URL (for example `/nope`). The Not Found page opens.

### Regenerate API types

Run this after you change backend schemas:

```bash
# in trading-journal/
uv run python -c "import json; from trading_journal.api.main import app; open('openapi.json', 'w', encoding='utf-8').write(json.dumps(app.openapi()))"
cd frontend && npm run generate:api
```

---

## 🔌 API overview

All routes are under `/api/v1`. Health checks are also at `/health` and `/api/v1/health`.

| Group | Routes |
| --- | --- |
| Health | `GET /health` |
| Accounts | `POST/GET /accounts`, `GET/PATCH /accounts/{id}`, `GET /accounts/{id}/stats`, `GET /accounts/{id}/equity-curve`, `POST/GET /accounts/{id}/snapshots` |
| Trades | `POST/GET /trades`, `GET/PATCH/DELETE /trades/{id}`, `POST /trades/{id}/close`, `POST /trades/{id}/cancel` |
| CSV | `POST /trades/import/preview`, `POST /trades/import`, `GET /trades/export` |
| Analytics | `GET /analytics/overview`, `/pnl`, `/daily`, `/monthly`, `/by-symbol`, `/by-strategy`, `/by-setup`, `/by-session`, `/by-direction`, `/by-weekday`, `/drawdown`, `/risk`, `/rule-violations` |
| Journal | `POST/GET /journal`, `GET/PATCH/DELETE /journal/{id}` |
| Plans | `POST/GET /trading-plans`, `GET/PATCH/DELETE /trading-plans/{id}` |
| Risk | `POST /risk/check` |
| Tags | `GET /tags` |

Errors use one envelope: `{"error": {"code", "message", "details"}}`.

---

## ⚠️ Known API gaps

The frontend does not fake features the backend does not have.

| Area | Gap |
| --- | --- |
| 🏷️ Tags | Only `GET /tags`. No create, rename or delete. No color field. Tags are auto-created from trade tags. The Tags page is read-only. |
| 🏦 Accounts | No `DELETE`. Archive with `PATCH status=closed`. No deposit or withdrawal routes. |
| 📊 Trades | No server-side sort or text search. The order is fixed by the backend. |
| 📝 Journal | One entry per trade (a second one returns 409). No server-side pagination or search. Journal tags are stored on the entry only. |
| 🔎 Analytics | Filter by account and date only. No previous-period endpoint. |
| 📥 MT5 import | The ingest pipeline is a library only. It has no HTTP route. The UI shows "Coming Soon". |
| 🔐 Auth | No authentication. Keep the API on localhost. |
| ➗ Close trade | `POST /trades/{id}/close` does not calculate P&L. Send gross and net values, or edit them after closing. Costs are negative. `net = gross + commission + swap + other_fees`. |
| ⏱️ Commit timing | The backend commits after sending the response. The UI waits about 250 ms before refetching after a change. |

---

## 📊 Data notes

- Reported profit, gross P&L and net P&L are separate fields.
- Commission and swap are not added to reported profit automatically in analytics.
- Results depend on how complete and correct your imported history is.
- Past performance does not guarantee future results.

---

## 📄 Disclaimer

Trading Journal is a personal software project for trade analysis and learning. It gives no investment advice, executes no trades, and does not guarantee the accuracy of third-party trading reports.
