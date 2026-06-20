# ScaleLens — System Architecture

## High-Level Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                            CLIENT BROWSER                                   │
│                         http://localhost:5173  (dev)                        │
│                         https://yourdomain.com  (prod)                      │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │ HTTP
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        NGINX REVERSE PROXY  :80                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │  • Rate limiting (20 r/s API / 10 r/s search)                       │   │
│   │  • Gzip compression (text, JSON, JS, CSS)                           │   │
│   │  • Security headers (HSTS, CSP, X-Frame-Options, nosniff)          │   │
│   │  • TLS termination (production)                                     │   │
│   └──────┬──────────────────────────────────────────┬───────────────────┘   │
│          │ /api/*                                    │ /*                    │
└──────────┼───────────────────────────────────────────┼───────────────────────┘
           │                                           │
           ▼                                           ▼
┌──────────────────────┐                  ┌────────────────────────┐
│  FASTAPI BACKEND :8000│                  │  REACT + VITE FRONTEND │
│  (4 uvicorn workers) │                  │  served by Nginx :80   │
│                      │                  │  (production)          │
│  ┌────────────────┐  │                  │                        │
│  │  API Routers   │  │                  │  Pages:                │
│  │  /distribution │  │                  │  • Home                │
│  │  /analytics    │  │                  │  • Data Distribution   │
│  │  /search       │  │                  │  • Analytics           │
│  │  /failure      │  │                  │  • Search Engine       │
│  │  /capacity     │  │                  │  • Failure Simulator   │
│  │  /interview    │  │                  │  • Capacity Planner    │
│  │  /benchmarks   │  │                  │  • Interview Mode      │
│  │  /cache        │  │                  │  • Benchmarks          │
│  └───────┬────────┘  │                  └────────────────────────┘
│          │            │
│  ┌───────▼────────┐  │
│  │  Services      │  │
│  │  distribution  │  │
│  │  search        │  │
│  │  failure       │  │
│  │  capacity      │  │
│  │  interview     │  │
│  │  benchmark     │  │
│  └───────┬────────┘  │
│          │            │
│  ┌───────▼────────┐  │
│  │  Middleware    │  │
│  │  Prometheus ───┼──┼──► GET /metrics ◄── Prometheus scraper
│  │  Logging       │  │    (structured JSON)
│  └────────────────┘  │
└──────────┬───────────┘
           │
     ┌─────┴──────────────────┐
     │                        │
     ▼                        ▼
┌─────────────┐        ┌─────────────┐
│  MongoDB :27017│      │  Redis :6379 │
│             │        │             │
│ Collections:│        │ Namespaced  │
│ simulations │        │ cache keys: │
│ forecasts   │        │ sl:cache:   │
│ search_idx  │        │ analytics   │
│ failure_sim │        │ capacity    │
│ benchmark   │        │ search      │
│ _results    │        │ interview   │
└─────────────┘        │             │
                       │ Metrics:    │
                       │ sl:metrics: │
                       │ hits/misses │
                       └─────────────┘
```

## Observability Stack

```
┌─────────────────────────────────────────────────────┐
│              OBSERVABILITY LAYER                     │
│                                                      │
│  FastAPI :8000/metrics ──► Prometheus :9090          │
│   (scraped every 15s)          │                     │
│                                ▼                     │
│                         Grafana :3000                │
│                         (12-panel dashboard)         │
│                                                      │
│  Metrics collected:                                  │
│  • scalelens_http_requests_total (Counter)           │
│  • scalelens_http_request_duration_seconds (Hist.)   │
│  • scalelens_http_errors_total (Counter)             │
│  • scalelens_search_query_duration_seconds (Hist.)   │
│  • scalelens_search_index_build_duration_seconds     │
│  • scalelens_capacity_forecast_duration_seconds      │
│  • scalelens_failure_simulation_duration_seconds     │
│  • scalelens_cache_hit_ratio (Gauge)                 │
│  • scalelens_cache_hits_total (Gauge)                │
│  • scalelens_cache_misses_total (Gauge)              │
│  • scalelens_redis_up (Gauge)                        │
│  • scalelens_mongo_query_duration_seconds (Hist.)    │
└─────────────────────────────────────────────────────┘
```

## Load Testing Stack

```
┌───────────────────────────────────────────────────────┐
│                  LOCUST :8089                          │
│                                                        │
│  ScaleLensUser (HttpUser)                              │
│  ├─ analytics_overview    weight: 5  (cache-friendly)  │
│  ├─ search_query          weight: 4  (index reads)     │
│  ├─ capacity_forecast     weight: 3  (deterministic)   │
│  ├─ capacity_recommend    weight: 2  (fast compute)    │
│  ├─ distribution_simulate weight: 2  (hash ring)       │
│  ├─ failure_simulate      weight: 1  (expensive)       │
│  ├─ failure_recover       weight: 1  (ring rebalance)  │
│  └─ search_index_build    weight: 1  (slow write)      │
│                                                        │
│  on_test_stop ──POST──► /api/benchmarks/store          │
│                              │                         │
│                              ▼                         │
│                    MongoDB benchmark_results           │
│                              │                         │
│                              ▼                         │
│                    GET /api/benchmarks/latest          │
│                              │                         │
│                              ▼                         │
│                  React BenchmarkDashboard              │
└───────────────────────────────────────────────────────┘
```

## CI/CD Pipeline

```
GitHub Push / PR
      │
      ▼
┌─────────────────────────────────────────────────────────────┐
│                  GitHub Actions CI                           │
│                                                              │
│  ┌──────────────┐    ┌──────────────┐                        │
│  │backend-lint  │    │frontend-lint │                        │
│  │(Ruff check + │    │(ESLint,      │                        │
│  │ format check)│    │ max-warn 0)  │                        │
│  └──────┬───────┘    └──────┬───────┘                        │
│         │                   │                                │
│         ▼                   ▼                                │
│  ┌──────────────┐    ┌──────────────┐                        │
│  │backend-test  │    │frontend-build│                        │
│  │(pytest+cov   │    │(vite build,  │                        │
│  │ real Mongo + │    │ artifact)    │                        │
│  │ Redis in CI) │    └──────┬───────┘                        │
│  │ Codecov ✓   │           │                                │
│  └──────┬───────┘           │                                │
│         └──────────┬────────┘                                │
│                    ▼                                         │
│             ┌──────────────┐                                 │
│             │docker-build  │                                 │
│             │(backend dev, │                                 │
│             │ backend prod,│                                 │
│             │ frontend prod│                                 │
│             │ nginx prod)  │                                 │
│             │Buildx cache ✓│                                 │
│             └──────────────┘                                 │
└─────────────────────────────────────────────────────────────┘
```

## Data Flow: Cache-Aside Pattern

```
Request
   │
   ▼
FastAPI Route
   │
   ├─► Redis GET(key) ──── HIT ──► Return cached response (< 1ms)
   │                                      │
   │                                      ▼
   │                             Increment hits counter
   │
   └─► Redis GET(key) ── MISS ──► Call service layer
                                        │
                                        ▼
                                  Query MongoDB
                                        │
                                        ▼
                                  Redis SET(key, ttl)
                                        │
                                        ▼
                                  Return response

Cache TTLs:
  analytics overview : 60 s
  capacity forecast  : 300 s  (content-addressed by SHA-256 of inputs)
  search query       : 120 s  (content-addressed)
  interview explain  : 3600 s (static content)
```

## Production Deployment Architecture

```
Internet
   │
   ▼
ALB / Cloud Load Balancer  (TLS termination)
   │
   ▼
ECS Fargate Task / Docker Container
   ├─ Nginx :80    (rate limit, gzip, security headers)
   └─ FastAPI :8000 (4 workers, non-root, JSON logs)
         │
         ├─► MongoDB Atlas / DocumentDB
         ├─► Redis ElastiCache
         └─► /metrics ──► Prometheus ──► Grafana
```
