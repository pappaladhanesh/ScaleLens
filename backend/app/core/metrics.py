"""
metrics.py
Central Prometheus metric definitions for ScaleLens.

Design principles:
  - All metrics are module-level singletons: defined once, imported
    wherever they are updated. This prevents duplicate-registration
    errors from prometheus_client.
  - Histograms over Gauges for latency: histograms record the full
    distribution, enabling P50/P95/P99 queries in Grafana.
    Gauges only tell you the current value.
  - Labels are kept minimal (method, endpoint, status_code) to avoid
    label-cardinality explosion which would exhaust Prometheus memory.
  - The 'scalelens_' prefix namespaces all metrics to prevent collisions
    when Prometheus scrapes multiple services.
"""

from prometheus_client import Counter, Gauge, Histogram, Info

# ── Label sets ────────────────────────────────────────────────────────────────
_HTTP_LABELS = ["method", "endpoint", "status_code"]
_MODULE_LABEL = ["module"]

# ── HTTP request metrics (populated by middleware) ────────────────────────────

# Total requests by method / endpoint / status — use rate() in Grafana.
HTTP_REQUESTS_TOTAL = Counter(
    "scalelens_http_requests_total",
    "Total HTTP requests received.",
    _HTTP_LABELS,
)

# Latency histogram — powers P50/P95/P99 panels.
# Buckets chosen to cover sub-ms Redis hits (0.001) through slow DB queries (10 s).
HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "scalelens_http_request_duration_seconds",
    "HTTP request latency in seconds.",
    _HTTP_LABELS,
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0),
)

# Errors broken out separately so Grafana can graph error_rate = errors / total.
HTTP_ERRORS_TOTAL = Counter(
    "scalelens_http_errors_total",
    "Total HTTP 4xx/5xx responses.",
    _HTTP_LABELS,
)

# ── Search module ─────────────────────────────────────────────────────────────

SEARCH_QUERY_DURATION_SECONDS = Histogram(
    "scalelens_search_query_duration_seconds",
    "Full-text search query execution time in seconds.",
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0),
)

SEARCH_INDEX_BUILD_DURATION_SECONDS = Histogram(
    "scalelens_search_index_build_duration_seconds",
    "Inverted index build time in seconds.",
    buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0, 30.0),
)

SEARCH_QUERIES_TOTAL = Counter(
    "scalelens_search_queries_total",
    "Total search queries executed.",
)

# ── Capacity planner ──────────────────────────────────────────────────────────

CAPACITY_FORECAST_DURATION_SECONDS = Histogram(
    "scalelens_capacity_forecast_duration_seconds",
    "Capacity forecast computation time in seconds.",
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0),
)

CAPACITY_FORECASTS_TOTAL = Counter(
    "scalelens_capacity_forecasts_total",
    "Total capacity forecasts generated.",
)

# ── Failure simulator ─────────────────────────────────────────────────────────

FAILURE_SIM_DURATION_SECONDS = Histogram(
    "scalelens_failure_simulation_duration_seconds",
    "Failure simulation execution time in seconds.",
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0),
)

FAILURE_SIMS_TOTAL = Counter(
    "scalelens_failure_simulations_total",
    "Total failure simulations executed.",
)

# ── Cache metrics (synced from Redis on each /metrics scrape) ─────────────────

CACHE_HITS_TOTAL = Gauge(
    "scalelens_cache_hits_total",
    "Total Redis cache hits (synced from Redis counters).",
)

CACHE_MISSES_TOTAL = Gauge(
    "scalelens_cache_misses_total",
    "Total Redis cache misses (synced from Redis counters).",
)

CACHE_HIT_RATIO = Gauge(
    "scalelens_cache_hit_ratio",
    "Cache hit ratio as a fraction [0.0, 1.0] (synced on /metrics scrape).",
)

REDIS_UP = Gauge(
    "scalelens_redis_up",
    "1 if Redis is reachable, 0 otherwise.",
)

# ── MongoDB ───────────────────────────────────────────────────────────────────

MONGO_QUERY_DURATION_SECONDS = Histogram(
    "scalelens_mongo_query_duration_seconds",
    "MongoDB operation latency in seconds (manually instrumented).",
    ["operation", "collection"],
    buckets=(0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0),
)

# ── Service info ──────────────────────────────────────────────────────────────

BUILD_INFO = Info(
    "scalelens_build",
    "Static build / version information.",
)
BUILD_INFO.info({"version": "1.2.0", "service": "scalelens-backend"})
