"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bookmark, RefreshCw, Search, Volume2 } from "lucide-react";
import { DataClassificationBadge, SectionCard, SkeletonBlock, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { localDb } from "@/lib/indexed-db";
import { getDiseaseRegistryList } from "@/lib/onnx-crop-doctor";
import { useBrowserSpeech } from "@/lib/speech";
import type { DiseaseKnowledgeEntry, KnowledgeArticle } from "@/lib/types";

const CATEGORIES: Array<[string, string]> = [
  ["all", "All Guides"],
  ["bookmarks", "Saved Bookmarks"],
  ["diseases", "Crop Diseases (ICAR)"],
  ["seed_selection", "Seeds"],
  ["soil_preparation", "Soil Prep"],
  ["fertilizer_management", "Fertilizers"],
  ["pest_prevention", "Pest Control"],
  ["harvesting", "Harvest"],
];

export default function KnowledgePage() {
  const { prefs, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);
  const speech = useBrowserSpeech();

  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [articles, setArticles] = useState<KnowledgeArticle[]>([]);
  const [diseases, setDiseases] = useState<DiseaseKnowledgeEntry[]>([]);
  const [bookmarkedIds, setBookmarkedIds] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const apiCat = category === "bookmarks" || category === "diseases" ? "all" : category;
      const [kn, bms, reg] = await Promise.all([
        agriApi.getKnowledge(apiCat, query, prefs.preferredLanguage),
        localDb.getBookmarks(),
        getDiseaseRegistryList(),
      ]);
      setArticles(kn.data);
      setCacheNotice(kn.fromCache ? kn.cacheNotice || "Offline cache" : null);
      setBookmarkedIds(new Set(bms.map((b) => b.id)));
      setDiseases(reg);
    } finally {
      setLoading(false);
    }
  }, [category, prefs.preferredLanguage, query]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const toggleSave = async (id: string, kind: "knowledge" | "disease", title: string) => {
    const saved = await localDb.toggleBookmark(id, kind, title);
    setBookmarkedIds((prev) => {
      const next = new Set(prev);
      if (saved) next.add(id);
      else next.delete(id);
      return next;
    });
    try {
      if (saved) await agriApi.saveBookmarkToServer(id, kind, title);
      else await agriApi.deleteBookmarkFromServer(kind, id);
    } catch {
      // Guest or offline: local IndexedDB bookmark still persists cleanly
    }
    showToast(saved ? "Saved to offline & profile bookmarks." : "Removed from bookmarks.", "info");
  };

  const visibleArticles =
    category === "bookmarks"
      ? articles.filter((a) => bookmarkedIds.has(a.id))
      : category === "diseases"
        ? []
        : articles;

  const visibleDiseases =
    category === "diseases"
      ? diseases.filter(
          (d) =>
            !query.trim() ||
            d.crop.toLowerCase().includes(query.toLowerCase()) ||
            d.disease_name.toLowerCase().includes(query.toLowerCase())
        )
      : [];

  return (
    <div className="space-y-4">
      <SectionCard>
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-lg font-bold">{copy.knowledgeTitle}</h1>
          <button type="button" onClick={loadAll} aria-label="Refresh articles" className="rounded-full bg-[var(--bg-muted)] p-2">
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>

        <div className="mt-3 flex items-center gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3">
          <Search className="h-4 w-4 text-[var(--text-secondary)]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search crop guides, IPM, soil, urea, rice blight…"
            className="h-10 flex-1 bg-transparent text-xs outline-none"
          />
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {CATEGORIES.map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setCategory(key)}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                category === key ? "bg-emerald-800 text-white" : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </SectionCard>

      {cacheNotice && <StatusNotice text={cacheNotice} tone="warning" />}
      {loading && <SkeletonBlock className="h-40" />}

      {visibleArticles.map((art) => (
        <SectionCard key={art.id}>
          <div className="flex items-start justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <DataClassificationBadge classification={art.data_classification || "VERIFIED OFFLINE KNOWLEDGE"} />
              <span className="text-[11px] font-bold uppercase text-emerald-700 dark:text-emerald-400">
                {art.category_label}
              </span>
            </div>
            <div className="flex items-center gap-1">
              {speech.ttsSupported && (
                <button
                  type="button"
                  onClick={() => speech.speak(`${art.title}. ${art.summary}`, langSpec.bcp47Locale, prefs.voiceSpeed)}
                  aria-label="Read guide aloud"
                  className="rounded-full p-1.5 hover:bg-[var(--bg-muted)]"
                >
                  <Volume2 className="h-4 w-4 text-emerald-700 dark:text-emerald-300" />
                </button>
              )}
              <button
                type="button"
                onClick={() => toggleSave(art.id, "knowledge", art.title)}
                aria-label="Bookmark article"
                className="rounded-full p-1.5 hover:bg-[var(--bg-muted)]"
              >
                <Bookmark
                  className={`h-4 w-4 ${bookmarkedIds.has(art.id) ? "fill-amber-500 text-amber-500" : "text-[var(--text-secondary)]"}`}
                />
              </button>
            </div>
          </div>
          <h2 className="mt-1 text-base font-bold">{art.title}</h2>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">{art.summary}</p>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-xs">
            {art.key_steps.map((step, i) => <li key={i}>{step}</li>)}
          </ul>
          <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
            Crops: {art.crops_applicable.join(", ")} • Source: {art.source} ({art.updated_at})
          </p>
        </SectionCard>
      ))}

      {visibleDiseases.map((d) => (
        <SectionCard key={d.id}>
          <div className="flex items-start justify-between gap-2">
            <span className="text-[11px] font-bold uppercase text-emerald-700 dark:text-emerald-400">
              {d.crop} • {d.model_supported ? "ONNX Visually Supported" : "Advisory Reference"}
            </span>
            <button
              type="button"
              onClick={() => toggleSave(d.id, "disease", `${d.crop} — ${d.disease_name}`)}
              aria-label="Bookmark disease guide"
              className="rounded-full p-1.5 hover:bg-[var(--bg-muted)]"
            >
              <Bookmark
                className={`h-4 w-4 ${bookmarkedIds.has(d.id) ? "fill-amber-500 text-amber-500" : "text-[var(--text-secondary)]"}`}
              />
            </button>
          </div>
          <h2 className="mt-1 text-base font-bold">{d.disease_name}</h2>
          {d.scientific_name && <p className="text-[11px] italic text-[var(--text-secondary)]">{d.scientific_name}</p>}
          <p className="mt-1.5 text-xs"><span className="font-bold">Symptoms:</span> {d.visual_symptoms}</p>
          <p className="mt-1 text-xs text-[var(--text-secondary)]"><span className="font-bold">Management:</span> {d.safe_management_guidance}</p>
          <p className="mt-1.5 text-[11px] text-[var(--text-secondary)]">Ref: {d.references[0] || "ICAR / KVK"}</p>
        </SectionCard>
      ))}
    </div>
  );
}
