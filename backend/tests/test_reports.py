"""
test_reports.py
Tests for the PDF generation endpoints.
"""

from __future__ import annotations

import os


class TestReportsEndpoint:
    async def test_generate_capacity_report(self, client):
        payload = {
            "dau": 1000,
            "requests_per_user": 10,
            "avg_payload_kb": 2.5,
            "monthly_growth_pct": 5,
            "replication_factor": 3,
            "retention_days": 30,
            "projections": [],
            "recommendations": ["Scale up nodes"],
        }
        resp = await client.post("/api/reports/generate/capacity", json={"payload": payload})
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "report" in data
        assert data["report"]["report_type"] == "capacity"
        assert "report_id" in data["report"]
        assert "file_path" in data["report"]

    async def test_list_reports(self, client):
        resp = await client.get("/api/reports")
        assert resp.status_code == 200
        assert isinstance(resp.json(), list)

    async def test_get_report_stats(self, client):
        resp = await client.get("/api/reports/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_reports" in data
        assert "total_downloads" in data

    async def test_download_and_delete_report(self, client):
        # Generate a report to delete
        payload = {"total_nodes": 5, "failed_nodes_count": 1}
        resp = await client.post("/api/reports/generate/failure", json={"payload": payload})
        report_id = resp.json()["report"]["report_id"]
        file_path = resp.json()["report"]["file_path"]

        # Download report
        download_resp = await client.get(f"/api/reports/{report_id}/download")
        assert download_resp.status_code == 200
        assert download_resp.headers["content-type"] == "application/pdf"

        # Delete report
        delete_resp = await client.delete(f"/api/reports/{report_id}")
        assert delete_resp.status_code == 200
        assert not os.path.exists(file_path)

    async def test_invalid_module(self, client):
        resp = await client.post("/api/reports/generate/invalid", json={"payload": {}})
        assert resp.status_code == 400
