"use client";

import React, { useEffect, useState } from "react";
import { Camera, Cpu, Send, Trash2, Upload, Volume2 } from "lucide-react";
import { SectionCard, StatusNotice, DataClassificationBadge } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { getBrowserModelStatus } from "@/lib/onnx-crop-doctor";
import { useBrowserSpeech } from "@/lib/speech";
import type { CropDoctorResponse } from "@/lib/types";

const CROP_CHIPS = ["Auto", "Tomato", "Potato", "Maize (Corn)", "Chilli", "Paddy (Rice)", "Cotton", "Wheat", "Groundnut"];

export default function CropDoctorPage() {
  const { prefs, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);
  const speech = useBrowserSpeech();

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [cropType, setCropType] = useState("");
  const [cropAge, setCropAge] = useState("");
  const [symptoms, setSymptoms] = useState("");
  const [affectedArea, setAffectedArea] = useState("");
  const [analyzing, setAnalyzing] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<CropDoctorResponse | null>(null);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);
  const [history, setHistory] = useState<CropDoctorResponse[]>([]);
  const [deleteId, setDeleteId] = useState<number | null>(null);

  const [consultInput, setConsultInput] = useState("");
  const [consultTurns, setConsultTurns] = useState<Array<{ isUser: boolean; text: string }>>([]);
  const [consulting, setConsulting] = useState(false);

  useEffect(() => {
    agriApi.getCropDoctorHistory().then(setHistory).catch(() => undefined);
  }, []);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFilePick = (picked: File | null) => {
    if (!picked) return;
    if (!picked.type.startsWith("image/")) {
      setErrorMsg("Please select a valid JPEG, PNG, or WebP crop photo.");
      return;
    }
    if (picked.size > 10 * 1024 * 1024) {
      setErrorMsg("Image exceeds 10 MB limit. Choose a smaller photo.");
      return;
    }
    setErrorMsg(null);
    setResult(null);
    setConsultTurns([]);
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setFile(picked);
    setPreviewUrl(URL.createObjectURL(picked));
  };

  const runAnalysis = async (preferOffline: boolean) => {
    if (!file || analyzing) return;
    setErrorMsg(null);
    setAnalyzing(true);
    try {
      const outcome = await agriApi.analyzeCropDoctor(file, {
        cropType,
        cropAgeDays: cropAge ? Number(cropAge) || null : null,
        symptoms,
        affectedArea,
        languageCode: prefs.preferredLanguage,
        preferOffline,
      });
      setResult(outcome.data);
      setCacheNotice(outcome.cacheNotice || null);
      setConsultTurns([]);
      const updated = await agriApi.getCropDoctorHistory();
      setHistory(updated);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not analyze image.");
    } finally {
      setAnalyzing(false);
    }
  };

  const askFollowUp = async (question: string) => {
    const clean = question.trim();
    if (!clean || consulting || !result) return;
    setConsultTurns((prev) => [...prev, { isUser: true, text: clean }]);
    setConsulting(true);
    try {
      const ans = await agriApi.askAssistant(clean, prefs.preferredLanguage, `cd_${result.analysis_id}`, "text", result);
      setConsultTurns((prev) => [...prev, { isUser: false, text: ans.data.answer_text }]);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Consultation failed.", "error");
    } finally {
      setConsulting(false);
    }
  };

  const modelStats = getBrowserModelStatus();

  return (
    <div className="space-y-4">
      <StatusNotice
        text="Crop Doctor provides preliminary AI screening only — never a confirmed laboratory diagnosis. Verify pesticide spraying with your local KVK."
        tone="warning"
      />

      {/* Capture / Upload Controls */}
      <SectionCard>
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-lg font-bold">{copy.cropDoctorTitle}</h1>
          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-2.5 py-1 text-[11px] font-semibold">
            <Cpu className="h-3 w-3 text-emerald-700" />
            {modelStats.modelLoaded ? `ONNX Ready (${modelStats.numClasses} classes)` : "35-Class ONNX Engine"}
          </span>
        </div>

        <div className="mt-3 grid grid-cols-2 gap-2.5">
          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-2xl bg-emerald-800 px-4 py-3 text-xs font-bold text-white hover:bg-emerald-700">
            <Camera className="h-4 w-4" />
            <span>Take Photo</span>
            <input
              type="file"
              accept="image/*"
              capture="environment"
              className="hidden"
              onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
            />
          </label>

          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-4 py-3 text-xs font-bold hover:border-emerald-700">
            <Upload className="h-4 w-4" />
            <span>Upload Image</span>
            <input
              type="file"
              accept="image/*"
              className="hidden"
              aria-label="Upload crop leaf image"
              onChange={(e) => handleFilePick(e.target.files?.[0] || null)}
            />
          </label>
        </div>

        {previewUrl && (
          <div className="mt-3 space-y-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={previewUrl}
              alt="Selected crop preview"
              className="max-h-60 w-full rounded-2xl object-cover"
            />
            <button
              type="button"
              onClick={() => {
                setFile(null);
                setPreviewUrl(null);
                setResult(null);
              }}
              className="text-xs font-bold text-red-600"
            >
              Clear Selected Photo
            </button>
          </div>
        )}

        {/* Crop Filter & Metadata */}
        <div className="mt-3 space-y-2.5">
          <p className="text-xs font-semibold text-[var(--text-secondary)]">
            Crop Selection (Leave Auto to detect visually across 15 trained crops):
          </p>
          <div className="flex flex-wrap gap-1.5">
            {CROP_CHIPS.map((c) => {
              const selected = (c === "Auto" && !cropType) || cropType.toLowerCase() === c.toLowerCase();
              return (
                <button
                  key={c}
                  type="button"
                  onClick={() => setCropType(c === "Auto" ? "" : c)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold ${
                    selected
                      ? "bg-emerald-800 text-white"
                      : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
                  }`}
                >
                  {c}
                </button>
              );
            })}
          </div>

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
            <input
              type="text"
              value={cropType}
              onChange={(e) => setCropType(e.target.value)}
              placeholder="Crop (optional / Auto)"
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
            />
            <input
              type="number"
              value={cropAge}
              onChange={(e) => setCropAge(e.target.value)}
              placeholder="Age in days (e.g. 45)"
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
            />
            <input
              type="text"
              value={affectedArea}
              onChange={(e) => setAffectedArea(e.target.value)}
              placeholder="Affected area (e.g. 1 acre patch)"
              className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
            />
          </div>
          <input
            type="text"
            value={symptoms}
            onChange={(e) => setSymptoms(e.target.value)}
            placeholder="Observed symptoms (yellow spots, curling, powdery patches)"
            className="w-full rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />

          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <button
              type="button"
              disabled={!file || analyzing}
              onClick={() => runAnalysis(false)}
              className="h-11 rounded-2xl bg-emerald-800 px-4 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-40"
            >
              {analyzing ? "Analyzing Leaf…" : "Analyze Crop Photo"}
            </button>
            <button
              type="button"
              disabled={!file || analyzing}
              onClick={() => runAnalysis(true)}
              className="h-11 rounded-2xl border border-[var(--border-subtle)] px-4 text-xs font-bold hover:border-emerald-700 disabled:opacity-40"
            >
              Scan Offline in Browser (ONNX WASM)
            </button>
          </div>
        </div>
      </SectionCard>

      {errorMsg && <StatusNotice text={errorMsg} tone="error" />}
      {cacheNotice && <StatusNotice text={cacheNotice} tone="info" />}

      {/* Result Display */}
      {result && (
        <div className="space-y-3">
          <SectionCard>
            <div className="flex items-start justify-between gap-2">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <DataClassificationBadge
                    classification={
                      result.is_live_ai
                        ? "LIVE API DATA"
                        : result.provider_used.includes("onnx")
                          ? "REAL LOCAL AI INFERENCE"
                          : "UNAVAILABLE"
                    }
                  />
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-[var(--text-secondary)]">
                    {result.provider_used}
                  </span>
                </div>
                <h2 className="mt-1.5 text-base font-bold">
                  Confidence: {result.confidence_level.toUpperCase()} ({Math.round(result.confidence_score * 100)}%)
                </h2>
                {result.model_version && (
                  <p className="text-[11px] text-[var(--text-secondary)]">Model: {result.model_version}</p>
                )}
                {result.inference_mode && (
                  <p className="text-[11px] text-[var(--text-secondary)]">Mode: {result.inference_mode}</p>
                )}
                {result.image_metadata && result.image_metadata.width && (
                  <p className="text-[11px] text-[var(--text-secondary)]">
                    Validated Image: {result.image_metadata.format} ({result.image_metadata.width}×{result.image_metadata.height}px, {Math.round((result.image_metadata.size_bytes || 0) / 1024)} KB)
                  </p>
                )}
                {result.crop_type && (
                  <p className="text-xs text-[var(--text-secondary)]">Crop Context: {result.crop_type}</p>
                )}
              </div>
              {speech.ttsSupported && (
                <button
                  type="button"
                  onClick={() =>
                    speech.speak(
                      `${result.crop_type || "Crop"} check: ${result.possible_causes[0]?.name || "Preliminary screening"}. ${result.safe_next_steps[0] || ""}`,
                      langSpec.bcp47Locale,
                      prefs.voiceSpeed
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-3 py-1.5 text-xs font-bold text-emerald-700 dark:text-emerald-300"
                >
                  <Volume2 className="h-3.5 w-3.5" /> Read Aloud
                </button>
              )}
            </div>

            {result.uncertainty_reason && (
              <div className="mt-2.5">
                <StatusNotice text={result.uncertainty_reason} tone="warning" />
              </div>
            )}
            {result.image_quality_note && (
              <p className="mt-2 text-xs text-[var(--text-secondary)]">{result.image_quality_note}</p>
            )}

            {result.top_candidates.length > 0 && (
              <div className="mt-3 rounded-2xl bg-[var(--bg-muted)] p-3">
                <p className="text-xs font-bold">Top Visual Candidates</p>
                <div className="mt-1.5 space-y-1 text-xs">
                  {result.top_candidates.slice(0, 3).map((c, idx) => (
                    <div key={c.class_id} className="flex justify-between">
                      <span>{idx + 1}. {c.crop} — {c.disease_name}</span>
                      <span className="font-bold">{Math.round(c.confidence * 100)}%</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </SectionCard>

          <SectionCard>
            <h3 className="text-sm font-bold">Possible Causes & Symptoms</h3>
            <div className="mt-2 space-y-2 text-xs">
              {result.possible_causes.map((c, i) => (
                <div key={i} className="rounded-2xl bg-[var(--bg-muted)] p-3">
                  <p className="font-bold">{c.name} ({c.likelihood})</p>
                  <p className="mt-0.5 text-[var(--text-secondary)]">{c.reasoning}</p>
                </div>
              ))}
            </div>
          </SectionCard>

          <SectionCard>
            <h3 className="text-sm font-bold">Safe Next Steps & Prevention</h3>
            <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs">
              {result.safe_next_steps.map((s, i) => <li key={i}>{s}</li>)}
            </ul>
            <h4 className="mt-3 text-xs font-bold uppercase text-[var(--text-secondary)]">Prevention Measures</h4>
            <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-[var(--text-secondary)]">
              {result.prevention_guidance.map((p, i) => <li key={i}>{p}</li>)}
            </ul>
            <p className="mt-2.5 text-[11px] text-[var(--text-secondary)]">{result.disclaimer}</p>
          </SectionCard>

          {/* Grounded Follow-Up Consultation */}
          <SectionCard>
            <h3 className="text-sm font-bold">Ask Crop Doctor About This Photo</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {["What disease does my plant have?", "What should I do now?", "Can I prevent this again?"].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => askFollowUp(q)}
                  className="rounded-full bg-[var(--bg-muted)] px-3 py-1 text-xs font-medium"
                >
                  {q}
                </button>
              ))}
            </div>
            {consultTurns.length > 0 && (
              <div className="mt-3 space-y-2 text-xs">
                {consultTurns.map((t, idx) => (
                  <div key={idx} className={`rounded-2xl p-2.5 ${t.isUser ? "bg-emerald-800 text-white" : "bg-[var(--bg-muted)]"}`}>
                    <span className="font-bold">{t.isUser ? "You" : "Crop Doctor"}: </span>
                    {t.text}
                  </div>
                ))}
              </div>
            )}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                const val = consultInput;
                setConsultInput("");
                askFollowUp(val);
              }}
              className="mt-3 flex gap-2"
            >
              <input
                type="text"
                value={consultInput}
                onChange={(e) => setConsultInput(e.target.value)}
                placeholder="Ask a follow-up question…"
                className="flex-1 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={consulting || !consultInput.trim()}
                className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-800 text-white disabled:opacity-40"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            </form>
          </SectionCard>
        </div>
      )}

      {deleteId != null && (
        <SectionCard className="border-red-400/50 bg-red-500/10">
          <p className="text-sm font-bold">Delete this crop scan record?</p>
          <div className="mt-2.5 flex gap-2">
            <button
              type="button"
              onClick={async () => {
                await agriApi.deleteCropDoctorRecord(deleteId);
                setHistory((prev) => prev.filter((x) => x.analysis_id !== deleteId));
                if (result?.analysis_id === deleteId) setResult(null);
                setDeleteId(null);
                showToast("Analysis record deleted.", "success");
              }}
              className="rounded-full bg-red-600 px-4 py-1.5 text-xs font-bold text-white"
            >
              Confirm Delete
            </button>
            <button
              type="button"
              onClick={() => setDeleteId(null)}
              className="rounded-full border border-[var(--border-subtle)] px-4 py-1.5 text-xs font-bold"
            >
              Cancel
            </button>
          </div>
        </SectionCard>
      )}

      {/* Analysis History */}
      {history.length > 0 && (
        <SectionCard>
          <h2 className="text-sm font-bold">Saved Crop Doctor History</h2>
          <div className="mt-2 space-y-2">
            {history.slice(0, 6).map((item) => (
              <div key={item.analysis_id} className="flex items-center justify-between gap-2 rounded-2xl bg-[var(--bg-muted)] p-3 text-xs">
                <div>
                  <p className="font-bold">
                    {item.crop_type || "Crop"} • {item.possible_causes[0]?.name || item.confidence_level}
                  </p>
                  <p className="text-[11px] text-[var(--text-secondary)]">
                    {item.confidence_level.toUpperCase()} ({Math.round(item.confidence_score * 100)}%) • {item.provider_used}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setDeleteId(item.analysis_id)}
                  aria-label="Delete scan record"
                  className="rounded-full p-1.5 text-red-600 hover:bg-red-500/10"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>
        </SectionCard>
      )}
    </div>
  );
}
