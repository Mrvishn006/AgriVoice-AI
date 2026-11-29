import logging
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.diagnostics import get_diagnostics_registry
from app.db.models import WeatherRecord

logger = logging.getLogger(__name__)


class _WeatherCircuitBreaker:
    """Short-circuits live weather calls temporarily after repeated upstream failures."""

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: float = 45.0):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.consecutive_failures = 0
        self.open_until = 0.0

    def allow_request(self) -> bool:
        if self.consecutive_failures < self.failure_threshold:
            return True
        if time.monotonic() >= self.open_until:
            # Half-open probe allowed after cooldown
            return True
        return False

    def record_success(self) -> None:
        self.consecutive_failures = 0
        self.open_until = 0.0

    def record_failure(self) -> None:
        self.consecutive_failures += 1
        if self.consecutive_failures >= self.failure_threshold:
            self.open_until = time.monotonic() + self.cooldown_seconds

    def reset(self) -> None:
        self.consecutive_failures = 0
        self.open_until = 0.0


_weather_breaker = _WeatherCircuitBreaker()


def reset_weather_circuit_breaker() -> None:
    _weather_breaker.reset()

# WMO weather code descriptions
WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    80: "Rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
}

CARDINAL_DIRS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def degrees_to_cardinal(deg: Optional[float]) -> Optional[str]:
    if deg is None:
        return None
    idx = int(((deg % 360) + 22.5) // 45) % 8
    return CARDINAL_DIRS[idx]


def build_farming_alerts(
    temp_c: float,
    humidity_pct: float,
    wind_kmh: float,
    rainfall_mm: float,
    forecast: list[dict[str, Any]],
) -> list[dict[str, str]]:
    """Derive practical, actionable farming alerts from weather metrics."""
    alerts: list[dict[str, str]] = []
    upcoming_rain = sum(float(d.get("rain_mm", 0.0)) for d in forecast[:2])

    if rainfall_mm >= 10.0 or upcoming_rain >= 15.0:
        alerts.append(
            {
                "type": "rain",
                "severity": "warning",
                "title": "Heavy Rain Advisory",
                "message": "Significant rain detected or expected in 48 hours. Postpone foliar spraying and clear field drainage channels.",
            }
        )
    if wind_kmh >= 18.0:
        alerts.append(
            {
                "type": "wind",
                "severity": "advisory",
                "title": "High Wind – Avoid Spraying",
                "message": f"Wind speed is {wind_kmh:.1f} km/h. Avoid pesticide/nutrient spraying to prevent drift.",
            }
        )
    if temp_c >= 38.0:
        alerts.append(
            {
                "type": "heat",
                "severity": "warning",
                "title": "Heat Stress Alert",
                "message": "High daytime temperature. Irrigate early morning or evening and consider mulching.",
            }
        )
    if humidity_pct >= 82.0 and 20.0 <= temp_c <= 32.0:
        alerts.append(
            {
                "type": "disease_risk",
                "severity": "advisory",
                "title": "High Humidity Fungal Risk",
                "message": "Warm humid conditions favor blight, powdery mildew, and blast. Inspect lower leaves.",
            }
        )
    if not alerts:
        alerts.append(
            {
                "type": "favorable",
                "severity": "info",
                "title": "Favorable Field Conditions",
                "message": "Weather is suitable for routine scouting, weeding, and early-morning irrigation.",
            }
        )
    return alerts


def _unpack_cached_weather(cached: WeatherRecord, location_name: Optional[str], is_live: bool) -> dict[str, Any]:
    fetched_at = cached.fetched_at
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)

    raw_forecast = cached.forecast_json
    if isinstance(raw_forecast, dict):
        daily = raw_forecast.get("daily", [])
        hourly = raw_forecast.get("hourly", [])
        apparent_c = raw_forecast.get("apparent_temperature_c")
        wind_dir_deg = raw_forecast.get("wind_direction_deg")
        wind_dir_card = raw_forecast.get("wind_direction_cardinal")
        precip_prob = raw_forecast.get("precipitation_probability_pct")
    else:
        daily = raw_forecast if isinstance(raw_forecast, list) else []
        hourly = []
        apparent_c = None
        wind_dir_deg = None
        wind_dir_card = None
        precip_prob = None

    return {
        "location_name": location_name or cached.location_key,
        "latitude": cached.latitude,
        "longitude": cached.longitude,
        "temperature_c": cached.temperature_c,
        "apparent_temperature_c": apparent_c,
        "humidity_pct": cached.humidity_pct,
        "wind_speed_kmh": cached.wind_speed_kmh,
        "wind_direction_deg": wind_dir_deg,
        "wind_direction_cardinal": wind_dir_card,
        "rainfall_mm": cached.rainfall_mm,
        "precipitation_probability_pct": precip_prob,
        "condition": cached.condition_text,
        "hourly_forecast": hourly,
        "forecast": daily,
        "farming_alerts": cached.farming_alerts_json,
        "data_source": cached.data_source if is_live else f"{cached.data_source} (Offline Cached)",
        "is_live": is_live,
        "is_cached": True,
        "last_updated": fetched_at.isoformat(),
    }


