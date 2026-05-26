"""Stats API router."""

from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

from llm_monitor import Storage

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
async def get_stats(
    start_date: Optional[str] = Query(None, description="Start date (ISO format)"),
    end_date: Optional[str] = Query(None, description="End date (ISO format)"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    model: Optional[str] = Query(None, description="Filter by model"),
):
    """Get aggregated statistics."""
    storage = Storage()

    start = datetime.fromisoformat(start_date) if start_date else None
    end = datetime.fromisoformat(end_date) if end_date else None

    stats = storage.get_stats(start_date=start, end_date=end)

    # Add filtering if specified
    if provider or model:
        filtered_requests = storage.get_requests(
            provider=provider,
            model=model,
            start_date=start,
            end_date=end,
            limit=10000,
        )

        total_tokens = sum(r.get("total_tokens", 0) for r in filtered_requests)
        total_cost = sum(r.get("cost_usd", 0) for r in filtered_requests)
        error_count = sum(1 for r in filtered_requests if r.get("status") == "error")

        stats["total_tokens"] = total_tokens
        stats["total_cost"] = total_cost
        stats["error_count"] = error_count
        stats["error_rate"] = error_count / len(filtered_requests) if filtered_requests else 0

    return stats


@router.get("/cost")
async def get_cost_breakdown(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
):
    """Get cost breakdown by model and provider."""
    storage = Storage()
    start_date = datetime.utcnow() - timedelta(days=days)

    stats = storage.get_stats(start_date=start_date)

    breakdown = {
        "total_cost_usd": stats.get("total_cost", 0),
        "by_provider": {},
        "by_model": {},
        "daily_cost": stats.get("daily_cost", []),
    }

    # Aggregate by provider
    for model_stat in stats.get("by_model", []):
        provider = model_stat.get("provider", "unknown")
        cost = model_stat.get("total_cost", 0)

        if provider not in breakdown["by_provider"]:
            breakdown["by_provider"][provider] = 0.0
        breakdown["by_provider"][provider] += cost

        model_name = model_stat.get("model", "unknown")
        if model_name not in breakdown["by_model"]:
            breakdown["by_model"][model_name] = {
                "provider": provider,
                "cost_usd": 0.0,
                "request_count": 0,
            }
        breakdown["by_model"][model_name]["cost_usd"] += cost
        breakdown["by_model"][model_name]["request_count"] += model_stat.get("request_count", 0)

    return breakdown


@router.get("/latency")
async def get_latency_stats(
    hours: int = Query(24, ge=1, le=168, description="Number of hours to analyze"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    model: Optional[str] = Query(None, description="Filter by model"),
):
    """Get latency percentiles."""
    storage = Storage()
    percentiles = storage.get_latency_percentiles(provider=provider, model=model, hours=hours)

    return {
        "hours": hours,
        "provider": provider,
        "model": model,
        "percentiles": percentiles,
    }


@router.get("/models")
async def get_model_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to analyze"),
):
    """Get usage statistics by model."""
    storage = Storage()
    start_date = datetime.utcnow() - timedelta(days=days)

    stats = storage.get_stats(start_date=start_date)

    models = []
    for model_stat in stats.get("by_model", []):
        models.append({
            "model": model_stat.get("model"),
            "provider": model_stat.get("provider"),
            "request_count": model_stat.get("request_count", 0),
            "total_cost": model_stat.get("total_cost", 0),
            "avg_latency_ms": model_stat.get("avg_duration", 0),
        })

    # Sort by request count
    models.sort(key=lambda x: x["request_count"], reverse=True)

    return {
        "days": days,
        "models": models,
        "total_requests": sum(m["request_count"] for m in models),
    }