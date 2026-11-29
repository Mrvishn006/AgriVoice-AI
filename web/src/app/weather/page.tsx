"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CloudRain, LocateFixed, MapPin, RefreshCw, Search, Wind } from "lucide-react";
import { SectionCard, SkeletonBlock, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { getUiCopy } from "@/lib/i18n";
import type { GeocodedLocationItem, WeatherResponse } from "@/lib/types";

export default function WeatherPage() {
  const { prefs, updatePrefsLocal, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);

  const [weather, setWeather] = useState<WeatherResponse | null>(null);
  const [fromCache, setFromCache] = useState(false);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [locating, setLocating] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<GeocodedLocationItem[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadWeather = useCallback(async (lat: number, lon: number, locationName?: string) => {
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await agriApi.getWeather(lat, lon, locationName);
      setWeather(res.data);
      setFromCache(res.fromCache);
      setCacheNotice(res.cacheNotice || null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not fetch weather.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (prefs.latitude != null && prefs.longitude != null && !weather) {
      loadWeather(prefs.latitude, prefs.longitude, prefs.district || undefined);
    }
  }, [loadWeather, prefs.district, prefs.latitude, prefs.longitude, weather]);

  const useDeviceGps = () => {
    setGpsError(null);
    if (typeof navigator === "undefined" || !("geolocation" in navigator)) {
      setGpsError("GPS geolocation is unavailable in this browser. Search your village or town below.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        setLocating(false);
        const lat = Number(pos.coords.latitude.toFixed(4));
        const lon = Number(pos.coords.longitude.toFixed(4));
        const label = prefs.district || `GPS (${lat.toFixed(2)}, ${lon.toFixed(2)})`;
        await updatePrefsLocal({ latitude: lat, longitude: lon, district: label });
        await loadWeather(lat, lon, label);
        showToast("Updated weather using device GPS.", "success");
      },
      (err) => {
        setLocating(false);
        setGpsError(
          err.code === err.PERMISSION_DENIED
            ? "Location permission denied. Enable location access or search your village, town, district, or PIN below."
            : "Could not obtain GPS fix. Search your location manually below."
        );
      },
      { enableHighAccuracy: false, timeout: 10_000 }
    );
  };

  const handleGeocode = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = searchQuery.trim();
    if (clean.length < 2) {
      setErrorMsg("Enter at least 2 characters to search your village, town, or district.");
      return;
    }
    setSearching(true);
    setErrorMsg(null);
    try {
      const items = await agriApi.geocodeLocation(clean);
      setResults(items);
      if (items.length === 0) setErrorMsg(`No matching places found for "${clean}".`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Location search failed.");
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-4">
      <SectionCard>
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-lg font-bold">{copy.weatherTitle}</h1>
          {prefs.latitude != null && prefs.longitude != null && (
            <button
              type="button"
              onClick={() => loadWeather(prefs.latitude!, prefs.longitude!, prefs.district || undefined)}
              aria-label="Refresh weather"
              className="rounded-full bg-[var(--bg-muted)] p-2"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={useDeviceGps}
          disabled={locating}
          className="mt-3 flex h-11 w-full items-center justify-center gap-2 rounded-2xl bg-emerald-800 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-50"
        >
          <LocateFixed className="h-4 w-4" />
          <span>{locating ? "Detecting Your Location…" : "Use My GPS Location"}</span>
        </button>

        <form onSubmit={handleGeocode} className="mt-3 flex gap-2">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search village, town, district (e.g., Warangal, Guntur)…"
            className="h-10 flex-1 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 text-xs"
          />
          <button
            type="submit"
            disabled={searching}
            className="inline-flex h-10 items-center gap-1 rounded-2xl border border-[var(--border-subtle)] px-3.5 text-xs font-bold"
          >
            <Search className="h-3.5 w-3.5" /> Find
          </button>
        </form>

        {results.length > 0 && (
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {results.map((r, i) => {
              const label = [r.name, r.admin2, r.admin1].filter(Boolean).join(", ");
              return (
                <button
                  key={`${r.latitude}-${i}`}
                  type="button"
                  onClick={async () => {
                    setResults([]);
                    await updatePrefsLocal({ district: label, state: r.admin1 || prefs.state, latitude: r.latitude, longitude: r.longitude });
                    await loadWeather(r.latitude, r.longitude, label);
                  }}
                  className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-3 py-1.5 text-xs font-semibold hover:bg-emerald-700 hover:text-white"
                >
                  <MapPin className="h-3 w-3" /> {label}
                </button>
              );
            })}
          </div>
        )}
      </SectionCard>

      {gpsError && <StatusNotice text={gpsError} tone="warning" />}
      {cacheNotice && <StatusNotice text={cacheNotice} tone="warning" />}
      {errorMsg && <StatusNotice text={errorMsg} tone="error" />}

      {loading && !weather && <SkeletonBlock className="h-48" />}

      {weather && (
        <>
          <SectionCard>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-xs font-semibold text-[var(--text-secondary)]">
                  {weather.location_name} ({weather.latitude.toFixed(2)}, {weather.longitude.toFixed(2)})
                </p>
                <p className="mt-1 text-3xl font-bold">{weather.temperature_c}°C</p>
                <p className="text-sm font-medium">{weather.condition}</p>
              </div>
              <span
                className={`rounded-full px-3 py-1 text-[11px] font-bold ${
                  fromCache || weather.is_cached
                    ? "bg-amber-500/15 text-amber-800 dark:text-amber-300"
                    : "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
                }`}
              >
                {fromCache || weather.is_cached ? "CACHED FORECAST" : "LIVE OPEN-METEO"}
              </span>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl bg-[var(--bg-muted)] p-3 text-center text-xs">
              <div>
                <p className="text-[11px] text-[var(--text-secondary)]">Humidity</p>
                <p className="font-bold">{weather.humidity_pct}%</p>
              </div>
              <div>
                <p className="inline-flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
                  <CloudRain className="h-3 w-3" /> Rain
                </p>
                <p className="font-bold">
                  {weather.rainfall_mm} mm{weather.precipitation_probability_pct != null ? ` (${weather.precipitation_probability_pct}%)` : ""}
                </p>
              </div>
              <div>
                <p className="inline-flex items-center gap-1 text-[11px] text-[var(--text-secondary)]">
                  <Wind className="h-3 w-3" /> Wind
                </p>
                <p className="font-bold">
                  {weather.wind_speed_kmh} km/h {weather.wind_direction_cardinal || ""}
                </p>
              </div>
            </div>

            <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
              Source: {weather.data_source} • Updated: {weather.last_updated}
            </p>
          </SectionCard>

          {weather.farming_alerts.length > 0 && (
            <SectionCard>
              <h2 className="text-sm font-bold">Agricultural Weather Advisories</h2>
              <div className="mt-2 space-y-2 text-xs">
                {weather.farming_alerts.map((a, i) => (
                  <StatusNotice key={i} text={`${a.title}: ${a.message}`} tone={a.severity === "high" ? "error" : "warning"} />
                ))}
              </div>
            </SectionCard>
          )}

          {weather.hourly_forecast.length > 0 && (
            <SectionCard>
              <h2 className="mb-2 text-sm font-bold">Next Hours</h2>
              <div className="flex gap-2 overflow-x-auto pb-1">
                {weather.hourly_forecast.slice(0, 12).map((h) => (
                  <div key={h.time} className="shrink-0 rounded-2xl bg-[var(--bg-muted)] px-3 py-2 text-center text-xs">
                    <p className="text-[11px] text-[var(--text-secondary)]">{h.time.slice(11, 16)}</p>
                    <p className="mt-0.5 font-bold">{h.temperature_c}°C</p>
                    <p className="text-[10px] text-sky-700 dark:text-sky-300">
                      {h.precipitation_probability_pct ?? 0}% rain
                    </p>
                  </div>
                ))}
              </div>
            </SectionCard>
          )}

          {weather.forecast.length > 0 && (
            <SectionCard>
              <h2 className="mb-2 text-sm font-bold">5-Day Outlook</h2>
              <div className="space-y-2 text-xs">
                {weather.forecast.map((d) => (
                  <div key={d.date} className="flex items-center justify-between rounded-2xl bg-[var(--bg-muted)] px-3 py-2">
                    <div>
                      <p className="font-bold">{d.date}</p>
                      <p className="text-[11px] text-[var(--text-secondary)]">{d.condition}</p>
                    </div>
                    <div className="text-right">
                      <p className="font-bold">
                        {d.temp_min_c}° / {d.temp_max_c}°C
                      </p>
                      <p className="text-[11px] text-sky-700 dark:text-sky-300">{d.rain_mm} mm</p>
                    </div>
                  </div>
                ))}
              </div>
            </SectionCard>
          )}
        </>
      )}
    </div>
  );
}