async def search_locations_open_meteo(query: str) -> list[dict[str, Any]]:
    """Search real Indian villages, towns, and districts using Open-Meteo Geocoding API."""
    clean = query.strip()
    if len(clean) < 2:
        return []
    url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {
        "name": clean,
        "count": 8,
        "language": "en",
        "format": "json",
        "countryCode": "IN",
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()
        results = payload.get("results") or []
        return [
            {
                "name": str(r.get("name", "")),
                "admin1": r.get("admin1"),
                "admin2": r.get("admin2"),
                "country": r.get("country"),
                "latitude": float(r["latitude"]),
                "longitude": float(r["longitude"]),
            }
            for r in results
            if "latitude" in r and "longitude" in r
        ]
    except Exception as exc:
        logger.warning("Open-Meteo geocoding failed for query='%s': %s", clean, exc)
        raise RuntimeError("Location search service is temporarily unreachable.") from exc


async def fetch_weather_with_cache(
    db: Session,
    latitude: float,
    longitude: float,
    location_name: Optional[str] = None,
) -> dict[str, Any]:
    """Fetch live weather from Open-Meteo (real API, no key required) with DB cache fallback."""
    if (
        math.isnan(latitude)
        or math.isnan(longitude)
        or (latitude == 0.0 and longitude == 0.0)
        or not (-90.0 <= latitude <= 90.0)
        or not (-180.0 <= longitude <= 180.0)
    ):
        raise ValueError("Invalid coordinates supplied.")

    settings = get_settings()
    loc_key = f"{round(latitude, 2)}:{round(longitude, 2)}"
    now = datetime.now(timezone.utc)
    ttl = timedelta(minutes=settings.WEATHER_CACHE_TTL_MINUTES)

    cached: Optional[WeatherRecord] = (
        db.query(WeatherRecord)
        .filter(WeatherRecord.location_key == loc_key)
        .order_by(WeatherRecord.fetched_at.desc())
        .first()
    )
    if cached is not None:
        fetched_at = cached.fetched_at
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        if (now - fetched_at) < ttl:
            res = _unpack_cached_weather(cached, location_name, is_live=cached.is_live)
            get_diagnostics_registry().record_success(
                "weather",
                data_source=res["data_source"],
                api_response_status="CACHE_HIT",
                cache_status="fresh_cache",
                records_retrieved=len(res.get("forecast", [])),
                updated_data=False,
            )
            return res

    if not _weather_breaker.allow_request():
        logger.warning("Weather circuit breaker is open; serving cache or failing fast.")
        if cached is not None:
            return _unpack_cached_weather(cached, location_name, is_live=False)
        get_diagnostics_registry().record_failure(
            "weather",
            error="Circuit breaker cooldown active",
            connection_status="degraded",
            api_response_status="503",
            cache_status="miss",
        )
        raise RuntimeError(
            "Weather service is temporarily in cooldown after repeated upstream failures."
        )

    # Fetch live data from Open-Meteo
    try:
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,rain,precipitation,wind_speed_10m,wind_direction_10m,weather_code",
            "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,et0_fao_evapotranspiration",
            "timezone": "Asia/Kolkata",
            "forecast_days": 5,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            payload = resp.json()

        current = payload.get("current", {})
        if "temperature_2m" not in current:
            raise ValueError("Malformed weather response from Open-Meteo.")
        _weather_breaker.record_success()

        daily = payload.get("daily", {})
        hourly = payload.get("hourly", {})

        temp_c = float(current["temperature_2m"])
        apparent_c = float(current["apparent_temperature"]) if current.get("apparent_temperature") is not None else None
        humidity_pct = float(current.get("relative_humidity_2m", 0.0))
        wind_kmh = float(current.get("wind_speed_10m", 0.0))
        wind_dir_deg = float(current["wind_direction_10m"]) if current.get("wind_direction_10m") is not None else None
        wind_dir_card = degrees_to_cardinal(wind_dir_deg)
        rainfall_mm = float(current.get("rain", current.get("precipitation", 0.0)) or 0.0)
        w_code = int(current.get("weather_code", 0))
        condition = WMO_CODES.get(w_code, "Clear to partly cloudy")

        # Hourly next 12 slots
        h_times = hourly.get("time", [])
        h_temps = hourly.get("temperature_2m", [])
        h_probs = hourly.get("precipitation_probability", [])
        h_precips = hourly.get("precipitation", [])
        h_codes = hourly.get("weather_code", [])
        hourly_forecast = []
        for idx in range(min(12, len(h_times))):
            hc = int(h_codes[idx]) if idx < len(h_codes) and h_codes[idx] is not None else 0
            hourly_forecast.append(
                {
                    "time": h_times[idx],
                    "temperature_c": float(h_temps[idx]) if idx < len(h_temps) else temp_c,
                    "precipitation_probability_pct": float(h_probs[idx]) if idx < len(h_probs) and h_probs[idx] is not None else None,
                    "precipitation_mm": float(h_precips[idx]) if idx < len(h_precips) and h_precips[idx] is not None else 0.0,
                    "condition": WMO_CODES.get(hc, "Fair"),
                }
            )

        dates = daily.get("time", [])
        t_max = daily.get("temperature_2m_max", [])
        t_min = daily.get("temperature_2m_min", [])
        p_sum = daily.get("precipitation_sum", [])
        p_prob = daily.get("precipitation_probability_max", [])
        d_et0 = daily.get("et0_fao_evapotranspiration", [])
        d_codes = daily.get("weather_code", [])

        forecast = []
        for idx, d_str in enumerate(dates):
            code = int(d_codes[idx]) if idx < len(d_codes) and d_codes[idx] is not None else 0
            forecast.append(
                {
                    "date": d_str,
                    "temp_max_c": float(t_max[idx]) if idx < len(t_max) else temp_c,
                    "temp_min_c": float(t_min[idx]) if idx < len(t_min) else temp_c,
                    "rain_mm": float(p_sum[idx]) if idx < len(p_sum) and p_sum[idx] is not None else 0.0,
                    "precipitation_probability_max_pct": float(p_prob[idx]) if idx < len(p_prob) and p_prob[idx] is not None else None,
                    "et0_mm": float(d_et0[idx]) if idx < len(d_et0) and d_et0[idx] is not None else None,
                    "condition": WMO_CODES.get(code, "Fair"),
                }
            )

        today_prob = forecast[0].get("precipitation_probability_max_pct") if forecast else None
        if hourly_forecast and hourly_forecast[0].get("precipitation_probability_pct") is not None:
            today_prob = hourly_forecast[0]["precipitation_probability_pct"]

        alerts = build_farming_alerts(temp_c, humidity_pct, wind_kmh, rainfall_mm, forecast)
        packed_meta = {
            "daily": forecast,
            "hourly": hourly_forecast,
            "apparent_temperature_c": apparent_c,
            "wind_direction_deg": wind_dir_deg,
            "wind_direction_cardinal": wind_dir_card,
            "precipitation_probability_pct": today_prob,
        }
        record = WeatherRecord(
            location_key=loc_key,
            latitude=latitude,
            longitude=longitude,
            temperature_c=temp_c,
            humidity_pct=humidity_pct,
            wind_speed_kmh=wind_kmh,
            rainfall_mm=rainfall_mm,
            condition_text=condition,
            forecast_json=packed_meta,
            farming_alerts_json=alerts,
            data_source="Open-Meteo Live Weather API",
            is_live=True,
            fetched_at=now,
        )
        db.add(record)
        db.commit()

        get_diagnostics_registry().record_success(
            "weather",
            data_source="Open-Meteo Live Weather API",
            api_response_status="200 OK",
            cache_status="live_stored_to_db",
            records_retrieved=len(forecast),
            updated_data=True,
        )

        return {
            "location_name": location_name or loc_key,
            "latitude": latitude,
            "longitude": longitude,
            "temperature_c": temp_c,
            "apparent_temperature_c": apparent_c,
            "humidity_pct": humidity_pct,
            "wind_speed_kmh": wind_kmh,
            "wind_direction_deg": wind_dir_deg,
            "wind_direction_cardinal": wind_dir_card,
            "rainfall_mm": rainfall_mm,
            "precipitation_probability_pct": today_prob,
            "condition": condition,
            "hourly_forecast": hourly_forecast,
            "forecast": forecast,
            "farming_alerts": alerts,
            "data_source": "Open-Meteo Live Weather API",
            "is_live": True,
            "is_cached": False,
            "last_updated": now.isoformat(),
        }
    except Exception as exc:
        _weather_breaker.record_failure()
        logger.warning("Open-Meteo fetch failed (%s). Checking cached weather.", exc)
        get_diagnostics_registry().record_failure(
            "weather",
            error=str(exc),
            connection_status="degraded" if cached is not None else "offline",
            api_response_status="UPSTREAM_ERROR",
            cache_status="stale_cache_served" if cached is not None else "miss",
        )
        if cached is not None:
            return _unpack_cached_weather(cached, location_name, is_live=False)
        raise RuntimeError(
            "Unable to reach live weather service and no cached weather exists for this location yet."
        ) from exc
