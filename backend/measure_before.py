import asyncio

# Add app to path
import os
import sys
import time

from motor.motor_asyncio import AsyncIOMotorClient

sys.path.append(os.path.dirname(os.path.abspath(__file__)))


async def main():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client.scalelens

    # 1. Measure get_analytics before
    from app.services.distribution_service import get_analytics

    # insert some dummy data
    for i in range(100):
        await db.simulations.insert_one(
            {
                "node_count": 10,
                "record_count": 1000,
                "replication_factor": 3,
                "nodes": [{"load_percentage": 10.0}] * 10,
            }
        )

    t0 = time.perf_counter()
    res = await get_analytics(db)
    t1 = time.perf_counter()
    print(f"get_analytics BEFORE: time={t1 - t0:.4f}s")

    # 2. Query plan before
    plan_reports = await db.reports.find({}).sort("created_at", -1).explain()
    print(f"reports plan BEFORE: {plan_reports['queryPlanner']['winningPlan']}")

    plan_bench = await db.benchmark_results.find({}).sort("stored_at", -1).explain()
    print(f"benchmarks plan BEFORE: {plan_bench['queryPlanner']['winningPlan']}")

    client.close()


if __name__ == "__main__":
    asyncio.run(main())
