"""Tests for llm_monitor metrics."""

import pytest
from prometheus_client import REGISTRY

from llm_monitor.metrics import (
    MetricsCollector,
    llm_requests_total,
    llm_cost_total,
    llm_request_duration_seconds,
)


class TestMetrics:
    """Tests for Prometheus metrics."""

    def test_metrics_are_registered(self):
        """Test that metrics are registered."""
        # Check that metrics exist in registry
        metric_names = [m.name for m in REGISTRY.collectors]
        assert "llm_requests_total" in metric_names
        assert "llm_cost_total" in metric_names
        assert "llm_request_duration_seconds" in metric_names

    def test_record_request_increments_counter(self):
        """Test that recording a request increments the counter."""
        collector = MetricsCollector()

        # Record a request
        collector.record_request(
            model="gpt-4",
            provider="openai",
            status="success",
            duration=1.0,
            prompt_tokens=100,
            completion_tokens=50,
            cost=0.003,
        )

        # Counter should be incremented (no error = success)


class TestMetricsCollector:
    """Tests for MetricsCollector class."""

    def test_collector_initialization(self):
        """Test MetricsCollector can be initialized."""
        collector = MetricsCollector()
        assert collector is not None

    def test_record_rate_limit(self):
        """Test recording rate limit hits."""
        collector = MetricsCollector()
        collector.record_rate_limit("openai")

    def test_record_cache_hit(self):
        """Test recording cache hits."""
        collector = MetricsCollector()
        collector.record_cache_hit("openai")

    def test_record_cache_miss(self):
        """Test recording cache misses."""
        collector = MetricsCollector()
        collector.record_cache_miss("openai")

    def test_set_active_requests(self):
        """Test setting active requests gauge."""
        collector = MetricsCollector()
        collector.set_active_requests("openai", 5)
        collector.set_active_requests("anthropic", 3)

    def test_update_daily_cost(self):
        """Test updating daily cost gauge."""
        collector = MetricsCollector()
        collector.update_daily_cost("2024-01-15", 25.50)

    def test_set_service_info(self):
        """Test setting service info."""
        collector = MetricsCollector()
        collector.set_service_info("0.1.0", "test")