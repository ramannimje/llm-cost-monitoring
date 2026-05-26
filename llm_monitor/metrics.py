"""Prometheus metrics collection for LLM monitoring."""

from prometheus_client import Counter, Histogram, Gauge, Info, CollectorRegistry, REGISTRY

try:
    # Try to use a separate registry to avoid conflicts
    METRICS_REGISTRY = CollectorRegistry()
except Exception:
    METRICS_REGISTRY = REGISTRY


# Request metrics
llm_requests_total = Counter(
    "llm_requests_total",
    "Total number of LLM requests",
    ["model", "provider", "status"],
    registry=METRICS_REGISTRY,
)

llm_request_duration_seconds = Histogram(
    "llm_request_duration_seconds",
    "LLM request latency in seconds",
    ["model", "provider"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 7.5, 10.0, 30.0, 60.0),
    registry=METRICS_REGISTRY,
)

# Token metrics
llm_tokens_used_total = Counter(
    "llm_tokens_used_total",
    "Total tokens used",
    ["model", "provider", "token_type"],
    registry=METRICS_REGISTRY,
)

llm_prompt_tokens = Histogram(
    "llm_prompt_tokens",
    "Distribution of prompt tokens per request",
    ["model", "provider"],
    buckets=(100, 500, 1000, 5000, 10000, 50000, 100000),
    registry=METRICS_REGISTRY,
)

llm_completion_tokens = Histogram(
    "llm_completion_tokens",
    "Distribution of completion tokens per request",
    ["model", "provider"],
    buckets=(10, 50, 100, 500, 1000, 5000, 10000),
    registry=METRICS_REGISTRY,
)

# Cost metrics
llm_cost_total = Counter(
    "llm_cost_total",
    "Total estimated cost in USD",
    ["model", "provider"],
    registry=METRICS_REGISTRY,
)

llm_daily_cost = Gauge(
    "llm_daily_cost",
    "Daily accumulated cost in USD",
    ["date"],
    registry=METRICS_REGISTRY,
)

# Error metrics
llm_errors_total = Counter(
    "llm_errors_total",
    "Total number of LLM errors",
    ["model", "provider", "error_type"],
    registry=METRICS_REGISTRY,
)

# Rate limiting metrics
llm_rate_limit_hits = Counter(
    "llm_rate_limit_hits_total",
    "Total rate limit hits",
    ["provider"],
    registry=METRICS_REGISTRY,
)

# Cache metrics
llm_cache_hits = Counter(
    "llm_cache_hits_total",
    "Total cache hits",
    ["provider"],
    registry=METRICS_REGISTRY,
)

llm_cache_misses = Counter(
    "llm_cache_misses_total",
    "Total cache misses",
    ["provider"],
    registry=METRICS_REGISTRY,
)

# System metrics
llm_active_requests = Gauge(
    "llm_active_requests",
    "Number of currently active LLM requests",
    ["provider"],
    registry=METRICS_REGISTRY,
)

# Service info
service_info = Info(
    "llm_monitor",
    "LLM Cost Monitor service information",
    registry=METRICS_REGISTRY,
)


class MetricsCollector:
    """Collect and record LLM metrics."""

    def __init__(self, registry=None):
        self._registry = registry or METRICS_REGISTRY

    def record_request(
        self,
        model: str,
        provider: str,
        status: str,
        duration: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        cost: float = 0.0,
        error_type: str = None,
    ) -> None:
        """Record metrics for an LLM request."""
        # Record request count
        llm_requests_total.labels(model=model, provider=provider, status=status).inc()

        # Record duration
        llm_request_duration_seconds.labels(model=model, provider=provider).observe(duration)

        # Record tokens
        if prompt_tokens > 0:
            llm_tokens_used_total.labels(
                model=model, provider=provider, token_type="prompt"
            ).inc(prompt_tokens)
            llm_prompt_tokens.labels(model=model, provider=provider).observe(prompt_tokens)

        if completion_tokens > 0:
            llm_tokens_used_total.labels(
                model=model, provider=provider, token_type="completion"
            ).inc(completion_tokens)
            llm_completion_tokens.labels(model=model, provider=provider).observe(completion_tokens)

        # Record cost
        if cost > 0:
            llm_cost_total.labels(model=model, provider=provider).inc(cost)

        # Record errors
        if error_type:
            llm_errors_total.labels(model=model, provider=provider, error_type=error_type).inc()

    def record_rate_limit(self, provider: str) -> None:
        """Record a rate limit hit."""
        llm_rate_limit_hits.labels(provider=provider).inc()

    def record_cache_hit(self, provider: str) -> None:
        """Record a cache hit."""
        llm_cache_hits.labels(provider=provider).inc()

    def record_cache_miss(self, provider: str) -> None:
        """Record a cache miss."""
        llm_cache_misses.labels(provider=provider).inc()

    def set_active_requests(self, provider: str, count: int) -> None:
        """Set the number of active requests."""
        llm_active_requests.labels(provider=provider).set(count)

    def update_daily_cost(self, date: str, cost: float) -> None:
        """Update the daily cost gauge."""
        llm_daily_cost.labels(date=date).set(cost)

    def set_service_info(self, version: str, environment: str = "production") -> None:
        """Set service information."""
        service_info.info({"version": version, "environment": environment})


# Global metrics collector instance
metrics_collector = MetricsCollector()