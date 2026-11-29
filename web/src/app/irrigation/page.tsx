"use client";

import React, { useState } from "react";
import { Droplets, Volume2 } from "lucide-react";
import { SectionCard, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { useBrowserSpeech } from "@/lib/speech";
import type { IrrigationAdviceResponse } from "@/lib/types";

const SOIL_TYPES = ["Black cotton soil", "Red sandy loam", "Alluvial loam", "Clayey"];
const METHODS = ["Drip", "Sprinkler", "Furrow / Flood"];

export default function IrrigationPage() {
  const { prefs } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);
  const speech = useBrowserSpeech();

  const [crop, setCrop] = useState(prefs.primaryCrop || "Cotton");
  const [soil, setSoil] = useState(prefs.soilType || "Black cotton soil");
  const [method, setMethod] = useState(prefs.irrigationMethod || "Drip");
  const [stage, setStage] = useState("Flowering / Boll Formation");
  const [location, setLocation] = useState(prefs.district || "");

  const [loading, setLoading] = useState(false);
  const [advice, setAdvice] = useState<IrrigationAdviceResponse | null>(null);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);

  const handleCalculate = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setCacheNotice(null);
    try {
      const res = await agriApi.adviseIrrigation({
        crop,
        soil_type: soil,
        irrigation_method: method,
        growth_stage: stage,
        location_name: location || null,
        latitude: prefs.latitude,
        longitude: prefs.longitude,
        language_code: prefs.preferredLanguage,
      });
      setAdvice(res.data);
      if (res.fromCache && res.cacheNotice) setCacheNotice(res.cacheNotice);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <SectionCard>
        <h1 className="text-lg font-bold">{copy.irrigationTitle}</h1>
        <p className="mt-1 text-xs text-[var(--text-secondary)]">
          Combines soil retention, crop stage, irrigation efficiency, and live/cached GPS weather. Estimates are explicitly labeled.
        </p>

        <form onSubmit={handleCalculate} className="mt-3 space-y-3">
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input
              type="text"
              value={crop}
              onChange={(e) => setCrop(e.target.value)}
              placeholder="Crop (Cotton, Paddy, Chilli…)"
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
            />
            <input
              type="text"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="Village / District"
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
            />
          </div>

          <div>
            <p className="mb-1.5 text-xs font-semibold">Soil Type</p>
            <div className="flex flex-wrap gap-1.5">
              {SOIL_TYPES.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSoil(s)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    soil === s ? "bg-emerald-800 text-white" : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>

          <div>
            <p className="mb-1.5 text-xs font-semibold">Irrigation Method</p>
            <div className="flex flex-wrap gap-1.5">
              {METHODS.map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMethod(m)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    method === m ? "bg-sky-700 text-white" : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <input
            type="text"
            value={stage}
            onChange={(e) => setStage(e.target.value)}
            placeholder="Growth stage (Seedling, Vegetative, Flowering, Harvest)"
            className="w-full rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />

          <button
            type="submit"
            disabled={loading}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-2xl bg-emerald-800 text-xs font-bold text-white hover:bg-emerald-700"
          >
            <Droplets className="h-4 w-4" />
            <span>{loading ? "Calculating…" : "Get Smart Irrigation Schedule"}</span>
          </button>
        </form>
      </SectionCard>

      {cacheNotice && <StatusNotice text={cacheNotice} tone="warning" />}

      {advice && (
        <div className="space-y-3">
          {!advice.sufficient_info && (
            <StatusNotice text={`Missing required details: ${advice.missing_fields.join(", ")}`} tone="warning" />
          )}

          <SectionCard>
            <div className="flex items-start justify-between gap-2">
              <h2 className="text-base font-bold">Irrigation Recommendation</h2>
              {speech.ttsSupported && (
                <button
                  type="button"
                  onClick={() =>
                    speech.speak(
                      `${advice.recommendation}. ${advice.next_window}. ${advice.estimated_water_note}`,
                      langSpec.bcp47Locale,
                      prefs.voiceSpeed
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-3 py-1 text-xs font-bold text-emerald-700 dark:text-emerald-300"
                >
                  <Volume2 className="h-3.5 w-3.5" /> Speak
                </button>
              )}
            </div>
            <p className="mt-2 text-sm font-semibold leading-relaxed">{advice.recommendation}</p>
            <div className="mt-3 space-y-1 rounded-2xl bg-[var(--bg-muted)] p-3 text-xs">
              <p><span className="font-bold">Next Window:</span> {advice.next_window}</p>
              <p><span className="font-bold">Estimated Method Note:</span> {advice.estimated_water_note}</p>
            </div>
          </SectionCard>

          <SectionCard>
            <h3 className="text-sm font-bold">Why This Recommendation Was Made</h3>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-[var(--text-secondary)]">
              {advice.reasons.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
            <h4 className="mt-3 text-xs font-bold uppercase text-[var(--text-secondary)]">Water-Saving Tips</h4>
            <ul className="mt-1 list-disc space-y-1 pl-4 text-xs">
              {advice.water_saving_tips.map((t, i) => <li key={i}>{t}</li>)}
            </ul>
          </SectionCard>
        </div>
      )}
    </div>
  );
}
