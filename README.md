# ScaleLens — Distributed Search & Capacity Planning Platform

[![CI](https://github.com/YOUR_USERNAME/scalelens/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/scalelens/actions/workflows/ci.yml)
[![codecov](https://codecov.io/gh/YOUR_USERNAME/scalelens/branch/main/graph/badge.svg)](https://codecov.io/gh/YOUR_USERNAME/scalelens)

ScaleLens is a full-stack platform for **visualising, simulating, and planning distributed systems** at scale. It models consistent hashing, data sharding, replication, failure recovery, search indexing, capacity forecasting, and Redis caching — all observable in real time through Prometheus and Grafana.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite, Recharts, React Router |
| Backend | FastAPI (Python 3.11), Motor (async MongoDB) |
| Database | MongoDB 7 |
| Cache | Redis 7 (LRU, namespaced keys, hit/miss metrics) |
| Observability | Prometheus + Grafana (12-panel prebuilt dashboard) |
| Load Testing | Locust 2.24 (5 API modules, auto benchmark storage) |
| Proxy | Nginx (rate limiting, gzip, security headers) |
| CI/CD | GitHub Actions (lint → test → build → docker) |
| Containers | Docker + Docker Compose |

---

## Feature Modules

| Module | Description |
|--------|-------------|
| **Data Distribution** | Consistent hashing with virtual nodes, configurable replication factor, shard allocation visualisation |
| **Search Engine** | Inverted index build, multi-term query, latency measurement |
| **Failure Simulator** | Fail nodes, watch shard reassignment, recover nodes |
| **Capacity Planner** | Forecast storage, bandwidth, and cost growth over time |
| **Interview Mode** | System-design interview answers for every architecture decision |
| **Analytics** | Cross-module KPIs, Redis cache metrics, service health |
| **Benchmarks** | Locust load test results: throughput, P95/P99, error rate, scaling recommendations |
| **Reports Center** | Generate, manage, and download professional PDF engineering reports for all major modules |

---

## PDF Reporting & Storage

ScaleLens includes a production-grade reporting engine built with **ReportLab**.
- Users can export data from any module (Capacity, Search, Failure, Benchmarks, Architecture) to a fully formatted PDF.
- PDF metadata (file size, timestamp, downloads) is stored in MongoDB.
- Physical PDF files are stored on disk in the `backend/data/reports` directory.
- This directory is persisted in Docker using the `reports_data` volume.

---

## Project Layout

```
scalelens/
├── .github/workflows/ci.yml   # GitHub Actions CI pipeline
├── backend/
│   ├── app/
│   │   ├── api/               # FastAPI route handlers
│   │   ├── core/              # Config, metrics, logging
│   │   ├── db/                # MongoDB + Redis clients
│   │   ├── middleware/        # Prometheus + logging ASGI middleware
│   │   └── services/          # Business logic layer
│   ├── tests/                 # pytest test suite
│   ├── Dockerfile             # Dev image
│   ├── Dockerfile.prod        # Production multi-stage image
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/               # API client (fetch wrapper)
│   │   ├── components/        # Shared UI components
│   │   ├── pages/             # One file per module page
│   │   ├── styles/            # Global + page CSS
│   │   └── utils/             # Formatters, helpers
│   ├── Dockerfile             # Dev image (Vite dev server)
│   └── Dockerfile.prod        # Production (build → nginx)
├── nginx/
│   ├── nginx.conf             # Reverse proxy, rate limit, gzip
│   └── Dockerfile
├── locust/
│   ├── locustfile.py          # Load test scenarios
│   ├── report_generator.py   # Auto Markdown + JSON reports
│   └── Dockerfile
├── observability/
│   ├── prometheus.yml         # Scrape config
│   └── grafana/               # Dashboard provisioning
├── deploy/
│   ├── railway.toml           # Railway deployment config
│   ├── render.yaml            # Render Blueprint
│   └── aws-ecs/               # ECS task definition + deploy script
├── docs/
│   └── architecture.md       # ASCII architecture diagrams
├── docker-compose.yml         # Development stack
└── docker-compose.prod.yml   # Production stack
```

---

## Quick Start

### Option 1 — Docker (recommended, everything in one command)

```bash
# 1. Clone and configure
git clone https://github.com/YOUR_USERNAME/scalelens.git
cd scalelens
cp .env.example .env          # Edit if needed (defaults work for local dev)

# 2. Start the full stack
docker compose up --build

# 3. Open in browser
# ScaleLens UI      → http://localhost:5173
# FastAPI Swagger   → http://localhost:8000/docs
# Prometheus        → http://localhost:9090
# Grafana           → http://localhost:3000  (no login in dev)
# Locust UI         → http://localhost:8089
```

### Option 2 — Local development (without Docker)

#### Backend

```bash
cd backend

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start MongoDB and Redis separately (Docker or local installs)
# Then start the API server
uvicorn app.main:app --reload --port 8000
```

#### Frontend

```bash
cd frontend
npm install
npm run dev        # Vite dev server at http://localhost:5173
```

> **Environment variables:** Copy `.env.example` to `.env` in the project root. The frontend reads `VITE_API_BASE_URL`; the backend reads `MONGO_URI`, `REDIS_URL`, and `CORS_ORIGINS`.

---

## Running Tests

```bash
cd backend

# Install test dependencies
pip install pytest pytest-asyncio pytest-cov httpx

# Run full test suite with coverage
pytest tests/ -v --cov=app --cov-report=term-missing

# Run a single test class
pytest tests/test_api.py::TestHealthEndpoint -v

# Run with coverage threshold enforcement
pytest tests/ --cov=app --cov-fail-under=60
```

The test suite requires MongoDB and Redis to be running (use `docker compose up mongo redis` for a lightweight setup).

---

## Monitoring Setup

### Prometheus + Grafana (auto-provisioned)

```bash
docker compose up --build
# Grafana dashboard available immediately at http://localhost:3000
```

**Dashboard panels include:**
- Requests/sec (per endpoint)
- P50 / P95 / P99 latency heatmap
- Error rate gauge
- Search query vs index-build latency comparison
- Cache hit ratio over time
- Redis connection status
- Capacity forecast execution time
- Failure simulation throughput

### Prometheus metrics endpoint

```bash
curl http://localhost:8000/metrics
```

All metrics are prefixed `scalelens_`. Key metrics:

| Metric | Type | Description |
|--------|------|-------------|
| `scalelens_http_requests_total` | Counter | Total requests by method/path/status |
| `scalelens_http_request_duration_seconds` | Histogram | P50/P95/P99 per route |
| `scalelens_cache_hit_ratio` | Gauge | Current cache hit ratio (0–1) |
| `scalelens_search_query_duration_seconds` | Histogram | Search latency |
| `scalelens_capacity_forecast_duration_seconds` | Histogram | Forecast compute time |

### Structured JSON logs

Every request produces a single JSON log line:

```json
{
  "timestamp": "2025-01-01T12:00:00.000000+00:00",
  "level": "INFO",
  "logger": "scalelens.access",
  "message": "POST /api/capacity/forecast 200 43.2ms",
  "request_id": "a1b2c3d4",
  "method": "POST",
  "path": "/api/capacity/forecast",
  "status_code": 200,
  "latency_ms": 43.2,
  "client_ip": "172.17.0.1"
}
```

---

## Load Testing Setup

### Interactive mode (Locust web UI)

```bash
docker compose up locust
# Open http://localhost:8089
# Set number of users → click "Start swarming"
```

### Headless mode (three preset scenarios)

```bash
# Smoke test — 100 users
docker compose run --rm locust locust \
  --headless --users 100 --spawn-rate 10 --run-time 60s \
  --host http://backend:8000 --csv /locust/reports/benchmark

# Load test — 1 000 users
docker compose run --rm locust locust \
  --headless --users 1000 --spawn-rate 50 --run-time 120s \
  --host http://backend:8000 --csv /locust/reports/benchmark

# Stress test — 10 000 users
docker compose run --rm locust locust \
  --headless --users 10000 --spawn-rate 200 --run-time 300s \
  --host http://backend:8000 --csv /locust/reports/benchmark
```

After each run:
- Results are **automatically stored** in MongoDB `benchmark_results`
- The **Benchmarks dashboard** at `/benchmarks` updates within 30 s
- Markdown + JSON reports are written to `./locust/reports/`

### Generate report manually

```bash
cd locust
python report_generator.py \
  --csv ./reports/benchmark \
  --out ./reports/ \
  --fail-on-threshold          # exits 1 if P95 > 500ms or error > 1%
```

---

## CI/CD Pipeline

The GitHub Actions workflow at [`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push:

```
backend-lint  →  backend-test  ─┐
                                 ├─► docker-build
frontend-lint →  frontend-build ─┘
```

| Job | What it does |
|-----|-------------|
| `backend-lint` | `ruff check` + `ruff format --check` |
| `backend-test` | `pytest` with real MongoDB + Redis service containers; uploads coverage to Codecov |
| `frontend-lint` | `eslint --max-warnings 0` |
| `frontend-build` | `vite build`; uploads `dist/` as artifact |
| `docker-build` | Builds all 4 images using Buildx layer cache |

### Setting up Codecov

1. Go to [codecov.io](https://codecov.io) and connect your GitHub repo.
2. Add `CODECOV_TOKEN` to GitHub → Settings → Secrets → Actions.

---

## Production Deployment

### Production Docker Compose

```bash
cp .env.example .env
# Edit .env: set REDIS_PASSWORD, GRAFANA_ADMIN_PASSWORD, CORS_ORIGINS

docker compose -f docker-compose.prod.yml up -d --build
```

Traffic flows: **Internet → Nginx :80 → FastAPI :8000 / React :80**

Only Nginx exposes a public port. All other containers communicate on the internal Docker network.

### Railway

```bash
# Install Railway CLI
npm install -g @railway/cli

railway login
railway link        # link to your Railway project
railway up          # deploys using deploy/railway.toml
```

### Render

1. Push the repo to GitHub.
2. In the Render Dashboard: **New → Blueprint** → connect your repo.
3. Render reads `deploy/render.yaml` and provisions all services automatically.

### AWS ECS (Fargate)

```bash
# Prerequisites: AWS CLI configured, ECR repos created, ECS cluster exists

export AWS_ACCOUNT_ID=123456789012
export AWS_REGION=us-east-1

# Replace placeholder tokens in task definition, then deploy
chmod +x deploy/aws-ecs/deploy.sh
./deploy/aws-ecs/deploy.sh
```

> **Secrets:** Update `arn:aws:secretsmanager:REGION:ACCOUNT_ID:secret:scalelens/*` in `task-definition.json` to point to your actual Secrets Manager ARNs.

---

## API Reference

All endpoints require `X-API-Key: scalelens-secret-key` (except `/api/health` and `/metrics`).

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Liveness + readiness probe |
| GET | `/metrics` | Prometheus text-format metrics |
| POST | `/api/distribution/simulate` | Run consistent-hashing simulation |
| GET | `/api/analytics/overview` | Aggregated cross-module KPIs |
| POST | `/api/search/index` | Build an inverted index |
| POST | `/api/search/query` | Query an index |
| POST | `/api/failure/cluster` | Create a cluster |
| POST | `/api/failure/simulate/random` | Fail random nodes |
| POST | `/api/capacity/forecast` | Project growth over time |
| GET | `/api/interview/explanation` | Architecture interview answers |
| GET | `/api/cache/stats` | Redis hit/miss metrics |
| DELETE | `/api/cache/invalidate` | Evict cached keys |
| GET | `/api/benchmarks/latest` | Latest load test result + recommendations |
| GET | `/api/benchmarks/history` | Last N benchmark runs |
| POST | `/api/benchmarks/store` | Store a benchmark result (called by Locust) |
| POST | `/api/reports/generate/{module}`| Generate a professional PDF report for a specific module |
| GET | `/api/reports` | List all generated PDF reports |
| GET | `/api/reports/{report_id}/download`| Download the physical PDF file |
| DELETE| `/api/reports/{report_id}` | Delete a report's metadata and file |
| GET | `/api/reports/stats` | View aggregated report statistics |

Interactive docs: **http://localhost:8000/docs**

---

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for full ASCII diagrams covering:
- High-level traffic flow
- Observability stack
- Locust load testing data flow
- CI/CD pipeline
- Cache-aside pattern with TTLs
- Production ECS deployment

---

## Contributing

```bash
# Lint before committing
cd backend && ruff check app && ruff format app
cd frontend && npm run lint

# Run tests
cd backend && pytest tests/ -v
```

All CI checks must pass before merging to `main`.

---

## License

MIT — see [LICENSE](LICENSE).
