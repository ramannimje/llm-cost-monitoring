"""Requests API router."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Query

from llm_monitor import Storage

router = APIRouter(prefix="/requests", tags=["requests"])


@router.get("")
async def list_requests(
    limit: int = Query(100, ge=1, le=1000, description="Number of requests to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    provider: Optional[str] = Query(None, description="Filter by provider"),
    model: Optional[str] = Query(None, description="Filter by model"),
    status: Optional[str] = Query(None, description="Filter by status"),
    start_date: Optional[str] = Query(None, description="Start date (ISO format)"),
    end_date: Optional[str] = Query(None, description="End date (ISO format)"),
):
    """List recent LLM requests with pagination."""
    storage = Storage()

    start = datetime.fromisoformat(start_date) if start_date else None
    end = datetime.fromisoformat(end_date) if end_date else None

    requests = storage.get_requests(
        provider=provider,
        model=model,
        status=status,
        start_date=start,
        end_date=end,
        limit=limit,
        offset=offset,
    )

    # Clean up request data
    for req in requests:
        if "metadata" in req and isinstance(req["metadata"], str):
            import json
            req["metadata"] = json.loads(req["metadata"])
        # Convert datetime
        if "timestamp" in req and req["timestamp"]:
            if isinstance(req["timestamp"], str):
                req["timestamp"] = req["timestamp"]
            else:
                req["timestamp"] = str(req["timestamp"])

    return {
        "requests": requests,
        "limit": limit,
        "offset": offset,
        "count": len(requests),
    }


@router.get("/recent")
async def recent_requests(
    minutes: int = Query(60, ge=1, le=1440, description="Number of minutes to look back"),
    limit: int = Query(50, ge=1, le=500, description="Number of requests to return"),
):
    """Get recent requests from the last N minutes."""
    storage = Storage()
    start_date = datetime.utcnow() - timedelta(minutes=minutes)

    requests = storage.get_requests(
        start_date=start_date,
        limit=limit,
    )

    return {
        "requests": requests,
        "minutes": minutes,
        "count": len(requests),
    }


@router.get("/{request_id}")
async def get_request(request_id: str):
    """Get a specific request by ID."""
    storage = Storage()
    requests = storage.get_requests(limit=1)

    # Search for the specific request
    all_requests = storage.get_requests(limit=1000)
    request = next((r for r in all_requests if r.get("request_id") == request_id), None)

    if not request:
        return {"error": "Request not found"}, 404

    return request


from datetime import timedelta