"""Tests for llm_monitor clients."""

import pytest
from unittest.mock import Mock, patch, MagicMock

from llm_monitor.client import OpenAIClient, AnthropicClient, LLMMonitor
from llm_monitor.metrics import MetricsCollector
from llm_monitor.storage import Storage


class TestMetricsCollector:
    """Tests for MetricsCollector."""

    def test_record_request_success(self):
        """Test recording a successful request."""
        collector = MetricsCollector()

        collector.record_request(
            model="gpt-4",
            provider="openai",
            status="success",
            duration=1.5,
            prompt_tokens=100,
            completion_tokens=50,
            cost=0.003,
        )

        # Verify no exceptions raised

    def test_record_request_error(self):
        """Test recording an error request."""
        collector = MetricsCollector()

        collector.record_request(
            model="gpt-4",
            provider="openai",
            status="error",
            duration=0.5,
            error_type="api_error",
        )

    def test_record_rate_limit(self):
        """Test recording rate limit hit."""
        collector = MetricsCollector()
        collector.record_rate_limit("openai")

    def test_set_active_requests(self):
        """Test setting active requests gauge."""
        collector = MetricsCollector()
        collector.set_active_requests("openai", 5)


class TestStorage:
    """Tests for Storage."""

    def test_init_creates_database(self, tmp_path):
        """Test storage initialization creates database."""
        db_path = tmp_path / "test.db"
        storage = Storage(str(db_path))

        assert db_path.exists()

    def test_insert_request(self, tmp_path):
        """Test inserting a request record."""
        storage = Storage(str(tmp_path / "test.db"))

        request_data = {
            "request_id": "test-123",
            "provider": "openai",
            "model": "gpt-4",
            "status": "success",
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
            "cost_usd": 0.003,
            "duration_ms": 1500,
        }

        row_id = storage.insert_request(request_data)
        assert row_id > 0

    def test_get_requests_empty(self, tmp_path):
        """Test getting requests when none exist."""
        storage = Storage(str(tmp_path / "test.db"))

        requests = storage.get_requests(limit=10)
        assert requests == []

    def test_get_requests_with_data(self, tmp_path):
        """Test getting requests with data."""
        storage = Storage(str(tmp_path / "test.db"))

        # Insert test data
        for i in range(5):
            storage.insert_request({
                "request_id": f"test-{i}",
                "provider": "openai",
                "model": "gpt-4",
                "status": "success",
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
                "cost_usd": 0.003,
                "duration_ms": 1500,
            })

        requests = storage.get_requests(limit=10)
        assert len(requests) == 5

    def test_get_requests_filter_by_provider(self, tmp_path):
        """Test filtering requests by provider."""
        storage = Storage(str(tmp_path / "test.db"))

        # Insert mixed data
        storage.insert_request({
            "request_id": "test-openai",
            "provider": "openai",
            "model": "gpt-4",
            "status": "success",
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
            "cost_usd": 0.003,
            "duration_ms": 1500,
        })

        storage.insert_request({
            "request_id": "test-anthropic",
            "provider": "anthropic",
            "model": "claude-3",
            "status": "success",
            "prompt_tokens": 100,
            "completion_tokens": 50,
            "total_tokens": 150,
            "cost_usd": 0.005,
            "duration_ms": 2000,
        })

        openai_requests = storage.get_requests(provider="openai", limit=10)
        assert len(openai_requests) == 1
        assert openai_requests[0]["provider"] == "openai"

        anthropic_requests = storage.get_requests(provider="anthropic", limit=10)
        assert len(anthropic_requests) == 1
        assert anthropic_requests[0]["provider"] == "anthropic"

    def test_get_stats(self, tmp_path):
        """Test getting aggregated statistics."""
        storage = Storage(str(tmp_path / "test.db"))

        # Insert test data
        for i in range(3):
            storage.insert_request({
                "request_id": f"test-{i}",
                "provider": "openai",
                "model": "gpt-4",
                "status": "success",
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
                "cost_usd": 0.003,
                "duration_ms": 1500,
            })

        stats = storage.get_stats()
        assert stats["total_requests"] == 3
        assert stats["total_cost"] == pytest.approx(0.009, rel=1e-6)

    def test_get_latency_percentiles(self, tmp_path):
        """Test getting latency percentiles."""
        storage = Storage(str(tmp_path / "test.db"))

        # Insert requests with varying latencies
        for i in range(100):
            storage.insert_request({
                "request_id": f"test-{i}",
                "provider": "openai",
                "model": "gpt-4",
                "status": "success",
                "prompt_tokens": 100,
                "completion_tokens": 50,
                "total_tokens": 150,
                "cost_usd": 0.003,
                "duration_ms": (i + 1) * 10,  # 10ms to 1000ms
            })

        percentiles = storage.get_latency_percentiles(hours=24)
        assert percentiles["p50"] > 0
        assert percentiles["p95"] > percentiles["p50"]
        assert percentiles["p99"] > percentiles["p95"]

    def test_save_and_get_daily_report(self, tmp_path):
        """Test saving and retrieving daily reports."""
        storage = Storage(str(tmp_path / "test.db"))

        report_data = {
            "total_requests": 100,
            "total_tokens": 15000,
            "total_cost_usd": 0.50,
            "error_count": 5,
            "avg_latency_ms": 500,
            "p95_latency_ms": 800,
            "p99_latency_ms": 950,
            "top_models": [{"model": "gpt-4", "count": 100}],
        }

        storage.save_daily_report("2024-01-15", report_data)

        retrieved = storage.get_daily_report("2024-01-15")
        assert retrieved is not None
        assert retrieved["total_requests"] == 100
        assert retrieved["total_cost_usd"] == pytest.approx(0.50)


