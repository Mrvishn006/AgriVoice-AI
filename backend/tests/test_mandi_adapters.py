from datetime import date, datetime, timedelta, timezone

import httpx

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.db.models import MarketPriceRecord
from app.services.mandi import (
    MandiStatus,
    expand_commodity_aliases,
    normalize_raw_record,
    parse_agmarknet_csv,
    parse_arrival_date,
    parse_price_inr,
    validate_price_tuple,
)
from app.services.mandi.cache import get_mandi_service


def test_mandi_price_and_date_validation_rules():
    assert parse_price_inr("6,800") == 6800.0
    assert parse_price_inr("₹ 2,450.50") == 2450.5
    assert parse_price_inr("NR") is None
    assert parse_price_inr("-") is None
    assert parse_price_inr("") is None
    assert parse_price_inr("-500") is None
    assert parse_price_inr("9999999") is None

    # min > max rejected; modal outside [min, max] rejected
    assert validate_price_tuple("7500", "7000", "7200") is None
    assert validate_price_tuple("6000", "7000", "8500") is None
    assert validate_price_tuple("6000", "7000", "6500") == (6000.0, 7000.0, 6500.0)

    assert parse_arrival_date("27/11/2026") == date(2026, 11, 27)
    assert parse_arrival_date("2026-11-27") == date(2026, 11, 27)
    assert parse_arrival_date("1890-01-01") is None
    assert parse_arrival_date("not-a-date") is None


def test_mandi_normalization_historical_status_and_aliases():
    aliases = expand_commodity_aliases("paddy")
    assert "Paddy(Common)" in aliases

    today_rec = normalize_raw_record(
        {
            "state": "Telangana",
            "district": "Warangal",
            "market": "Enumamula",
            "commodity": "Cotton",
            "variety": "Bunny",
            "grade": "FAQ",
            "arrival_date": "27/11/2026",
            "min_price": "6,600",
            "max_price": "7,400",
            "modal_price": "7,100",
        },
        source_label="Agmarknet (data.gov.in Current Daily)",
        adapter_name="ogd_agmarknet_daily_json",
        ref_today=date(2026, 11, 27),
    )
    assert today_rec is not None
    assert today_rec.source_status == MandiStatus.LIVE_OFFICIAL
    assert today_rec.is_live is True
    assert today_rec.price_per_kg_inr == 71.0

    # Historical price must NEVER be labeled live
    old_rec = normalize_raw_record(
        {
            "State": "Andhra Pradesh",
            "District": "Guntur",
            "Market": "Guntur Mirchi Yard",
            "Commodity": "Chillies(Red)",
            "Variety": "Teja",
            "Arrival_Date": "10/10/2026",
            "Min_Price": "14000",
            "Max_Price": "18000",
            "Modal_Price": "16500",
        },
        source_label="Agmarknet Variety-Wise",
        adapter_name="ogd_agmarknet_variety_wise",
        ref_today=date(2026, 11, 27),
    )
    assert old_rec is not None
    assert old_rec.source_status == MandiStatus.HISTORICAL
    assert old_rec.is_live is False


def test_mandi_csv_parser_and_duplicate_detection():
    csv_text = (
        "State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min_x0020_Price,Max_x0020_Price,Modal_x0020_Price\n"
        "Telangana,Warangal,Enumamula,Cotton,Long Staple,FAQ,27/11/2026,\"6,700\",\"7,400\",\"7,100\"\n"
        "Telangana,Warangal,Enumamula,Cotton,Long Staple,FAQ,27/11/2026,6700,7400,7100\n"
        "Telangana,Warangal,Enumamula,Cotton,Broken,FAQ,27/11/2026,7500,7000,7200\n"
        "Telangana,Warangal,Enumamula,Cotton,NRRow,FAQ,27/11/2026,NR,-,0\n"
    )
    parsed = parse_agmarknet_csv(csv_text)
    assert len(parsed) == 1
    assert parsed[0].modal_price_inr == 7100.0
    assert parsed[0].grade == "FAQ"


