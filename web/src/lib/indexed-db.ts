import { openDB, type DBSchema, type IDBPDatabase } from "idb";
import type {
  ConversationMessageItem,
  CropDoctorResponse,
  GovernmentScheme,
  KnowledgeArticle,
  MandiPriceResponse,
  PendingSyncItem,
  UserAlertItem,
  UserPrefsSnapshot,
  WeatherResponse,
} from "./types";

interface AgriVoiceDbSchema extends DBSchema {
  prefs: {
    key: string;
    value: UserPrefsSnapshot;
  };
  conversations: {
    key: string;
    value: ConversationMessageItem;
    indexes: { "by-created": string };
  };
  weather_cache: {
    key: string;
    value: { key: string; payload: WeatherResponse; savedAtEpochMs: number };
  };
  mandi_cache: {
    key: string;
    value: { filterKey: string; payload: MandiPriceResponse; savedAtEpochMs: number };
  };
  crop_analyses: {
    key: number;
    value: CropDoctorResponse & { savedAtEpochMs: number };
    indexes: { "by-saved": number };
  };
  knowledge_cache: {
    key: string;
    value: KnowledgeArticle;
  };
  schemes_cache: {
    key: string;
    value: GovernmentScheme;
  };
  alerts_cache: {
    key: number;
    value: UserAlertItem;
  };
  bookmarks: {
    key: string;
    value: { id: string; kind: "knowledge" | "scheme" | "disease"; title: string; savedAtEpochMs: number };
  };
  pending_sync: {
    key: number;
    value: PendingSyncItem;
  };
}

const DB_NAME = "agrivoice_pwa_db";
const DB_VERSION = 1;

let dbPromise: Promise<IDBPDatabase<AgriVoiceDbSchema>> | null = null;

export function resolveDefaultBackendUrl(): string {
  const envUrl = (process.env.NEXT_PUBLIC_API_BASE_URL || "").trim();
  if (envUrl) return envUrl;
  if (typeof window !== "undefined" && window.location?.origin) {
    return window.location.origin;
  }
  return "http://127.0.0.1:8000";
}

export function defaultPrefs(): UserPrefsSnapshot {
  return {
    authToken: "",
    userId: 0,
    fullName: "",
    phoneNumber: "",
    email: "",
    emailVerified: false,
    preferredLanguage: "te",
    onboardingCompleted: false,
    autoSpeakResponses: true,
    voiceSpeed: 0.95,
    voiceId: "vani_warm_te",
    voiceVolume: 1.0,
    assistantMode: "auto",
    responseStyle: "balanced",
    continuousConversation: false,
    autoDetectLanguage: true,
    backendBaseUrl: resolveDefaultBackendUrl(),
    district: "",
    state: "",
    latitude: null,
    longitude: null,
    primaryCrop: "",
    soilType: "",
    irrigationMethod: "",
    notificationsEnabled: true,
    lastSyncEpochMs: 0,
    themeMode: "system",
  };
}

