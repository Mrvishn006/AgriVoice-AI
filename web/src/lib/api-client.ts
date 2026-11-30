import { localDb } from "./indexed-db";
import {
  answerOfflineAgronomy,
  bundledKnowledgeBaseline,
  bundledSchemesBaseline,
  calculateIrrigationOffline,
  detectClientLanguage,
  parseMandiVoiceQuery,
} from "./offline-engine";
import { analyzeImageInBrowserOnnx } from "./onnx-crop-doctor";
import type {
  AssistantAskResponse,
  AuthResponse,
  CacheEnvelope,
  ConversationMessageItem,
  ConversationSummarizeResponse,
  CropDoctorResponse,
  CropInfoItem,
  EmailActionResponse,
  EmailStatusResponse,
  GeocodedLocationItem,
  GovernmentScheme,
  IrrigationAdviceRequest,
  IrrigationAdviceResponse,
  KnowledgeArticle,
  LanguageInfo,
  MandiCommodityItem,
  MandiCompareResponse,
  MandiMarketItem,
  MandiPriceResponse,
  MandiSourceStatusItem,
  NotificationPreferences,
  ProfileUpdateRequest,
  ReadinessResponse,
  ServerBookmarkItem,
  ServerSearchHistoryItem,
  ServiceDiagnosticItem,
  SpeechSynthesizeResponse,
  SpeechTranscribeResponse,
  UserAlertItem,
  UserPrefsSnapshot,
  UserProfile,
  VoiceProfileItem,
  WeatherResponse,
} from "./types";

export class ApiError extends Error {
  status: number;
  category: "offline" | "auth" | "timeout" | "server" | "validation" | "network";
  constructor(
    message: string,
    status = 0,
    category: ApiError["category"] = "network"
  ) {
    super(message);
    this.status = status;
    this.category = category;
  }
}

export function normalizeBackendUrl(rawUrl: string): string {
  let clean = rawUrl.trim();
  if (!clean) throw new Error("Server URL cannot be empty.");
  if (!/^https?:\/\//i.test(clean)) {
    const isLocal = clean.includes("localhost") || clean.includes("127.0.0.1") || clean.startsWith("192.168.");
    clean = `${isLocal ? "http://" : "https://"}${clean}`;
  }
  clean = clean.replace(/\/+$/, "");
  new URL(clean); // validates URL syntax
  return clean;
}

function resolveEffectiveBaseUrl(rawUrl: string): string {
  const clean = normalizeBackendUrl(rawUrl);
  if (typeof window !== "undefined" && window.location?.origin) {
    const host = window.location.hostname;
    const isRemoteBrowser = host !== "127.0.0.1" && host !== "localhost";
    const pointsToLoopback = clean.includes("://127.0.0.1") || clean.includes("://localhost");
    if (isRemoteBrowser && pointsToLoopback) {
      return window.location.origin;
    }
  }
  return clean;
}

function isBrowserOnline(): boolean {
  if (typeof navigator === "undefined") return true;
  return navigator.onLine !== false;
}

async function rawFetch<T>(
  path: string,
  options: RequestInit & { token?: string; baseUrl?: string; timeoutMs?: number } = {}
): Promise<T> {
  const prefs = await localDb.loadPrefs();
  const baseUrl = resolveEffectiveBaseUrl(options.baseUrl || prefs.backendBaseUrl);
  const token = options.token ?? prefs.authToken;
  const timeoutMs = options.timeoutMs ?? 20_000;

  if (!isBrowserOnline() && !baseUrl.includes("127.0.0.1") && !baseUrl.includes("localhost")) {
    throw new ApiError("Internet unavailable. Showing offline data where available.", 0, "offline");
  }

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const headers = new Headers(options.headers || {});
  headers.set("Accept", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  try {
    const res = await fetch(`${baseUrl}${path}`, {
      ...options,
      headers,
      signal: controller.signal,
    });
    if (!res.ok) {
      let detail = `HTTP ${res.status}`;
      try {
        const errJson = (await res.json()) as { detail?: string };
        if (errJson?.detail) detail = errJson.detail;
      } catch {
        // Ignore non-JSON error body
      }
      if (res.status === 401) throw new ApiError(detail || "Session expired. Please sign in again.", 401, "auth");
      if (res.status === 400 || res.status === 422) throw new ApiError(detail, res.status, "validation");
      throw new ApiError(detail, res.status, "server");
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError("Request timed out contacting AgriVoice backend.", 0, "timeout");
    }
    throw new ApiError(
      err instanceof Error ? err.message : "Cannot reach AgriVoice server.",
      0,
      "network"
    );
  } finally {
    clearTimeout(timer);
  }
}

export async function ensureAuthenticated(): Promise<UserPrefsSnapshot> {
  const prefs = await localDb.loadPrefs();
  if (!prefs.authToken) {
    throw new ApiError(
      "Sign in on the Profile page to persist or sync personal records with MySQL.",
      401,
      "auth"
    );
  }
  return prefs;
}

async function optionalAuthedFetch<T>(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {}
): Promise<T> {
  const prefs = await localDb.loadPrefs();
  try {
    return await rawFetch<T>(path, { ...options, token: prefs.authToken || "" });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401 && prefs.authToken) {
      await localDb.savePrefs({ authToken: "" });
      return rawFetch<T>(path, { ...options, token: "" });
    }
    throw err;
  }
}

async function authedFetch<T>(
  path: string,
  options: RequestInit & { timeoutMs?: number } = {}
): Promise<T> {
  const session = await ensureAuthenticated();
  try {
    return await rawFetch<T>(path, { ...options, token: session.authToken });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      await localDb.savePrefs({ authToken: "" });
    }
    throw err;
  }
}

