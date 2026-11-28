from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Optional


class MandiStatus(str, Enum):
    LIVE_OFFICIAL = "LIVE OFFICIAL DATA"
    PUBLIC_DATA = "PUBLIC DATA"
    HISTORICAL = "HISTORICAL"
    CACHED = "CACHED"
    UNAVAILABLE = "UNAVAILABLE"
    DEMO = "DEMO"


@dataclass
class NormalizedMandiRecord:
    commodity: str
    variety: Optional[str]
    grade: Optional[str]
    market_name: str
    district: str
    state: str
    min_price_inr: float
    max_price_inr: float
    modal_price_inr: float
    price_per_kg_inr: float
    unit: str
    arrival_date: date
    data_source: str
    source_adapter: str
    source_status: MandiStatus
    is_live: bool
    is_demo: bool
    record_hash: str
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class AdapterFetchResult:
    adapter_name: str
    source_label: str
    status: MandiStatus
    records: list[NormalizedMandiRecord] = field(default_factory=list)
    total_available: int = 0
    notice: str = ""
    error: Optional[str] = None
    requires_auth: bool = False
    auth_configured: bool = True


class AdapterCircuitBreaker:
    """Thread/async-safe per-adapter circuit breaker with half-open probe recovery."""

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: float = 60.0):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.consecutive_failures = 0
        self.open_until = 0.0
        self.last_error: Optional[str] = None
        self.last_success_at: Optional[datetime] = None

    def allow_request(self) -> bool:
        if self.consecutive_failures < self.failure_threshold:
            return True
        return time.monotonic() >= self.open_until

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.open_until = 0.0
        self.last_error = None
        self.last_success_at = datetime.now(timezone.utc)

    def record_failure(self, err: str) -> None:
        self.consecutive_failures += 1
        self.last_error = err[:240]
        if self.consecutive_failures >= self.failure_threshold:
            self.open_until = time.monotonic() + self.cooldown_seconds

    def reset(self) -> None:
        self.consecutive_failures = 0
        self.open_until = 0.0
        self.last_error = None

    def state_dict(self) -> dict[str, Any]:
        is_open = self.consecutive_failures >= self.failure_threshold and time.monotonic() < self.open_until
        return {
            "state": "open" if is_open else ("half_open" if self.consecutive_failures >= self.failure_threshold else "closed"),
            "consecutive_failures": self.consecutive_failures,
            "last_error": self.last_error,
            "last_success_at": self.last_success_at.isoformat() if self.last_success_at else None,
        }


class MandiSourceAdapter(ABC):
    name: str
    display_name: str
    requires_auth: bool = False

    def __init__(self) -> None:
        self.breaker = AdapterCircuitBreaker()

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def fetch(
        self,
        *,
        commodity: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        variety: Optional[str] = None,
        price_date: Optional[date] = None,
        offset: int = 0,
        limit: int = 50,
    ) -> AdapterFetchResult:
        ...

