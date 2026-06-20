"""
report_generator.py
Automatic benchmark report generator for ScaleLens.

Reads the CSV files produced by Locust's --csv flag and generates:
  1. A human-readable Markdown report.
  2. A JSON summary (machine-readable, used by CI to gate deploys).

Usage:
  python report_generator.py --csv ./reports/benchmark --out ./reports/

The ScaleLens docker-compose locust service runs this automatically
after every headless test run.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path


# ── Thresholds (fail CI if exceeded) ─────────────────────────────────────────
THRESHOLD_P95_MS   = 500   # 500 ms P95 target
THRESHOLD_ERROR_PCT = 1.0  # <1% error rate target
THRESHOLD_RPS_MIN  = 50    # at least 50 req/s throughput


def _read_stats(csv_prefix: str) -> list[dict]:
    path = Path(f"{csv_prefix}_stats.csv")
    if not path.exists():
        print(f"⚠  Stats CSV not found: {path}", file=sys.stderr)
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _read_history(csv_prefix: str) -> list[dict]:
    path = Path(f"{csv_prefix}_stats_history.csv")
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _find_total(rows: list[dict]) -> dict | None:
    for r in rows:
        if r.get("Name") == "Aggregated":
            return r
    return rows[-1] if rows else None


def generate_report(csv_prefix: str, out_dir: str) -> dict:
    """
    Parse Locust CSV output and write Markdown + JSON reports.
    Returns the JSON summary dict.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    stats   = _read_stats(csv_prefix)
    total   = _find_total(stats)

    if not total:
        print("No stats data found — was the test run?", file=sys.stderr)
        return {}

    # ── Extract numbers ────────────────────────────────────────────────────
    def f(key: str) -> float:
        try: return float(total.get(key) or 0)
        except ValueError: return 0.0

    total_reqs   = int(f("Request Count"))
    total_fails  = int(f("Failure Count"))
    avg_ms       = round(f("Average Response Time"), 2)
    p95_ms       = round(f("95%"), 2)
    p99_ms       = round(f("99%"), 2)
    rps          = round(f("Requests/s"), 2)
    error_pct    = round(total_fails / total_reqs * 100 if total_reqs else 0, 2)

    # ── Per-endpoint rows (exclude Aggregated) ─────────────────────────────
    endpoints = [r for r in stats if r.get("Name") != "Aggregated"]

    # ── CI pass/fail ──────────────────────────────────────────────────────
    p95_ok    = p95_ms    <= THRESHOLD_P95_MS
    error_ok  = error_pct <= THRESHOLD_ERROR_PCT
    rps_ok    = rps       >= THRESHOLD_RPS_MIN
    passed    = p95_ok and error_ok and rps_ok

    # ── Scaling recommendations ────────────────────────────────────────────
    recommendations = []
    if not p95_ok:
        recommendations.append(
            f"⚠ P95 latency {p95_ms}ms exceeds {THRESHOLD_P95_MS}ms target. "
            "Consider: adding Redis cache, horizontal scaling, or query optimisation."
        )
    if not error_ok:
        recommendations.append(
            f"⚠ Error rate {error_pct}% exceeds {THRESHOLD_ERROR_PCT}% target. "
            "Check logs for 5xx responses and consider circuit breakers."
        )
    if not rps_ok:
        recommendations.append(
            f"⚠ Throughput {rps} req/s is below {THRESHOLD_RPS_MIN} req/s minimum. "
            "Consider adding backend replicas or upgrading instance size."
        )
    if passed:
        recommendations.append("✅ All thresholds passed. System is performing within targets.")

    # ── JSON summary ──────────────────────────────────────────────────────
    summary = {
        "generated_at":     datetime.utcnow().isoformat() + "Z",
        "total_requests":   total_reqs,
        "total_failures":   total_fails,
        "requests_per_sec": rps,
        "avg_latency_ms":   avg_ms,
        "p95_latency_ms":   p95_ms,
        "p99_latency_ms":   p99_ms,
        "error_rate_pct":   error_pct,
        "ci_passed":        passed,
        "thresholds": {
            "p95_ms_limit":      THRESHOLD_P95_MS,
            "error_pct_limit":   THRESHOLD_ERROR_PCT,
            "min_rps":           THRESHOLD_RPS_MIN,
        },
        "recommendations":  recommendations,
        "per_endpoint": [
            {
                "name":     e.get("Name"),
                "method":   e.get("Type"),
                "requests": int(e.get("Request Count") or 0),
                "failures": int(e.get("Failure Count") or 0),
                "avg_ms":   round(float(e.get("Average Response Time") or 0), 2),
                "p95_ms":   round(float(e.get("95%") or 0), 2),
                "p99_ms":   round(float(e.get("99%") or 0), 2),
                "rps":      round(float(e.get("Requests/s") or 0), 2),
            }
            for e in endpoints
        ],
    }

    json_path = out_path / "benchmark_report.json"
    with open(json_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"📄 JSON report: {json_path}")

    # ── Markdown report ───────────────────────────────────────────────────
    status_icon = "✅ PASSED" if passed else "❌ FAILED"
    md_lines = [
        f"# ScaleLens Load Test Report",
        f"",
        f"**Generated:** {summary['generated_at']}  ",
        f"**CI Status:** {status_icon}",
        f"",
        f"## Summary",
        f"",
        f"| Metric | Value | Target | Status |",
        f"|--------|-------|--------|--------|",
        f"| Requests/sec | {rps} | ≥ {THRESHOLD_RPS_MIN} | {'✅' if rps_ok else '❌'} |",
        f"| Avg Latency | {avg_ms} ms | — | — |",
        f"| P95 Latency | {p95_ms} ms | ≤ {THRESHOLD_P95_MS} ms | {'✅' if p95_ok else '❌'} |",
        f"| P99 Latency | {p99_ms} ms | — | — |",
        f"| Error Rate | {error_pct}% | ≤ {THRESHOLD_ERROR_PCT}% | {'✅' if error_ok else '❌'} |",
        f"| Total Requests | {total_reqs} | — | — |",
        f"| Total Failures | {total_fails} | — | — |",
        f"",
        f"## Recommendations",
        f"",
        *[f"- {r}" for r in recommendations],
        f"",
        f"## Per-Endpoint Breakdown",
        f"",
        f"| Endpoint | Requests | Failures | Avg ms | P95 ms | P99 ms | RPS |",
        f"|----------|----------|----------|--------|--------|--------|-----|",
        *[
            f"| {e['name']} | {e['requests']} | {e['failures']} "
            f"| {e['avg_ms']} | {e['p95_ms']} | {e['p99_ms']} | {e['rps']} |"
            for e in summary["per_endpoint"]
        ],
    ]

    md_path = out_path / "benchmark_report.md"
    with open(md_path, "w") as f:
        f.write("\n".join(md_lines))
    print(f"📝 Markdown report: {md_path}")

    # ── CI exit code ──────────────────────────────────────────────────────
    return summary


def main():
    parser = argparse.ArgumentParser(description="Generate ScaleLens benchmark report")
    parser.add_argument("--csv", default="./reports/benchmark",
                        help="Locust CSV prefix (same as --csv flag to locust)")
    parser.add_argument("--out", default="./reports/",
                        help="Output directory for the generated reports")
    parser.add_argument("--fail-on-threshold", action="store_true",
                        help="Exit with code 1 if any threshold is breached (for CI)")
    args = parser.parse_args()

    summary = generate_report(args.csv, args.out)
    if args.fail_on_threshold and not summary.get("ci_passed", True):
        print("\n❌ Load test FAILED — thresholds breached.", file=sys.stderr)
        sys.exit(1)
    print("\n✅ Report generation complete.")


if __name__ == "__main__":
    main()
