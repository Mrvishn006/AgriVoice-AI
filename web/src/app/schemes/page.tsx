"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Bookmark, ExternalLink, RefreshCw, Search, Volume2 } from "lucide-react";
import { DataClassificationBadge, SectionCard, SkeletonBlock, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { localDb } from "@/lib/indexed-db";
import { useBrowserSpeech } from "@/lib/speech";
import type { GovernmentScheme } from "@/lib/types";

const SCHEME_CATEGORIES = ["all", "Income Support", "Crop Insurance", "Credit", "Soil", "Irrigation", "Market Access"];

export default function SchemesPage() {
  const { prefs, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);
  const speech = useBrowserSpeech();

  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [schemes, setSchemes] = useState<GovernmentScheme[]>([]);
  const [bookmarked, setBookmarked] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [cacheNotice, setCacheNotice] = useState<string | null>(null);

  const loadSchemes = useCallback(async () => {
    setLoading(true);
    try {
      const [res, bms] = await Promise.all([agriApi.getSchemes(category, query), localDb.getBookmarks()]);
      setSchemes(res.data);
      setCacheNotice(res.fromCache ? res.cacheNotice || "Cached schemes" : null);
      setBookmarked(new Set(bms.map((b) => b.id)));
    } finally {
      setLoading(false);
    }
  }, [category, query]);

  useEffect(() => {
    loadSchemes();
  }, [loadSchemes]);

  return (
    <div className="space-y-4">
      <SectionCard>
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-lg font-bold">{copy.schemesTitle}</h1>
          <button type="button" onClick={loadSchemes} aria-label="Refresh schemes" className="rounded-full bg-[var(--bg-muted)] p-2">
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>

        <div className="mt-3 flex items-center gap-2 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3">
          <Search className="h-4 w-4 text-[var(--text-secondary)]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search PM-KISAN, PMFBY, KCC, Soil Health, e-NAM…"
            className="h-10 flex-1 bg-transparent text-xs outline-none"
          />
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {SCHEME_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                category === cat ? "bg-emerald-800 text-white" : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
            >
              {cat === "all" ? "All Schemes" : cat}
            </button>
          ))}
        </div>
      </SectionCard>

      {cacheNotice && <StatusNotice text={cacheNotice} tone="warning" />}
      {loading && <SkeletonBlock className="h-48" />}

      {schemes.map((s) => (
        <SectionCard key={s.id}>
          <div className="flex items-start justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <DataClassificationBadge classification="VERIFIED OFFLINE KNOWLEDGE" />
              <span className="text-[11px] font-bold uppercase text-emerald-700 dark:text-emerald-400">
                {s.category} • Verified: {s.last_verified}
              </span>
            </div>
            <div className="flex items-center gap-1">
              {speech.ttsSupported && (
                <button
                  type="button"
                  onClick={() =>
                    speech.speak(`${s.name}. ${s.summary}. Benefits: ${s.benefits.join(". ")}`, langSpec.bcp47Locale, prefs.voiceSpeed)
                  }
                  aria-label="Read scheme summary"
                  className="rounded-full p-1.5 hover:bg-[var(--bg-muted)]"
                >
                  <Volume2 className="h-4 w-4 text-emerald-700 dark:text-emerald-300" />
                </button>
              )}
              <button
                type="button"
                onClick={async () => {
                  const saved = await localDb.toggleBookmark(s.id, "scheme", s.name);
                  setBookmarked((prev) => {
                    const n = new Set(prev);
                    if (saved) n.add(s.id);
                    else n.delete(s.id);
                    return n;
                  });
                  try {
                    if (saved) await agriApi.saveBookmarkToServer(s.id, "scheme", s.name);
                    else await agriApi.deleteBookmarkFromServer("scheme", s.id);
                  } catch {
                    // Guest or offline: IndexedDB still stores bookmark
                  }
                  showToast(saved ? "Scheme bookmarked." : "Bookmark removed.", "info");
                }}
                aria-label="Bookmark scheme"
                className="rounded-full p-1.5 hover:bg-[var(--bg-muted)]"
              >
                <Bookmark className={`h-4 w-4 ${bookmarked.has(s.id) ? "fill-amber-500 text-amber-500" : "text-[var(--text-secondary)]"}`} />
              </button>
            </div>
          </div>

          <h2 className="mt-1 text-base font-bold">{s.name}</h2>
          <p className="text-[11px] text-[var(--text-secondary)]">{s.ministry_or_state}</p>
          <p className="mt-1.5 text-xs">{s.summary}</p>

          <div className="mt-3 space-y-2 text-xs">
            <div>
              <p className="font-bold">Eligibility</p>
              <ul className="list-disc pl-4 text-[var(--text-secondary)]">
                {s.eligibility.map((e, i) => <li key={i}>{e}</li>)}
              </ul>
            </div>
            <div>
              <p className="font-bold">Benefits & Required Documents</p>
              <ul className="list-disc pl-4 text-[var(--text-secondary)]">
                {s.benefits.map((b, i) => <li key={`b-${i}`}>{b}</li>)}
                {s.required_documents.map((d, i) => <li key={`d-${i}`}>Doc: {d}</li>)}
              </ul>
            </div>
            <div>
              <p className="font-bold">Application Steps</p>
              <ol className="list-decimal pl-4 text-[var(--text-secondary)]">
                {s.application_steps.map((st, i) => <li key={i}>{st}</li>)}
              </ol>
            </div>
          </div>

          {s.verification_status && (
            <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
              Source: {s.source_url || s.official_url} • {s.verification_status}
            </p>
          )}
          <a
            href={s.official_url}
            target="_blank"
            rel="noopener noreferrer"
            className="mt-3 flex h-10 w-full items-center justify-center gap-2 rounded-2xl border border-[var(--border-subtle)] text-xs font-bold text-emerald-800 hover:border-emerald-700 dark:text-emerald-300"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            <span>Open Official Portal ({s.official_url})</span>
          </a>
        </SectionCard>
      ))}
    </div>
  );
}
