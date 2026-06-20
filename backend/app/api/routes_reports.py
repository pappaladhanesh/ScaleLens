"""
routes_reports.py
FastAPI routes for generating, listing, downloading, and deleting PDF reports.
"""

import os
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.db import redis_client
from app.db.mongo import get_database
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])

_CACHE_KEY_STATS = redis_client.make_key("reports:stats")


class ReportGenerationRequest(BaseModel):
    # Flexible payload depending on the module
    payload: dict[str, Any] = {}


def get_report_service(db=Depends(get_database)) -> ReportService:
    return ReportService(db)


@router.post("/generate/{module}")
async def generate_report(
    module: str,
    request: ReportGenerationRequest,
    service: ReportService = Depends(get_report_service),
):
    """Trigger PDF report generation for a specific module."""
    valid_modules = ["capacity", "search", "failure", "benchmark", "architecture"]
    if module not in valid_modules:
        raise HTTPException(
            status_code=400, detail=f"Invalid module. Must be one of {valid_modules}"
        )

    try:
        if module == "capacity":
            meta = await service.generate_capacity_report(request.payload)
        elif module == "search":
            meta = await service.generate_search_report(request.payload)
        elif module == "failure":
            meta = await service.generate_failure_report(request.payload)
        elif module == "benchmark":
            meta = await service.generate_benchmark_report(request.payload)
        elif module == "architecture":
            meta = await service.generate_architecture_report(request.payload)

        await redis_client.delete(_CACHE_KEY_STATS)
        return {"success": True, "report": meta}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {str(e)}") from e


@router.get("")
async def list_reports(service: ReportService = Depends(get_report_service)):
    """Return all reports sorted by newest first."""
    cursor = service.collection.find({}).sort("created_at", -1)
    reports = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        reports.append(doc)
    return reports


@router.get("/stats")
async def get_report_stats(service: ReportService = Depends(get_report_service)):
    """Return aggregate statistics for all reports."""
    cached = await redis_client.get(_CACHE_KEY_STATS)
    if cached is not None:
        return cached

    pipeline = [
        {
            "$group": {
                "_id": None,
                "total_reports": {"$sum": 1},
                "total_downloads": {"$sum": "$download_count"},
                "storage_used_bytes": {"$sum": "$size_bytes"},
            }
        }
    ]
    cursor = service.collection.aggregate(pipeline)
    stats = {
        "total_reports": 0,
        "total_downloads": 0,
        "storage_used_mb": 0.0,
        "latest_report": None,
    }

    async for doc in cursor:
        stats["total_reports"] = doc["total_reports"]
        stats["total_downloads"] = doc["total_downloads"]
        stats["storage_used_mb"] = round(doc["storage_used_bytes"] / (1024 * 1024), 2)

    latest = await service.collection.find_one({}, sort=[("created_at", -1)])
    if latest:
        latest["_id"] = str(latest["_id"])
        stats["latest_report"] = latest

    await redis_client.set(_CACHE_KEY_STATS, stats, ttl=300)
    return stats


@router.get("/{report_id}/download")
async def download_report(report_id: str, service: ReportService = Depends(get_report_service)):
    """Download the PDF file for a given report ID."""
    doc = await service.collection.find_one({"report_id": report_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found")

    file_path = doc["file_path"]
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Physical PDF file missing")

    # Increment download count
    await service.collection.update_one({"report_id": report_id}, {"$inc": {"download_count": 1}})

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=doc["file_name"],
    )


@router.delete("/{report_id}")
async def delete_report(report_id: str, service: ReportService = Depends(get_report_service)):
    """Delete a report metadata and its physical file."""
    doc = await service.collection.find_one({"report_id": report_id})
    if not doc:
        raise HTTPException(status_code=404, detail="Report not found")

    # Delete physical file
    file_path = doc["file_path"]
    if os.path.exists(file_path):
        os.remove(file_path)

    # Delete DB record
    await service.collection.delete_one({"report_id": report_id})
    await redis_client.delete(_CACHE_KEY_STATS)
    return {"success": True, "message": "Report deleted"}