class TestOpenAIClient:
    """Tests for OpenAIClient."""

    def test_init_without_key(self):
        """Test initialization without API key."""
        client = OpenAIClient()
        assert client.client is None

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"})
    def test_init_with_env_key(self):
        """Test initialization with environment variable."""
        client = OpenAIClient()
        assert client.client is not None

    def test_calculate_cost(self):
        """Test cost calculation."""
        client = OpenAIClient(api_key="test-key")

        cost = client._calculate_cost("gpt-4", 1000, 500)
        # gpt-4: $2.25/1M input, $9/1M output
        expected = (1000 / 1000) * 0.00225 + (500 / 1000) * 0.009
        assert cost == pytest.approx(expected, rel=1e-6)

    def test_get_cache_key(self):
        """Test cache key generation."""
        client = OpenAIClient(api_key="test-key")

        messages = [{"role": "user", "content": "Hello"}]
        key1 = client._get_cache_key(messages, "gpt-4")
        key2 = client._get_cache_key(messages, "gpt-4")

        assert key1 == key2
        assert len(key1) == 64  # SHA256 hex

    def test_call_without_client(self):
        """Test calling without API key raises error."""
        client = OpenAIClient()

        with pytest.raises(ValueError, match="API key not configured"):
            client.call([{"role": "user", "content": "Hello"}])


class TestAnthropicClient:
    """Tests for AnthropicClient."""

    def test_init_without_key(self):
        """Test initialization without API key."""
        client = AnthropicClient()
        # Client might be None if anthropic not installed
        assert client.api_key == ""

    def test_calculate_cost(self):
        """Test cost calculation."""
        client = AnthropicClient(api_key="test-key")

        cost = client._calculate_cost("claude-3-5-sonnet", 1000, 500)
        # claude-3-5-sonnet: $3/1M input, $15/1M output
        expected = (1000 / 1000) * 0.003 + (500 / 1000) * 0.015
        assert cost == pytest.approx(expected, rel=1e-6)


class TestLLMMonitor:
    """Tests for LLMMonitor."""

    def test_init(self, tmp_path):
        """Test LLMMonitor initialization."""
        monitor = LLMMonitor(storage=Storage(str(tmp_path / "test.db")))
        assert monitor.openai is not None
        assert monitor.anthropic is not None

    def test_call_unsupported_provider(self, tmp_path):
        """Test calling unsupported provider raises error."""
        monitor = LLMMonitor(storage=Storage(str(tmp_path / "test.db")))

        with pytest.raises(ValueError, match="Unknown provider"):
            monitor.call("unknown", "test prompt")