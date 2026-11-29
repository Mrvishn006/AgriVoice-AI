import React from "react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";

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