export async function getDb(): Promise<IDBPDatabase<AgriVoiceDbSchema>> {
  if (typeof window === "undefined") {
    throw new Error("IndexedDB is only available in browser contexts.");
  }
  if (!dbPromise) {
    dbPromise = openDB<AgriVoiceDbSchema>(DB_NAME, DB_VERSION, {
      upgrade(db) {
        if (!db.objectStoreNames.contains("prefs")) {
          db.createObjectStore("prefs");
        }
        if (!db.objectStoreNames.contains("conversations")) {
          const store = db.createObjectStore("conversations", { keyPath: "id" });
          store.createIndex("by-created", "created_at");
        }
        if (!db.objectStoreNames.contains("weather_cache")) {
          db.createObjectStore("weather_cache", { keyPath: "key" });
        }
        if (!db.objectStoreNames.contains("mandi_cache")) {
          db.createObjectStore("mandi_cache", { keyPath: "filterKey" });
        }
        if (!db.objectStoreNames.contains("crop_analyses")) {
          const cs = db.createObjectStore("crop_analyses", { keyPath: "analysis_id" });
          cs.createIndex("by-saved", "savedAtEpochMs");
        }
        if (!db.objectStoreNames.contains("knowledge_cache")) {
          db.createObjectStore("knowledge_cache", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("schemes_cache")) {
          db.createObjectStore("schemes_cache", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("alerts_cache")) {
          db.createObjectStore("alerts_cache", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("bookmarks")) {
          db.createObjectStore("bookmarks", { keyPath: "id" });
        }
        if (!db.objectStoreNames.contains("pending_sync")) {
          db.createObjectStore("pending_sync", { keyPath: "id", autoIncrement: true });
        }
      },
    });
  }
  return dbPromise;
}

export const localDb = {
  async loadPrefs(): Promise<UserPrefsSnapshot> {
    if (typeof window === "undefined") return defaultPrefs();
    try {
      const db = await getDb();
      const stored = await db.get("prefs", "current");
      return { ...defaultPrefs(), ...(stored || {}) };
    } catch {
      return defaultPrefs();
    }
  },

  async savePrefs(patch: Partial<UserPrefsSnapshot>): Promise<UserPrefsSnapshot> {
    const current = await this.loadPrefs();
    const merged: UserPrefsSnapshot = { ...current, ...patch };
    if (typeof window !== "undefined") {
      try {
        const db = await getDb();
        await db.put("prefs", merged, "current");
      } catch {
        // Best-effort persistence fallback
      }
    }
    return merged;
  },

  async resetAllForAccountDeletion(): Promise<void> {
    if (typeof window === "undefined") return;
    const db = await getDb();
    await Promise.all([
      db.clear("prefs"),
      db.clear("conversations"),
      db.clear("crop_analyses"),
      db.clear("alerts_cache"),
      db.clear("pending_sync"),
      db.clear("bookmarks"),
    ]);
  },

  async clearCachedDataOnly(): Promise<void> {
    if (typeof window === "undefined") return;
    const db = await getDb();
    await Promise.all([
      db.clear("weather_cache"),
      db.clear("mandi_cache"),
      db.clear("knowledge_cache"),
      db.clear("schemes_cache"),
    ]);
  },

  async getConversations(): Promise<ConversationMessageItem[]> {
    if (typeof window === "undefined") return [];
    const db = await getDb();
    const rows = await db.getAll("conversations");
    return rows.sort((a, b) => a.created_at.localeCompare(b.created_at));
  },

  async addConversation(msg: ConversationMessageItem): Promise<void> {
    const db = await getDb();
    await db.put("conversations", msg);
  },

  async replaceConversations(msgs: ConversationMessageItem[]): Promise<void> {
    const db = await getDb();
    const tx = db.transaction("conversations", "readwrite");
    await tx.store.clear();
    for (const m of msgs) {
      await tx.store.put(m);
    }
    await tx.done;
  },

  async clearConversations(): Promise<void> {
    const db = await getDb();
    await db.clear("conversations");
  },

  async saveWeather(payload: WeatherResponse): Promise<number> {
    const db = await getDb();
    const now = Date.now();
    await db.put("weather_cache", { key: "latest", payload, savedAtEpochMs: now });
    return now;
  },

  async getLatestWeather(): Promise<{ payload: WeatherResponse; savedAtEpochMs: number } | undefined> {
    const db = await getDb();
    return db.get("weather_cache", "latest");
  },

  async saveMandi(filterKey: string, payload: MandiPriceResponse): Promise<number> {
    const db = await getDb();
    const now = Date.now();
    await db.put("mandi_cache", { filterKey, payload, savedAtEpochMs: now });
    return now;
  },

  async getMandi(filterKey: string): Promise<{ payload: MandiPriceResponse; savedAtEpochMs: number } | undefined> {
    const db = await getDb();
    return db.get("mandi_cache", filterKey);
  },

  async getAllMandi(): Promise<Array<{ filterKey: string; payload: MandiPriceResponse; savedAtEpochMs: number }>> {
    const db = await getDb();
    return db.getAll("mandi_cache");
  },

  async saveCropAnalysis(res: CropDoctorResponse): Promise<void> {
    const db = await getDb();
    await db.put("crop_analyses", { ...res, savedAtEpochMs: Date.now() });
  },

  async getCropAnalyses(): Promise<CropDoctorResponse[]> {
    const db = await getDb();
    const rows = await db.getAll("crop_analyses");
    return rows.sort((a, b) => b.savedAtEpochMs - a.savedAtEpochMs);
  },

  async deleteCropAnalysis(analysisId: number): Promise<void> {
    const db = await getDb();
    await db.delete("crop_analyses", analysisId);
  },

  async saveKnowledge(items: KnowledgeArticle[]): Promise<void> {
    const db = await getDb();
    const tx = db.transaction("knowledge_cache", "readwrite");
    for (const item of items) {
      await tx.store.put(item);
    }
    await tx.done;
  },

  async getKnowledge(): Promise<KnowledgeArticle[]> {
    const db = await getDb();
    return db.getAll("knowledge_cache");
  },

  async saveSchemes(items: GovernmentScheme[]): Promise<void> {
    const db = await getDb();
    const tx = db.transaction("schemes_cache", "readwrite");
    for (const item of items) {
      await tx.store.put(item);
    }
    await tx.done;
  },

  async getSchemes(): Promise<GovernmentScheme[]> {
    const db = await getDb();
    return db.getAll("schemes_cache");
  },

  async saveAlerts(items: UserAlertItem[]): Promise<void> {
    const db = await getDb();
    const tx = db.transaction("alerts_cache", "readwrite");
    for (const a of items) {
      await tx.store.put(a);
    }
    await tx.done;
  },

  async getAlerts(): Promise<UserAlertItem[]> {
    const db = await getDb();
    const rows = await db.getAll("alerts_cache");
    return rows.sort((a, b) => b.id - a.id);
  },

  async markAlertRead(id: number): Promise<void> {
    const db = await getDb();
    const existing = await db.get("alerts_cache", id);
    if (existing) {
      await db.put("alerts_cache", { ...existing, is_read: true });
    }
  },

  async getBookmarks(): Promise<Array<{ id: string; kind: "knowledge" | "scheme" | "disease"; title: string; savedAtEpochMs: number }>> {
    const db = await getDb();
    return db.getAll("bookmarks");
  },

  async toggleBookmark(id: string, kind: "knowledge" | "scheme" | "disease", title: string): Promise<boolean> {
    const db = await getDb();
    const existing = await db.get("bookmarks", id);
    if (existing) {
      await db.delete("bookmarks", id);
      return false;
    }
    await db.put("bookmarks", { id, kind, title, savedAtEpochMs: Date.now() });
    return true;
  },

  async enqueuePendingSync(actionType: PendingSyncItem["actionType"], payload: unknown): Promise<void> {
    const db = await getDb();
    await db.add("pending_sync", {
      actionType,
      payloadJson: JSON.stringify(payload),
      createdAtEpochMs: Date.now(),
      retryCount: 0,
    });
  },

  async getPendingSync(): Promise<PendingSyncItem[]> {
    const db = await getDb();
    return db.getAll("pending_sync");
  },

  async deletePendingSync(id: number): Promise<void> {
    const db = await getDb();
    await db.delete("pending_sync", id);
  },

  async incrementPendingRetry(item: PendingSyncItem): Promise<void> {
    if (item.id == null) return;
    const db = await getDb();
    await db.put("pending_sync", { ...item, retryCount: item.retryCount + 1 });
  },
};
