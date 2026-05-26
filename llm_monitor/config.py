"""Configuration loader for llm_monitor."""

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


class Config:
    """Configuration management for LLM monitoring."""

    _instance: Optional["Config"] = None
    _config: Dict[str, Any] = {}

    def __new__(cls, config_path: Optional[str] = None) -> "Config":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config(config_path)
        return cls._instance

    def _load_config(self, config_path: Optional[str] = None) -> None:
        """Load configuration from YAML file."""
        if config_path is None:
            config_path = os.environ.get(
                "LLM_MONITOR_CONFIG",
                str(Path(__file__).parent.parent / "config.yaml"),
            )

        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file) as f:
                self._config = yaml.safe_load(f) or {}
        else:
            self._config = self._default_config()

        self._apply_env_overrides()

    def _default_config(self) -> Dict[str, Any]:
        """Return default configuration."""
        return {
            "llm": {
                "providers": {
                    "openai": {
                        "api_key": os.environ.get("OPENAI_API_KEY", ""),
                        "default_model": "gpt-4o",
                        "cost_per_1k_input": 0.00225,
                        "cost_per_1k_output": 0.009,
                    },
                    "anthropic": {
                        "api_key": os.environ.get("ANTHROPIC_API_KEY", ""),
                        "default_model": "claude-3-5-sonnet-20241022",
                        "cost_per_1k_input": 0.003,
                        "cost_per_1k_output": 0.015,
                    },
                },
            },
            "storage": {
                "type": os.environ.get("STORAGE_TYPE", "sqlite"),
                "path": os.environ.get("DATABASE_PATH", "data/metrics.db"),
            },
            "prometheus": {
                "port": int(os.environ.get("PROMETHEUS_PORT", "9090")),
                "scrape_interval": "15s",
            },
            "grafana": {
                "port": int(os.environ.get("GRAFANA_PORT", "3000")),
            },
            "otel": {
                "service_name": "llm-cost-monitor",
                "exporter": os.environ.get("OTEL_EXPORTER", "console"),
            },
            "alerts": {
                "cost_spike_threshold": 2.0,
                "error_rate_threshold": 0.05,
                "latency_p95_threshold_ms": 5000,
            },
            "app": {
                "host": "0.0.0.0",
                "port": 8000,
            },
        }

    def _apply_env_overrides(self) -> None:
        """Apply environment variable overrides."""
        env_mappings = {
            "OPENAI_API_KEY": ("llm", "providers", "openai", "api_key"),
            "ANTHROPIC_API_KEY": ("llm", "providers", "anthropic", "api_key"),
            "DATABASE_URL": ("storage", "path"),
        }

        for env_var, path in env_mappings.items():
            value = os.environ.get(env_var)
            if value:
                self._set_nested(path, value)

    def _set_nested(self, path: tuple, value: Any) -> None:
        """Set a nested configuration value."""
        current = self._config
        for key in path[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        current[path[-1]] = value

    def get(self, *path: str, default: Any = None) -> Any:
        """Get a configuration value by path."""
        current = self._config
        for key in path:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default
        return current

    @property
    def llm_providers(self) -> Dict[str, Any]:
        """Get LLM provider configuration."""
        return self.get("llm", "providers", default={})

    @property
    def storage_type(self) -> str:
        """Get storage type."""
        return self.get("storage", "type", default="sqlite")

    @property
    def storage_path(self) -> str:
        """Get storage path."""
        return self.get("storage", "path", default="data/metrics.db")

    @property
    def otel_service_name(self) -> str:
        """Get OpenTelemetry service name."""
        return self.get("otel", "service_name", default="llm-cost-monitor")

    @property
    def otel_exporter(self) -> str:
        """Get OpenTelemetry exporter."""
        return self.get("otel", "exporter", default="console")

    def reload(self, config_path: Optional[str] = None) -> None:
        """Reload configuration from file."""
        self._load_config(config_path)


def load_config(config_path: Optional[str] = None) -> Config:
    """Load or get the singleton configuration."""
    return Config(config_path)