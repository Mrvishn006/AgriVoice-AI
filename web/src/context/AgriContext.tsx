"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { agriApi } from "@/lib/api-client";
import { defaultPrefs, localDb } from "@/lib/indexed-db";
import type { UserPrefsSnapshot } from "@/lib/types";

export type ConnectionState = "ONLINE" | "OFFLINE" | "SYNCING";

interface ToastMessage {
  id: number;
  text: string;
  tone: "info" | "success" | "warning" | "error";
}

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

interface AgriContextValue {
  prefs: UserPrefsSnapshot;
  prefsReady: boolean;
  connectionState: ConnectionState;
  backendReachable: boolean | null;
  pendingSyncCount: number;
  toasts: ToastMessage[];
  canInstallPwa: boolean;
  showToast: (text: string, tone?: ToastMessage["tone"]) => void;
  dismissToast: (id: number) => void;
  updatePrefsLocal: (patch: Partial<UserPrefsSnapshot>) => Promise<UserPrefsSnapshot>;
  syncNow: () => Promise<number>;
  refreshConnectivity: () => Promise<void>;
  triggerInstallPwa: () => Promise<void>;
  refreshPendingCount: () => Promise<void>;
}

const AgriContext = createContext<AgriContextValue | null>(null);

export function AgriProvider({ children }: { children: React.ReactNode }) {
  const [prefs, setPrefs] = useState<UserPrefsSnapshot>(defaultPrefs);
  const [prefsReady, setPrefsReady] = useState(false);
  const [browserOnline, setBrowserOnline] = useState(true);
  const [isSyncing, setIsSyncing] = useState(false);
  const [backendReachable, setBackendReachable] = useState<boolean | null>(null);
  const [pendingSyncCount, setPendingSyncCount] = useState(0);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);

  const showToast = useCallback((text: string, tone: ToastMessage["tone"] = "info") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-2), { id, text, tone }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshPendingCount = useCallback(async () => {
    try {
      const pending = await localDb.getPendingSync();
      setPendingSyncCount(pending.length);
    } catch {
      setPendingSyncCount(0);
    }
  }, []);

  const applyThemeClass = useCallback((mode: UserPrefsSnapshot["themeMode"]) => {
    if (typeof document === "undefined") return;
    const root = document.documentElement;
    const prefersDark =
      typeof window !== "undefined" &&
      window.matchMedia &&
      window.matchMedia("(prefers-color-scheme: dark)").matches;
    const useDark = mode === "dark" || (mode === "system" && prefersDark);
    root.classList.toggle("dark", useDark);
  }, []);

  const updatePrefsLocal = useCallback(
    async (patch: Partial<UserPrefsSnapshot>) => {
      const updated = await localDb.savePrefs(patch);
      setPrefs(updated);
      if (patch.themeMode) {
        applyThemeClass(patch.themeMode);
      }
      return updated;
    },
    [applyThemeClass]
  );

  const refreshConnectivity = useCallback(async () => {
    const online = typeof navigator !== "undefined" ? navigator.onLine !== false : true;
    setBrowserOnline(online);
    if (!online) {
      setBackendReachable(false);
      return;
    }
    try {
      await agriApi.checkHealthReady();
      setBackendReachable(true);
    } catch {
      setBackendReachable(false);
    }
  }, []);

  const syncNow = useCallback(async () => {
    if (isSyncing) return 0;
    setIsSyncing(true);
    try {
      const count = await agriApi.flushPendingSync();
      await refreshPendingCount();
      const reloaded = await localDb.loadPrefs();
      setPrefs(reloaded);
      if (count > 0) {
        showToast(`Synced ${count} queued offline update(s).`, "success");
      }
      return count;
    } finally {
      setIsSyncing(false);
    }
  }, [isSyncing, refreshPendingCount, showToast]);

  useEffect(() => {
    let mounted = true;
    (async () => {
      const loaded = await localDb.loadPrefs();
      if (!mounted) return;
      setPrefs(loaded);
      applyThemeClass(loaded.themeMode);
      setPrefsReady(true);
      await refreshPendingCount();
      await refreshConnectivity();
    })();

    // Register Service Worker cleanly
    if (typeof window !== "undefined" && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }

    const onOnline = () => {
      setBrowserOnline(true);
      refreshConnectivity().then(() => syncNow());
    };
    const onOffline = () => {
      setBrowserOnline(false);
      setBackendReachable(false);
      showToast("You are offline — switched to cached & local ONNX mode.", "warning");
    };
    const onBeforeInstall = (e: Event) => {
      e.preventDefault();
      setInstallPrompt(e as BeforeInstallPromptEvent);
    };

    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    window.addEventListener("beforeinstallprompt", onBeforeInstall);

    return () => {
      mounted = false;
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
    };
  }, [applyThemeClass, refreshConnectivity, refreshPendingCount, showToast, syncNow]);

  const triggerInstallPwa = useCallback(async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    const res = await installPrompt.userChoice;
    if (res.outcome === "accepted") {
      showToast("AgriVoice AI installed to your home screen.", "success");
    }
    setInstallPrompt(null);
  }, [installPrompt, showToast]);

  const connectionState: ConnectionState = isSyncing
    ? "SYNCING"
    : browserOnline
      ? "ONLINE"
      : "OFFLINE";

  return (
    <AgriContext.Provider
      value={{
        prefs,
        prefsReady,
        connectionState,
        backendReachable,
        pendingSyncCount,
        toasts,
        canInstallPwa: Boolean(installPrompt),
        showToast,
        dismissToast,
        updatePrefsLocal,
        syncNow,
        refreshConnectivity,
        triggerInstallPwa,
        refreshPendingCount,
      }}
    >
      {children}
    </AgriContext.Provider>
  );
}

export function useAgri(): AgriContextValue {
  const ctx = useContext(AgriContext);
  if (!ctx) throw new Error("useAgri must be used inside AgriProvider");
  return ctx;
}
