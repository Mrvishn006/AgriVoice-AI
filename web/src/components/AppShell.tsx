"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  BookOpen,
  Camera,
  CloudSun,
  Download,
  Droplets,
  Home,
  Landmark,
  Mic,
  RefreshCw,
  Sprout,
  Store,
  User,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { useAgri } from "@/context/AgriContext";
import { CORE_LANGUAGES, getUiCopy } from "@/lib/i18n";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    prefs,
    prefsReady,
    connectionState,
    pendingSyncCount,
    toasts,
    canInstallPwa,
    triggerInstallPwa,
    dismissToast,
    syncNow,
    updatePrefsLocal,
  } = useAgri();

  const copy = getUiCopy(prefs.preferredLanguage);

  const primaryTabs = [
    { href: "/", label: copy.navHome, icon: Home },
    { href: "/assistant", label: copy.navAssistant, icon: Mic },
    { href: "/crop-doctor", label: copy.navCropDoctor, icon: Camera },
    { href: "/mandi", label: copy.navMandi, icon: Store },
    { href: "/profile", label: copy.navProfile, icon: User },
  ];

  const desktopExtraNav = [
    { href: "/weather", label: copy.weatherTitle, icon: CloudSun },
    { href: "/irrigation", label: copy.irrigationTitle, icon: Droplets },
    { href: "/knowledge", label: copy.knowledgeTitle, icon: BookOpen },
    { href: "/schemes", label: copy.schemesTitle, icon: Landmark },
    { href: "/diagnostics", label: "Live Data Monitor", icon: Activity },
  ];

  const isRouteActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname?.startsWith(href);

  return (
    <div
      data-prefs-ready={prefsReady ? "true" : "false"}
      className="flex min-h-screen w-full overflow-x-hidden bg-[var(--bg-app)] text-[var(--text-primary)]"
    >
      {/* Desktop Adaptive Navigation Rail */}
      <aside className="hidden md:flex md:w-64 md:flex-col md:border-r md:border-[var(--border-subtle)] md:bg-[var(--bg-card)] md:px-4 md:py-5">
        <Link href="/" className="mb-6 flex items-center gap-3 px-2">
          <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-emerald-800 text-white shadow-sm">
            <Sprout className="h-5 w-5" />
          </div>
          <div>
            <p className="text-base font-bold tracking-tight">{copy.appName}</p>
            <p className="text-xs text-[var(--text-secondary)]">Offline-First PWA</p>
          </div>
        </Link>

        <nav className="flex flex-1 flex-col gap-1" aria-label="Primary sidebar navigation">
          {[...primaryTabs, ...desktopExtraNav].map((item) => {
            const Icon = item.icon;
            const active = isRouteActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-emerald-700/15 text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-300"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-muted)]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-4 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-muted)] p-3 text-xs">
          <p className="font-semibold">Zero-Key Modes Ready</p>
          <p className="mt-1 text-[var(--text-secondary)]">
            Browser ONNX (35 classes), AGMARKNET public feed & Open-Meteo weather.
          </p>
        </div>
      </aside>

      {/* Main Responsive App Canvas */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Sticky Mobile App Header */}
        <header className="sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[var(--bg-card)]/95 backdrop-blur">
          <div className="mx-auto flex h-14 max-w-4xl items-center justify-between gap-2 px-4">
            <Link href="/" className="flex items-center gap-2.5 md:hidden">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-800 text-white">
                <Sprout className="h-4 w-4" />
              </div>
              <span className="truncate text-base font-bold">{copy.appName}</span>
            </Link>

            <div className="hidden text-sm font-semibold text-[var(--text-secondary)] md:block">
              {[...primaryTabs, ...desktopExtraNav].find((t) => isRouteActive(t.href))?.label || copy.appName}
            </div>

            <div className="flex items-center gap-2">
              {canInstallPwa && (
                <button
                  type="button"
                  onClick={triggerInstallPwa}
                  className="inline-flex items-center gap-1.5 rounded-full bg-emerald-800 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <Download className="h-3.5 w-3.5" />
                  <span>Install App</span>
                </button>
              )}

              {pendingSyncCount > 0 && connectionState !== "OFFLINE" && (
                <button
                  type="button"
                  onClick={() => syncNow()}
                  className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-2.5 py-1 text-xs font-semibold text-amber-800 dark:text-amber-300"
                >
                  <RefreshCw className="h-3 w-3" />
                  <span>Sync ({pendingSyncCount})</span>
                </button>
              )}

              <span
                data-testid="connection-pill"
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold tracking-wide ${
                  connectionState === "ONLINE"
                    ? "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
                    : connectionState === "SYNCING"
                      ? "bg-amber-500/15 text-amber-800 dark:text-amber-300"
                      : "bg-red-500/15 text-red-700 dark:text-red-300"
                }`}
              >
                {connectionState === "OFFLINE" ? (
                  <WifiOff className="h-3 w-3" />
                ) : connectionState === "SYNCING" ? (
                  <RefreshCw className="h-3 w-3 animate-spin" />
                ) : (
                  <Wifi className="h-3 w-3" />
                )}
                <span>{connectionState}</span>
              </span>
            </div>
          </div>
        </header>

        {/* First-Run Native-Style Onboarding Banner Modal */}
        {prefsReady && !prefs.onboardingCompleted && (
          <div className="mx-auto mt-3 w-full max-w-4xl px-4">
            <div className="rounded-3xl border border-emerald-700/30 bg-gradient-to-br from-emerald-900 to-emerald-700 p-4 text-white shadow-md">
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-200">
                Welcome to AgriVoice AI
              </p>
              <h2 className="mt-1 text-lg font-bold">Choose Your Farming Language</h2>
              <p className="mt-1 text-xs text-emerald-100">
                Works both online and offline (35-class ONNX leaf scan, cached mandi & weather).
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {CORE_LANGUAGES.slice(0, 3).map((lang) => (
                  <button
                    key={lang.code}
                    type="button"
                    onClick={() => updatePrefsLocal({ preferredLanguage: lang.code })}
                    className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                      prefs.preferredLanguage === lang.code
                        ? "bg-white text-emerald-950"
                        : "bg-white/15 text-white hover:bg-white/25"
                    }`}
                  >
                    {lang.nativeName} ({lang.englishName})
                  </button>
                ))}
              </div>
              <div className="mt-3 flex justify-end">
                <button
                  type="button"
                  onClick={() => updatePrefsLocal({ onboardingCompleted: true })}
                  className="rounded-full bg-amber-400 px-4 py-1.5 text-xs font-bold text-emerald-950 hover:bg-amber-300"
                >
                  Start Farming App
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Toast Stack */}
        {toasts.length > 0 && (
          <div className="fixed right-4 top-16 z-50 flex max-w-xs flex-col gap-2">
            {toasts.map((t) => (
              <div
                key={t.id}
                role="status"
                className={`flex items-start justify-between gap-2 rounded-2xl border px-3.5 py-2.5 text-xs font-medium shadow-lg ${
                  t.tone === "error"
                    ? "border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950 dark:text-red-100"
                    : t.tone === "warning"
                      ? "border-amber-300 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-100"
                      : t.tone === "success"
                        ? "border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-100"
                        : "border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-primary)]"
                }`}
              >
                <span>{t.text}</span>
                <button
                  type="button"
                  onClick={() => dismissToast(t.id)}
                  aria-label="Dismiss notification"
                  className="shrink-0 opacity-70 hover:opacity-100"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}

        <main className="mx-auto w-full max-w-4xl flex-1 px-4 pt-4 safe-bottom-pad">
          {children}
        </main>

        {/* Fixed 5-Tab Mobile Bottom Navigation Bar */}
        <nav
          aria-label="Mobile bottom navigation"
          className="fixed bottom-0 left-0 right-0 z-40 border-t border-[var(--border-subtle)] bg-[var(--bg-card)]/95 backdrop-blur md:hidden"
        >
          <div className="mx-auto grid max-w-md grid-cols-5">
            {primaryTabs.map((tab) => {
              const Icon = tab.icon;
              const active = isRouteActive(tab.href);
              return (
                <Link
                  key={tab.href}
                  href={tab.href}
                  className={`flex min-h-[58px] flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[11px] font-medium transition-colors ${
                    active
                      ? "text-emerald-800 dark:text-emerald-400"
                      : "text-[var(--text-secondary)]"
                  }`}
                >
                  <span
                    className={`flex h-7 w-12 items-center justify-center rounded-full ${
                      active ? "bg-emerald-600/15" : ""
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                  </span>
                  <span className="max-w-full truncate">{tab.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>
      </div>
    </div>
  );
}
