import asyncio
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from motor.motor_asyncio import AsyncIOMotorClient

from app.db.mongo import close_mongo_connection, connect_to_mongo


async def main():
    # 1. Init DB (this creates indexes)
    await connect_to_mongo()

    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client.scalelens

    # 2. Measure get_analytics after
    from app.services.distribution_service import get_analytics

    t0 = time.perf_counter()
    res = await get_analytics(db)
    t1 = time.perf_counter()
    print(f"get_analytics AFTER: time={t1 - t0:.4f}s")

    # 3. Query plan after
    plan_reports = await db.reports.find({}).sort("created_at", -1).explain()
    print(f"reports plan AFTER: {plan_reports['queryPlanner']['winningPlan']}")

    plan_bench = await db.benchmark_results.find({}).sort("stored_at", -1).explain()
    print(f"benchmarks plan AFTER: {plan_bench['queryPlanner']['winningPlan']}")

    client.close()
    await close_mongo_connection()


if __name__ == "__main__":
    asyncio.run(main())
