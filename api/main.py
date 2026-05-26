"""FastAPI main application entry point."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from llm_monitor import __version__, MetricsCollector, Storage, setup_tracing
from llm_monitor.metrics import METRICS_REGISTRY

from .routers import health, stats, requests, llm, reports


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    storage = Storage()

    # Set up OpenTelemetry
    service_name = os.environ.get("OTEL_SERVICE_NAME", "llm-cost-monitor")
    exporter = os.environ.get("OTEL_EXPORTER", "console")
    setup_tracing(service_name, exporter)

    # Set service info
    metrics = MetricsCollector()
    metrics.set_service_info(__version__, os.environ.get("ENVIRONMENT", "production"))

    yield

    # Shutdown
    pass


app = FastAPI(
    title="LLM Cost Monitor",
    description="Production-grade observability for LLM usage, costs, latency, and errors",
    version=__version__,
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, tags=["health"])
app.include_router(stats.router, prefix="/api/v1", tags=["stats"])
app.include_router(requests.router, prefix="/api/v1", tags=["requests"])
app.include_router(llm.router, prefix="/api/v1", tags=["llm"])
app.include_router(reports.router, prefix="/api/v1", tags=["reports"])


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "service": "llm-cost-monitor",
        "version": __version__,
        "docs": "/docs",
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    metrics_output = []

    # Collect all metrics
    for collector in METRICS_REGISTRY.collectors:
        try:
            for metric in collector.collect():
                metrics_output.append(f"# HELP {metric.name} {metric.documentation}")
                metrics_output.append(f"# TYPE {metric.name} {metric.type}")

                for sample in metric.samples:
                    labels = ",".join(
                        f'{sample.labels.get("__name__", "")}="{sample.labels.get(label, "")}"'
                        for label in sorted(sample.labels.keys())
                        if label != "__name__"
                    )
                    if labels:
                        metrics_output.append(f"{sample.name}{{{labels}}} {sample.value}")
                    else:
                        metrics_output.append(f"{sample.name} {sample.value}")
        except Exception:
            pass

    return Response(content="\n".join(metrics_output), media_type="text/plain")


@app.get("/healthz")
async def healthz():
    """Kubernetes-style health check."""
    return {"status": "healthy"}


@app.get("/ready")
async def ready():
    """Readiness check."""
    try:
        storage = Storage()
        with storage.get_connection() as conn:
            conn.execute("SELECT 1")
        return {"status": "ready"}
    except Exception as e:
        return {"status": "not_ready", "error": str(e)}, 503