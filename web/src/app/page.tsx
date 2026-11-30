"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Bell,
  BookOpen,
  Camera,
  CloudSun,
  Droplets,
  Landmark,
  Mic,
  RefreshCw,
  ShieldCheck,
  Store,
  TrendingUp,
} from "lucide-react";
import { SectionCard, SkeletonBlock, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { localDb } from "@/lib/indexed-db";
import type { CropDoctorResponse, MandiPriceResponse, UserAlertItem, WeatherResponse } from "@/lib/types";

export default function HomePage() {
  const { prefs, connectionState, showToast, updatePrefsLocal } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);

  const [weather, setWeather] = useState<{ data: WeatherResponse; fromCache: boolean } | null>(null);
  const [mandi, setMandi] = useState<{ data: MandiPriceResponse; fromCache: boolean } | null>(null);
  const [alerts, setAlerts] = useState<UserAlertItem[]>([]);
  const [recentScans, setRecentScans] = useState<CropDoctorResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const loadDashboard = useCallback(async () => {
    if (!mountedRef.current) return;
    setLoading(true);
    try {
      const [cachedW, cachedA, scans] = await Promise.all([
        localDb.getLatestWeather(),
        localDb.getAlerts(),
        localDb.getCropAnalyses(),
      ]);
      if (!mountedRef.current) return;
      if (cachedW) setWeather({ data: cachedW.payload, fromCache: true });
      if (cachedA.length > 0) setAlerts(cachedA);
      setRecentScans(scans.slice(0, 3));

      if (prefs.latitude != null && prefs.longitude != null) {
        try {
          const wRes = await agriApi.getWeather(prefs.latitude, prefs.longitude, prefs.district || undefined);
          if (!mountedRef.current) return;
          setWeather({ data: wRes.data, fromCache: wRes.fromCache });
          const aRes = await agriApi.syncAlerts(prefs.latitude, prefs.longitude, prefs.district || "My Farm");
          if (!mountedRef.current) return;
          setAlerts(aRes.data);
        } catch {
          // Keep cached weather/alerts if unavailable
        }
      }

      try {
        const mRes = await agriApi.getMandiPrices({
          commodity: prefs.primaryCrop || undefined,
          state: prefs.state || undefined,
        });
        if (!mountedRef.current) return;
        setMandi({ data: mRes.data, fromCache: mRes.fromCache });
      } catch {
        // Keep unavailable cleanly
      }
    } finally {
      if (mountedRef.current && typeof window !== "undefined") {
        setLoading(false);
      }
    }
  }, [prefs.district, prefs.latitude, prefs.longitude, prefs.primaryCrop, prefs.state]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const unreadAlerts = alerts.filter((a) => !a.is_read).slice(0, 2);
  const topMandi = mandi?.data.items[0];

  const tiles = [
    { href: "/crop-doctor", title: copy.cropDoctorTitle, sub: "ONNX leaf scan (35 classes)", icon: Camera, color: "bg-emerald-600/15 text-emerald-700 dark:text-emerald-300" },
    { href: "/mandi", title: copy.mandiTitle, sub: "Official AGMARKNET rates", icon: Store, color: "bg-amber-500/15 text-amber-700 dark:text-amber-300" },
    { href: "/weather", title: copy.weatherTitle, sub: "Open-Meteo GPS & alerts", icon: CloudSun, color: "bg-sky-500/15 text-sky-700 dark:text-sky-300" },
    { href: "/irrigation", title: copy.irrigationTitle, sub: "FAO-56 ET0 calculator", icon: Droplets, color: "bg-cyan-500/15 text-cyan-700 dark:text-cyan-300" },
    { href: "/knowledge", title: copy.knowledgeTitle, sub: "ICAR crop & pest guides", icon: BookOpen, color: "bg-lime-600/15 text-lime-700 dark:text-lime-300" },
    { href: "/schemes", title: copy.schemesTitle, sub: "PM-KISAN, PMFBY, e-NAM", icon: Landmark, color: "bg-indigo-500/15 text-indigo-700 dark:text-indigo-300" },
    { href: "/diagnostics", title: "Live Data Monitor", sub: "API, ONNX & MySQL status", icon: ShieldCheck, color: "bg-teal-500/15 text-teal-700 dark:text-teal-300" },
  ];

  return (
    <div className="space-y-4">
      {connectionState === "OFFLINE" && <StatusNotice text={copy.offlineBanner} tone="warning" />}

      {/* Voice-First Hero Card + 1-Tap Language Selection & Mic Launch */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-emerald-900 via-emerald-800 to-green-700 p-5 text-white shadow-md">
        <div className="flex items-start justify-between gap-2">
          <div>
            <p className="text-xs font-medium text-emerald-100">
              {langSpec.nativeName} • {prefs.fullName || "Guest Farmer"} • {prefs.district || "Speak in your language"}
            </p>
            <h1 className="mt-1.5 text-xl font-bold leading-snug">{copy.homeGreeting}</h1>
            <p className="mt-1 text-xs text-emerald-100/90">
              {prefs.preferredLanguage === "te"
                ? "తెలుగు, హిందీ లేదా ఇంగ్లీష్‌లో మాట్లాడి మండి ధరలు, పంట సలహా పొందండి."
                : prefs.preferredLanguage === "hi"
                  ? "तेलुगु, हिंदी या अंग्रेजी में बोलकर मंडी भाव और खेती सलाह पाएं।"
                  : "Speak naturally in Telugu, Hindi, or English for live mandi rates & crop guidance."}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              loadDashboard();
              showToast("Refreshing farm dashboard…", "info");
            }}
            aria-label="Refresh dashboard"
            className="rounded-full bg-white/15 p-2 text-white hover:bg-white/25"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>

        {/* 1-Tap Language Selector Pills (Step 2) */}
        <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Quick language selection">
          {[
            { code: "te", label: "తెలుగు" },
            { code: "hi", label: "हिन्दी" },
            { code: "en", label: "English" },
          ].map((l) => {
            const active = prefs.preferredLanguage === l.code;
            return (
              <button
                key={l.code}
                type="button"
                onClick={() =>
                  void updatePrefsLocal({
                    preferredLanguage: l.code,
                    autoDetectLanguage: false,
                    onboardingCompleted: true,
                    voiceId:
                      l.code === "te"
                        ? "vani_warm_te"
                        : l.code === "hi"
                          ? "ananya_hi"
                          : "kavya_clear_en",
                  })
                }
                className={`min-h-[38px] rounded-full px-4 py-1.5 text-xs font-bold transition ${
                  active
                    ? "bg-amber-400 text-emerald-950 shadow-sm"
                    : "bg-white/15 text-white hover:bg-white/25"
                }`}
              >
                {l.label}
              </button>
            );
          })}
          <Link
            href="/profile"
            className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1.5 text-xs font-semibold hover:bg-white/25"
          >
            <TrendingUp className="h-3.5 w-3.5 text-amber-300" />
            <span>{prefs.primaryCrop ? `Primary Crop: ${prefs.primaryCrop}` : "Set Crop & Location in Profile"}</span>
          </Link>
        </div>

        <div className="mt-4 flex flex-col items-center justify-center gap-2.5">
          <Link
            href="/assistant"
            className="group relative flex w-full max-w-sm items-center justify-center gap-3 rounded-full bg-white px-6 py-3.5 text-base font-bold text-emerald-950 shadow-lg transition hover:brightness-105 active:scale-95"
          >
            <span className="flex h-11 w-11 items-center justify-center rounded-full bg-emerald-800 text-white shadow">
              <Mic className="h-5 w-5" />
            </span>
            <span>{copy.tapAndSpeak}</span>
          </Link>

          <Link
            href={`/assistant?question=${encodeURIComponent(
              prefs.preferredLanguage === "hi"
                ? "वारंगल मंडी में कपास का भाव क्या है?"
                : prefs.preferredLanguage === "en"
                  ? "What is the cotton price in Warangal market?"
                  : "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"
            )}`}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-white/10 px-3.5 py-1.5 text-xs font-medium text-emerald-50 hover:bg-white/20"
          >
            <span>
              {prefs.preferredLanguage === "hi"
                ? 'आजमाएं: "वारंगल मंडी में कपास का भाव क्या है?"'
                : prefs.preferredLanguage === "en"
                  ? 'Try: "What is the cotton price in Warangal market?"'
                  : 'అడగండి: "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?"'}
            </span>
          </Link>
        </div>
      </div>

      {/* Live Weather & Mandi Summary Cards */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <SectionCard>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-secondary)]">
                {copy.weatherTitle}
              </p>
              {loading && !weather ? (
                <SkeletonBlock className="mt-2 h-10 w-36" />
              ) : weather ? (
                <>
                  <p className="mt-1 text-lg font-bold">
                    {weather.data.temperature_c}°C • {weather.data.condition}
                  </p>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {weather.data.location_name} • Rain {weather.data.rainfall_mm} mm • Wind {weather.data.wind_speed_kmh} km/h
                  </p>
                  <p className={`mt-1 text-[11px] font-semibold ${weather.fromCache ? "text-amber-600 dark:text-amber-400" : "text-emerald-700 dark:text-emerald-400"}`}>
                    {weather.fromCache ? "CACHED" : "LIVE OPEN-METEO"} • {weather.data.last_updated.slice(0, 16)}
                  </p>
                </>
              ) : (
                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  Open Weather to detect GPS or search your village/town.
                </p>
              )}
            </div>
            <Link href="/weather" className="text-xs font-bold text-emerald-700 dark:text-emerald-400">
              Details
            </Link>
          </div>
        </SectionCard>

        <SectionCard>
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wide text-[var(--text-secondary)]">
                Mandi Highlight
              </p>
              {loading && !mandi ? (
                <SkeletonBlock className="mt-2 h-10 w-36" />
              ) : topMandi ? (
                <>
                  <p className="mt-1 text-lg font-bold">
                    ₹{Math.round(topMandi.modal_price_inr)}/{topMandi.unit}
                  </p>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {topMandi.commodity} • {topMandi.market_name}, {topMandi.state}
                  </p>
                  <p className={`mt-1 text-[11px] font-semibold ${topMandi.is_demo || mandi?.fromCache ? "text-amber-600 dark:text-amber-400" : "text-emerald-700 dark:text-emerald-400"}`}>
                    {mandi?.fromCache ? "CACHED" : topMandi.source_status} • {topMandi.price_date}
                  </p>
                </>
              ) : (
                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  Tap Prices to search AGMARKNET mandi rates across India.
                </p>
              )}
            </div>
            <Link href="/mandi" className="text-xs font-bold text-emerald-700 dark:text-emerald-400">
              Prices
            </Link>
          </div>
        </SectionCard>
      </div>

      {/* Unread Farm Alerts */}
      {unreadAlerts.length > 0 && (
        <SectionCard>
          <div className="mb-2 flex items-center gap-2">
            <Bell className="h-4 w-4 text-amber-600" />
            <h2 className="text-sm font-bold">Farm Alerts ({unreadAlerts.length})</h2>
          </div>
          <div className="space-y-2">
            {unreadAlerts.map((a) => (
              <div
                key={a.id}
                className="flex items-start justify-between gap-2 rounded-2xl bg-[var(--bg-muted)] p-3 text-xs"
              >
                <div>
                  <p className="font-bold">{a.title}</p>
                  <p className="mt-0.5 text-[var(--text-secondary)]">{a.message}</p>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await agriApi.markAlertRead(a.id);
                    setAlerts((prev) => prev.map((x) => (x.id === a.id ? { ...x, is_read: true } : x)));
                  }}
                  className="shrink-0 font-bold text-emerald-700 dark:text-emerald-400"
                >
                  Dismiss
                </button>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* 2-Column Mobile Module Grid */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {tiles.map((t) => {
          const Icon = t.icon;
          return (
            <Link
              key={t.href}
              href={t.href}
              className="flex flex-col justify-between rounded-3xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 shadow-sm transition active:scale-[0.98] hover:border-emerald-600/40"
            >
              <div className={`flex h-10 w-10 items-center justify-center rounded-2xl ${t.color}`}>
                <Icon className="h-5 w-5" />
              </div>
              <div className="mt-3">
                <p className="text-sm font-bold leading-tight">{t.title}</p>
                <p className="mt-0.5 text-[11px] text-[var(--text-secondary)]">{t.sub}</p>
              </div>
            </Link>
          );
        })}
      </div>

      {/* Recent Offline/Online Crop Activity */}
      {recentScans.length > 0 && (
        <SectionCard>
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-bold">Recent Crop Doctor Scans</h2>
            <Link href="/crop-doctor" className="text-xs font-bold text-emerald-700 dark:text-emerald-400">
              Open Scanner
            </Link>
          </div>
          <div className="space-y-2">
            {recentScans.map((s) => (
              <div key={s.analysis_id} className="flex items-center justify-between rounded-2xl bg-[var(--bg-muted)] px-3 py-2 text-xs">
                <div>
                  <p className="font-semibold">{s.possible_causes[0]?.name || s.crop_type || "Leaf Scan"}</p>
                  <p className="text-[11px] text-[var(--text-secondary)]">
                    {s.confidence_level.toUpperCase()} ({Math.round(s.confidence_score * 100)}%) • {s.provider_used}
                  </p>
                </div>
                <span className="text-[10px] text-[var(--text-secondary)]">{s.created_at.slice(0, 10)}</span>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Offline Guarantee Card */}
      <SectionCard className="bg-[var(--bg-muted)]">
        <div className="flex items-start gap-2.5 text-xs">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700 dark:text-emerald-400" />
          <p className="text-[var(--text-secondary)]">
            <span className="font-semibold text-[var(--text-primary)]">Zero-Key Offline Readiness:</span> Browser MobileNetV3 ONNX Crop Doctor, cached Mandi & Weather, local Irrigation calculator, and Knowledge/Schemes work even without internet.
          </p>
        </div>
      </SectionCard>
    </div>
  );
}