def test_mandi_cache_pagination_compare_sources_and_health(client, auth_headers):
    svc = get_mandi_service()
    with SessionLocal() as db:
        r1 = normalize_raw_record(
            {
                "state": "Telangana",
                "district": "Warangal",
                "market": "Enumamula",
                "commodity": "Cotton",
                "variety": "Bunny",
                "arrival_date": "27/11/2026",
                "min_price": "6700",
                "max_price": "7400",
                "modal_price": "7100",
            },
            source_label="Agmarknet",
            adapter_name="ogd_agmarknet_daily_json",
            ref_today=date(2026, 11, 27),
        )
        r2 = normalize_raw_record(
            {
                "state": "Telangana",
                "district": "Adilabad",
                "market": "Adilabad APMC",
                "commodity": "Cotton",
                "variety": "Local",
                "arrival_date": "27/11/2026",
                "min_price": "6500",
                "max_price": "7200",
                "modal_price": "6950",
            },
            source_label="Agmarknet",
            adapter_name="ogd_agmarknet_daily_json",
            ref_today=date(2026, 11, 27),
        )
        assert r1 is not None and r2 is not None
        inserted = svc.upsert_records(db, [r1, r2, r1])  # r1 twice tests dedup
        assert inserted == 2

    # Paginated fetch hits DB cache (never labeled LIVE since served from cache)
    p1 = client.get("/api/v1/mandi/prices", headers=auth_headers, params={"commodity": "Cotton", "page": 1, "page_size": 1})
    assert p1.status_code == 200
    b1 = p1.json()
    assert len(b1["items"]) == 1
    assert b1["total"] == 2
    assert b1["is_live"] is False
    assert b1["status"] in ("CACHED", "HISTORICAL")

    # Compare markets sorted highest -> lowest
    cmp_r = client.get("/api/v1/mandi/compare", headers=auth_headers, params={"commodity": "Cotton"})
    assert cmp_r.status_code == 200
    cmp_b = cmp_r.json()
    assert cmp_b["highest_modal_market"] == "Enumamula"
    assert cmp_b["price_spread_inr"] == 150.0

    # Commodities, markets, sources, health
    assert client.get("/api/v1/mandi/commodities", headers=auth_headers).status_code == 200
    mkts = client.get("/api/v1/mandi/markets", headers=auth_headers, params={"state": "Telangana"})
    assert mkts.status_code == 200
    assert len(mkts.json()) >= 2

    srcs = client.get("/api/v1/mandi/sources", headers=auth_headers)
    assert srcs.status_code == 200
    names = {s["name"] for s in srcs.json()}
    assert {"ogd_agmarknet_daily_json", "data_gov_csv", "ceda_ashoka", "enam_portal"}.issubset(names)

    hlth = client.get("/api/v1/mandi/health", headers=auth_headers)
    assert hlth.status_code == 200
    assert hlth.json()["live_or_cached_records"] == 2

    # Stale timestamp verification (> cache TTL triggers fetch attempt -> falls back to CACHED cleanly)
    with SessionLocal() as db:
        db.query(MarketPriceRecord).filter(MarketPriceRecord.is_demo.is_(False)).update(
            {"fetched_at": datetime.now(timezone.utc) - timedelta(hours=12)}
        )
        db.commit()
    stale_r = client.get("/api/v1/mandi/prices", headers=auth_headers, params={"commodity": "Cotton"})
    assert stale_r.status_code == 200
    assert stale_r.json()["is_live"] is False
    assert stale_r.json()["status"] in ("CACHED", "HISTORICAL")


def test_mandi_csv_fallback_when_json_fails(client, auth_headers, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "DATA_GOV_USE_PUBLIC_FALLBACK", True)

    class _CsvFallbackClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            req = httpx.Request("GET", url)
            if (params or {}).get("format") == "json":
                return httpx.Response(503, request=req, json={"error": "upstream busy"})
            csv_payload = (
                "State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min_x0020_Price,Max_x0020_Price,Modal_x0020_Price\n"
                "Telangana,Warangal,Enumamula,Cotton,Bunny,FAQ,27/11/2026,6900,7500,7250\n"
            )
            return httpx.Response(200, request=req, text=csv_payload)

    monkeypatch.setattr(httpx, "AsyncClient", _CsvFallbackClient)
    r = client.get("/api/v1/mandi/prices", headers=auth_headers, params={"commodity": "Cotton", "refresh": "true"})
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 1
    assert "CSV" in body["data_source"]

