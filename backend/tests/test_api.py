"""
test_health.py
Tests for the health and metrics endpoints.

Why test health first:
  Health is the contract between the application and its orchestrator.
  If health is broken, container schedulers won't route traffic to the
  instance, so this is the highest-priority endpoint to protect.
"""

from __future__ import annotations


class TestHealthEndpoint:
    async def test_health_returns_200(self, client):
        resp = await client.get("/api/health")
        assert resp.status_code == 200

    async def test_health_shape(self, client):
        data = (await client.get("/api/health")).json()
        assert data["status"] == "ok"
        assert "mongo" in data
        assert "redis" in data
        assert "cache_enabled" in data

    async def test_health_mongo_connected(self, client):
        data = (await client.get("/api/health")).json()
        assert data["mongo"] == "connected"


class TestMetricsEndpoint:
    async def test_metrics_returns_200(self, client):
        # /metrics is unauthenticated — send without API key.
        resp = await client.get("/metrics", headers={})
        assert resp.status_code == 200

    async def test_metrics_content_type(self, client):
        resp = await client.get("/metrics", headers={})
        assert "text/plain" in resp.headers["content-type"]

    async def test_metrics_contains_scalelens_prefix(self, client):
        resp = await client.get("/metrics", headers={})
        assert b"scalelens_" in resp.content


class TestAnalyticsEndpoint:
    async def test_analytics_overview_returns_200(self, client):
        resp = await client.get("/api/analytics/overview")
        assert resp.status_code == 200

    async def test_analytics_overview_shape(self, client):
        data = (await client.get("/api/analytics/overview")).json()
        assert "total_simulations" in data
        assert "total_nodes" in data
        assert "total_records" in data
        assert "average_storage_utilization" in data
        assert "replication_overhead_percentage" in data

    async def test_analytics_empty_db_returns_zeros(self, client):
        data = (await client.get("/api/analytics/overview")).json()
        assert data["total_simulations"] == 0
        assert data["total_nodes"] == 0


class TestDistributionEndpoint:
    async def test_simulate_returns_200(self, client):
        payload = {
            "node_count": 3,
            "replication_factor": 2,
            "record_count": 100,
            "vnodes": 50,
            "avg_record_bytes": 1024,
        }
        resp = await client.post("/api/distribution/simulate", json=payload)
        assert resp.status_code == 200

    async def test_simulate_shape(self, client):
        payload = {
            "node_count": 3,
            "replication_factor": 1,
            "record_count": 50,
            "vnodes": 50,
            "avg_record_bytes": 512,
        }
        data = (await client.post("/api/distribution/simulate", json=payload)).json()
        assert data["node_count"] == 3
        assert len(data["nodes"]) == 3
        assert data["record_count"] == 50

    async def test_simulate_rejects_missing_fields(self, client):
        resp = await client.post("/api/distribution/simulate", json={})
        assert resp.status_code == 422


class TestCapacityEndpoint:
    _WORKLOAD = {
        "dau": 10_000,
        "requests_per_user": 10,
        "avg_payload_kb": 5.0,
        "monthly_growth_pct": 10,
        "replication_factor": 2,
        "retention_days": 90,
    }

    async def test_forecast_returns_200(self, client):
        resp = await client.post("/api/capacity/forecast", json=self._WORKLOAD)
        assert resp.status_code == 200

    async def test_forecast_has_projections(self, client):
        data = (await client.post("/api/capacity/forecast", json=self._WORKLOAD)).json()
        assert "projections" in data
        assert len(data["projections"]) > 0

    async def test_recommend_returns_200(self, client):
        resp = await client.post("/api/capacity/recommend", json=self._WORKLOAD)
        assert resp.status_code == 200

    async def test_history_returns_list(self, client):
        resp = await client.get("/api/capacity/history")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestCacheEndpoint:
    async def test_cache_stats_returns_200(self, client):
        resp = await client.get("/api/cache/stats")
        assert resp.status_code == 200

    async def test_cache_stats_shape(self, client):
        data = (await client.get("/api/cache/stats")).json()
        assert "hits" in data
        assert "misses" in data
        assert "hit_ratio" in data
        assert "redis_connected" in data

    async def test_cache_invalidate_all(self, client):
        resp = await client.delete("/api/cache/invalidate?module=all")
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    async def test_cache_invalidate_unknown_module(self, client):
        resp = await client.delete("/api/cache/invalidate?module=nonexistent")
        assert resp.status_code == 200
        assert resp.json()["success"] is False


class TestBenchmarkEndpoint:
    async def test_latest_no_data(self, client):
        resp = await client.get("/api/benchmarks/latest")
        assert resp.status_code == 200
        data = resp.json()
        assert data["has_data"] is False

    async def test_store_and_retrieve(self, client):
        payload = {
            "run_id": "test-run-001",
            "timestamp": "2025-01-01T00:00:00Z",
            "user_count": 100,
            "duration_seconds": 60,
            "total_requests": 5000,
            "total_failures": 10,
            "requests_per_sec": 83.3,
            "avg_latency_ms": 45.2,
            "p95_latency_ms": 120.0,
            "p99_latency_ms": 280.0,
            "error_rate_pct": 0.2,
            "throughput_mb_s": 1.5,
            "per_endpoint": [],
        }
        store_resp = await client.post("/api/benchmarks/store", json=payload)
        assert store_resp.status_code == 200

        latest_resp = await client.get("/api/benchmarks/latest")
        latest = latest_resp.json()
        assert latest["has_data"] is True
        assert latest["latest"]["run_id"] == "test-run-001"
        assert "recommendations" in latest["latest"]

    async def test_history_returns_list(self, client):
        resp = await client.get("/api/benchmarks/history?limit=5")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)


class TestAuthRequired:
    async def test_protected_endpoint_requires_key(self, client):
        resp = await client.get("/api/analytics/overview", headers={"X-API-Key": "wrong"})
        assert resp.status_code == 403

    async def test_health_no_auth_needed(self, client):
        resp = await client.get("/api/health", headers={})
        assert resp.status_code == 200
