"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ArrowLeftRight, Mic, RefreshCw, Search, Volume2 } from "lucide-react";
import { DataClassificationBadge, SectionCard, SkeletonBlock, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { parseMandiVoiceQuery } from "@/lib/offline-engine";
import { useBrowserSpeech } from "@/lib/speech";
import type { DataClassification, MandiCompareResponse, MandiPriceResponse, MandiSourceStatusItem } from "@/lib/types";

function mapMandiClassification(status: string, fromCache = false): DataClassification {
  if (fromCache) return "CACHED HISTORICAL DATA";
  switch (status) {
    case "LIVE OFFICIAL DATA":
    case "PUBLIC DATA":
      return "LIVE API DATA";
    case "CACHED":
    case "HISTORICAL":
      return "CACHED HISTORICAL DATA";
    case "DEMO":
      return "DEMONSTRATION DATA";
    default:
      return "UNAVAILABLE";
  }
}

const CROP_FILTERS = ["All", "Cotton", "Paddy", "Chilli", "Wheat", "Tomato", "Maize"];
const STATE_FILTERS: Array<[string, string]> = [
  ["", "All States"],
  ["Telangana", "Telangana"],
  ["Andhra Pradesh", "Andhra Pradesh"],
  ["Madhya Pradesh", "Madhya Pradesh"],
  ["Punjab", "Punjab"],
];

function badgeStyle(status: string): string {
  switch (status) {
    case "LIVE OFFICIAL DATA":
    case "PUBLIC DATA":
      return "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300";
    case "CACHED":
    case "HISTORICAL":
      return "bg-amber-500/15 text-amber-800 dark:text-amber-300";
    default:
      return "bg-red-500/15 text-red-700 dark:text-red-300";
  }
}

export default function MandiPage() {
  const { prefs } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);
  const speech = useBrowserSpeech();

  const [commodity, setCommodity] = useState("");
  const [selectedState, setSelectedState] = useState("");
  const [district, setDistrict] = useState("");
  const [market, setMarket] = useState("");
  const [variety, setVariety] = useState("");
  const [priceDate, setPriceDate] = useState("");

  const [data, setData] = useState<MandiPriceResponse | null>(null);
  const [comparison, setComparison] = useState<MandiCompareResponse | null>(null);
  const [sources, setSources] = useState<MandiSourceStatusItem[]>([]);
  const [fromCache, setFromCache] = useState(false);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);

  const searchMandi = useCallback(
    async (overrides?: { c?: string; s?: string; m?: string; refresh?: boolean }) => {
      setLoading(true);
      setErrorMsg(null);
      try {
        const res = await agriApi.getMandiPrices({
          commodity: (overrides?.c ?? commodity) || undefined,
          state: (overrides?.s ?? selectedState) || undefined,
          district: district || undefined,
          market: (overrides?.m ?? market) || undefined,
          variety: variety || undefined,
          priceDate: priceDate || undefined,
          refresh: Boolean(overrides?.refresh),
        });
        setData(res.data);
        setFromCache(res.fromCache);
        setCacheNotice(res.cacheNotice || null);
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to load mandi prices.");
      } finally {
        setLoading(false);
      }
    },
    [commodity, district, market, priceDate, selectedState, variety]
  );

  useEffect(() => {
    searchMandi();
    agriApi.getMandiSources().then(setSources).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleCompare = async () => {
    const targetCrop = commodity.trim() || data?.items[0]?.commodity || "";
    if (targetCrop.length < 2) {
      setErrorMsg("Enter or select a crop name to compare mandis.");
      return;
    }
    setComparing(true);
    setErrorMsg(null);
    try {
      const res = await agriApi.compareMandiMarkets(targetCrop, selectedState || undefined);
      setComparison(res.data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Unable to compare mandis.");
    } finally {
      setComparing(false);
    }
  };

  return (
    <div className="space-y-4">
      <SectionCard>
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-lg font-bold">{copy.mandiTitle}</h1>
          <div className="flex gap-1.5">
            <button
              type="button"
              onClick={() =>
                speech.startListening(langSpec.bcp47Locale, (spoken) => {
                  const parsed = parseMandiVoiceQuery(spoken);
                  setVoiceNote(`Voice query: "${spoken}"`);
                  if (parsed.commodity) setCommodity(parsed.commodity);
                  if (parsed.state) setSelectedState(parsed.state);
                  if (parsed.market) setMarket(parsed.market);
                  searchMandi({
                    c: parsed.commodity ?? commodity,
                    s: parsed.state ?? selectedState,
                    m: parsed.market ?? market,
                  });
                })
              }
              disabled={!speech.sttSupported}
              className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-3 py-1.5 text-xs font-bold disabled:opacity-40"
            >
              <Mic className="h-3.5 w-3.5 text-emerald-700" /> Voice Search
            </button>
            {speech.ttsSupported && data?.items[0] && (
              <button
                type="button"
                onClick={() => {
                  const top = data.items[0];
                  speech.speak(
                    `${top.is_demo ? "Demonstration price: " : "Official price: "}${top.commodity} in ${top.market_name}, ${top.state} is ${Math.round(top.modal_price_inr)} rupees per ${top.unit}.`,
                    langSpec.bcp47Locale,
                    prefs.voiceSpeed
                  );
                }}
                className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-3 py-1.5 text-xs font-bold"
              >
                <Volume2 className="h-3.5 w-3.5 text-emerald-700" /> Speak
              </button>
            )}
          </div>
        </div>

        {/* Commodity Filter Chips */}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {CROP_FILTERS.map((c) => {
            const active = (c === "All" && !commodity) || commodity.toLowerCase() === c.toLowerCase();
            return (
              <button
                key={c}
                type="button"
                onClick={() => {
                  const next = c === "All" ? "" : c;
                  setCommodity(next);
                  searchMandi({ c: next });
                }}
                className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  active ? "bg-emerald-800 text-white" : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
                }`}
              >
                {c}
              </button>
            );
          })}
        </div>

        {/* State Chips */}
        <div className="mt-2 flex flex-wrap gap-1.5">
          {STATE_FILTERS.map(([val, label]) => (
            <button
              key={label}
              type="button"
              onClick={() => {
                setSelectedState(val);
                searchMandi({ s: val });
              }}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                selectedState === val
                  ? "bg-amber-600 text-white"
                  : "border border-[var(--border-subtle)] text-[var(--text-secondary)]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {/* Detailed Filters */}
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
          <input
            type="text"
            value={commodity}
            onChange={(e) => setCommodity(e.target.value)}
            placeholder="Commodity (Cotton, Paddy…)"
            className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />
          <input
            type="text"
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            placeholder="District"
            className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />
          <input
            type="text"
            value={market}
            onChange={(e) => setMarket(e.target.value)}
            placeholder="Market / APMC (Warangal…)"
            className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />
          <input
            type="text"
            value={variety}
            onChange={(e) => setVariety(e.target.value)}
            placeholder="Variety (MCU-5, Common…)"
            className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={priceDate}
            onChange={(e) => setPriceDate(e.target.value)}
            aria-label="Filter price arrival date"
            className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />
          <button
            type="button"
            onClick={() => searchMandi()}
            className="inline-flex items-center gap-1.5 rounded-full bg-emerald-800 px-4 py-2 text-xs font-bold text-white"
          >
            <Search className="h-3.5 w-3.5" /> Search Prices
          </button>
          <button
            type="button"
            onClick={handleCompare}
            disabled={comparing}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold"
          >
            <ArrowLeftRight className="h-3.5 w-3.5" /> {comparing ? "Comparing…" : "Compare Mandis"}
          </button>
          <button
            type="button"
            onClick={() => searchMandi({ refresh: true })}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh Official Feed
          </button>
        </div>
      </SectionCard>

      {voiceNote && <StatusNotice text={voiceNote} tone="info" />}
      {cacheNotice && <StatusNotice text={cacheNotice} tone="warning" />}
      {errorMsg && <StatusNotice text={errorMsg} tone="error" />}

      {data && (
        <SectionCard className="flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <DataClassificationBadge classification={mapMandiClassification(data.status, fromCache)} />
              <span className="text-xs font-bold">{data.data_source}</span>
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              {data.notice} (Records: {data.total} • Last updated: {data.last_updated})
            </p>
          </div>
        </SectionCard>
      )}

      {/* Mandi Comparison View */}
      {comparison && (
        <SectionCard>
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Mandi Spread Comparison: {comparison.commodity}</h2>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${badgeStyle(comparison.status)}`}>
              {comparison.status}
            </span>
          </div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Highest: <span className="font-bold">{comparison.highest_modal_market || "N/A"}</span> (₹{comparison.highest_modal_price_inr ?? "-"}/q) • Spread: ₹{Math.round(comparison.price_spread_inr)}
          </p>
          <div className="mt-2.5 space-y-2">
            {comparison.markets.map((m, idx) => (
              <div key={`${m.market_name}-${idx}`} className="flex items-center justify-between rounded-2xl bg-[var(--bg-muted)] px-3 py-2 text-xs">
                <div>
                  <p className="font-bold">{idx + 1}. {m.market_name} ({m.state})</p>
                  <p className="text-[11px] text-[var(--text-secondary)]">{m.district} • {m.price_date}</p>
                </div>
                <p className="text-sm font-bold text-emerald-800 dark:text-emerald-300">
                  ₹{Math.round(m.modal_price_inr)}/{m.unit}
                </p>
              </div>
            ))}
          </div>
        </SectionCard>
      )}

      {/* Results List */}
      {loading && !data ? (
        <SkeletonBlock className="h-44" />
      ) : data && data.items.length > 0 ? (
        <div className="space-y-2.5">
          {data.items.map((item, idx) => (
            <SectionCard key={`${item.market_name}-${item.commodity}-${idx}`}>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold">
                    {item.commodity}
                    {item.variety ? ` (${item.variety})` : ""}
                  </h3>
                  <p className="text-xs text-[var(--text-secondary)]">
                    {item.market_name}, {item.district}, {item.state}
                  </p>
                </div>
                <span className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${badgeStyle(fromCache ? "CACHED" : item.source_status)}`}>
                  {fromCache ? "CACHED" : item.source_status}
                </span>
              </div>

              <div className="mt-3 grid grid-cols-3 gap-2 rounded-2xl bg-[var(--bg-muted)] p-2.5 text-center text-xs">
                <div>
                  <p className="text-[11px] text-[var(--text-secondary)]">Min</p>
                  <p className="font-bold">₹{Math.round(item.min_price_inr)}</p>
                </div>
                <div>
                  <p className="text-[11px] text-[var(--text-secondary)]">Modal ({item.unit})</p>
                  <p className="text-sm font-bold text-emerald-800 dark:text-emerald-300">
                    ₹{Math.round(item.modal_price_inr)}
                  </p>
                  {item.price_per_kg_inr != null && (
                    <p className="text-[11px] text-[var(--text-secondary)]">₹{item.price_per_kg_inr.toFixed(1)}/kg</p>
                  )}
                </div>
                <div>
                  <p className="text-[11px] text-[var(--text-secondary)]">Max</p>
                  <p className="font-bold">₹{Math.round(item.max_price_inr)}</p>
                </div>
              </div>

              <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
                Arrival: {item.price_date}{item.grade ? ` • Grade: ${item.grade}` : ""} • Source: {item.data_source}
              </p>
            </SectionCard>
          ))}
        </div>
      ) : (
        !loading && <StatusNotice text="UNAVAILABLE — No matching mandi records found for your selected filters." tone="warning" />
      )}

      {/* Adapter Transparency Footer */}
      {sources.length > 0 && (
        <SectionCard>
          <h2 className="text-xs font-bold uppercase tracking-wide text-[var(--text-secondary)]">
            Connected Public Data Adapters
          </h2>
          <div className="mt-2 space-y-1.5 text-xs">
            {sources.map((s) => (
              <div key={s.name} className="flex items-center justify-between rounded-xl bg-[var(--bg-muted)] px-3 py-2">
                <div>
                  <p className="font-semibold">{s.display_name}</p>
                  <p className="text-[11px] text-[var(--text-secondary)]">{s.notes}</p>
                </div>
                <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${s.configured ? "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300" : "bg-amber-500/15 text-amber-800"}`}>
                  {s.configured ? "ENABLED" : "KEY OPTIONAL"}
                </span>
              </div>
            ))}
          </div>
        </SectionCard>
      )}
    </div>
  );
}
