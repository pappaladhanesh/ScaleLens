"""
locustfile.py
Enterprise-grade Locust load test for the ScaleLens backend API.

Architecture:
  - One parent class `ScaleLensUser` sets the API key header and base host.
  - Five TaskSet classes, one per module: Distribution, Search, Capacity,
    Failure, Analytics. Each TaskSet has realistic task weights so the
    simulated traffic mix matches real-world usage patterns.
  - @task weights: read-heavy endpoints (analytics, search query) get higher
    weights than write-heavy ones (index build, cluster create).

How to run (three user-count scenarios):
  locust --headless -f locustfile.py --host http://localhost:8000
         --users 100  --spawn-rate 10  --run-time 60s
  locust --headless -f locustfile.py --host http://localhost:8000
         --users 1000 --spawn-rate 50  --run-time 120s
  locust --headless -f locustfile.py --host http://localhost:8000
         --users 10000 --spawn-rate 200 --run-time 300s

Or use the Locust web UI (omit --headless) to run interactively.
"""

import json
import random
import string
import uuid

from locust import HttpUser, between, task, events
from locust.runners import MasterRunner

# ── Payload factories ─────────────────────────────────────────────────────────

def _rand_str(n: int = 6) -> str:
    return "".join(random.choices(string.ascii_lowercase, k=n))


def distribution_payload() -> dict:
    return {
        "node_count":       random.randint(3, 16),
        "replication_factor": random.randint(1, 3),
        "record_count":     random.randint(100, 5000),
        "vnodes":           random.choice([50, 100, 150]),
        "avg_record_bytes": random.randint(256, 4096),
    }


def capacity_payload() -> dict:
    return {
        "dau":                random.randint(1_000, 500_000),
        "requests_per_user":  random.randint(5, 100),
        "avg_payload_kb":     round(random.uniform(0.5, 50.0), 1),
        "monthly_growth_pct": random.randint(0, 30),
        "replication_factor": random.randint(1, 3),
        "retention_days":     random.choice([30, 90, 180, 365]),
    }


def index_build_payload() -> dict:
    words = [_rand_str() for _ in range(20)]
    return {
        "document_count": random.randint(50, 500),
        "custom_words":   words,
        "use_synthetic":  True,
    }


def search_query_payload(index_id: str | None) -> dict:
    return {
        "query":    _rand_str(4),
        "index_id": index_id or "default",
        "top_k":    random.randint(5, 20),
    }


def cluster_payload() -> dict:
    return {
        "node_count":       random.randint(3, 10),
        "replication_factor": random.randint(1, 3),
        "cluster_id":       f"cluster-{uuid.uuid4().hex[:8]}",
    }


# ── Shared state (set during test) ────────────────────────────────────────────

# In a distributed Locust run (master+workers), these are maintained
# per-worker. Each worker independently tracks its own cluster IDs and
# search index IDs to simulate realistic stateful user flows.
_cluster_ids: list[str]   = []
_index_ids:   list[str]   = []


# ── Main user class ───────────────────────────────────────────────────────────

