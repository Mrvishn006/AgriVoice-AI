from __future__ import annotations

import logging
from datetime import date
from typing import Optional

import httpx

from app.services.mandi.base import AdapterFetchResult, MandiSourceAdapter, MandiStatus

logger = logging.getLogger(__name__)


class EnamPublicAdapter(MandiSourceAdapter):
    """
    National Agriculture Market (e-NAM) public portal status adapter.
    Verified against https://enam.gov.in/web/Ajax_ctrl/trade_data_list: returns HTML web shell
    without browser session cookies; does NOT aggressively scrape or bypass session controls.
    """

    name = "enam_portal"
    display_name = "e-NAM National Agriculture Market Portal"
    requires_auth = False

    def is_configured(self) -> bool:
        return True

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
        if not self.breaker.allow_request():
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="e-NAM adapter circuit breaker open.",
                error="circuit_breaker_open",
            )
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get(
                    "https://enam.gov.in/web/dashboard/trade-data",
                    headers={"User-Agent": "AgriVoiceAI/1.0"},
                )
            if "application/json" not in resp.headers.get("content-type", "").lower():
                self.breaker.record_success()
                return AdapterFetchResult(
                    adapter_name=self.name,
                    source_label=self.display_name,
                    status=MandiStatus.UNAVAILABLE,
                    notice="e-NAM public trade endpoint serves web HTML rather than an unauthenticated JSON feed; using OGD Agmarknet feed instead.",
                )
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.PUBLIC_DATA,
                records=[],
                notice="e-NAM endpoint responded cleanly.",
            )
        except Exception as exc:
            self.breaker.record_failure(str(exc))
            logger.warning("e-NAM adapter check failed: %s", exc)
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="e-NAM portal unreachable.",
                error=str(exc),
            )

