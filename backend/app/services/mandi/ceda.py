from __future__ import annotations

import logging
from datetime import date
from typing import Optional

import httpx

from app.core.config import get_settings
from app.services.mandi.base import (
    AdapterFetchResult,
    MandiSourceAdapter,
    MandiStatus,
)

logger = logging.getLogger(__name__)


class CedaAgmarknetAdapter(MandiSourceAdapter):
    """
    CEDA Ashoka University Agri-Market API adapter (https://api.ceda.ashoka.edu.in/documentation/).
    Verified against live server: all /v1/agmarknet/* endpoints enforce Bearer API key auth
    (HTTP 401 'Unauthorised, no api key passed'). Active automatically when CEDA_API_KEY is set.
    """

    name = "ceda_ashoka"
    display_name = "CEDA Agri-Market API (Ashoka University)"
    requires_auth = True

    def is_configured(self) -> bool:
        return bool(get_settings().CEDA_API_KEY.strip())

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
        token = get_settings().CEDA_API_KEY.strip()
        if not token:
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="Requires free registered Bearer token (CEDA_API_KEY). Skipped automatically without key.",
                requires_auth=True,
                auth_configured=False,
            )

        if not self.breaker.allow_request():
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="CEDA adapter circuit breaker open.",
                error="circuit_breaker_open",
            )

        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                r = await client.get(
                    "https://api.ceda.ashoka.edu.in/v1/agmarknet/commodities",
                    headers={"Authorization": f"Bearer {token}"},
                )
                r.raise_for_status()
            self.breaker.record_success()
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.PUBLIC_DATA,
                records=[],
                notice="CEDA API reachable; commodity-ID resolution ready for historical cross-check.",
                requires_auth=True,
                auth_configured=True,
            )
        except Exception as exc:
            self.breaker.record_failure(str(exc))
            logger.warning("CEDA adapter error: %s", exc)
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="CEDA Agri-Market API request failed.",
                error=str(exc),
                requires_auth=True,
                auth_configured=True,
            )

