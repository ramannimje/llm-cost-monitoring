# LLM Cost & Token Monitoring Dashboard

## Overview

A production-grade observability stack for tracking LLM usage, costs, latency, and errors. Designed for engineers who run AI in production and need to understand what's actually happening under the hood.

## The Core Idea

The star of the project is the `llm_monitor` instrumentation library — a thin wrapper around any LLM API call that records everything: latency, token usage, cost, errors, model, prompt size. Drop it into any Python project, and you get instant Prometheus metrics + OpenTelemetry traces.

```
pip install llm-cost-monitor

from llm_monitor import LLMMonitor

monitor = LLMMonitor()
response = monitor.call("gpt-4", prompt, system_prompt=system)
# behind the scenes: records everything, exposes Prometheus metrics, emits trace
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Your Application                          │
│   ┌─────────────────────────────────────────────────────────┐   │
│   │                   llm_monitor library                   │   │
│   │  ┌─────────────┐  ┌─────────────┐  ┌─────────────────┐  │   │
│   │  │ OpenAI client │ │ Anthropic  │  │  Generic wrapper │  │   │
│   │  └─────────────┘  └─────────────┘  └─────────────────┘  │   │
│   │         │                │                    │          │   │
│   │         └────────────────┴────────────────────┘          │   │
│   │                         │                                 │   │
│   │              ┌──────────▼──────────┐                    │   │
│   │              │   Metrics Collector  │                    │   │
│   │              └──────────┬──────────┘                    │   │
│   └────────────────────────┼────────────────────────────────┘   │
│                            │                                     │
│              ┌─────────────▼──────────────┐                    │
│              │      FastAPI Service        │                    │
│              │   (metrics, health, reports)│                    │
│              └─────────────┬──────────────┘                    │
└────────────────────────────┼────────────────────────────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        │                    │                    │
   ┌────▼────┐        ┌─────▼─────┐        ┌────▼────┐
   │Prometheus│        │  SQLite   │        │ OpenTel │
   │(scrape)  │        │ (storage) │        │(traces) │
   └────┬────┘        └───────────┘        └─────────┘
        │
   ┌────▼────┐
   │ Grafana │
   │(dashboards)│
   └─────────┘
```

## Features

### Core (what gets built)
- [x] `llm_monitor` instrumentation library with OpenAI and Anthropic clients
- [x] Prometheus metrics endpoint (`/metrics`)
- [x] SQLite storage for request history
- [x] FastAPI service with REST API
- [x] Grafana dashboards (cost over time, latency p50/p95/p99, error rates, token breakdown)
- [x] Docker Compose full stack
- [x] Alerting rules (cost spike, high error rate, latency)
- [x] Daily usage reports
- [x] OpenTelemetry tracing
- [x] Tests

### Nice-to-have (documented, can be added)
- [ ] Request replay
- [ ] Cache hit ratio tracking
- [ ] Kubernetes manifests

## Stack

| Component | Technology | Why |
|-----------|------------|-----|
| Instrumentation | Python `llm_monitor` | Works in any project |
| API | FastAPI + Uvicorn | Fast, async, self-documenting |
| Metrics | Prometheus + prometheus-client | Industry standard |
| Storage | SQLite (dev) / Postgres (prod) | Zero config for dev |
| Dashboards | Grafana | Powerful, works with Prometheus |
| Tracing | OpenTelemetry | Vendor-neutral |
| Container | Docker Compose | One command up |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/metrics` | Prometheus metrics |
| GET | `/api/v1/stats` | Aggregated statistics |
| GET | `/api/v1/requests` | Recent requests with pagination |
| GET | `/api/v1/cost` | Cost breakdown by model/provider |
| GET | `/api/v1/latency` | Latency percentiles |
| POST | `/api/v1/report/daily` | Trigger daily report |
| GET | `/api/v1/report/daily` | Get daily report |
| POST | `/api/v1/llm/openai` | Proxy OpenAI call with instrumentation |
| POST | `/api/v1/llm/anthropic` | Proxy Anthropic call with instrumentation |

## Prometheus Metrics

| Metric | Type | Labels | Description |
|--------|------|--------|-------------|
| `llm_requests_total` | Counter | model, provider, status | Total requests |
| `llm_request_duration_seconds` | Histogram | model, provider | Request latency |
| `llm_tokens_used_total` | Counter | model, provider, type (prompt/completion) | Token usage |
| `llm_cost_total` | Counter | model, provider | Estimated cost in USD |
| `llm_errors_total` | Counter | model, provider, error_type | Error counts |
| `llm_prompt_tokens` | Histogram | model, provider | Prompt token distribution |
| `llm_completion_tokens` | Histogram | model, provider | Completion token distribution |

## Configuration

All via `config.yaml`:

```yaml
llm:
  providers:
    openai:
      api_key: ${OPENAI_API_KEY}
      default_model: "gpt-4o"
      cost_per_1k_input: 0.00225
      cost_per_1k_output: 0.009
    anthropic:
      api_key: ${ANTHROPIC_API_KEY}
      default_model: "claude-3-5-sonnet-20241022"
      cost_per_1k_input: 0.003
      cost_per_1k_output: 0.015

