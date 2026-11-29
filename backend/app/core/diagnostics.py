from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any, Optional


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ServiceTelemetry:
    service_id: str
    service_name: str
    data_source: str
    connection_status: str = "untested"  # connected | degraded | offline | unconfigured | untested
    last_successful_request: Optional[str] = None
    last_successful_data_update: Optional[str] = None
    last_error: Optional[str] = None
    api_response_status: Optional[str] = None
    cache_status: str = "unknown"
    records_retrieved: int = 0
    extra_notes: Optional[str] = None
    updated_at: str = field(default_factory=_now_iso)


class DiagnosticsRegistry:
    """Thread-safe live telemetry store for backend external integrations & ML engines (no secrets exposed)."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._services: dict[str, ServiceTelemetry] = {
            "database": ServiceTelemetry(
                service_id="database",
                service_name="Primary Database",
                data_source="MySQL 8.0 / SQLite",
                cache_status="persistent_storage",
            ),
            "weather": ServiceTelemetry(
                service_id="weather",
                service_name="Weather Forecast & Geocoding",
                data_source="Open-Meteo API (api.open-meteo.com)",
                cache_status="30m DB TTL",
            ),
            "mandi": ServiceTelemetry(
                service_id="mandi",
                service_name="Mandi Market Prices",
                data_source="Government of India AGMARKNET / data.gov.in",
                cache_status="DB cache",
            ),
            "crop_doctor": ServiceTelemetry(
                service_id="crop_doctor",
                service_name="Crop Doctor ONNX Model",
                data_source="MobileNetV3-Small ONNX (35 classes, 15 crops)",
                cache_status="local_model_loaded",
            ),
            "ai_provider": ServiceTelemetry(
                service_id="ai_provider",
                service_name="Voice Assistant / Agronomy Engine",
                data_source="Configurable LLM + Verified Knowledge Retrieval",
                cache_status="indexed_knowledge_base",
            ),
            "email": ServiceTelemetry(
                service_id="email",
                service_name="Email OTP & Alerts (Resend)",
                data_source="Resend HTTPS API",
                cache_status="transactional_only",
            ),
        }

    def record_success(
        self,
        service_id: str,
        *,
        data_source: Optional[str] = None,
        api_response_status: str = "200 OK",
        cache_status: Optional[str] = None,
        records_retrieved: Optional[int] = None,
        updated_data: bool = True,
        extra_notes: Optional[str] = None,
    ) -> None:
        now = _now_iso()
        with self._lock:
            entry = self._services.get(service_id)
            if entry is None:
                entry = ServiceTelemetry(
                    service_id=service_id,
                    service_name=service_id.title(),
                    data_source=data_source or service_id,
                )
                self._services[service_id] = entry
            entry.connection_status = "connected"
            if data_source:
                entry.data_source = data_source
            entry.last_successful_request = now
            if updated_data:
                entry.last_successful_data_update = now
            entry.last_error = None
            entry.api_response_status = api_response_status
            if cache_status is not None:
                entry.cache_status = cache_status
            if records_retrieved is not None:
                entry.records_retrieved = records_retrieved
            if extra_notes is not None:
                entry.extra_notes = extra_notes
            entry.updated_at = now

    def record_failure(
        self,
        service_id: str,
        *,
        error: str,
        connection_status: str = "degraded",
        api_response_status: Optional[str] = None,
        cache_status: Optional[str] = None,
        data_source: Optional[str] = None,
        records_retrieved: Optional[int] = None,
    ) -> None:
        now = _now_iso()
        with self._lock:
            entry = self._services.get(service_id)
            if entry is None:
                entry = ServiceTelemetry(
                    service_id=service_id,
                    service_name=service_id.title(),
                    data_source=data_source or service_id,
                )
                self._services[service_id] = entry
            entry.connection_status = connection_status
            if data_source:
                entry.data_source = data_source
            entry.last_error = error[:400]
            if api_response_status is not None:
                entry.api_response_status = api_response_status
            if cache_status is not None:
                entry.cache_status = cache_status
            if records_retrieved is not None:
                entry.records_retrieved = records_retrieved
            entry.updated_at = now

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [asdict(item) for item in self._services.values()]

    def get_one(self, service_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            item = self._services.get(service_id)
            return asdict(item) if item else None


_registry = DiagnosticsRegistry()


def get_diagnostics_registry() -> DiagnosticsRegistry:
    return _registry
