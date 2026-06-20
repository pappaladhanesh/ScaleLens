"""
benchmark_service.py
Persistence and analysis layer for Locust benchmark results.

Responsibilities:
  1. Store raw benchmark payloads sent by Locust's on_test_stop hook.
  2. Query the latest N results from MongoDB.
  3. Generate scaling recommendations from benchmark stats.
"""

from __future__ import annotations

from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

_COLLECTION = "benchmark_results"
_DEFAULT_LIMIT = 20


# ── Recommendation engine ─────────────────────────────────────────────────────


def _recommend(result: dict) -> list[dict]:
    """
    Generate scaling recommendations from a benchmark result.

    Each recommendation has:
      - priority: "critical" | "warning" | "info"
      - action:   short title
      - reason:   explanation with numbers
    """
    recs: list[dict] = []

    p95 = result.get("p95_latency_ms", 0)
    p99 = result.get("p99_latency_ms", 0)
    err = result.get("error_rate_pct", 0)
    rps = result.get("requests_per_sec", 0)
    users = result.get("user_count", 0)

    # ── P95 latency ────────────────────────────────────────────────────────
    if p95 > 2000:
        recs.append(
            {
                "priority": "critical",
                "action": "Immediate horizontal scaling required",
                "reason": (
                    f"P95 latency {p95} ms is critically high (>2000 ms). "
                    "Add 2–4 backend replicas behind a load balancer immediately. "
                    "Enable Redis caching on all GET endpoints if not already active."
                ),
            }
        )
    elif p95 > 500:
        recs.append(
            {
                "priority": "warning",
                "action": "Review slow endpoints and add caching",
                "reason": (
                    f"P95 latency {p95} ms exceeds the 500 ms target. "
                    "Profile the slowest endpoints in Grafana and add Redis caching "
                    "or DB indexes to the hottest queries."
                ),
            }
        )
    else:
        recs.append(
            {
                "priority": "info",
                "action": "Latency within target",
                "reason": f"P95 latency {p95} ms is within the 500 ms SLO.",
            }
        )

    # ── P99 tail latency ───────────────────────────────────────────────────
    if p99 > 5000:
        recs.append(
            {
                "priority": "warning",
                "action": "Investigate tail latency",
                "reason": (
                    f"P99 latency {p99} ms suggests outlier requests are very slow. "
                    "Check MongoDB slow-query log and Redis key expiry storms."
                ),
            }
        )

    # ── Error rate ─────────────────────────────────────────────────────────
    if err > 5:
        recs.append(
            {
                "priority": "critical",
                "action": "High error rate — check service health",
                "reason": (
                    f"Error rate {err}% is dangerously high. "
                    "Check backend logs for 5xx patterns and verify MongoDB/Redis connectivity."
                ),
            }
        )
    elif err > 1:
        recs.append(
            {
                "priority": "warning",
                "action": "Error rate above 1% — add circuit breakers",
                "reason": (
                    f"Error rate {err}% exceeds the 1% target. "
                    "Implement circuit breakers on downstream calls and add retry logic."
                ),
            }
        )

    # ── Throughput ─────────────────────────────────────────────────────────
    if rps < 20 and users >= 100:
        recs.append(
            {
                "priority": "warning",
                "action": "Low throughput — scale backend replicas",
                "reason": (
                    f"Only {rps} req/s under {users} concurrent users. "
                    "Add uvicorn workers (--workers flag) or deploy multiple containers "
                    "behind a reverse proxy."
                ),
            }
        )
    elif rps > 500:
        recs.append(
            {
                "priority": "info",
                "action": "Excellent throughput",
                "reason": f"{rps} req/s indicates the system is handling load well.",
            }
        )

    # ── Cache effectiveness hint ───────────────────────────────────────────
    recs.append(
        {
            "priority": "info",
            "action": "Increase Redis TTLs for repeated workloads",
            "reason": (
                "Load tests exercise the same endpoints repeatedly. "
                "Check Analytics → Cache Hit Ratio. If it is below 70%, "
                "increase TTL for analytics (60→300 s) and interview (1h→24h)."
            ),
        }
    )

    return recs


# ── Public API ────────────────────────────────────────────────────────────────


async def store_result(db: AsyncIOMotorDatabase, payload: dict) -> dict:
    """
    Persist a raw benchmark result and attach scaling recommendations.

    The payload arrives exactly as Locust's on_test_stop hook sends it.
    We enrich it with recommendations before storage so the frontend
    can display them without additional computation.
    """
    payload["stored_at"] = datetime.now(timezone.utc)
    payload["recommendations"] = _recommend(payload)
    await db[_COLLECTION].insert_one(payload)
    payload.pop("_id", None)
    # Convert datetime to ISO string for JSON serialisation.
    if isinstance(payload.get("stored_at"), datetime):
        payload["stored_at"] = payload["stored_at"].isoformat()
    return payload


async def list_latest(db: AsyncIOMotorDatabase, limit: int = _DEFAULT_LIMIT) -> list[dict]:
    """
    Return the most recent benchmark results, newest first.

    Each result includes the full per-endpoint breakdown and
    scaling recommendations computed at storage time.
    """
    cursor = db[_COLLECTION].find({}).sort("stored_at", -1).limit(limit)
    results: list[dict] = []
    async for doc in cursor:
        doc.pop("_id", None)
        if isinstance(doc.get("stored_at"), datetime):
            doc["stored_at"] = doc["stored_at"].isoformat()
        results.append(doc)
    return results


async def get_summary(db: AsyncIOMotorDatabase) -> dict:
    """
    Return a single summary dict: the latest result + trend data
    computed by comparing the two most recent runs.

    This is what GET /api/benchmarks/latest returns.
    """
    latest_two = await list_latest(db, limit=2)
    if not latest_two:
        return {"has_data": False, "message": "No benchmark runs recorded yet."}

    current = latest_two[0]
    previous = latest_two[1] if len(latest_two) > 1 else None

    trend: dict = {}
    if previous:

        def _delta(key: str) -> float | None:
            c = current.get(key)
            p = previous.get(key)
            if c is not None and p and p != 0:
                return round((c - p) / p * 100, 1)
            return None

        trend = {
            "rps_delta_pct": _delta("requests_per_sec"),
            "p95_delta_pct": _delta("p95_latency_ms"),
            "p99_delta_pct": _delta("p99_latency_ms"),
            "error_delta_pct": _delta("error_rate_pct"),
        }

    return {
        "has_data": True,
        "latest": current,
        "trend_vs_previous": trend,
        "history_count": await db[_COLLECTION].count_documents({}),
    }
