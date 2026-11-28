from __future__ import annotations

import asyncio
import csv
import io
import logging
from datetime import date
from typing import Any, Optional

import httpx

from app.core.config import get_settings
from app.services.mandi.base import (
    AdapterFetchResult,
    MandiSourceAdapter,
    MandiStatus,
    NormalizedMandiRecord,
)
from app.services.mandi.normalizer import normalize_raw_record

logger = logging.getLogger(__name__)


def parse_agmarknet_csv(
    csv_text: str,
    *,
    source_label: str = "Agmarknet CSV (data.gov.in)",
    adapter_name: str = "data_gov_csv",
    is_official_daily: bool = True,
) -> list[NormalizedMandiRecord]:
    """Parse OGD India AGMARKNET CSV output with full price & date validation."""
    if not csv_text or not csv_text.strip():
        return []
    reader = csv.DictReader(io.StringIO(csv_text))
    records: list[NormalizedMandiRecord] = []
    seen_hashes: set[str] = set()
    for row in reader:
        rec = normalize_raw_record(
            dict(row),
            source_label=source_label,
            adapter_name=adapter_name,
            is_official_daily=is_official_daily,
        )
        if rec is None or rec.record_hash in seen_hashes:
            continue
        seen_hashes.add(rec.record_hash)
        records.append(rec)
    return records


class DataGovCsvAdapter(MandiSourceAdapter):
    """Official data.gov.in CSV export fallback adapter (handles bounded CSV slices cleanly)."""

    name = "data_gov_csv"
    display_name = "Agmarknet OGD CSV Download"
    requires_auth = True

    def is_configured(self) -> bool:
        settings = get_settings()
        return bool(
            settings.DATA_GOV_API_KEY.strip()
            or (settings.DATA_GOV_USE_PUBLIC_FALLBACK and settings.DATA_GOV_PUBLIC_DOC_KEY.strip())
        )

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
        settings = get_settings()
        api_key = settings.DATA_GOV_API_KEY.strip() or (
            settings.DATA_GOV_PUBLIC_DOC_KEY.strip() if settings.DATA_GOV_USE_PUBLIC_FALLBACK else ""
        )
        if not api_key:
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="No data.gov.in key configured for CSV export.",
                auth_configured=False,
                requires_auth=True,
            )

        if not self.breaker.allow_request():
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="CSV adapter circuit breaker open.",
                error="circuit_breaker_open",
            )

        url = f"https://api.data.gov.in/resource/{settings.DATA_GOV_MANDI_RESOURCE_ID}"
        params: dict[str, Any] = {
            "api-key": api_key,
            "format": "csv",
            "offset": offset,
            "limit": min(max(limit, 1), 100),
        }
        if commodity and commodity.strip():
            params["filters[commodity]"] = commodity.strip()
        if state and state.strip():
            params["filters[state]"] = state.strip()
        if district and district.strip():
            params["filters[district]"] = district.strip()
        if market and market.strip():
            params["filters[market]"] = market.strip()

        try:
            csv_body = ""
            for attempt in range(2):
                async with httpx.AsyncClient(timeout=14.0, headers={"User-Agent": "AgriVoiceAI/1.0"}) as client:
                    resp = await client.get(url, params=params)
                    if resp.status_code >= 500 and attempt == 0:
                        await asyncio.sleep(0.5)
                        continue
                    resp.raise_for_status()
                    csv_body = resp.text
                    break

            parsed = parse_agmarknet_csv(csv_body, source_label=self.display_name, adapter_name=self.name)
            if variety and variety.strip():
                parsed = [r for r in parsed if r.variety and variety.strip().lower() in r.variety.lower()]
            if price_date:
                parsed = [r for r in parsed if r.arrival_date == price_date]

            self.breaker.record_success()
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=parsed[0].source_status if parsed else MandiStatus.PUBLIC_DATA,
                records=parsed,
                total_available=len(parsed),
                notice=f"CSV fallback retrieved {len(parsed)} records.",
                requires_auth=True,
                auth_configured=True,
            )
        except Exception as exc:
            self.breaker.record_failure(str(exc))
            logger.warning("DataGovCsvAdapter failed: %s", exc)
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="OGD CSV download failed.",
                error=str(exc),
                requires_auth=True,
                auth_configured=True,
            )
