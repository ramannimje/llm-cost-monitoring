"""Tests for FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from api.main import app


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_root(self, client):
        """Test root endpoint."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "llm-cost-monitor"
        assert "version" in data

    def test_healthz(self, client):
        """Test Kubernetes-style health endpoint."""
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    def test_health_endpoint(self, client):
        """Test basic health endpoint."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"

    def test_ready_endpoint(self, client):
        """Test readiness endpoint."""
        response = client.get("/ready")
        # May be 503 if database not initialized
        assert response.status_code in [200, 503]


class TestMetricsEndpoint:
    """Tests for metrics endpoint."""

    def test_metrics_endpoint(self, client):
        """Test Prometheus metrics endpoint."""
        response = client.get("/metrics")
        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        # Metrics should contain our custom metrics
        content = response.text
        assert "llm_requests_total" in content or "llm_cost_total" in content


class TestStatsEndpoints:
    """Tests for stats API endpoints."""

    def test_get_stats(self, client):
        """Test getting aggregated stats."""
        response = client.get("/api/v1/stats")
        assert response.status_code == 200
        data = response.json()
        assert "total_requests" in data
        assert "total_cost" in data

    def test_get_cost_breakdown(self, client):
        """Test getting cost breakdown."""
        response = client.get("/api/v1/stats/cost")
        assert response.status_code == 200
        data = response.json()
        assert "total_cost_usd" in data
        assert "by_provider" in data
        assert "by_model" in data

    def test_get_latency_stats(self, client):
        """Test getting latency stats."""
        response = client.get("/api/v1/stats/latency")
        assert response.status_code == 200
        data = response.json()
        assert "percentiles" in data
        assert "p50" in data["percentiles"]
        assert "p95" in data["percentiles"]

    def test_get_model_stats(self, client):
        """Test getting model stats."""
        response = client.get("/api/v1/stats/models")
        assert response.status_code == 200
        data = response.json()
        assert "models" in data
        assert "total_requests" in data


class TestRequestsEndpoints:
    """Tests for requests API endpoints."""

    def test_list_requests(self, client):
        """Test listing requests."""
        response = client.get("/api/v1/requests")
        assert response.status_code == 200
        data = response.json()
        assert "requests" in data
        assert "count" in data

    def test_list_requests_with_pagination(self, client):
        """Test listing requests with pagination."""
        response = client.get("/api/v1/requests?limit=10&offset=0")
        assert response.status_code == 200
        data = response.json()
        assert data["limit"] == 10
        assert data["offset"] == 0

    def test_recent_requests(self, client):
        """Test getting recent requests."""
        response = client.get("/api/v1/requests/recent?minutes=60")
        assert response.status_code == 200
        data = response.json()
        assert "requests" in data
        assert "minutes" in data


class TestLLMProxyEndpoints:
    """Tests for LLM proxy endpoints."""

    def test_openai_invalid_key(self, client):
        """Test OpenAI endpoint with invalid API key returns error."""
        response = client.post(
            "/api/v1/llm/openai",
            json={
                "messages": [{"role": "user", "content": "Hello"}],
            },
        )
        # Should return 500 due to no API key
        assert response.status_code == 500

    def test_anthropic_invalid_key(self, client):
        """Test Anthropic endpoint with invalid API key returns error."""
        response = client.post(
            "/api/v1/llm/anthropic",
            json={
                "prompt": "Hello",
            },
        )
        # Should return 500 due to no API key
        assert response.status_code == 500

    def test_generic_call_invalid_provider(self, client):
        """Test generic call with invalid provider."""
        response = client.post(
            "/api/v1/llm/call",
            json={
                "provider": "invalid",
                "prompt": "Hello",
            },
        )
        assert response.status_code == 400


class TestReportsEndpoints:
    """Tests for reports API endpoints."""

    def test_get_daily_report(self, client):
        """Test getting daily report."""
        response = client.get("/api/v1/reports/daily")
        assert response.status_code == 200
        data = response.json()
        assert "date" in data
        assert "report" in data

    def test_trigger_daily_report(self, client):
        """Test triggering daily report generation."""
        response = client.post("/api/v1/reports/daily")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "report" in data

    def test_get_report_history(self, client):
        """Test getting report history."""
        response = client.get("/api/v1/reports/daily/history?days=7")
        assert response.status_code == 200
        data = response.json()
        assert data["days"] == 7
        assert "reports" in data

    def test_get_weekly_report(self, client):
        """Test getting weekly report."""
        response = client.get("/api/v1/reports/weekly")
        assert response.status_code == 200
        data = response.json()
        assert "period" in data
        assert "total_requests" in data