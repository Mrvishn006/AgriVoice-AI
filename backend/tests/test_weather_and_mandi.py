from datetime import datetime, timezone

import httpx

from app.db.database import SessionLocal
from app.db.models import WeatherRecord


class _MockResponse:
    def __init__(self, status_code: int, payload):
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self):
        if self.status_code >= 400:
            req = httpx.Request("GET", "https://api.open-meteo.com/v1/forecast")
            resp = httpx.Response(self.status_code, request=req)
            raise httpx.HTTPStatusError(f"HTTP {self.status_code}", request=req, response=resp)

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def test_weather_uses_cache_and_exposes_timestamps(client, auth_headers):
    with SessionLocal() as db:
        db.add(
            WeatherRecord(
                location_key="16.3:80.44",
                latitude=16.30,
                longitude=80.44,
                temperature_c=31.5,
                humidity_pct=64.0,
                wind_speed_kmh=11.0,
                rainfall_mm=0.0,
                condition_text="Partly cloudy",
                forecast_json=[
                    {
                        "date": "2026-11-26",
                        "temp_max_c": 32.0,
                        "temp_min_c": 22.0,
                        "rain_mm": 2.0,
                        "precipitation_probability_max_pct": 40.0,
                        "condition": "Partly cloudy",
                    }
                ],
                farming_alerts_json=[
                    {"type": "favorable", "severity": "info", "title": "Favorable", "message": "Good conditions"}
                ],
                data_source="Open-Meteo Live Weather API",
                is_live=True,
                fetched_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    r = client.get(
        "/api/v1/weather",
        headers=auth_headers,
        params={"lat": 16.30, "lon": 80.44, "location_name": "Guntur"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["location_name"] == "Guntur"
    assert body["temperature_c"] == 31.5
    assert body["last_updated"]
    assert len(body["forecast"]) == 1


def test_weather_rejects_invalid_coordinates(client, auth_headers):
    r = client.get(
        "/api/v1/weather",
        headers=auth_headers,
        params={"lat": 200.0, "lon": 78.0},
    )
    assert r.status_code == 422

    r_null_island = client.get(
        "/api/v1/weather",
        headers=auth_headers,
        params={"lat": 0.0, "lon": 0.0},
    )
    assert r_null_island.status_code == 400


def test_weather_live_parses_feels_like_wind_cardinal_and_hourly(client, auth_headers, monkeypatch):
    sample_open_meteo = {
        "current": {
            "temperature_2m": 30.2,
            "apparent_temperature": 33.4,
            "relative_humidity_2m": 68,
            "wind_speed_10m": 12.5,
            "wind_direction_10m": 135,
            "precipitation": 0.4,
            "weather_code": 2,
        },
        "hourly": {
            "time": ["2026-11-27T12:00", "2026-11-27T13:00"],
            "temperature_2m": [30.2, 31.0],
            "precipitation_probability": [25, 35],
            "precipitation": [0.4, 0.0],
            "weather_code": [2, 1],
        },
        "daily": {
            "time": ["2026-11-27"],
            "temperature_2m_max": [33.0],
            "temperature_2m_min": [22.0],
            "precipitation_sum": [1.5],
            "precipitation_probability_max": [35],
            "weather_code": [2],
        },
    }

    class _MockClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            return _MockResponse(200, sample_open_meteo)

    monkeypatch.setattr(httpx, "AsyncClient", _MockClient)

    r = client.get(
        "/api/v1/weather",
        headers=auth_headers,
        params={"lat": 17.385, "lon": 78.4867, "location_name": "Hyderabad"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["apparent_temperature_c"] == 33.4
    assert body["wind_direction_cardinal"] == "SE"
    assert len(body["hourly_forecast"]) == 2
    assert body["hourly_forecast"][0]["precipitation_probability_pct"] == 25.0
    assert body["forecast"][0]["precipitation_probability_max_pct"] == 35.0
    assert body["is_live"] is True


def test_weather_handles_rate_limit_timeout_and_malformed_json(client, auth_headers, monkeypatch):
    scenario = {"mode": "429"}

    class _ErrorClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            if scenario["mode"] == "429":
                return _MockResponse(429, {"error": True})
            if scenario["mode"] == "500":
                return _MockResponse(500, {"error": True})
            if scenario["mode"] == "timeout":
                raise httpx.ReadTimeout("Timed out")
            return _MockResponse(200, {"current": {}})  # missing temperature_2m

    monkeypatch.setattr(httpx, "AsyncClient", _ErrorClient)

    for idx, mode in enumerate(("429", "500", "timeout", "malformed")):
        from app.providers.weather_provider import reset_weather_circuit_breaker

        reset_weather_circuit_breaker()
        scenario["mode"] = mode
        r = client.get(
            "/api/v1/weather",
            headers=auth_headers,
            params={"lat": 12.1 + idx, "lon": 77.1 + idx},
        )
        assert r.status_code == 503


def test_weather_circuit_breaker_trips_after_three_failures(client, auth_headers, monkeypatch):
    calls = {"count": 0}

    class _DownClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            calls["count"] += 1
            raise httpx.ConnectTimeout("Upstream unreachable")

    monkeypatch.setattr(httpx, "AsyncClient", _DownClient)

    for idx in range(5):
        r = client.get(
            "/api/v1/weather",
            headers=auth_headers,
            params={"lat": 14.1 + idx * 0.1, "lon": 78.1 + idx * 0.1},
        )
        assert r.status_code == 503

    # Circuit breaker opens on 3rd consecutive failure; 4th and 5th calls fail fast
    assert calls["count"] == 3


def test_weather_geocode_returns_locations_and_handles_empty(client, auth_headers, monkeypatch):
    class _GeoClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            if params.get("name") == "Warangal":
                return _MockResponse(
                    200,
                    {
                        "results": [
                            {
                                "name": "Warangal",
                                "admin1": "Telangana",
                                "admin2": "Warangal",
                                "country": "India",
                                "latitude": 17.9784,
                                "longitude": 79.5941,
                            }
                        ]
                    },
                )
            return _MockResponse(200, {"results": []})

    monkeypatch.setattr(httpx, "AsyncClient", _GeoClient)

    r_ok = client.get("/api/v1/weather/geocode", headers=auth_headers, params={"query": "Warangal"})
    assert r_ok.status_code == 200
    items = r_ok.json()
    assert len(items) == 1
    assert items[0]["name"] == "Warangal"

    r_empty = client.get("/api/v1/weather/geocode", headers=auth_headers, params={"query": "ZzzUnknown"})
    assert r_empty.status_code == 200
    assert r_empty.json() == []


def test_mandi_prices_clearly_mark_demo_and_unavailable(client, auth_headers):
    r = client.get(
        "/api/v1/mandi/prices",
        headers=auth_headers,
        params={"commodity": "Cotton"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["is_demo"] is True
    assert body["is_live"] is False
    assert "DEMONSTRATION DATA ONLY" in body["notice"]
    assert len(body["items"]) >= 1

    r_empty = client.get(
        "/api/v1/mandi/prices",
        headers=auth_headers,
        params={"commodity": "NonExistentCropXYZ"},
    )
    assert r_empty.status_code == 200
    assert r_empty.json()["items"] == []


def test_mandi_live_agmarknet_parsing_and_auth_error_handling(client, auth_headers, monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "DATA_GOV_API_KEY", "sample-invalid-or-test-key")

    mode = {"status": 403}

    class _MandiClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            from app.services.mandi.validator import today_ist_date

            if mode["status"] == 403:
                return _MockResponse(403, {"message": "Invalid key"})
            return _MockResponse(
                200,
                {
                    "records": [
                        {
                            "commodity": "Cotton",
                            "variety": "MCU-5",
                            "market": "Warangal",
                            "district": "Warangal",
                            "state": "Telangana",
                            "min_price": "6,800",
                            "max_price": "7450",
                            "modal_price": "7150",
                            "arrival_date": today_ist_date().strftime("%d/%m/%Y"),
                        },
                        {
                            "commodity": "BrokenRow",
                            "min_price": "NR",
                            "max_price": "-",
                            "modal_price": "",
                        },
                    ]
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", _MandiClient)
    r_auth = client.get("/api/v1/mandi/prices", headers=auth_headers, params={"commodity": "Cotton"})
    assert r_auth.status_code == 200
    b_auth = r_auth.json()
    assert b_auth["is_live"] is False
    assert b_auth["is_demo"] is False
    assert "401/403" in b_auth["notice"]

    mode["status"] = 200
    r_live = client.get(
        "/api/v1/mandi/prices",
        headers=auth_headers,
        params={"commodity": "Cotton", "state": "Telangana", "market": "Warangal"},
    )
    assert r_live.status_code == 200
    b_live = r_live.json()
    assert b_live["is_live"] is True
    assert b_live["is_demo"] is False
    assert len(b_live["items"]) == 1
    assert b_live["items"][0]["min_price_inr"] == 6800.0
    assert b_live["items"][0]["modal_price_inr"] == 7150.0
