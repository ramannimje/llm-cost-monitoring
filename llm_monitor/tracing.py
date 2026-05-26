"""OpenTelemetry tracing setup for LLM monitoring."""

import os
from typing import Optional

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.console import ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource, SERVICE_NAME
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter as ConsoleExporter
from opentelemetry.trace import Tracer


_tracer: Optional[Tracer] = None


def setup_tracing(service_name: str = "llm-cost-monitor", exporter: str = "console") -> Tracer:
    """Set up OpenTelemetry tracing."""
    global _tracer

    if _tracer is not None:
        return _tracer

    resource = Resource.create({SERVICE_NAME: service_name})

    provider = TracerProvider(resource=resource)

    if exporter == "otlp":
        otlp_exporter = OTLPSpanExporter()
        processor = BatchSpanProcessor(otlp_exporter)
    elif exporter == "jaeger":
        from opentelemetry.exporter.jaeger.thrift import JaegerExporter
        jaeger_exporter = JaegerExporter()
        processor = BatchSpanProcessor(jaeger_exporter)
    else:
        processor = BatchSpanProcessor(ConsoleExporter())

    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)

    _tracer = trace.get_tracer(service_name)
    return _tracer


def get_tracer() -> Tracer:
    """Get the configured tracer."""
    global _tracer
    if _tracer is None:
        exporter = os.environ.get("OTEL_EXPORTER", "console")
        service_name = os.environ.get("OTEL_SERVICE_NAME", "llm-cost-monitor")
        _tracer = setup_tracing(service_name, exporter)
    return _tracer


def create_span(name: str, attributes: Optional[dict] = None):
    """Create a new span."""
    tracer = get_tracer()
    return tracer.start_as_current_span(name, attributes=attributes)


class LLMSpan:
    """Context manager for LLM spans with automatic attribute recording."""

    def __init__(
        self,
        name: str,
        provider: str,
        model: str,
        attributes: Optional[dict] = None,
    ):
        self.name = name
        self.provider = provider
        self.model = model
        self.attributes = attributes or {}
        self.span = None

    def __enter__(self):
        tracer = get_tracer()
        span = tracer.start_span(self.name)
        span.set_attribute("llm.provider", self.provider)
        span.set_attribute("llm.model", self.model)

        for key, value in self.attributes.items():
            span.set_attribute(key, value)

        self.span = span
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.span:
            if exc_type:
                self.span.set_attribute("error", True)
                self.span.set_attribute("error.type", exc_type.__name__)
                self.span.set_attribute("error.message", str(exc_val))
            self.span.end()
        return False

    def set_attribute(self, key: str, value) -> None:
        """Set an attribute on the current span."""
        if self.span:
            self.span.set_attribute(key, value)

    def set_status(self, status: str, message: str = "") -> None:
        """Set span status."""
        if self.span:
            from opentelemetry.trace import Status, StatusCode
            if status == "ok":
                self.span.set_status(Status(StatusCode.OK, message))
            else:
                self.span.set_status(Status(StatusCode.ERROR, message))