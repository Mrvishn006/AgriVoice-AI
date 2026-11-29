"use client";

import React from "react";
import Link from "next/link";
import { Camera, CloudOff, Droplets, Home, Landmark, Store } from "lucide-react";
import { SectionCard } from "@/components/UiPrimitives";

export default function OfflineFallbackPage() {
  return (
    <div className="space-y-4">
      <SectionCard className="text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300">
          <CloudOff className="h-7 w-7" />
        </div>
        <h1 className="mt-3 text-xl font-bold">You Are Currently Offline</h1>
        <p className="mt-1 text-xs text-[var(--text-secondary)]">
          AgriVoice AI keeps your critical offline tools ready while network connectivity recovers.
        </p>

        <div className="mt-4 grid grid-cols-1 gap-2 text-left text-xs sm:grid-cols-2">
          <div className="rounded-2xl bg-[var(--bg-muted)] p-3">
            <p className="font-bold text-emerald-800 dark:text-emerald-300">Available Offline Now</p>
            <ul className="mt-1.5 space-y-1 text-[var(--text-secondary)]">
              <li>• On-device Browser ONNX Crop Doctor (35 classes)</li>
              <li>• Cached Mandi prices & Weather forecasts</li>
              <li>• Local Irrigation estimator & ICAR guides</li>
              <li>• Offline Crop Doctor follow-up consultation</li>
            </ul>
          </div>
          <div className="rounded-2xl bg-[var(--bg-muted)] p-3">
            <p className="font-bold text-amber-800 dark:text-amber-300">Requires Connectivity</p>
            <ul className="mt-1.5 space-y-1 text-[var(--text-secondary)]">
              <li>• Fresh live AGMARKNET price updates</li>
              <li>• New village/PIN geocoding & Open-Meteo sync</li>
              <li>• Cloud LLM Q&A & Email OTP delivery</li>
            </ul>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap justify-center gap-2">
          <Link href="/" className="inline-flex items-center gap-1.5 rounded-full bg-emerald-800 px-4 py-2 text-xs font-bold text-white">
            <Home className="h-3.5 w-3.5" /> Home
          </Link>
          <Link href="/crop-doctor" className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold">
            <Camera className="h-3.5 w-3.5" /> Scan Leaf Offline
          </Link>
          <Link href="/mandi" className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold">
            <Store className="h-3.5 w-3.5" /> Cached Mandi
          </Link>
          <Link href="/irrigation" className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold">
            <Droplets className="h-3.5 w-3.5" /> Irrigation
          </Link>
          <Link href="/schemes" className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold">
            <Landmark className="h-3.5 w-3.5" /> Schemes
          </Link>
        </div>
      </SectionCard>
    </div>
  );
}