storage:
  type: "sqlite"
  path: "data/metrics.db"

prometheus:
  port: 9090
  scrape_interval: "15s"

grafana:
  port: 3000

otel:
  service_name: "llm-cost-monitor"
  exporter: "console"  # or "jaeger", "otlp"

alerts:
  cost_spike_threshold: 2.0  # 2x daily average
  error_rate_threshold: 0.05  # 5%
  latency_p95_threshold_ms: 5000
```

## Alerting Rules

1. **Cost Spike** — Alert when daily cost exceeds 2x the 7-day average
2. **High Error Rate** — Alert when error rate exceeds 5%
3. **Latency Degradation** — Alert when p95 latency exceeds 5s
4. **API Quota Warning** — Alert when approaching rate limits

## Daily Report

Generated at midnight (configurable), includes:
- Total requests, tokens, cost
- Breakdown by model
- Top 10 slowest requests
- Error summary
- Recommendations

## Installation & Usage

```bash
# Clone
git clone https://github.com/yourusername/llm-cost-monitor.git
cd llm-cost-monitor

# Configure
cp config.example.yaml config.yaml
# Edit config.yaml with your API keys

# Run
docker-compose up -d

# Access
# Grafana: http://localhost:3000 (admin/admin)
# API: http://localhost:8000
# Prometheus: http://localhost:9090
```

## Development

```bash
# Local development
pip install -e .

# Run tests
pytest tests/ -v

# Run just the API
uvicorn api.main:app --reload
```

## Project Structure

```
llm-cost-monitor/
├── llm_monitor/           # Core instrumentation library
│   ├── __init__.py
│   ├── client.py          # LLM client wrappers
│   ├── storage.py          # Database operations
│   ├── metrics.py          # Prometheus metrics
│   ├── config.py           # Configuration loader
│   └── tracing.py         # OpenTelemetry setup
├── api/                   # FastAPI service
│   ├── __init__.py
│   ├── main.py            # App entry point
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── health.py
│   │   ├── stats.py
│   │   ├── requests.py
│   │   ├── llm.py
│   │   └── reports.py
│   └── background.py     # Daily report scheduler
├── dashboard/
│   ├── grafana/
│   │   └── provisioning/
│   │       ├── dashboards/
│   │       └── datasources/
│   └── prometheus/
│       └── prometheus.yml
├── alerting/
│   └── alerts.yml
├── tests/
│   ├── __init__.py
│   ├── test_client.py
│   ├── test_metrics.py
│   └── test_api.py
├── config.example.yaml
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `OPENAI_API_KEY` | Yes | OpenAI API key |
| `ANTHROPIC_API_KEY` | No | Anthropic API key (if using Claude) |
| `DATABASE_URL` | No | Postgres connection string (overrides SQLite) |
| `OTEL_EXPORTER` | No | OpenTelemetry exporter (console/jaeger/otlp) |

## Cost Calculation

OpenAI pricing (as of 2024):
- GPT-4o: $2.25/1M input, $9/1M output
- GPT-4o-mini: $0.15/1M input, $0.60/1M output

Anthropic pricing:
- Claude 3.5 Sonnet: $3/1M input, $15/1M output

Costs are calculated per-request using token counts from API response.

## License

MIT