export const agriApi = {
  async checkHealthReady(): Promise<ReadinessResponse> {
    return rawFetch<ReadinessResponse>("/health/ready", { token: "", timeoutMs: 15000 });
  },

  async registerOrLogin(phone: string, pin: string, fullName: string, languageCode: string): Promise<UserPrefsSnapshot> {
    const cleanPhone = phone.trim();
    const body = { phone_number: cleanPhone, pin: pin.trim(), full_name: fullName.trim() || "Farmer", preferred_language: languageCode };
    let res: AuthResponse;
    try {
      res = await rawFetch<AuthResponse>("/api/v1/auth/register", { method: "POST", token: "", body: JSON.stringify(body) });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        res = await rawFetch<AuthResponse>("/api/v1/auth/login", {
          method: "POST",
          token: "",
          body: JSON.stringify({ phone_number: cleanPhone, pin: pin.trim() }),
        });
      } else {
        throw err;
      }
    }
    const updated = await localDb.savePrefs({
      authToken: res.access_token,
      userId: res.user_id,
      fullName: res.full_name,
      phoneNumber: cleanPhone,
      preferredLanguage: res.preferred_language,
      email: res.email || "",
      emailVerified: Boolean(res.email_verified),
    });
    try {
      await this.fetchProfile();
    } catch {
      // Ignore profile hydration failure right after auth
    }
    return updated;
  },

  async fetchProfile(): Promise<UserProfile> {
    const p = await authedFetch<UserProfile>("/api/v1/profile/me");
    await localDb.savePrefs({
      userId: p.user_id,
      fullName: p.full_name,
      phoneNumber: p.phone_number,
      email: p.email || "",
      emailVerified: p.email_verified,
      preferredLanguage: p.preferred_language,
      voiceSpeed: p.voice_speed,
      autoSpeakResponses: p.auto_speak_responses,
      district: p.district || "",
      state: p.state || "",
      latitude: p.latitude ?? null,
      longitude: p.longitude ?? null,
      primaryCrop: p.primary_crops[0] || "",
      soilType: p.soil_type || "",
      irrigationMethod: p.irrigation_method || "",
    });
    return p;
  },

  async updateProfile(patch: ProfileUpdateRequest): Promise<{ synced: boolean; message: string }> {
    try {
      await authedFetch<UserProfile>("/api/v1/profile/me", {
        method: "PUT",
        body: JSON.stringify(patch),
      });
      await localDb.savePrefs({ lastSyncEpochMs: Date.now() });
      return { synced: true, message: "Saved & synced with server." };
    } catch (err) {
      await localDb.enqueuePendingSync("profile_update", patch);
      return {
        synced: false,
        message: `Saved locally & queued for sync (${err instanceof Error ? err.message : "offline"}).`,
      };
    }
  },

  async deleteAccount(): Promise<void> {
    await authedFetch<{ status: string }>("/api/v1/profile/me", { method: "DELETE" });
    await localDb.resetAllForAccountDeletion();
  },

  async getLanguages(): Promise<LanguageInfo[]> {
    return rawFetch<LanguageInfo[]>("/api/v1/profile/languages", { token: "" });
  },

  async getCrops(): Promise<CropInfoItem[]> {
    return optionalAuthedFetch<CropInfoItem[]>("/api/v1/crops");
  },

  async getWeather(lat: number, lon: number, locationName?: string | null): Promise<CacheEnvelope<WeatherResponse>> {
    try {
      const q = new URLSearchParams({ lat: String(lat), lon: String(lon) });
      if (locationName) q.set("location_name", locationName);
      const data = await optionalAuthedFetch<WeatherResponse>(`/api/v1/weather?${q.toString()}`);
      const savedAt = await localDb.saveWeather(data);
      return { data, fromCache: false, cachedAtEpochMs: savedAt };
    } catch (err) {
      const cached = await localDb.getLatestWeather();
      if (cached) {
        return {
          data: { ...cached.payload, is_live: false, is_cached: true },
          fromCache: true,
          cachedAtEpochMs: cached.savedAtEpochMs,
          cacheNotice: `Offline cached weather (${err instanceof Error ? err.message : "offline"})`,
        };
      }
      throw err;
    }
  },

  async geocodeLocation(query: string): Promise<GeocodedLocationItem[]> {
    return optionalAuthedFetch<GeocodedLocationItem[]>(`/api/v1/weather/geocode?query=${encodeURIComponent(query)}`);
  },

  async getMandiPrices(params: {
    commodity?: string;
    state?: string;
    district?: string;
    market?: string;
    variety?: string;
    priceDate?: string;
    refresh?: boolean;
  }): Promise<CacheEnvelope<MandiPriceResponse>> {
    const key = `${params.commodity || ""}|${params.state || ""}|${params.market || ""}|${params.district || ""}`;
    try {
      const qs = new URLSearchParams();
      if (params.commodity) qs.set("commodity", params.commodity);
      if (params.state) qs.set("state", params.state);
      if (params.district) qs.set("district", params.district);
      if (params.market) qs.set("market", params.market);
      if (params.variety) qs.set("variety", params.variety);
      if (params.priceDate) qs.set("price_date", params.priceDate);
      if (params.refresh) qs.set("refresh", "true");
      const data = await optionalAuthedFetch<MandiPriceResponse>(`/api/v1/mandi/prices?${qs.toString()}`);
      if (data.items.length > 0 && !data.is_demo) {
        const savedAt = await localDb.saveMandi(key, data);
        return { data, fromCache: false, cachedAtEpochMs: savedAt };
      }
      return { data, fromCache: false };
    } catch (err) {
      const exact = await localDb.getMandi(key);
      if (exact) {
        return {
          data: {
            ...exact.payload,
            is_live: false,
            status: exact.payload.is_demo ? "DEMO" : "CACHED",
            items: exact.payload.items.map((it) => ({
              ...it,
              is_live: false,
              source_status: it.is_demo ? "DEMO" : "CACHED",
            })),
          },
          fromCache: true,
          cachedAtEpochMs: exact.savedAtEpochMs,
          cacheNotice: err instanceof Error ? err.message : "Offline cache",
        };
      }
      const pool = await localDb.getAllMandi();
      const matched = pool
        .flatMap((entry) => entry.payload.items)
        .filter((it) => {
          const cOk = !params.commodity || it.commodity.toLowerCase().includes(params.commodity.toLowerCase());
          const sOk = !params.state || it.state.toLowerCase().includes(params.state.toLowerCase());
          const mOk =
            !params.market ||
            it.market_name.toLowerCase().includes(params.market.toLowerCase()) ||
            it.district.toLowerCase().includes(params.market.toLowerCase());
          const dOk = !params.district || it.district.toLowerCase().includes(params.district.toLowerCase());
          const vOk = !params.variety || (it.variety || "").toLowerCase().includes(params.variety.toLowerCase());
          return cOk && sOk && mOk && dOk && vOk;
        })
        .map((it) => ({ ...it, is_live: false, source_status: it.is_demo ? "DEMO" : "CACHED" }));
      if (matched.length > 0) {
        const latestSaved = Math.max(...pool.map((p) => p.savedAtEpochMs));
        const hasNonDemo = matched.some((it) => !it.is_demo);
        return {
          data: {
            items: matched,
            is_live: false,
            is_demo: !hasNonDemo,
            status: hasNonDemo ? "CACHED" : "DEMO",
            data_source: `Offline IndexedDB Cache (${matched[0].data_source})`,
            notice: `Showing ${matched.length} cached record(s) from offline storage.`,
            last_updated: matched[0].price_date,
            total: matched.length,
            page: 1,
            page_size: 25,
          },
          fromCache: true,
          cachedAtEpochMs: latestSaved,
          cacheNotice: err instanceof Error ? err.message : "Offline cache",
        };
      }
      throw err;
    }
  },

  async compareMandiMarkets(commodity: string, state?: string): Promise<CacheEnvelope<MandiCompareResponse>> {
    try {
      const qs = new URLSearchParams({ commodity });
      if (state) qs.set("state", state);
      const data = await optionalAuthedFetch<MandiCompareResponse>(`/api/v1/mandi/compare?${qs.toString()}`);
      return { data, fromCache: false };
    } catch (err) {
      const pool = await localDb.getAllMandi();
      const matching = pool
        .flatMap((entry) => entry.payload.items)
        .filter(
          (it) =>
            it.commodity.toLowerCase().includes(commodity.toLowerCase()) &&
            (!state || it.state.toLowerCase().includes(state.toLowerCase()))
        )
        .sort((a, b) => b.modal_price_inr - a.modal_price_inr);
      if (matching.length > 0) {
        const hi = matching[0];
        const lo = matching[matching.length - 1];
        return {
          data: {
            commodity,
            state: state || null,
            status: "CACHED",
            data_source: "Offline Cached Mandi Records",
            notice: `Offline comparison from ${matching.length} cached record(s).`,
            highest_modal_market: hi.market_name,
            highest_modal_price_inr: hi.modal_price_inr,
            lowest_modal_price_inr: lo.modal_price_inr,
            price_spread_inr: Math.max(0, hi.modal_price_inr - lo.modal_price_inr),
            markets: matching.slice(0, 10),
            last_updated: hi.price_date,
          },
          fromCache: true,
          cacheNotice: err instanceof Error ? err.message : "Offline cache",
        };
      }
      throw err;
    }
  },

  async getMandiSources(): Promise<MandiSourceStatusItem[]> {
    return optionalAuthedFetch<MandiSourceStatusItem[]>("/api/v1/mandi/sources");
  },

  async getMandiCommodities(): Promise<MandiCommodityItem[]> {
    return optionalAuthedFetch<MandiCommodityItem[]>("/api/v1/mandi/commodities");
  },

  async getMandiMarkets(state?: string): Promise<MandiMarketItem[]> {
    const q = state ? `?state=${encodeURIComponent(state)}` : "";
    return optionalAuthedFetch<MandiMarketItem[]>(`/api/v1/mandi/markets${q}`);
  },

  async askAssistant(
    question: string,
    languageCode: string,
    sessionId: string,
    inputMode: "voice" | "text",
    cropAnalysisOrOpts?:
      | CropDoctorResponse
      | null
      | {
          cropAnalysis?: CropDoctorResponse | null;
          assistantMode?: "auto" | "agriculture" | "general";
          responseStyle?: "short" | "balanced" | "detailed";
          clientHistory?: Array<{ role: string; message_text: string }>;
        }
  ): Promise<CacheEnvelope<AssistantAskResponse>> {
    const trimmed = question.trim();
    const opts =
      cropAnalysisOrOpts && "analysis_id" in cropAnalysisOrOpts
        ? { cropAnalysis: cropAnalysisOrOpts }
        : (cropAnalysisOrOpts as
            | {
                cropAnalysis?: CropDoctorResponse | null;
                assistantMode?: "auto" | "agriculture" | "general";
                responseStyle?: "short" | "balanced" | "detailed";
                clientHistory?: Array<{ role: string; message_text: string }>;
              }
            | undefined) || {};
    const cropAnalysis = opts.cropAnalysis ?? null;
    const assistantMode = opts.assistantMode || "auto";
    const responseStyle = opts.responseStyle || "balanced";

    const userMsg: ConversationMessageItem = {
      id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      session_id: sessionId,
      role: "user",
      language_code: languageCode,
      message_text: trimmed,
      input_mode: inputMode,
      follow_up_questions: [],
      created_at: new Date().toISOString(),
    };
    await localDb.addConversation(userMsg);

    try {
      const payload: Record<string, unknown> = {
        question: trimmed,
        language_code: languageCode,
        session_id: sessionId,
        input_mode: inputMode,
        assistant_mode: assistantMode,
        response_style: responseStyle,
      };
      if (cropAnalysis || (opts.clientHistory && opts.clientHistory.length > 0)) {
        const cropCtx: Record<string, unknown> = cropAnalysis
          ? {
              crop_type: cropAnalysis.crop_type || "Crop",
              confidence_level: cropAnalysis.confidence_level,
              possible_causes: cropAnalysis.possible_causes,
              safe_next_steps: cropAnalysis.safe_next_steps,
              prevention_guidance: cropAnalysis.prevention_guidance,
            }
          : {};
        if (opts.clientHistory && opts.clientHistory.length > 0) {
          cropCtx.client_history = opts.clientHistory.slice(-10);
        }
        payload.crop_context = cropCtx;
      }
      const resp = await optionalAuthedFetch<AssistantAskResponse>("/api/v1/assistant/ask", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await localDb.addConversation({
        id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        session_id: resp.session_id,
        role: "assistant",
        language_code: resp.language_code,
        message_text: resp.answer_text,
        input_mode: inputMode,
        intent: resp.intent,
        follow_up_questions: resp.follow_up_questions,
        confidence_note: resp.confidence_note,
        created_at: resp.created_at,
      });
      return { data: resp, fromCache: false };
    } catch (err) {
      const localResp = answerOfflineAgronomy(
        trimmed,
        languageCode,
        sessionId,
        cropAnalysis,
        opts.clientHistory
      );
      if (localResp) {
        await localDb.addConversation({
          id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
          session_id: localResp.session_id,
          role: "assistant",
          language_code: localResp.language_code,
          message_text: localResp.answer_text,
          input_mode: inputMode,
          intent: localResp.intent,
          follow_up_questions: localResp.follow_up_questions,
          confidence_note: localResp.confidence_note,
          created_at: localResp.created_at,
        });
        return { data: localResp, fromCache: true, cacheNotice: localResp.confidence_note };
      }
      await localDb.enqueuePendingSync("assistant_question", {
        question: trimmed,
        language_code: languageCode,
        session_id: sessionId,
        input_mode: inputMode,
      });
      throw err;
    }
  },

  async askAssistantStream(
    question: string,
    languageCode: string,
    sessionId: string,
    inputMode: "voice" | "text",
    opts?: {
      cropAnalysis?: CropDoctorResponse | null;
      assistantMode?: "auto" | "agriculture" | "general";
      responseStyle?: "short" | "balanced" | "detailed";
      clientHistory?: Array<{ role: string; message_text: string }>;
      onChunk?: (chunkText: string, accumulated: string) => void;
      signal?: AbortSignal;
    }
  ): Promise<CacheEnvelope<AssistantAskResponse>> {
    const trimmed = question.trim();
    const prefs = await localDb.loadPrefs();
    const baseUrl = resolveEffectiveBaseUrl(prefs.backendBaseUrl);
    if (!isBrowserOnline() && !baseUrl.includes("127.0.0.1") && !baseUrl.includes("localhost")) {
      return this.askAssistant(trimmed, languageCode, sessionId, inputMode, opts);
    }

    const userMsg: ConversationMessageItem = {
      id: `u_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      session_id: sessionId,
      role: "user",
      language_code: languageCode,
      message_text: trimmed,
      input_mode: inputMode,
      follow_up_questions: [],
      created_at: new Date().toISOString(),
    };
    await localDb.addConversation(userMsg);

    try {
      const payload: Record<string, unknown> = {
        question: trimmed,
        language_code: languageCode,
        session_id: sessionId,
        input_mode: inputMode,
        assistant_mode: opts?.assistantMode || "auto",
        response_style: opts?.responseStyle || "balanced",
      };
      if (opts?.cropAnalysis || (opts?.clientHistory && opts.clientHistory.length > 0)) {
        const cropCtx: Record<string, unknown> = opts?.cropAnalysis
          ? {
              crop_type: opts.cropAnalysis.crop_type || "Crop",
              confidence_level: opts.cropAnalysis.confidence_level,
              possible_causes: opts.cropAnalysis.possible_causes,
              safe_next_steps: opts.cropAnalysis.safe_next_steps,
              prevention_guidance: opts.cropAnalysis.prevention_guidance,
            }
          : {};
        if (opts?.clientHistory && opts.clientHistory.length > 0) {
          cropCtx.client_history = opts.clientHistory.slice(-10);
        }
        payload.crop_context = cropCtx;
      }

      const buildHeaders = (tok: string) => {
        const h = new Headers({
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        });
        if (tok) h.set("Authorization", `Bearer ${tok}`);
        return h;
      };

      let res = await fetch(`${baseUrl}/api/v1/assistant/ask/stream`, {
        method: "POST",
        headers: buildHeaders(prefs.authToken || ""),
        body: JSON.stringify(payload),
        signal: opts?.signal,
      });
      if (res.status === 401 && prefs.authToken) {
        await localDb.savePrefs({ authToken: "" });
        res = await fetch(`${baseUrl}/api/v1/assistant/ask/stream`, {
          method: "POST",
          headers: buildHeaders(""),
          body: JSON.stringify(payload),
          signal: opts?.signal,
        });
      }
      if (!res.ok || !res.body) {
        throw new Error(`HTTP ${res.status}`);
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let accumulated = "";
      let finalMeta: AssistantAskResponse | null = null;

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const evt = JSON.parse(line.slice(6)) as {
              type?: string;
              text?: string;
              payload?: AssistantAskResponse;
            };
            if (evt.type === "chunk" && evt.text) {
              accumulated = accumulated ? `${accumulated} ${evt.text}` : evt.text;
              opts?.onChunk?.(evt.text, accumulated);
            } else if (evt.type === "meta" && evt.payload) {
              finalMeta = evt.payload;
            }
          } catch {
            // Ignore partial JSON frame
          }
        }
      }

      if (!finalMeta) {
        throw new Error("Stream ended before metadata frame.");
      }

      await localDb.addConversation({
        id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        session_id: finalMeta.session_id,
        role: "assistant",
        language_code: finalMeta.language_code,
        message_text: finalMeta.answer_text,
        input_mode: inputMode,
        intent: finalMeta.intent,
        follow_up_questions: finalMeta.follow_up_questions,
        confidence_note: finalMeta.confidence_note,
        data_classification: finalMeta.data_classification,
        mandi_results: finalMeta.mandi_results,
        mandi_meta: finalMeta.mandi_meta,
        created_at: finalMeta.created_at,
      });
      return { data: finalMeta, fromCache: false };
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        throw err;
      }
      const lowerQ = trimmed.toLowerCase();
      const isMandiQuery = [
        "price", "mandi", "market", "rate", "quintal", "dhara", "bhav",
        "ధర", "మండి", "మార్కెట్", "రేటు", "भाव", "मंडी", "बाजार", "दाम", "कीमत",
      ].some((tok) => lowerQ.includes(tok));
      if (isMandiQuery) {
        const parsed = parseMandiVoiceQuery(trimmed);
        const lang = detectClientLanguage(trimmed, languageCode);
        const bcp = lang === "te" ? "te-IN" : lang === "hi" ? "hi-IN" : "en-IN";
        const pool = await localDb.getAllMandi();
        const nonDemo = pool.flatMap((e) => e.payload.items).filter((it) => !it.is_demo);
        const matched = nonDemo
          .filter((it) => {
            const cOk = !parsed.commodity || it.commodity.toLowerCase().includes(parsed.commodity.toLowerCase());
            const mOk =
              !parsed.market ||
              it.market_name.toLowerCase().includes(parsed.market.toLowerCase()) ||
              it.district.toLowerCase().includes(parsed.market.toLowerCase());
            return cOk && mOk;
          })
          .map((it) => ({ ...it, is_live: false, source_status: "CACHED" }));
        const fallbackByCrop =
          matched.length > 0 || !parsed.commodity
            ? matched
            : nonDemo
                .filter((it) => it.commodity.toLowerCase().includes(parsed.commodity!.toLowerCase()))
                .map((it) => ({ ...it, is_live: false, source_status: "CACHED" }));
        if (fallbackByCrop.length > 0) {
          const top = fallbackByCrop[0];
          const pMin = Math.round(top.min_price_inr);
          const pMax = Math.round(top.max_price_inr);
          const pMod = Math.round(top.modal_price_inr);
          const ans =
            lang === "te"
              ? `ఆఫ్‌లైన్ సేవ్ చేసిన AGMARKNET ధర (${top.market_name}, ${top.state} — ${top.price_date}): ${top.commodity} మోడల్ ₹${pMod}/క్వింటాల్ (కనిష్ట ₹${pMin}, గరిష్ట ₹${pMax}).`
              : lang === "hi"
                ? `ऑफ़लाइन सेव AGMARKNET भाव (${top.market_name}, ${top.state} — ${top.price_date}): ${top.commodity} मॉडल ₹${pMod}/क्विंटल (न्यूनतम ₹${pMin}, अधिकतम ₹${pMax})।`
                : `Offline cached AGMARKNET rate for ${top.commodity} at ${top.market_name}, ${top.state} (${top.price_date}): Modal ₹${pMod}/quintal (Min ₹${pMin}, Max ₹${pMax}).`;
          const offlineMandiResp: AssistantAskResponse = {
            session_id: sessionId,
            language_code: lang,
            detected_language: lang,
            bcp47_locale: bcp,
            answer_text: ans,
            intent: "market_price",
            assistant_mode_used: "agriculture",
            follow_up_questions: ["Open Mandi Live Prices", "Check internet connection"],
            confidence_note: "CACHED HISTORICAL DATA from device IndexedDB (offline).",
            provider_used: "offline_mandi_cache",
            data_classification: "CACHED HISTORICAL DATA",
            sources: [top.data_source],
            mandi_results: fallbackByCrop.slice(0, 3),
            mandi_meta: {
              requested_commodity: parsed.commodity || null,
              requested_market: parsed.market || null,
              requested_state: parsed.state || null,
              match_scope: matched.length > 0 ? "exact_match" : "national_fallback",
              status: "CACHED",
              data_source: top.data_source,
              last_updated: top.price_date,
            },
            is_live_ai: false,
            created_at: new Date().toISOString(),
          };
          return { data: offlineMandiResp, fromCache: true, cacheNotice: offlineMandiResp.confidence_note };
        }
        const unavailAns =
          lang === "te"
            ? "ఇంటర్నెట్ అందుబాటులో లేదు మరియు ఈ పంటకు సేవ్ చేసిన మండి ధరలు లేవు. దయచేసి ఇంటర్నెట్ ఆన్ చేసి మళ్లీ ప్రయత్నించండి."
            : lang === "hi"
              ? "इंटरनेट उपलब्ध नहीं है और इस फसल का कोई सेव मंडी भाव मौजूद नहीं है। कृपया ऑनलाइन होने पर फिर प्रयास करें।"
              : "No internet connection and no cached official mandi prices for this query on device. Connect to the internet to fetch live AGMARKNET rates.";
        const unavailResp: AssistantAskResponse = {
          session_id: sessionId,
          language_code: lang,
          detected_language: lang,
          bcp47_locale: bcp,
          answer_text: unavailAns,
          intent: "market_price",
          assistant_mode_used: "agriculture",
          follow_up_questions: ["Open Mandi Prices"],
          confidence_note: "UNAVAILABLE: Device offline and no cached AGMARKNET records.",
          provider_used: "offline_mandi_cache",
          data_classification: "UNAVAILABLE",
          sources: ["AGMARKNET / Offline Cache"],
          mandi_results: [],
          mandi_meta: {
            requested_commodity: parsed.commodity || null,
            requested_market: parsed.market || null,
            status: "UNAVAILABLE",
            data_source: "AGMARKNET / Offline Cache",
            notice: "Device is offline with no cached records for this filter.",
          },
          is_live_ai: false,
          created_at: new Date().toISOString(),
        };
        return { data: unavailResp, fromCache: true, cacheNotice: unavailResp.confidence_note };
      }

      const localResp = answerOfflineAgronomy(
        trimmed,
        languageCode,
        sessionId,
        opts?.cropAnalysis ?? null,
        opts?.clientHistory
      );
      if (localResp) {
        await localDb.addConversation({
          id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
          session_id: localResp.session_id,
          role: "assistant",
          language_code: localResp.language_code,
          message_text: localResp.answer_text,
          input_mode: inputMode,
          intent: localResp.intent,
          follow_up_questions: localResp.follow_up_questions,
          confidence_note: localResp.confidence_note,
          created_at: localResp.created_at,
        });
        return { data: localResp, fromCache: true, cacheNotice: localResp.confidence_note };
      }
      throw err;
    }
  },

  async summarizeAssistant(
    sessionId: string,
    languageCode: string
  ): Promise<ConversationSummarizeResponse> {
    return optionalAuthedFetch<ConversationSummarizeResponse>("/api/v1/assistant/summarize", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId, language_code: languageCode }),
    });
  },

  async getVoiceProfiles(): Promise<VoiceProfileItem[]> {
    return optionalAuthedFetch<VoiceProfileItem[]>("/api/v1/voice/voices");
  },

  async synthesizeVoiceAudio(
    text: string,
    languageCode: string,
    voiceId: string,
    speakingRate = 0.96
  ): Promise<SpeechSynthesizeResponse> {
    return optionalAuthedFetch<SpeechSynthesizeResponse>("/api/v1/voice/synthesize", {
      method: "POST",
      body: JSON.stringify({
        text,
        language_code: languageCode,
        voice_id: voiceId,
        speaking_rate: speakingRate,
      }),
    });
  },

  async transcribeVoiceAudio(
    audioBlob: Blob,
    languageCode: string
  ): Promise<SpeechTranscribeResponse> {
    const fd = new FormData();
    fd.append("audio", audioBlob, "voice_query.webm");
    fd.append("language_code", languageCode);
    return optionalAuthedFetch<SpeechTranscribeResponse>("/api/v1/voice/transcribe", {
      method: "POST",
      body: fd,
    });
  },

  async getAssistantHistory(limit = 60): Promise<ConversationMessageItem[]> {
    try {
      const remote = await authedFetch<ConversationMessageItem[]>(
        `/api/v1/assistant/history?limit=${limit}`
      );
      for (const item of remote) {
        await localDb.addConversation(item);
      }
      return remote;
    } catch {
      return localDb.getConversations();
    }
  },

  async clearAssistantHistory(): Promise<void> {
    await localDb.clearConversations();
    try {
      await authedFetch("/api/v1/assistant/history", { method: "DELETE" });
    } catch {
      // Offline local wipe still succeeds cleanly
    }
  },

  async analyzeCropDoctor(
    file: File,
    opts: { cropType?: string; cropAgeDays?: number | null; symptoms?: string; affectedArea?: string; languageCode: string; preferOffline?: boolean }
  ): Promise<CacheEnvelope<CropDoctorResponse>> {
    if (opts.preferOffline) {
      const res = await analyzeImageInBrowserOnnx(file, {
        cropType: opts.cropType,
        cropAgeDays: opts.cropAgeDays,
        languageCode: opts.languageCode,
      });
      await localDb.saveCropAnalysis(res);
      return { data: res, fromCache: true, cacheNotice: "Analyzed privately inside your browser using MobileNetV3 ONNX WASM." };
    }

    try {
      const form = new FormData();
      form.append("image", file);
      if (opts.cropType?.trim()) form.append("crop_type", opts.cropType.trim());
      if (opts.cropAgeDays != null) form.append("crop_age_days", String(opts.cropAgeDays));
      if (opts.symptoms?.trim()) form.append("symptoms", opts.symptoms.trim());
      if (opts.affectedArea?.trim()) form.append("affected_area", opts.affectedArea.trim());
      form.append("language_code", opts.languageCode);
      const data = await optionalAuthedFetch<CropDoctorResponse>("/api/v1/crop-doctor/analyze", {
        method: "POST",
        body: form,
        timeoutMs: 30_000,
      });
      await localDb.saveCropAnalysis(data);
      return { data, fromCache: false };
    } catch (err) {
      if (err instanceof ApiError && (err.category === "validation" || err.category === "server")) {
        throw err;
      }
      const offlineRes = await analyzeImageInBrowserOnnx(file, {
        cropType: opts.cropType,
        cropAgeDays: opts.cropAgeDays,
        languageCode: opts.languageCode,
      });
      await localDb.saveCropAnalysis(offlineRes);
      return {
        data: offlineRes,
        fromCache: true,
        cacheNotice: "Backend unreachable — analyzed locally via Browser ONNX MobileNetV3 WASM.",
      };
    }
  },

  async getCropDoctorHistory(): Promise<CropDoctorResponse[]> {
    try {
      const remote = await authedFetch<CropDoctorResponse[]>("/api/v1/crop-doctor/history?limit=20");
      for (const r of remote) {
        await localDb.saveCropAnalysis(r);
      }
      return localDb.getCropAnalyses();
    } catch {
      return localDb.getCropAnalyses();
    }
  },

  async deleteCropDoctorRecord(analysisId: number): Promise<void> {
    await localDb.deleteCropAnalysis(analysisId);
    if (analysisId > 0) {
      try {
        await authedFetch(`/api/v1/crop-doctor/history/${analysisId}`, { method: "DELETE" });
      } catch {
        // Already removed from IndexedDB locally
      }
    }
  },

  async adviseIrrigation(req: IrrigationAdviceRequest): Promise<CacheEnvelope<IrrigationAdviceResponse>> {
    try {
      const data = await optionalAuthedFetch<IrrigationAdviceResponse>("/api/v1/irrigation/advise", {
        method: "POST",
        body: JSON.stringify(req),
      });
      return { data, fromCache: false };
    } catch (err) {
      const cachedW = await localDb.getLatestWeather();
      const offline = calculateIrrigationOffline(req, cachedW?.payload);
      return {
        data: offline,
        fromCache: true,
        cacheNotice: `Calculated locally (${err instanceof Error ? err.message : "offline"})`,
      };
    }
  },

  async getKnowledge(category?: string, query?: string, lang = "en"): Promise<CacheEnvelope<KnowledgeArticle[]>> {
    try {
      const qs = new URLSearchParams({ lang });
      if (category && category !== "all") qs.set("category", category);
      if (query?.trim()) qs.set("query", query.trim());
      const list = await optionalAuthedFetch<KnowledgeArticle[]>(`/api/v1/knowledge?${qs.toString()}`);
      if ((!category || category === "all") && !query?.trim()) {
        await localDb.saveKnowledge(list);
      }
      return { data: list, fromCache: false };
    } catch (err) {
      const cached = await localDb.getKnowledge();
      const sourceList = cached.length > 0 ? cached : bundledKnowledgeBaseline(lang);
      const filtered = sourceList.filter((a) => {
        const cOk = !category || category === "all" || a.category === category;
        const qOk = !query?.trim() || a.title.toLowerCase().includes(query.toLowerCase()) || a.summary.toLowerCase().includes(query.toLowerCase());
        return cOk && qOk;
      });
      return {
        data: filtered,
        fromCache: true,
        cacheNotice:
          cached.length > 0
            ? `Showing offline cached articles (${err instanceof Error ? err.message : "offline"})`
            : "VERIFIED OFFLINE KNOWLEDGE: Bundled ICAR/KVK reference articles.",
      };
    }
  },

  async getSchemes(category?: string, query?: string): Promise<CacheEnvelope<GovernmentScheme[]>> {
    try {
      const qs = new URLSearchParams();
      if (category && category !== "all") qs.set("category", category);
      if (query?.trim()) qs.set("query", query.trim());
      const list = await optionalAuthedFetch<GovernmentScheme[]>(`/api/v1/schemes?${qs.toString()}`);
      if ((!category || category === "all") && !query?.trim()) {
        await localDb.saveSchemes(list);
      }
      return { data: list, fromCache: false };
    } catch (err) {
      const cached = await localDb.getSchemes();
      const sourceList = cached.length > 0 ? cached : bundledSchemesBaseline();
      const filtered = sourceList.filter((s) => {
        const cOk = !category || category === "all" || s.category.toLowerCase().includes(category.toLowerCase());
        const qOk =
          !query?.trim() ||
          s.name.toLowerCase().includes(query.toLowerCase()) ||
          s.short_name.toLowerCase().includes(query.toLowerCase());
        return cOk && qOk;
      });
      return {
        data: filtered,
        fromCache: true,
        cacheNotice:
          cached.length > 0
            ? `Showing cached official schemes (${err instanceof Error ? err.message : "offline"})`
            : "VERIFIED OFFLINE KNOWLEDGE: Bundled govt portal links (verify live deadlines on .gov.in).",
      };
    }
  },

  async getDiagnostics(): Promise<ServiceDiagnosticItem[]> {
    return optionalAuthedFetch<ServiceDiagnosticItem[]>("/api/v1/diagnostics", { timeoutMs: 12000 });
  },

  async testDiagnosticService(serviceId: string): Promise<ServiceDiagnosticItem> {
    return optionalAuthedFetch<ServiceDiagnosticItem>(`/api/v1/diagnostics/test/${encodeURIComponent(serviceId)}`, {
      method: "POST",
      timeoutMs: 18000,
    });
  },

  async syncBookmarksFromServer(): Promise<ServerBookmarkItem[]> {
    return authedFetch<ServerBookmarkItem[]>("/api/v1/profile/bookmarks");
  },

  async saveBookmarkToServer(itemId: string, itemKind: "knowledge" | "scheme" | "disease", title: string): Promise<void> {
    const prefs = await localDb.loadPrefs();
    if (!prefs.authToken) return;
    await authedFetch("/api/v1/profile/bookmarks", {
      method: "POST",
      body: JSON.stringify({ item_id: itemId, item_kind: itemKind, title }),
    });
  },

  async deleteBookmarkFromServer(itemKind: "knowledge" | "scheme" | "disease", itemId: string): Promise<void> {
    const prefs = await localDb.loadPrefs();
    if (!prefs.authToken) return;
    await authedFetch(`/api/v1/profile/bookmarks/${itemKind}/${encodeURIComponent(itemId)}`, { method: "DELETE" });
  },

  async getSearchHistory(): Promise<ServerSearchHistoryItem[]> {
    return authedFetch<ServerSearchHistoryItem[]>("/api/v1/profile/search-history");
  },

  async clearSearchHistory(): Promise<void> {
    await authedFetch("/api/v1/profile/search-history", { method: "DELETE" });
  },

  async syncAlerts(lat: number, lon: number, locationName: string): Promise<CacheEnvelope<UserAlertItem[]>> {
    try {
      const list = await authedFetch<UserAlertItem[]>(
        `/api/v1/alerts/sync-weather?lat=${lat}&lon=${lon}&location_name=${encodeURIComponent(locationName)}`,
        { method: "POST" }
      );
      await localDb.saveAlerts(list);
      return { data: list, fromCache: false };
    } catch {
      const cached = await localDb.getAlerts();
      return { data: cached, fromCache: true };
    }
  },

  async markAlertRead(id: number): Promise<void> {
    await localDb.markAlertRead(id);
    try {
      await authedFetch(`/api/v1/alerts/${id}/read`, { method: "PATCH" });
    } catch {
      await localDb.enqueuePendingSync("alert_read", { id });
    }
  },

  async getEmailStatus(): Promise<EmailStatusResponse> {
    return authedFetch<EmailStatusResponse>("/api/v1/email/status");
  },

  async requestEmailVerification(email: string): Promise<EmailActionResponse> {
    return authedFetch<EmailActionResponse>("/api/v1/email/verification/request", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },

  async verifyEmailOtp(email: string, otpCode: string): Promise<EmailActionResponse> {
    return authedFetch<EmailActionResponse>("/api/v1/email/verification/verify", {
      method: "POST",
      body: JSON.stringify({ email, otp_code: otpCode }),
    });
  },

  async requestLoginOtp(email: string): Promise<EmailActionResponse> {
    return rawFetch<EmailActionResponse>("/api/v1/email/login-otp/request", {
      method: "POST",
      token: "",
      body: JSON.stringify({ email }),
    });
  },

  async verifyLoginOtp(email: string, otpCode: string): Promise<UserPrefsSnapshot> {
    const res = await rawFetch<AuthResponse>("/api/v1/email/login-otp/verify", {
      method: "POST",
      token: "",
      body: JSON.stringify({ email, otp_code: otpCode }),
    });
    return localDb.savePrefs({
      authToken: res.access_token,
      userId: res.user_id,
      fullName: res.full_name,
      email: res.email || email,
      emailVerified: Boolean(res.email_verified),
      preferredLanguage: res.preferred_language,
    });
  },

  async getNotificationPrefs(): Promise<NotificationPreferences> {
    return authedFetch<NotificationPreferences>("/api/v1/email/notifications/preferences");
  },

  async updateNotificationPrefs(patch: Partial<NotificationPreferences>): Promise<NotificationPreferences> {
    return authedFetch<NotificationPreferences>("/api/v1/email/notifications/preferences", {
      method: "PUT",
      body: JSON.stringify(patch),
    });
  },

  async flushPendingSync(): Promise<number> {
    const pending = await localDb.getPendingSync();
    if (pending.length === 0) return 0;
    let synced = 0;
    for (const item of pending) {
      if (item.id == null) continue;
      try {
        const parsed = JSON.parse(item.payloadJson) as Record<string, unknown>;
        if (item.actionType === "profile_update") {
          await authedFetch("/api/v1/profile/me", { method: "PUT", body: JSON.stringify(parsed) });
        } else if (item.actionType === "assistant_question") {
          const resp = await authedFetch<AssistantAskResponse>("/api/v1/assistant/ask", {
            method: "POST",
            body: JSON.stringify(parsed),
          });
          await localDb.addConversation({
            id: `a_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
            session_id: resp.session_id,
            role: "assistant",
            language_code: resp.language_code,
            message_text: resp.answer_text,
            input_mode: String(parsed.input_mode || "text"),
            intent: resp.intent,
            follow_up_questions: resp.follow_up_questions,
            confidence_note: resp.confidence_note,
            created_at: resp.created_at,
          });
        } else if (item.actionType === "alert_read") {
          await authedFetch(`/api/v1/alerts/${String(parsed.id)}/read`, { method: "PATCH" });
        }
        await localDb.deletePendingSync(item.id);
        synced++;
      } catch {
        await localDb.incrementPendingRetry(item);
      }
    }
    if (synced > 0) {
      await localDb.savePrefs({ lastSyncEpochMs: Date.now() });
    }
    return synced;
  },
};