class ScaleLensUser(HttpUser):
    """
    Simulates a realistic mix of API traffic against the ScaleLens backend.

    wait_time: uniform jitter 0.5–2 s between tasks, simulating think time.
    The API key header is injected on every request automatically.
    """
    wait_time = between(0.5, 2.0)

    def on_start(self):
        """
        Bootstrap: each user creates one cluster and one search index
        before running tasks. This mirrors a real user who must provision
        resources before exercising them.
        """
        self.headers = {"X-API-Key": "scalelens-secret-key"}
        self._bootstrap_cluster()
        self._bootstrap_index()

    # ── Bootstrap helpers ─────────────────────────────────────────────────

    def _bootstrap_cluster(self):
        payload = cluster_payload()
        with self.client.post(
            "/api/failure/cluster",
            json=payload,
            headers=self.headers,
            catch_response=True,
            name="/api/failure/cluster [bootstrap]",
        ) as resp:
            if resp.status_code == 200:
                data = resp.json()
                cid  = data.get("cluster_id") or payload["cluster_id"]
                _cluster_ids.append(cid)
                self._cluster_id = cid
                resp.success()
            else:
                self._cluster_id = None
                resp.failure(f"cluster bootstrap failed: {resp.status_code}")

    def _bootstrap_index(self):
        with self.client.post(
            "/api/search/index",
            json=index_build_payload(),
            headers=self.headers,
            catch_response=True,
            name="/api/search/index [bootstrap]",
        ) as resp:
            if resp.status_code == 200:
                data = resp.json()
                iid  = data.get("index_id", "default")
                _index_ids.append(iid)
                self._index_id = iid
                resp.success()
            else:
                self._index_id = "default"
                resp.failure(f"index bootstrap failed: {resp.status_code}")

    # ── Analytics tasks (weight 5 — high read frequency) ─────────────────

    @task(5)
    def analytics_overview(self):
        """
        Analytics overview is the most frequently polled endpoint in a
        dashboard — it hits the Redis cache most of the time.
        """
        with self.client.get(
            "/api/analytics/overview",
            headers=self.headers,
            catch_response=True,
            name="/api/analytics/overview",
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"analytics/overview returned {resp.status_code}")

    # ── Search tasks (weight 4 — frequent queries, occasional rebuilds) ───

    @task(4)
    def search_query(self):
        iid = (
            random.choice(_index_ids) if _index_ids
            else getattr(self, "_index_id", "default")
        )
        with self.client.post(
            "/api/search/query",
            json=search_query_payload(iid),
            headers=self.headers,
            catch_response=True,
            name="/api/search/query",
        ) as resp:
            if resp.status_code not in (200, 404):
                resp.failure(f"search/query returned {resp.status_code}")

    @task(1)
    def search_index_build(self):
        """Index builds are expensive; lower weight to reflect real usage."""
        with self.client.post(
            "/api/search/index",
            json=index_build_payload(),
            headers=self.headers,
            catch_response=True,
            name="/api/search/index",
        ) as resp:
            if resp.status_code == 200:
                iid = resp.json().get("index_id", "default")
                _index_ids.append(iid)
                self._index_id = iid
            elif resp.status_code != 200:
                resp.failure(f"search/index returned {resp.status_code}")

    # ── Capacity tasks (weight 3 — deterministic, hits cache quickly) ─────

    @task(3)
    def capacity_forecast(self):
        with self.client.post(
            "/api/capacity/forecast",
            json=capacity_payload(),
            headers=self.headers,
            catch_response=True,
            name="/api/capacity/forecast",
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"capacity/forecast returned {resp.status_code}")

    @task(2)
    def capacity_recommend(self):
        with self.client.post(
            "/api/capacity/recommend",
            json=capacity_payload(),
            headers=self.headers,
            catch_response=True,
            name="/api/capacity/recommend",
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"capacity/recommend returned {resp.status_code}")

    # ── Distribution tasks (weight 2) ─────────────────────────────────────

    @task(2)
    def distribution_simulate(self):
        with self.client.post(
            "/api/distribution/simulate",
            json=distribution_payload(),
            headers=self.headers,
            catch_response=True,
            name="/api/distribution/simulate",
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"distribution/simulate returned {resp.status_code}")

    # ── Failure simulator tasks (weight 1 — expensive, low frequency) ─────

    @task(1)
    def failure_simulate(self):
        cid = (
            random.choice(_cluster_ids) if _cluster_ids
            else getattr(self, "_cluster_id", None)
        )
        if not cid:
            return
        with self.client.post(
            "/api/failure/simulate/random",
            json={"cluster_id": cid, "count": 1},
            headers=self.headers,
            catch_response=True,
            name="/api/failure/simulate/random",
        ) as resp:
            if resp.status_code not in (200, 404):
                resp.failure(f"failure/simulate/random returned {resp.status_code}")

    @task(1)
    def failure_recover(self):
        cid = (
            random.choice(_cluster_ids) if _cluster_ids
            else getattr(self, "_cluster_id", None)
        )
        if not cid:
            return
        # Recover all nodes by passing empty list (full recovery).
        with self.client.post(
            "/api/failure/recover",
            json={"cluster_id": cid, "node_names": []},
            headers=self.headers,
            catch_response=True,
            name="/api/failure/recover",
        ) as resp:
            if resp.status_code not in (200, 404):
                resp.failure(f"failure/recover returned {resp.status_code}")

    @task(1)
    def health_check(self):
        """Include health checks to verify availability under load."""
        with self.client.get(
            "/api/health",
            catch_response=True,
            name="/api/health",
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"health returned {resp.status_code}")


# ── Event hooks ───────────────────────────────────────────────────────────────

@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """
    After every test run, POST the aggregated stats to the ScaleLens backend
    so they are stored in MongoDB and surfaced in the Benchmark Dashboard.

    This fires on the Locust master (or standalone) process only.
    """
    if isinstance(environment.runner, MasterRunner):
        return  # workers do not write; only the master aggregates

    import datetime, requests as req_lib

    stats     = environment.stats
    total     = stats.total
    user_count = environment.runner.user_count if environment.runner else 0

    payload = {
        "run_id":          uuid.uuid4().hex,
        "timestamp":       datetime.datetime.utcnow().isoformat() + "Z",
        "user_count":      user_count,
        "duration_seconds": int(
            (stats.last_request_timestamp or 0)
            - (stats.start_time or 0)
        ),
        "total_requests":  total.num_requests,
        "total_failures":  total.num_failures,
        "requests_per_sec": round(total.current_rps, 2),
        "avg_latency_ms":  round(total.avg_response_time, 2),
        "p95_latency_ms":  total.get_response_time_percentile(0.95) or 0,
        "p99_latency_ms":  total.get_response_time_percentile(0.99) or 0,
        "error_rate_pct":  round(
            (total.num_failures / total.num_requests * 100)
            if total.num_requests > 0 else 0.0,
            2,
        ),
        "throughput_mb_s": round(
            total.total_content_length / 1024 / 1024
            / max(
                (stats.last_request_timestamp or 1)
                - (stats.start_time or 0),
                1,
            ),
            4,
        ),
        "per_endpoint": [
            {
                "name":           e.name,
                "method":         e.method,
                "requests":       e.num_requests,
                "failures":       e.num_failures,
                "avg_ms":         round(e.avg_response_time, 2),
                "p95_ms":         e.get_response_time_percentile(0.95) or 0,
                "p99_ms":         e.get_response_time_percentile(0.99) or 0,
                "rps":            round(e.current_rps, 2),
            }
            for e in stats.entries.values()
            if e.name != "Total"
        ],
    }

    host = environment.host or "http://localhost:8000"
    try:
        resp = req_lib.post(
            f"{host}/api/benchmarks/store",
            json=payload,
            headers={"X-API-Key": "scalelens-secret-key"},
            timeout=10,
        )
        if resp.status_code == 200:
            print(f"\n✅ Benchmark stored. run_id={payload['run_id']}")
        else:
            print(f"\n⚠  Benchmark store failed: {resp.status_code} {resp.text}")
    except Exception as exc:
        print(f"\n⚠  Could not reach benchmark endpoint: {exc}")
