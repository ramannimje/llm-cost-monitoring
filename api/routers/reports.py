"""Reports API router."""

import json
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

from llm_monitor import Storage

router = APIRouter(prefix="/reports", tags=["reports"])


def generate_daily_report(storage: Storage, date: str) -> dict:
    """Generate a daily report for the given date."""
    from datetime import datetime as dt

    start_date = dt.strptime(date, "%Y-%m-%d")
    end_date = start_date + timedelta(days=1)

    # Get all requests for the day
    requests = storage.get_requests(
        start_date=start_date,
        end_date=end_date,
        limit=10000,
    )

    if not requests:
        return {
            "date": date,
            "total_requests": 0,
            "total_tokens": 0,
            "total_cost_usd": 0.0,
            "error_count": 0,
            "avg_latency_ms": 0.0,
            "p95_latency_ms": 0.0,
            "p99_latency_ms": 0.0,
            "top_models": [],
        }

    # Calculate stats
    total_requests = len(requests)
    total_tokens = sum(r.get("total_tokens", 0) for r in requests)
    total_cost = sum(r.get("cost_usd", 0) for r in requests)
    error_count = sum(1 for r in requests if r.get("status") == "error")

    latencies = sorted([r.get("duration_ms", 0) for r in requests])
    n = len(latencies)

    avg_latency = sum(latencies) / n if n > 0 else 0
    p95_latency = latencies[int(n * 0.95)] if n > 0 else 0
    p99_latency = latencies[int(n * 0.99)] if n > 0 else 0

    # Top models
    model_stats = {}
    for r in requests:
        model = r.get("model", "unknown")
        if model not in model_stats:
            model_stats[model] = {
                "model": model,
                "provider": r.get("provider", "unknown"),
                "count": 0,
                "cost": 0.0,
            }
        model_stats[model]["count"] += 1
        model_stats[model]["cost"] += r.get("cost_usd", 0)

    top_models = sorted(model_stats.values(), key=lambda x: x["cost"], reverse=True)[:5]

    # Slowest requests
    slowest = sorted(requests, key=lambda x: x.get("duration_ms", 0), reverse=True)[:10]
    slowest_requests = [
        {
            "request_id": r.get("request_id"),
            "model": r.get("model"),
            "duration_ms": r.get("duration_ms", 0),
            "status": r.get("status"),
        }
        for r in slowest
    ]

    report = {
        "date": date,
        "generated_at": datetime.utcnow().isoformat(),
        "total_requests": total_requests,
        "total_tokens": total_tokens,
        "total_cost_usd": round(total_cost, 6),
        "error_count": error_count,
        "error_rate": round(error_count / total_requests, 4) if total_requests > 0 else 0,
        "avg_latency_ms": round(avg_latency, 2),
        "p95_latency_ms": round(p95_latency, 2),
        "p99_latency_ms": round(p99_latency, 2),
        "top_models": top_models,
        "slowest_requests": slowest_requests,
    }

    return report


@router.post("/daily")
async def trigger_daily_report(date: Optional[str] = Query(None, description="Date (YYYY-MM-DD), defaults to today")):
    """Generate a daily report."""
    storage = Storage()
    report_date = date or datetime.utcnow().strftime("%Y-%m-%d")

    report = generate_daily_report(storage, report_date)

    # Save to storage
    storage.save_daily_report(report_date, report)

    return {
        "success": True,
        "report": report,
    }


@router.get("/daily")
async def get_daily_report(date: Optional[str] = Query(None, description="Date (YYYY-MM-DD)")):
    """Get a daily report."""
    storage = Storage()
    report_date = date or datetime.utcnow().strftime("%Y-%m-%d")

    # Try to get from storage first
    existing = storage.get_daily_report(report_date)
    if existing:
        if existing.get("report_json"):
            report = json.loads(existing["report_json"])
        else:
            report = dict(existing)
    else:
        # Generate fresh
        report = generate_daily_report(storage, report_date)

    return {
        "date": report_date,
        "report": report,
    }


@router.get("/daily/history")
async def get_report_history(days: int = Query(30, ge=1, le=365)):
    """Get historical daily reports."""
    storage = Storage()

    reports = []
    for i in range(days):
        date = (datetime.utcnow() - timedelta(days=i)).strftime("%Y-%m-%d")
        existing = storage.get_daily_report(date)
        if existing:
            if existing.get("report_json"):
                report = json.loads(existing["report_json"])
            else:
                report = dict(existing)
            reports.append(report)
        else:
            report = generate_daily_report(storage, date)
            reports.append(report)

    return {
        "days": days,
        "reports": reports,
    }


@router.get("/weekly")
async def get_weekly_report():
    """Get weekly aggregated report."""
    storage = Storage()

    week_ago = datetime.utcnow() - timedelta(days=7)
    stats = storage.get_stats(start_date=week_ago)

    # Get daily reports for the week
    daily_reports = []
    for i in range(7):
        date = (datetime.utcnow() - timedelta(days=i)).strftime("%Y-%m-%d")
        report = generate_daily_report(storage, date)
        daily_reports.append(report)

    return {
        "period": "7 days",
        "start_date": week_ago.strftime("%Y-%m-%d"),
        "end_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "total_requests": stats.get("total_requests", 0),
        "total_cost": stats.get("total_cost", 0),
        "error_rate": stats.get("error_rate", 0),
        "daily_reports": daily_reports,
    }