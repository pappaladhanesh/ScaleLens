"""REST endpoints for the Data Distribution module."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.db.mongo import get_database
from app.schemas.distribution import DistributionRequest, DistributionResponse
from app.services import distribution_service

router = APIRouter(prefix="/distribution", tags=["distribution"])


@router.post("/simulate", response_model=DistributionResponse)
async def simulate(
    req: DistributionRequest,
    db: AsyncIOMotorDatabase = Depends(get_database),
) -> DistributionResponse:
    import asyncio

    result = await asyncio.to_thread(distribution_service.run_distribution, req)
    return await distribution_service.save_simulation(db, result)
