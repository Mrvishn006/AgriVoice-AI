import React from "react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { DataClassification } from "@/lib/types";

export function DataClassificationBadge({
  classification,
}: {
  classification: DataClassification;
}) {
  const palette: Record<DataClassification, string> = {
    "LIVE API DATA": "border-emerald-500/40 bg-emerald-500/15 text-emerald-800 dark:text-emerald-200",
    "REAL LOCAL AI INFERENCE": "border-teal-500/40 bg-teal-500/15 text-teal-800 dark:text-teal-200",
    "VERIFIED OFFLINE KNOWLEDGE": "border-sky-500/40 bg-sky-500/15 text-sky-800 dark:text-sky-200",
    "USER-PROVIDED DATA": "border-indigo-500/40 bg-indigo-500/15 text-indigo-800 dark:text-indigo-200",
    "CACHED HISTORICAL DATA": "border-amber-500/40 bg-amber-500/15 text-amber-800 dark:text-amber-200",
    "DEMONSTRATION DATA": "border-orange-500/40 bg-orange-500/15 text-orange-800 dark:text-orange-200",
    UNAVAILABLE: "border-red-500/40 bg-red-500/15 text-red-800 dark:text-red-200",
  };
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[10px] font-bold tracking-wide ${palette[classification]}`}
    >
      {classification}
    </span>
  );
}

export function SectionCard({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-3xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-4 shadow-sm ${className}`}
    >
      {children}
    </section>
  );
}

export function StatusNotice({
  text,
  tone = "info",
}: {
  text: string;
  tone?: "info" | "warning" | "error" | "success";
}) {
  const styles =
    tone === "error"
      ? "border-red-300/70 bg-red-500/10 text-red-800 dark:text-red-200"
      : tone === "warning"
        ? "border-amber-400/60 bg-amber-500/10 text-amber-900 dark:text-amber-200"
        : tone === "success"
          ? "border-emerald-400/60 bg-emerald-500/10 text-emerald-900 dark:text-emerald-200"
          : "border-[var(--border-subtle)] bg-[var(--bg-muted)] text-[var(--text-secondary)]";

  const Icon =
    tone === "error" || tone === "warning"
      ? AlertTriangle
      : tone === "success"
        ? CheckCircle2
        : Info;

  return (
    <div className={`flex items-start gap-2.5 rounded-2xl border px-3.5 py-2.5 text-xs leading-relaxed ${styles}`}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <span>{text}</span>
    </div>
  );
}

export function SkeletonBlock({ className = "h-20 w-full" }: { className?: string }) {
  return <div className={`animate-pulse rounded-2xl bg-[var(--bg-muted)] ${className}`} />;
}
