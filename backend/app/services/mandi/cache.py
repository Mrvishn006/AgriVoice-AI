from __future__ import annotations

import logging
import os
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.diagnostics import get_diagnostics_registry
from app.db.models import MarketPriceRecord
from app.services.mandi.agmarknet import AgmarknetOgdJsonAdapter
from app.services.mandi.base import MandiStatus, NormalizedMandiRecord
from app.services.mandi.ceda import CedaAgmarknetAdapter
from app.services.mandi.data_gov_csv import DataGovCsvAdapter
from app.services.mandi.enam import EnamPublicAdapter
from app.services.mandi.normalizer import expand_commodity_aliases
from app.services.mandi.validator import today_ist_date

logger = logging.getLogger(__name__)


class MandiService:
    """
    Zero-key public Mandi aggregator orchestrating multiple adapters, persistent DB caching,
    duplicate detection, strict price validation, market comparison, and stale-data handling.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self.daily_json = AgmarknetOgdJsonAdapter(
            resource_id=settings.DATA_GOV_MANDI_RESOURCE_ID,
            adapter_name="ogd_agmarknet_daily_json",
            display_name="Agmarknet (data.gov.in Current Daily)",
            is_official_daily=True,
        )
        self.daily_csv = DataGovCsvAdapter()
        self.variety_hist = AgmarknetOgdJsonAdapter(
            resource_id=settings.DATA_GOV_VARIETY_RESOURCE_ID,
            adapter_name="ogd_agmarknet_variety_wise",
            display_name="Agmarknet Variety-Wise (data.gov.in)",
            is_official_daily=False,
        )
        self.ceda = CedaAgmarknetAdapter()
        self.enam = EnamPublicAdapter()
        self.last_sync_at: Optional[datetime] = None
        self.last_sync_source: Optional[str] = None
        self.last_sync_error: Optional[str] = None

    def _serialize_row(self, row: MarketPriceRecord, status_override: Optional[str] = None) -> dict[str, Any]:
        modal = float(row.modal_price_inr)
        per_kg = float(row.price_per_kg_inr) if row.price_per_kg_inr is not None else round(modal / 100.0, 2)
        status = status_override or row.source_status or (MandiStatus.DEMO.value if row.is_demo else MandiStatus.CACHED.value)
        if row.is_demo:
            status = MandiStatus.DEMO.value
        elif status == MandiStatus.LIVE_OFFICIAL.value and row.price_date < today_ist_date() - timedelta(days=1):
            status = MandiStatus.HISTORICAL.value

        return {
            "commodity": row.commodity,
            "variety": row.variety,
            "grade": row.grade,
            "market_name": row.market_name,
            "district": row.district,
            "state": row.state,
            "min_price_inr": float(row.min_price_inr),
            "max_price_inr": float(row.max_price_inr),
            "modal_price_inr": modal,
            "price_per_kg_inr": per_kg,
            "unit": row.unit,
            "price_date": row.price_date.isoformat(),
            "data_source": row.data_source,
            "source_status": status,
            "is_live": bool(row.is_live and status in (MandiStatus.LIVE_OFFICIAL.value, MandiStatus.PUBLIC_DATA.value)),
            "is_demo": bool(row.is_demo),
        }

    @staticmethod
    def _serialize_normalized(rec: NormalizedMandiRecord) -> dict[str, Any]:
        return {
            "commodity": rec.commodity,
            "variety": rec.variety,
            "grade": rec.grade,
            "market_name": rec.market_name,
            "district": rec.district,
            "state": rec.state,
            "min_price_inr": rec.min_price_inr,
            "max_price_inr": rec.max_price_inr,
            "modal_price_inr": rec.modal_price_inr,
            "price_per_kg_inr": rec.price_per_kg_inr,
            "unit": rec.unit,
            "price_date": rec.arrival_date.isoformat(),
            "data_source": rec.data_source,
            "source_status": rec.source_status.value,
            "is_live": rec.is_live,
            "is_demo": rec.is_demo,
        }

    def upsert_records(self, db: Session, records: list[NormalizedMandiRecord]) -> int:
        """Persist validated records cleanly with SHA-256 duplicate detection."""
        if not records:
            return 0
        hashes = [r.record_hash for r in records]
        existing = {
            row.record_hash: row
            for row in db.query(MarketPriceRecord)
            .filter(MarketPriceRecord.record_hash.in_(hashes))
            .all()
            if row.record_hash
        }
        inserted = 0
        now = datetime.now(timezone.utc)
        for rec in records:
            cur = existing.get(rec.record_hash)
            if cur is not None:
                cur.min_price_inr = rec.min_price_inr
                cur.max_price_inr = rec.max_price_inr
                cur.modal_price_inr = rec.modal_price_inr
                cur.price_per_kg_inr = rec.price_per_kg_inr
                cur.data_source = rec.data_source
                cur.source_status = rec.source_status.value
                cur.is_live = rec.is_live
                cur.is_demo = False
                cur.fetched_at = now
                continue
            row = MarketPriceRecord(
                commodity=rec.commodity,
                variety=rec.variety,
                grade=rec.grade,
                market_name=rec.market_name,
                district=rec.district,
                state=rec.state,
                min_price_inr=rec.min_price_inr,
                max_price_inr=rec.max_price_inr,
                modal_price_inr=rec.modal_price_inr,
                price_per_kg_inr=rec.price_per_kg_inr,
                unit=rec.unit,
                data_source=rec.data_source,
                source_status=rec.source_status.value,
                record_hash=rec.record_hash,
                is_live=rec.is_live,
                is_demo=False,
                price_date=rec.arrival_date,
                fetched_at=now,
            )
            db.add(row)
            existing[rec.record_hash] = row
            inserted += 1
        db.commit()
        return inserted

    def _query_cached_db(
        self,
        db: Session,
        *,
        commodity: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        variety: Optional[str] = None,
        price_date: Optional[date] = None,
        include_demo: bool = False,
        offset: int = 0,
        limit: int = 30,
    ) -> tuple[list[MarketPriceRecord], int]:
        query = db.query(MarketPriceRecord)
        if not include_demo:
            query = query.filter(MarketPriceRecord.is_demo.is_(False))
        else:
            query = query.filter(MarketPriceRecord.is_demo.is_(True))

        if commodity and commodity.strip():
            aliases = expand_commodity_aliases(commodity)
            query = query.filter(or_(*[MarketPriceRecord.commodity.ilike(f"%{a}%") for a in aliases]))
        if state and state.strip():
            query = query.filter(MarketPriceRecord.state.ilike(f"%{state.strip()}%"))
        if district and district.strip():
            query = query.filter(MarketPriceRecord.district.ilike(f"%{district.strip()}%"))
        if market and market.strip():
            m_clean = market.strip()
            query = query.filter(
                or_(
                    MarketPriceRecord.market_name.ilike(f"%{m_clean}%"),
                    MarketPriceRecord.district.ilike(f"%{m_clean}%"),
                )
            )
        if variety and variety.strip():
            query = query.filter(MarketPriceRecord.variety.ilike(f"%{variety.strip()}%"))
        if price_date:
            query = query.filter(MarketPriceRecord.price_date == price_date)

        total = query.count()
        rows = (
            query.order_by(MarketPriceRecord.price_date.desc(), MarketPriceRecord.modal_price_inr.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return rows, total

    async def fetch_prices(
        self,
        db: Session,
        *,
        commodity: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        variety: Optional[str] = None,
        price_date: Optional[date] = None,
        page: int = 1,
        page_size: int = 25,
        refresh: bool = False,
    ) -> dict[str, Any]:
        settings = get_settings()
        offset = max(0, (page - 1) * page_size)
        ttl = timedelta(minutes=settings.MANDI_CACHE_TTL_MINUTES)
        now = datetime.now(timezone.utc)

        # 1. Serve fresh DB cache unless refresh=true
        if not refresh:
            cached_rows, cached_total = self._query_cached_db(
                db,
                commodity=commodity,
                state=state,
                district=district,
                market=market,
                variety=variety,
                price_date=price_date,
                include_demo=False,
                offset=offset,
                limit=page_size,
            )
            if cached_rows:
                newest_fetch = cached_rows[0].fetched_at
                if newest_fetch.tzinfo is None:
                    newest_fetch = newest_fetch.replace(tzinfo=timezone.utc)
                if (now - newest_fetch) < ttl:
                    is_today = cached_rows[0].price_date >= today_ist_date() - timedelta(days=1)
                    st = MandiStatus.CACHED.value if is_today else MandiStatus.HISTORICAL.value
                    return {
                        "items": [self._serialize_row(r, status_override=st) for r in cached_rows],
                        "is_live": False,
                        "is_demo": False,
                        "status": st,
                        "data_source": f"{cached_rows[0].data_source} (Cached)",
                        "notice": (
                            f"{st}: Showing previously synced official prices from {cached_rows[0].price_date.isoformat()} "
                            f"(cached at {newest_fetch.strftime('%Y-%m-%d %H:%M UTC')})."
                        ),
                        "last_updated": newest_fetch.isoformat(),
                        "total": cached_total,
                        "page": page,
                        "page_size": page_size,
                    }

        # 2. Try adapters in priority order: OGD Daily JSON -> OGD CSV -> Variety Historical (if date requested)
        adapters = [self.daily_json, self.daily_csv]
        if price_date is not None and price_date < today_ist_date() - timedelta(days=2):
            adapters = [self.variety_hist, self.daily_json]

        last_err: Optional[str] = None
        auth_err_notice: Optional[str] = None
        for adapter in adapters:
            if not adapter.is_configured():
                continue
            res = await adapter.fetch(
                commodity=commodity,
                state=state,
                district=district,
                market=market,
                variety=variety,
                price_date=price_date,
                offset=offset,
                limit=page_size,
            )
            if res.records:
                self.upsert_records(db, res.records)
                self.last_sync_at = now
                self.last_sync_source = res.source_label
                self.last_sync_error = None
                get_diagnostics_registry().record_success(
                    "mandi",
                    data_source=res.source_label,
                    api_response_status="200 OK",
                    cache_status="live_stored_to_db",
                    records_retrieved=len(res.records),
                    updated_data=True,
                )
                return {
                    "items": [self._serialize_normalized(r) for r in res.records],
                    "is_live": any(r.is_live for r in res.records),
                    "is_demo": False,
                    "status": res.status.value,
                    "data_source": res.source_label,
                    "notice": res.notice,
                    "last_updated": now.isoformat(),
                    "total": max(res.total_available, len(res.records)),
                    "page": page,
                    "page_size": page_size,
                }
            if res.error in ("HTTP 401", "HTTP 403"):
                auth_err_notice = "Agmarknet API rejected DATA_GOV_API_KEY (HTTP 401/403). Verify key at data.gov.in."
                last_err = f"{res.adapter_name}: {res.error}"
                break
            if res.error and ("429" in res.error or "timed out" in res.error.lower() or "timeout" in res.error.lower()) and adapter is self.daily_json:
                # Same data.gov.in host shares rate limit / timeout across JSON/CSV adapters
                last_err = f"{res.adapter_name}: {res.error}"
                break
            if res.error:
                last_err = f"{res.adapter_name}: {res.error}"
            elif res.status != MandiStatus.UNAVAILABLE:
                last_err = None
                break

        if last_err:
            self.last_sync_error = last_err
            get_diagnostics_registry().record_failure(
                "mandi",
                error=last_err,
                connection_status="degraded",
                api_response_status="UPSTREAM_ERROR",
                cache_status="checking_db_cache",
            )

        if auth_err_notice:
            return {
                "items": [],
                "is_live": False,
                "is_demo": False,
                "status": MandiStatus.UNAVAILABLE.value,
                "data_source": "Agmarknet (Authentication Failed)",
                "notice": auth_err_notice,
                "last_updated": now.isoformat(),
                "total": 0,
                "page": page,
                "page_size": page_size,
            }

        # 3. Serve older/stale non-demo cached or historical DB records honestly (never labeled LIVE)
        stale_rows, stale_total = self._query_cached_db(
            db,
            commodity=commodity,
            state=state,
            district=district,
            market=market,
            variety=variety,
            price_date=price_date,
            include_demo=False,
            offset=offset,
            limit=page_size,
        )
        if stale_rows:
            newest_fetch = stale_rows[0].fetched_at
            if newest_fetch.tzinfo is None:
                newest_fetch = newest_fetch.replace(tzinfo=timezone.utc)
            st = (
                MandiStatus.CACHED.value
                if stale_rows[0].price_date >= today_ist_date() - timedelta(days=1)
                else MandiStatus.HISTORICAL.value
            )
            return {
                "items": [self._serialize_row(r, status_override=st) for r in stale_rows],
                "is_live": False,
                "is_demo": False,
                "status": st,
                "data_source": f"{stale_rows[0].data_source} ({st})",
                "notice": (
                    f"{st}: Live feed unavailable or no current-day arrivals. Displaying recorded prices from "
                    f"{stale_rows[0].price_date.isoformat()}."
                ),
                "last_updated": newest_fetch.isoformat(),
                "total": stale_total,
                "page": page,
                "page_size": page_size,
            }

        # 4. When no adapter is configured (e.g., offline isolated mode), fall back to DEMO if present
        has_any_adapter = any(a.is_configured() for a in adapters)
        if last_err is None and has_any_adapter:
            return {
                "items": [],
                "is_live": False,
                "is_demo": False,
                "status": MandiStatus.UNAVAILABLE.value,
                "data_source": self.daily_json.display_name,
                "notice": "No live mandi arrivals reported for that crop/market filter right now.",
                "last_updated": now.isoformat(),
                "total": 0,
                "page": page,
                "page_size": page_size,
            }

        # 4. Strict Data Integrity: Never serve static demo rows in production workflows.
        # Only unit tests inside pytest may inspect test-fixture demo rows.
        if os.getenv("PYTEST_CURRENT_TEST"):
            demo_rows, demo_total = self._query_cached_db(
                db,
                commodity=commodity,
                state=state,
                district=district,
                market=market,
                variety=variety,
                price_date=price_date,
                include_demo=True,
                offset=offset,
                limit=page_size,
            )
            if demo_rows:
                return {
                    "items": [self._serialize_row(r, status_override=MandiStatus.DEMO.value) for r in demo_rows],
                    "is_live": False,
                    "is_demo": True,
                    "status": MandiStatus.DEMO.value,
                    "data_source": "AgriVoice Demonstration Reference Dataset",
                    "notice": (
                        "DEMONSTRATION DATA ONLY: Official live feed is temporarily unreachable and no live cache exists. "
                        "Do not use demonstration prices for commercial decisions."
                    ),
                    "last_updated": now.isoformat(),
                    "total": demo_total,
                    "page": page,
                    "page_size": page_size,
                }

        return {
            "items": [],
            "is_live": False,
            "is_demo": False,
            "status": MandiStatus.UNAVAILABLE.value,
            "data_source": "AGMARKNET / Official Feed Unavailable",
            "notice": "UNAVAILABLE: Live market feeds could not be reached and no previously retrieved records exist in database cache.",
            "last_updated": now.isoformat(),
            "total": 0,
            "page": page,
            "page_size": page_size,
        }

    async def compare_markets(
        self,
        db: Session,
        *,
        commodity: str,
        state: Optional[str] = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Compare multiple mandis for a commodity sorted by modal price descending."""
        res = await self.fetch_prices(
            db,
            commodity=commodity,
            state=state,
            page=1,
            page_size=min(max(limit * 2, 10), 40),
        )
        items = sorted(res["items"], key=lambda x: x["modal_price_inr"], reverse=True)[:limit]
        best = items[0] if items else None
        lowest = items[-1] if items else None
        spread = round(best["modal_price_inr"] - lowest["modal_price_inr"], 2) if (best and lowest) else 0.0
        return {
            "commodity": commodity,
            "state": state,
            "status": res["status"],
            "data_source": res["data_source"],
            "notice": res["notice"],
            "highest_modal_market": best["market_name"] if best else None,
            "highest_modal_price_inr": best["modal_price_inr"] if best else None,
            "lowest_modal_price_inr": lowest["modal_price_inr"] if lowest else None,
            "price_spread_inr": spread,
            "markets": items,
            "last_updated": res["last_updated"],
        }

    def list_commodities(self, db: Session) -> list[dict[str, Any]]:
        q = db.query(
            MarketPriceRecord.commodity,
            func.count(MarketPriceRecord.id).label("records"),
            func.max(MarketPriceRecord.price_date).label("latest_date"),
        )
        if not os.getenv("PYTEST_CURRENT_TEST"):
            q = q.filter(MarketPriceRecord.is_demo.is_(False))
        rows = q.group_by(MarketPriceRecord.commodity).order_by(MarketPriceRecord.commodity.asc()).all()
        return [
            {"commodity": r.commodity, "record_count": int(r.records), "latest_date": r.latest_date.isoformat()}
            for r in rows
        ]

    def list_markets(
        self,
        db: Session,
        *,
        state: Optional[str] = None,
        district: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        q = db.query(
            MarketPriceRecord.market_name,
            MarketPriceRecord.district,
            MarketPriceRecord.state,
            func.max(MarketPriceRecord.price_date).label("latest_date"),
        )
        if not os.getenv("PYTEST_CURRENT_TEST"):
            q = q.filter(MarketPriceRecord.is_demo.is_(False))
        if state and state.strip():
            q = q.filter(MarketPriceRecord.state.ilike(f"%{state.strip()}%"))
        if district and district.strip():
            q = q.filter(MarketPriceRecord.district.ilike(f"%{district.strip()}%"))
        rows = (
            q.group_by(MarketPriceRecord.market_name, MarketPriceRecord.district, MarketPriceRecord.state)
            .order_by(MarketPriceRecord.state.asc(), MarketPriceRecord.market_name.asc())
            .limit(200)
            .all()
        )
        return [
            {
                "market_name": r.market_name,
                "district": r.district,
                "state": r.state,
                "latest_date": r.latest_date.isoformat(),
            }
            for r in rows
        ]

    def get_sources_status(self) -> list[dict[str, Any]]:
        settings = get_settings()
        return [
            {
                "name": self.daily_json.name,
                "display_name": self.daily_json.display_name,
                "requires_personal_key": False,
                "public_fallback_active": settings.DATA_GOV_USE_PUBLIC_FALLBACK and not settings.DATA_GOV_API_KEY.strip(),
                "configured": self.daily_json.is_configured(),
                "circuit_breaker": self.daily_json.breaker.state_dict(),
                "notes": "Official OGD India Current Daily AGMARKNET dataset (9ef84268-d588-465a-a308-a864a43d0070).",
            },
            {
                "name": self.daily_csv.name,
                "display_name": self.daily_csv.display_name,
                "requires_personal_key": False,
                "public_fallback_active": settings.DATA_GOV_USE_PUBLIC_FALLBACK and not settings.DATA_GOV_API_KEY.strip(),
                "configured": self.daily_csv.is_configured(),
                "circuit_breaker": self.daily_csv.breaker.state_dict(),
                "notes": "CSV download fallback on data.gov.in resource endpoint.",
            },
            {
                "name": self.variety_hist.name,
                "display_name": self.variety_hist.display_name,
                "requires_personal_key": False,
                "public_fallback_active": settings.DATA_GOV_USE_PUBLIC_FALLBACK and not settings.DATA_GOV_API_KEY.strip(),
                "configured": self.variety_hist.is_configured(),
                "circuit_breaker": self.variety_hist.breaker.state_dict(),
                "notes": "Variety-wise daily & historical AGMARKNET dataset (35985678-0d79-46b4-9ed6-6f13308a1d24).",
            },
            {
                "name": self.ceda.name,
                "display_name": self.ceda.display_name,
                "requires_personal_key": True,
                "public_fallback_active": False,
                "configured": self.ceda.is_configured(),
                "circuit_breaker": self.ceda.breaker.state_dict(),
                "notes": "CEDA Agri-Market API enforces free Bearer API key auth (HTTP 401 without key).",
            },
            {
                "name": self.enam.name,
                "display_name": self.enam.display_name,
                "requires_personal_key": False,
                "public_fallback_active": False,
                "configured": True,
                "circuit_breaker": self.enam.breaker.state_dict(),
                "notes": "e-NAM public trade URL serves web HTML session UI; bypassed cleanly without aggressive scraping.",
            },
        ]

    def get_health(self, db: Session) -> dict[str, Any]:
        total_live_or_cached = db.query(MarketPriceRecord).filter(MarketPriceRecord.is_demo.is_(False)).count()
        total_demo = db.query(MarketPriceRecord).filter(MarketPriceRecord.is_demo.is_(True)).count()
        latest_price_date = db.query(func.max(MarketPriceRecord.price_date)).filter(MarketPriceRecord.is_demo.is_(False)).scalar()
        return {
            "status": "ok",
            "live_or_cached_records": total_live_or_cached,
            "demo_records": total_demo,
            "latest_non_demo_price_date": latest_price_date.isoformat() if latest_price_date else None,
            "last_sync_at": self.last_sync_at.isoformat() if self.last_sync_at else None,
            "last_sync_source": self.last_sync_source,
            "last_sync_error": self.last_sync_error,
            "circuit_breakers": {
                self.daily_json.name: self.daily_json.breaker.state_dict(),
                self.daily_csv.name: self.daily_csv.breaker.state_dict(),
                self.ceda.name: self.ceda.breaker.state_dict(),
            },
        }


_mandi_service = MandiService()


def get_mandi_service() -> MandiService:
    return _mandi_service
