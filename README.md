# LLM Cost & Token Monitoring Dashboard

A production-grade observability stack for tracking LLM usage, costs, latency, and errors. Built for engineers who run AI in production and need to understand what's actually happening under the hood.

## The Core Idea

The star of the project is the `llm_monitor` instrumentation library — a thin wrapper around any LLM API call that records everything: latency, token usage, cost, errors, model, prompt size. Drop it into any Python project, and you get instant Prometheus metrics + OpenTelemetry traces.

```python
from llm_monitor import LLMMonitor

monitor = LLMMonitor()
response = monitor.call("openai", "What is 2+2?")
# behind the scenes: records everything, exposes Prometheus metrics, emits trace
```

## Features

- **Instrumentation Library** — Drop-in wrapper for OpenAI and Anthropic APIs
- **Prometheus Metrics** — Request count, latency, token usage, cost, error rates
- **Grafana Dashboards** — Pre-built visualizations for cost, latency, and usage
- **Alerting** — Configurable alerts for cost spikes, high error rates, latency degradation
- **Daily Reports** — Automated daily usage reports
- **OpenTelemetry Tracing** — Full distributed tracing support
- **SQLite Storage** — Zero-config local storage (optional Postgres for production)
- **Docker Compose** — One command brings up the full stack

## Quick Start

### Prerequisites

- Python 3.10+
- Docker and Docker Compose
- OpenAI API key (and/or Anthropic API key)

### 1. Clone and Configure

```bash
git clone https://github.com/yourusername/llm-cost-monitor.git
cd llm-cost-monitor

# Copy and edit configuration
cp config.example.yaml config.yaml
```

### 2. Set Your API Keys

```bash
export OPENAI_API_KEY="sk-..."
export ANTHROPIC_API_KEY="sk-ant-..."
```

Or edit `config.yaml`:

```yaml
llm:
  providers:
    openai:
      api_key: "${OPENAI_API_KEY}"
```

### 3. Launch the Stack

```bash
docker-compose up -d
```

### 4. Access the Services

| Service | URL | Default Credentials |
|---------|-----|---------------------|
| API | http://localhost:8000 | - |
| API Docs | http://localhost:8000/docs | - |
| Grafana | http://localhost:3000 | admin / admin |
| Prometheus | http://localhost:9090 | - |

## Usage

### Using the Instrumentation Library

#### OpenAI

```python
from llm_monitor import OpenAIClient

client = OpenAIClient(api_key="sk-...")
response = client.call(
    messages=[{"role": "user", "content": "Hello!"}],
    model="gpt-4o",
    temperature=0.7,
)
print(f"Cost: ${response['cost_usd']:.6f}")
print(f"Latency: {response['duration_ms']:.0f}ms")
```

#### Anthropic

```python
from llm_monitor import AnthropicClient

client = AnthropicClient(api_key="sk-ant-...")
response = client.call(
    prompt="What is the capital of France?",
    system_prompt="You are a helpful assistant.",
    model="claude-3-5-sonnet-20241022",
)
print(f"Cost: ${response['cost_usd']:.6f}")
```

#### Unified Interface

```python
from llm_monitor import LLMMonitor

monitor = LLMMonitor()

# OpenAI
result = monitor.call("openai", "Hello!", model="gpt-4o")

# Anthropic
result = monitor.call("anthropic", "Hello!", model="claude-3-5-sonnet")
```

### Using the API Proxy

```bash
# OpenAI call via proxy
curl -X POST http://localhost:8000/api/v1/llm/openai \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [{"role": "user", "content": "Hello!"}],
    "model": "gpt-4o"
  }'

# Get statistics
curl http://localhost:8000/api/v1/stats

# Get cost breakdown
curl http://localhost:8000/api/v1/stats/cost

# Get daily report
curl http://localhost:8000/api/v1/reports/daily
```

## API Reference

### Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/healthz` | Kubernetes health check |
| GET | `/ready` | Readiness check |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/v1/stats` | Aggregated statistics |
| GET | `/api/v1/stats/cost` | Cost breakdown |
| GET | `/api/v1/stats/latency` | Latency percentiles |
| GET | `/api/v1/stats/models` | Usage by model |
| GET | `/api/v1/requests` | Recent requests |
| GET | `/api/v1/requests/recent` | Recent requests (time-based) |
| POST | `/api/v1/llm/openai` | Proxy OpenAI call |
| POST | `/api/v1/llm/anthropic` | Proxy Anthropic call |
| POST | `/api/v1/reports/daily` | Generate daily report |
| GET | `/api/v1/reports/daily` | Get daily report |
| GET | `/api/v1/reports/weekly` | Get weekly report |

### Prometheus Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `llm_requests_total` | Counter | model, provider, status | Total requests |
| `llm_request_duration_seconds` | Histogram | model, provider | Request latency |
| `llm_tokens_used_total` | Counter | model, provider, token_type | Token usage |
| `llm_cost_total` | Counter | model, provider | Estimated cost in USD |
| `llm_errors_total` | Counter | model, provider, error_type | Error counts |
| `llm_rate_limit_hits_total` | Counter | provider | Rate limit hits |
| `llm_active_requests` | Gauge | provider | Currently active requests |

## Configuration

All configuration is done via `config.yaml`:

```yaml
llm:
  providers:
    openai:
      api_key: "${OPENAI_API_KEY}"
      default_model: "gpt-4o"
      cost_per_1k_input: 0.00225
      cost_per_1k_output: 0.009
    anthropic:
      api_key: "${ANTHROPIC_API_KEY}"
      default_model: "claude-3-5-sonnet-20241022"
      cost_per_1k_input: 0.003
      cost_per_1k_output: 0.015

storage:
  type: "sqlite"
  path: "data/metrics.db"

alerts:
  cost_spike_threshold: 2.0    # Alert at 2x daily average
  error_rate_threshold: 0.05   # Alert at 5% error rate
  latency_p95_threshold_ms: 5000  # Alert at 5s p95

otel:
  service_name: "llm-cost-monitor"
  exporter: "console"  # Options: console, otlp, jaeger
```

## Alerting

Pre-configured alerts for:

- **Cost Spike** — Triggered when hourly cost exceeds 2x the 7-day average
- **High Error Rate** — Triggered when error rate exceeds 5%
- **Latency Degradation** — Triggered when p95 latency exceeds 5 seconds
- **Rate Limit Hits** — Triggered when rate limit hits exceed 10 per 15 minutes

Alerts are defined in `alerting/alerts.yml` and can be viewed in Grafana.

## Development

### Local Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run the API
uvicorn api.main:app --reload
```

### Project Structure

```
llm-cost-monitor/
├── llm_monitor/           # Core instrumentation library
│   ├── __init__.py
│   ├── client.py          # LLM client wrappers
│   ├── storage.py         # Database operations
│   ├── metrics.py         # Prometheus metrics
│   ├── config.py          # Configuration loader
│   └── tracing.py         # OpenTelemetry setup
├── api/                   # FastAPI service
│   ├── main.py            # App entry point
│   ├── routers/           # API routers
│   └── background.py      # Background tasks
├── dashboard/
│   ├── grafana/           # Grafana provisioning
│   └── prometheus/        # Prometheus config
├── alerting/              # Alert rules
├── tests/                 # Test suite
├── config.example.yaml    # Configuration template
├── docker-compose.yml     # Docker Compose stack
├── Dockerfile             # API container
└── pyproject.toml         # Project metadata
```

## Monitoring in Production

### Adding to Existing Projects

```python
from llm_monitor import OpenAIClient

# Initialize with your existing API key
client = OpenAIClient(api_key=os.environ["OPENAI_API_KEY"])

# Use like normal
response = client.call(messages=[...])

# Metrics are automatically recorded
```

### Connecting to Existing Prometheus

Update your `prometheus.yml`:

```yaml
scrape_configs:
  - job_name: 'llm-cost-monitor'
    static_configs:
      - targets: ['your-host:8000']
    metrics_path: '/metrics'
```

### Using with OpenTelemetry

Set the exporter in environment:

```bash
export OTEL_EXPORTER=otlp
export OTEL_EXPORTER_ENDPOINT=http://jaeger:4317
```

## Cost Calculation

Pricing is based on token counts from API responses:

**OpenAI (as of 2024):**
- GPT-4o: $2.25/1M input, $9/1M output
- GPT-4o-mini: $0.15/1M input, $0.60/1M output

**Anthropic:**
- Claude 3.5 Sonnet: $3/1M input, $15/1M output

## License

MIT