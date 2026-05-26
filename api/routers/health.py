"""Health check router."""

from datetime import datetime

from fastapi import APIRouter

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check():
    """Basic health check."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/detailed")
async def detailed_health():
    """Detailed health check including component status."""
    from llm_monitor import Storage

    components = {
        "api": "healthy",
        "storage": "unknown",
    }

    # Check storage
    try:
        storage = Storage()
        with storage.get_connection() as conn:
            conn.execute("SELECT 1")
        components["storage"] = "healthy"
    except Exception as e:
        components["storage"] = f"unhealthy: {str(e)}"

    overall = "healthy" if all(v == "healthy" for v in components.values()) else "degraded"

    return {
        "status": overall,
        "timestamp": datetime.utcnow().isoformat(),
        "components": components,
    }