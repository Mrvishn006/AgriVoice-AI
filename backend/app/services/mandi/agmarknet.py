from __future__ import annotations

import asyncio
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
from app.services.mandi.normalizer import expand_commodity_aliases, normalize_raw_record

logger = logging.getLogger(__name__)


async def _get_json_with_backoff(
    url: str,
    params: dict[str, Any],
    timeout_s: float = 6.0,
) -> tuple[int, dict[str, Any]]:
    last_exc: Optional[Exception] = None
    for attempt in range(2):
        try:
            async with httpx.AsyncClient(timeout=timeout_s, headers={"User-Agent": "AgriVoiceAI/1.0"}) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 429:
                    return resp.status_code, {}
                if resp.status_code in (500, 502, 503, 504) and attempt == 0:
                    await asyncio.sleep(0.4)
                    continue
                if resp.status_code >= 400:
                    return resp.status_code, {}
                return resp.status_code, resp.json()
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            last_exc = exc
            if attempt == 0:
                await asyncio.sleep(0.4)
        except Exception as exc:
            last_exc = exc
            break
    if last_exc:
        raise last_exc
    raise RuntimeError("OGD Agmarknet JSON request failed")


class AgmarknetOgdJsonAdapter(MandiSourceAdapter):
    """
    Official Government of India Open Government Data (data.gov.in) AGMARKNET API.
    Supports both user-supplied DATA_GOV_API_KEY and the official OGD Portal
    public documentation key when DATA_GOV_USE_PUBLIC_FALLBACK=true.
    """

    def __init__(
        self,
        *,
        resource_id: Optional[str] = None,
        adapter_name: str = "ogd_agmarknet_daily_json",
        display_name: str = "Agmarknet (data.gov.in Current Daily)",
        is_official_daily: bool = True,
    ) -> None:
        super().__init__()
        self.resource_id_override = resource_id
        self.name = adapter_name
        self.display_name = display_name
        self.is_official_daily = is_official_daily
        self.requires_auth = True

    def _resolve_api_key(self) -> tuple[str, bool]:
        settings = get_settings()
        personal = settings.DATA_GOV_API_KEY.strip()
        if personal:
            return personal, False
        if settings.DATA_GOV_USE_PUBLIC_FALLBACK and settings.DATA_GOV_PUBLIC_DOC_KEY.strip():
            return settings.DATA_GOV_PUBLIC_DOC_KEY.strip(), True
        return "", False

    def is_configured(self) -> bool:
        key, _ = self._resolve_api_key()
        return bool(key)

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
        api_key, using_public_doc_key = self._resolve_api_key()
        if not api_key:
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="DATA_GOV_API_KEY not configured and public portal fallback disabled.",
                requires_auth=True,
                auth_configured=False,
            )

        if not self.breaker.allow_request():
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=self.display_name,
                status=MandiStatus.UNAVAILABLE,
                notice="Agmarknet feed temporarily paused by circuit breaker after upstream errors.",
                error="circuit_breaker_open",
            )

        rid = self.resource_id_override or settings.DATA_GOV_MANDI_RESOURCE_ID
        url = f"https://api.data.gov.in/resource/{rid}"
        source_label = (
            f"{self.display_name} [Public Portal Key]" if using_public_doc_key else self.display_name
        )

        # Build query variants so generic names like 'Paddy' match 'Paddy(Common)' cleanly
        commodity_candidates = expand_commodity_aliases(commodity) if commodity else [None]
        seen_hashes: set[str] = set()
        normalized: list[NormalizedMandiRecord] = []
        total_available = 0

        try:
            for idx, cand_comm in enumerate(commodity_candidates[:3]):
                params: dict[str, Any] = {
                    "api-key": api_key,
                    "format": "json",
                    "offset": offset,
                    "limit": min(max(limit, 1), 100),
                }
                if cand_comm:
                    params["filters[commodity]"] = cand_comm
                if state and state.strip():
                    params["filters[state]"] = state.strip()
                if district and district.strip():
                    params["filters[district]"] = district.strip()
                if market and market.strip():
                    params["filters[market]"] = market.strip()

                status_code, body = await _get_json_with_backoff(url, params)
                if status_code in (401, 403):
                    self.breaker.record_failure(f"HTTP {status_code}")
                    return AdapterFetchResult(
                        adapter_name=self.name,
                        source_label=source_label,
                        status=MandiStatus.UNAVAILABLE,
                        notice="data.gov.in rejected the API key (HTTP 401/403).",
                        error=f"HTTP {status_code}",
                        requires_auth=True,
                        auth_configured=True,
                    )
                if status_code >= 400:
                    raise RuntimeError(f"OGD HTTP {status_code}")

                total_available = max(total_available, int(body.get("total", 0) or 0))
                for raw in body.get("records", []):
                    rec = normalize_raw_record(
                        raw,
                        source_label=source_label,
                        adapter_name=self.name,
                        is_official_daily=self.is_official_daily,
                    )
                    if rec is None:
                        continue
                    if variety and variety.strip():
                        if not rec.variety or variety.strip().lower() not in rec.variety.lower():
                            continue
                    if price_date and rec.arrival_date != price_date:
                        continue
                    if rec.record_hash not in seen_hashes:
                        seen_hashes.add(rec.record_hash)
                        normalized.append(rec)

                # Stop early once primary match yields records cleanly, or when market filter already returned clean 200
                if normalized or (market and status_code == 200):
                    break

            self.breaker.record_success()
            overall_status = (
                normalized[0].source_status
                if normalized
                else (MandiStatus.LIVE_OFFICIAL if self.is_official_daily else MandiStatus.PUBLIC_DATA)
            )
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=source_label,
                status=overall_status,
                records=normalized,
                total_available=total_available,
                notice=(
                    f"Retrieved {len(normalized)} validated records from {source_label}."
                    if normalized
                    else "Official source responded cleanly, but no arrivals matched your filters."
                ),
                requires_auth=True,
                auth_configured=True,
            )
        except Exception as exc:
            err_msg = str(exc).strip() or exc.__class__.__name__
            self.breaker.record_failure(err_msg)
            logger.warning("Adapter %s failed: %s", self.name, err_msg)
            return AdapterFetchResult(
                adapter_name=self.name,
                source_label=source_label,
                status=MandiStatus.UNAVAILABLE,
                notice="Agmarknet JSON endpoint is temporarily unreachable.",
                error=err_msg,
                requires_auth=True,
                auth_configured=True,
            )
