from __future__ import annotations

from contextlib import nullcontext

from app.core.config import Settings


class NoopTelemetry:
    def span(self, name: str, **attributes: object):
        return nullcontext()

    def readiness(self) -> tuple[bool, str]:
        return True, "disabled"


class OpenTelemetryAdapter:
    def __init__(self, settings: Settings) -> None:
        try:
            from opentelemetry import trace
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install requirements-observability.txt for OpenTelemetry") from exc
        provider = TracerProvider(resource=Resource.create({"service.name": settings.otel_service_name}))
        if settings.otel_exporter_otlp_endpoint:
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint)))
        trace.set_tracer_provider(provider)
        self.tracer = trace.get_tracer(settings.otel_service_name)

    def span(self, name: str, **attributes: object):
        return self.tracer.start_as_current_span(name, attributes=attributes)

    def readiness(self) -> tuple[bool, str]:
        return True, "opentelemetry"


def create_telemetry(settings: Settings):
    return OpenTelemetryAdapter(settings) if settings.otel_enabled else NoopTelemetry()
