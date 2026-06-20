"""
report_service.py
Generates professional PDFs using ReportLab and stores metadata in MongoDB.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ── Directory configuration ─────────────────────────────────────────────────────
REPORTS_DIR = Path("/app/data/reports") if os.path.exists("/app") else Path("data/reports")
REPORTS_DIR.mkdir(parents=True, exist_ok=True)


class ReportService:
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.collection = db["reports"]
        self.styles = getSampleStyleSheet()
        self._add_custom_styles()

    def _add_custom_styles(self):
        """Add custom corporate styles to the ReportLab stylesheet."""
        self.styles.add(
            ParagraphStyle(
                name="ReportTitle",
                parent=self.styles["Heading1"],
                fontSize=24,
                spaceAfter=20,
                textColor=colors.HexColor("#1e293b"),
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SectionHeader",
                parent=self.styles["Heading2"],
                fontSize=16,
                spaceBefore=15,
                spaceAfter=10,
                textColor=colors.HexColor("#334155"),
                borderPadding=(0, 0, 4, 0),
                borderColor=colors.HexColor("#e2e8f0"),
                borderWidth=1,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BodyTextCustom",
                parent=self.styles["Normal"],
                fontSize=11,
                spaceAfter=10,
                leading=16,
                textColor=colors.HexColor("#475569"),
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="MetricValue",
                parent=self.styles["Normal"],
                fontSize=14,
                fontName="Helvetica-Bold",
                textColor=colors.HexColor("#0ea5e9"),
                spaceAfter=5,
            )
        )

    def _create_table(self, data: list[list[Any]], col_widths: list[float] | None = None) -> Table:
        """Create a styled table."""
        t = Table(data, colWidths=col_widths)
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f8fafc")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("TEXTCOLOR", (0, 1), (-1, -1), colors.HexColor("#334155")),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 1), (-1, -1), 10),
                    ("ALIGN", (0, 1), (-1, -1), "LEFT"),
                    ("GRID", (0, 0), (-1, -1), 1, colors.HexColor("#e2e8f0")),
                    (
                        "ROWBACKGROUNDS",
                        (0, 1),
                        (-1, -1),
                        [colors.white, colors.HexColor("#f1f5f9")],
                    ),
                ]
            )
        )
        return t

    def _get_timestamp(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    async def _save_report_metadata(
        self, report_id: str, report_type: str, file_name: str, file_path: Path
    ) -> dict[str, Any]:
        """Save report metadata to MongoDB."""
        stat = os.stat(file_path)
        doc = {
            "report_id": report_id,
            "report_type": report_type,
            "file_name": file_name,
            "file_path": str(file_path),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "size_bytes": stat.st_size,
            "download_count": 0,
            "status": "completed",
        }
        await self.collection.insert_one(doc)
        # Ensure _id is string for JSON serialization
        doc["_id"] = str(doc["_id"])
        return doc

    # ── Generators ────────────────────────────────────────────────────────────

    async def generate_capacity_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Generate a Capacity Planner PDF report."""
        report_id = str(uuid.uuid4())
        file_name = f"Capacity_Report_{report_id[:8]}.pdf"
        file_path = REPORTS_DIR / file_name

        doc = SimpleDocTemplate(
            str(file_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        story = []

        # Title Page / Header
        story.append(Paragraph("ScaleLens Capacity Planner Report", self.styles["ReportTitle"]))
        story.append(
            Paragraph(f"Generated: {self._get_timestamp()}", self.styles["BodyTextCustom"])
        )
        story.append(Spacer(1, 20))

        # Executive Summary
        story.append(Paragraph("Executive Summary", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "This report details the projected storage, bandwidth, and cost requirements "
                "over the next 12 months based on the current workload profile and estimated growth.",
                self.styles["BodyTextCustom"],
            )
        )

        # Input Parameters
        story.append(Paragraph("Input Parameters", self.styles["SectionHeader"]))
        inputs = [
            ["Parameter", "Value"],
            ["Daily Active Users (DAU)", f"{payload.get('dau', 0):,}"],
            ["Requests / User / Day", str(payload.get("requests_per_user", 0))],
            ["Avg Payload (KB)", f"{payload.get('avg_payload_kb', 0):.2f}"],
            ["Monthly Growth (%)", str(payload.get("monthly_growth_pct", 0))],
            ["Replication Factor", str(payload.get("replication_factor", 0))],
            ["Retention (Days)", str(payload.get("retention_days", 0))],
        ]
        story.append(self._create_table(inputs, col_widths=[250, 200]))
        story.append(Spacer(1, 15))

        # Projections
        story.append(Paragraph("Projections", self.styles["SectionHeader"]))
        projections = payload.get("projections", [])
        if projections:
            proj_data = [["Month", "DAU", "Storage (GB)", "Daily Data (GB)", "Est. Cost ($)"]]
            for p in projections:
                # Include Current (0), Month 3, 6, 12
                if p.get("month") in [0, 3, 6, 12]:
                    proj_data.append(
                        [
                            f"Month {p['month']}" if p.get("month", 0) > 0 else "Current",
                            f"{int(p.get('dau', 0)):,}",
                            f"{p.get('stored_gb', 0):.2f}",
                            f"{p.get('daily_data_gb', 0):.2f}",
                            f"${p.get('total_monthly_cost', 0):.2f}",
                        ]
                    )
            story.append(self._create_table(proj_data))

        story.append(Spacer(1, 20))

        # Recommendations
        story.append(Paragraph("Scaling Recommendations", self.styles["SectionHeader"]))
        recommendations = payload.get("recommendations", [])
        for rec in recommendations:
            story.append(Paragraph(f"• {rec}", self.styles["BodyTextCustom"]))

        doc.build(story)
        return await self._save_report_metadata(report_id, "capacity", file_name, file_path)

    async def generate_search_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Generate a Search Engine PDF report."""
        report_id = str(uuid.uuid4())
        file_name = f"Search_Benchmark_{report_id[:8]}.pdf"
        file_path = REPORTS_DIR / file_name

        doc = SimpleDocTemplate(
            str(file_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        story = []

        story.append(Paragraph("ScaleLens Search Performance Report", self.styles["ReportTitle"]))
        story.append(
            Paragraph(f"Generated: {self._get_timestamp()}", self.styles["BodyTextCustom"])
        )
        story.append(Spacer(1, 20))

        # Build stats
        if "build_time_ms" in payload:
            story.append(Paragraph("Index Build Statistics", self.styles["SectionHeader"]))
            build_data = [
                ["Metric", "Value"],
                ["Total Documents", f"{payload.get('total_documents', 0):,}"],
                ["Unique Tokens", f"{payload.get('unique_tokens', 0):,}"],
                ["Build Time (ms)", f"{payload.get('build_time_ms', 0):.2f}"],
            ]
            story.append(self._create_table(build_data, col_widths=[250, 200]))
            story.append(Spacer(1, 20))

        # Query stats
        if "latency_ms" in payload:
            story.append(Paragraph("Query Performance", self.styles["SectionHeader"]))
            query_data = [
                ["Metric", "Value"],
                ["Query Strategy", str(payload.get("strategy", "N/A"))],
                ["Results Count", str(payload.get("count", 0))],
                ["Total Query Latency (ms)", f"{payload.get('latency_ms', 0):.2f}"],
            ]
            story.append(self._create_table(query_data, col_widths=[250, 200]))
            story.append(Spacer(1, 15))

            stats = payload.get("stats", {})
            if stats:
                story.append(
                    Paragraph("Indexed vs Full Scan Comparison", self.styles["SectionHeader"])
                )
                comp_data = [
                    ["Metric", "Value"],
                    ["Documents Scanned", str(stats.get("documents_scanned", 0))],
                    ["Performance Improvement", f"{stats.get('improvement_percentage', 0):.1f}%"],
                ]
                story.append(self._create_table(comp_data, col_widths=[250, 200]))

        doc.build(story)
        return await self._save_report_metadata(report_id, "search", file_name, file_path)

    async def generate_failure_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Generate a Failure Simulator PDF report."""
        report_id = str(uuid.uuid4())
        file_name = f"Failure_Simulation_{report_id[:8]}.pdf"
        file_path = REPORTS_DIR / file_name

        doc = SimpleDocTemplate(
            str(file_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        story = []

        story.append(Paragraph("ScaleLens Failure Simulation Report", self.styles["ReportTitle"]))
        story.append(
            Paragraph(f"Generated: {self._get_timestamp()}", self.styles["BodyTextCustom"])
        )
        story.append(Spacer(1, 20))

        # Cluster configuration
        story.append(Paragraph("Cluster Configuration", self.styles["SectionHeader"]))
        config_data = [
            ["Metric", "Value"],
            ["Total Nodes", str(payload.get("total_nodes", 0))],
            ["Failed Nodes", str(payload.get("failed_nodes_count", 0))],
            ["Replication Factor", str(payload.get("replication_factor", 0))],
        ]
        story.append(self._create_table(config_data, col_widths=[250, 200]))
        story.append(Spacer(1, 20))

        # Event Details
        story.append(Paragraph("Recovery Actions & Impact", self.styles["SectionHeader"]))
        event_data = [
            ["Metric", "Value"],
            ["Availability Before", "100.0%"],
            [
                "Availability After",
                "100.0%" if payload.get("data_loss_risk") is False else "Degraded",
            ],
            ["Data Loss Risk", "Yes" if payload.get("data_loss_risk") else "No"],
            ["Recovery Time (ms)", f"{payload.get('recovery_time_ms', 0):.2f}"],
            ["Throughput Impact", "Minor" if payload.get("failed_nodes_count", 0) < 3 else "High"],
        ]
        story.append(self._create_table(event_data, col_widths=[250, 200]))

        doc.build(story)
        return await self._save_report_metadata(report_id, "failure", file_name, file_path)

    async def generate_benchmark_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Generate a Locust Benchmark PDF report."""
        report_id = str(uuid.uuid4())
        file_name = f"Benchmark_Run_{report_id[:8]}.pdf"
        file_path = REPORTS_DIR / file_name

        doc = SimpleDocTemplate(
            str(file_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        story = []

        story.append(Paragraph("ScaleLens Load Benchmark Report", self.styles["ReportTitle"]))
        story.append(
            Paragraph(f"Generated: {self._get_timestamp()}", self.styles["BodyTextCustom"])
        )
        story.append(Spacer(1, 20))

        story.append(Paragraph("Global Benchmark Metrics", self.styles["SectionHeader"]))
        bm_data = [
            ["Metric", "Value"],
            ["Simulated Users", str(payload.get("user_count", 0))],
            ["Duration (sec)", str(payload.get("duration_seconds", 0))],
            ["Total Requests", f"{payload.get('total_requests', 0):,}"],
            ["Total Failures", f"{payload.get('total_failures', 0):,}"],
            ["Requests / Sec (RPS)", f"{payload.get('requests_per_sec', 0):.2f}"],
            ["Error Rate (%)", f"{payload.get('error_rate_pct', 0):.2f}%"],
            ["Throughput (MB/s)", f"{payload.get('throughput_mb_s', 0):.2f}"],
        ]
        story.append(self._create_table(bm_data, col_widths=[250, 200]))
        story.append(Spacer(1, 20))

        story.append(Paragraph("Latency Percentiles", self.styles["SectionHeader"]))
        lat_data = [
            ["Percentile", "Latency (ms)"],
            ["Average", f"{payload.get('avg_latency_ms', 0):.1f}"],
            [
                "P50 (Median)",
                f"{payload.get('p50_latency_ms', payload.get('avg_latency_ms', 0)):.1f}",
            ],
            ["P95", f"{payload.get('p95_latency_ms', 0):.1f}"],
            ["P99", f"{payload.get('p99_latency_ms', 0):.1f}"],
        ]
        story.append(self._create_table(lat_data, col_widths=[250, 200]))
        story.append(Spacer(1, 20))

        story.append(Paragraph("Recommendations", self.styles["SectionHeader"]))
        recommendations = payload.get("recommendations", [])
        if not recommendations:
            story.append(
                Paragraph(
                    "• No immediate scaling required. System is stable.",
                    self.styles["BodyTextCustom"],
                )
            )
        else:
            for rec in recommendations:
                story.append(
                    Paragraph(
                        f"• {rec.get('action', rec)}: {rec.get('reason', '')}",
                        self.styles["BodyTextCustom"],
                    )
                )

        doc.build(story)
        return await self._save_report_metadata(report_id, "benchmark", file_name, file_path)

    async def generate_architecture_report(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Generate a complete System Architecture PDF report."""
        report_id = str(uuid.uuid4())
        file_name = f"Architecture_Overview_{report_id[:8]}.pdf"
        file_path = REPORTS_DIR / file_name

        doc = SimpleDocTemplate(
            str(file_path),
            pagesize=A4,
            rightMargin=50,
            leftMargin=50,
            topMargin=50,
            bottomMargin=50,
        )
        story = []

        story.append(
            Paragraph("ScaleLens System Architecture Document", self.styles["ReportTitle"])
        )
        story.append(
            Paragraph(f"Generated: {self._get_timestamp()}", self.styles["BodyTextCustom"])
        )
        story.append(Spacer(1, 20))

        # Executive Summary
        story.append(Paragraph("System Overview", self.styles["SectionHeader"]))
        story.append(
            Paragraph(
                "ScaleLens is a high-performance, distributed engineering platform designed to simulate "
                "data sharding, replication, and search engine mechanics. It employs a modern microservices-style "
                "backend using FastAPI, layered over a distributed MongoDB persistence tier and a Redis caching tier, "
                "fronted by Nginx and a React SPA.",
                self.styles["BodyTextCustom"],
            )
        )

        # Tech Stack
        story.append(Paragraph("Technology Stack", self.styles["SectionHeader"]))
        stack_data = [
            ["Layer", "Technology"],
            ["Frontend", "React 18 + Vite, Recharts"],
            ["Backend API", "FastAPI (Python 3.11), Uvicorn"],
            ["Database", "MongoDB (Async Motor)"],
            ["Cache Layer", "Redis (LRU Eviction)"],
            ["Reverse Proxy", "Nginx (Gzip, Rate Limiting, Security)"],
            ["Observability", "Prometheus + Grafana"],
            ["Load Testing", "Locust (Distributed)"],
            ["CI/CD", "GitHub Actions"],
        ]
        story.append(self._create_table(stack_data, col_widths=[150, 300]))
        story.append(Spacer(1, 20))

        # Core Concepts
        concepts = [
            (
                "Consistent Hashing",
                "Distributes data evenly across nodes using a ring structure and virtual nodes to minimize data movement during scaling.",
            ),
            (
                "Sharding Strategy",
                "Data is partitioned automatically based on a hash function applied to document keys, ensuring uniform distribution.",
            ),
            (
                "Replication Strategy",
                "Data is replicated to N successive nodes on the hash ring to guarantee high availability and fault tolerance.",
            ),
            (
                "Search Engine Architecture",
                "Utilizes an inverted index mapping tokens to document IDs. Queries are resolved by set intersection for extreme speed.",
            ),
            (
                "Redis Cache Design",
                "Implements a Cache-Aside pattern. Heavy computations (forecasts, search queries) are cached with TTLs and namespaced keys.",
            ),
            (
                "Observability Stack",
                "Custom Prometheus middleware exposes latency histograms and RPS counters, visualized in an auto-provisioned Grafana dashboard.",
            ),
            (
                "Deployment Architecture",
                "Containerized via Docker, deployed to AWS ECS Fargate, with all external traffic passing through an Nginx load balancer.",
            ),
        ]

        for title, desc in concepts:
            story.append(Paragraph(title, self.styles["SectionHeader"]))
            story.append(Paragraph(desc, self.styles["BodyTextCustom"]))
            story.append(Spacer(1, 5))

        doc.build(story)
        return await self._save_report_metadata(report_id, "architecture", file_name, file_path)
