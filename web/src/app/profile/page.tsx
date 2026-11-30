"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, Bookmark, CheckCircle2, Database, History, LogOut, Moon, Server, Sun, Trash2, Volume2 } from "lucide-react";
import { DataClassificationBadge, SectionCard, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi, normalizeBackendUrl } from "@/lib/api-client";
import { CORE_LANGUAGES, getUiCopy } from "@/lib/i18n";
import { localDb } from "@/lib/indexed-db";
import { ensureBrowserModelLoaded, getBrowserModelStatus } from "@/lib/onnx-crop-doctor";
import { speakText } from "@/lib/speech";
import type { LanguageInfo, ReadinessResponse, ServerBookmarkItem, ServerSearchHistoryItem } from "@/lib/types";

export default function ProfilePage() {
  const { prefs, updatePrefsLocal, syncNow, pendingSyncCount, refreshConnectivity, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);

  const [fullName, setFullName] = useState(prefs.fullName);
  const [district, setDistrict] = useState(prefs.district);
  const [stateVal, setStateVal] = useState(prefs.state);
  const [primaryCrop, setPrimaryCrop] = useState(prefs.primaryCrop);
  const [soil, setSoil] = useState(prefs.soilType);
  const [method, setMethod] = useState(prefs.irrigationMethod);
  const [autoSpeak, setAutoSpeak] = useState(prefs.autoSpeakResponses);
  const [voiceSpeed, setVoiceSpeed] = useState(prefs.voiceSpeed);
  const [voiceId, setVoiceId] = useState(prefs.voiceId);
  const [voiceVolume, setVoiceVolume] = useState(prefs.voiceVolume);
  const [autoDetectLang, setAutoDetectLang] = useState(prefs.autoDetectLanguage);
  const [continuousConv, setContinuousConv] = useState(prefs.continuousConversation);
  const [assistantMode, setAssistantMode] = useState(prefs.assistantMode);
  const [responseStyle, setResponseStyle] = useState(prefs.responseStyle);

  const [phone, setPhone] = useState(prefs.phoneNumber);
  const [pin, setPin] = useState("");
  const [emailInput, setEmailInput] = useState(prefs.email);
  const [otpInput, setOtpInput] = useState("");
  const [backendUrl, setBackendUrl] = useState(prefs.backendBaseUrl);

  const [remoteLanguages, setRemoteLanguages] = useState<LanguageInfo[]>([]);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [diagError, setDiagError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [serverBookmarks, setServerBookmarks] = useState<ServerBookmarkItem[]>([]);
  const [serverSearches, setServerSearches] = useState<ServerSearchHistoryItem[]>([]);

  useEffect(() => {
    setFullName(prefs.fullName);
    setDistrict(prefs.district);
    setStateVal(prefs.state);
    setPrimaryCrop(prefs.primaryCrop);
    setSoil(prefs.soilType);
    setMethod(prefs.irrigationMethod);
    setAutoSpeak(prefs.autoSpeakResponses);
    setVoiceSpeed(prefs.voiceSpeed);
    setVoiceId(prefs.voiceId);
    setVoiceVolume(prefs.voiceVolume);
    setAutoDetectLang(prefs.autoDetectLanguage);
    setContinuousConv(prefs.continuousConversation);
    setAssistantMode(prefs.assistantMode);
    setResponseStyle(prefs.responseStyle);
    setPhone(prefs.phoneNumber);
    setEmailInput(prefs.email);
    setBackendUrl(prefs.backendBaseUrl);
  }, [prefs]);

  useEffect(() => {
    agriApi.getLanguages().then(setRemoteLanguages).catch(() => undefined);
    ensureBrowserModelLoaded().catch(() => undefined);
  }, []);

  useEffect(() => {
    if (prefs.authToken) {
      agriApi.syncBookmarksFromServer().then(setServerBookmarks).catch(() => undefined);
      agriApi.getSearchHistory().then(setServerSearches).catch(() => undefined);
    } else {
      setServerBookmarks([]);
      setServerSearches([]);
    }
  }, [prefs.authToken]);

  const runDiagnostics = async () => {
    setDiagError(null);
    try {
      const r = await agriApi.checkHealthReady();
      setReadiness(r);
      await refreshConnectivity();
      showToast("Diagnostics refreshed.", "success");
    } catch (err) {
      setReadiness(null);
      setDiagError(err instanceof Error ? err.message : "Backend unreachable.");
    }
  };

  const modelStat = getBrowserModelStatus();

  return (
    <div className="space-y-4">
      <SectionCard>
        <h1 className="text-lg font-bold">{copy.profileTitle}</h1>
        <p className="text-xs text-[var(--text-secondary)]">
          Manage language, theme, farm profile, authentication, offline cache, and live server diagnostics.
        </p>
      </SectionCard>

      {/* Theme & Language */}
      <SectionCard>
        <h2 className="text-sm font-bold">Theme & Language</h2>
        <div className="mt-2.5 flex flex-wrap gap-2">
          {(["system", "light", "dark"] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => updatePrefsLocal({ themeMode: m })}
              className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold ${
                prefs.themeMode === m ? "bg-emerald-800 text-white" : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
            >
              {m === "dark" ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
              <span className="capitalize">{m} Theme</span>
            </button>
          ))}
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {CORE_LANGUAGES.map((l) => (
            <button
              key={l.code}
              type="button"
              onClick={async () => {
                await updatePrefsLocal({ preferredLanguage: l.code });
                await agriApi.updateProfile({ preferred_language: l.code });
                showToast(`Language set to ${l.nativeName}.`, "success");
              }}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                prefs.preferredLanguage === l.code
                  ? "bg-emerald-800 text-white"
                  : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
            >
              {l.nativeName} ({l.englishName})
            </button>
          ))}
        </div>
        {remoteLanguages.length > 0 && (
          <p className="mt-2 text-[11px] text-[var(--text-secondary)]">
            Backend language registry connected: {remoteLanguages.length} languages available.
          </p>
        )}
      </SectionCard>

      {/* Farm & Voice Profile */}
      <SectionCard>
        <h2 className="text-sm font-bold">Farmer & Field Details</h2>
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          <input value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Full Name" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          <input value={district} onChange={(e) => setDistrict(e.target.value)} placeholder="District / Village" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          <input value={stateVal} onChange={(e) => setStateVal(e.target.value)} placeholder="State" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          <input value={primaryCrop} onChange={(e) => setPrimaryCrop(e.target.value)} placeholder="Primary Crop" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          <input value={soil} onChange={(e) => setSoil(e.target.value)} placeholder="Soil Type" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          <input value={method} onChange={(e) => setMethod(e.target.value)} placeholder="Irrigation Method" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
        </div>

        <div className="mt-3 space-y-2.5 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold">Female Voice Companion Settings</span>
            <button
              type="button"
              onClick={() => {
                const msg =
                  voiceId === "vani_warm_te"
                    ? "Hi! ఎలా ఉన్నారు? ఈరోజు మీకు నేను ఏ విధంగా సహాయం చేయగలను?"
                    : voiceId === "ananya_hi"
                      ? "नमस्ते! मैं आपकी किस तरह मदद कर सकती हूँ?"
                      : "Hi there! Let us check your question step by step.";
                void speakText(msg, {
                  languageCode: voiceId === "vani_warm_te" ? "te" : voiceId === "ananya_hi" ? "hi" : "en",
                  voiceId,
                  rate: voiceSpeed,
                  volume: voiceVolume,
                });
              }}
              className="inline-flex items-center gap-1 rounded-xl bg-[var(--accent-primary)] px-2.5 py-1 font-semibold text-white"
            >
              <Volume2 className="h-3.5 w-3.5" />
              Test Voice
            </button>
          </div>

          <div className="grid gap-2 sm:grid-cols-3">
            <select
              value={voiceId}
              onChange={(e) => setVoiceId(e.target.value)}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
            >
              <option value="vani_warm_te">Vani — Warm Telugu/Tenglish (Female)</option>
              <option value="kavya_clear_en">Kavya — Clear Indian English (Female)</option>
              <option value="ananya_hi">Ananya — Calm Hindi (Female)</option>
            </select>
            <select
              value={assistantMode}
              onChange={(e) => setAssistantMode(e.target.value as "auto" | "agriculture" | "general")}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
            >
              <option value="auto">Smart Auto Mode</option>
              <option value="agriculture">Agriculture & Mandi Specialist</option>
              <option value="general">General Knowledge Companion</option>
            </select>
            <select
              value={responseStyle}
              onChange={(e) => setResponseStyle(e.target.value as "short" | "balanced" | "detailed")}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
            >
              <option value="short">Short Voice Replies</option>
              <option value="balanced">Balanced Warm Replies</option>
              <option value="detailed">Detailed Step-by-Step</option>
            </select>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            <label className="space-y-1">
              <span>Speed ({voiceSpeed.toFixed(2)}x)</span>
              <input
                type="range"
                min="0.7"
                max="1.3"
                step="0.05"
                value={voiceSpeed}
                onChange={(e) => setVoiceSpeed(Number(e.target.value))}
                className="w-full"
              />
            </label>
            <label className="space-y-1">
              <span>Volume ({Math.round(voiceVolume * 100)}%)</span>
              <input
                type="range"
                min="0.1"
                max="1"
                step="0.05"
                value={voiceVolume}
                onChange={(e) => setVoiceVolume(Number(e.target.value))}
                className="w-full"
              />
            </label>
          </div>

          <div className="flex flex-wrap gap-3">
            <label className="inline-flex items-center gap-2 font-medium">
              <input type="checkbox" checked={autoSpeak} onChange={(e) => setAutoSpeak(e.target.checked)} />
              Auto-speak replies
            </label>
            <label className="inline-flex items-center gap-2 font-medium">
              <input type="checkbox" checked={autoDetectLang} onChange={(e) => setAutoDetectLang(e.target.checked)} />
              Auto-detect spoken language
            </label>
            <label className="inline-flex items-center gap-2 font-medium">
              <input type="checkbox" checked={continuousConv} onChange={(e) => setContinuousConv(e.target.checked)} />
              Continuous voice conversation
            </label>
          </div>
        </div>

        <button
          type="button"
          onClick={async () => {
            await updatePrefsLocal({
              fullName,
              district,
              state: stateVal,
              primaryCrop,
              soilType: soil,
              irrigationMethod: method,
              autoSpeakResponses: autoSpeak,
              voiceSpeed,
              voiceId,
              voiceVolume,
              autoDetectLanguage: autoDetectLang,
              continuousConversation: continuousConv,
              assistantMode,
              responseStyle,
            });
            const res = await agriApi.updateProfile({
              full_name: fullName,
              district,
              state: stateVal,
              primary_crops: primaryCrop ? [primaryCrop] : [],
              soil_type: soil,
              irrigation_method: method,
              auto_speak_responses: autoSpeak,
              voice_speed: voiceSpeed,
            });
            showToast(res.message, res.synced ? "success" : "warning");
          }}
          className="mt-3 h-10 w-full rounded-2xl bg-emerald-800 text-xs font-bold text-white hover:bg-emerald-700"
        >
          Save Farm & Voice Profile
        </button>
      </SectionCard>

      {/* Account Authentication & Email OTP */}
      <SectionCard>
        <h2 className="text-sm font-bold">Farmer Account & Session</h2>
        <p className="mt-1 text-xs text-[var(--text-secondary)]">
          {prefs.authToken
            ? `Signed in (User #${prefs.userId}, Phone: ${prefs.phoneNumber || "Guest session"})`
            : "Not currently signed in to server."}
        </p>
        <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
          <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone Number (10 digits)" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          <input type="password" value={pin} onChange={(e) => setPin(e.target.value)} placeholder="4+ Digit PIN" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={async () => {
              if (phone.trim().length < 8 || pin.trim().length < 4) {
                showToast("Enter valid 8+ digit phone and 4+ digit PIN.", "error");
                return;
              }
              try {
                const u = await agriApi.registerOrLogin(phone, pin, fullName, prefs.preferredLanguage);
                await updatePrefsLocal(u);
                showToast("Signed in & synced profile.", "success");
              } catch (err) {
                showToast(err instanceof Error ? err.message : "Authentication failed.", "error");
              }
            }}
            className="rounded-full bg-emerald-800 px-4 py-2 text-xs font-bold text-white"
          >
            Register / Sign In
          </button>
          {prefs.authToken && (
            <button
              type="button"
              onClick={async () => {
                await updatePrefsLocal({ authToken: "", userId: 0 });
                showToast("Signed out cleanly.", "info");
              }}
              className="inline-flex items-center gap-1 rounded-full border border-[var(--border-subtle)] px-4 py-2 text-xs font-bold"
            >
              <LogOut className="h-3.5 w-3.5" /> Log Out
            </button>
          )}
        </div>

        <div className="mt-3 border-t border-[var(--border-subtle)] pt-3">
          <p className="text-xs font-semibold">Email Verification / OTP Sign-In</p>
          <div className="mt-1.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
            <input value={emailInput} onChange={(e) => setEmailInput(e.target.value)} placeholder="farmer@email.com" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
            <input value={otpInput} onChange={(e) => setOtpInput(e.target.value)} placeholder="6-digit OTP code" className="rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs" />
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={async () => {
                try {
                  const res = await agriApi.requestEmailVerification(emailInput);
                  showToast(res.message, "info");
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Email OTP request failed.", "error");
                }
              }}
              className="rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold"
            >
              Request Verification OTP
            </button>
            <button
              type="button"
              onClick={async () => {
                try {
                  const res = await agriApi.verifyEmailOtp(emailInput, otpInput);
                  await updatePrefsLocal({ email: emailInput, emailVerified: Boolean(res.email_verified) });
                  showToast(res.message, "success");
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "OTP verification failed.", "error");
                }
              }}
              className="rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-semibold"
            >
              Verify OTP
            </button>
          </div>
        </div>
      </SectionCard>

      {/* Server Connection, Offline Storage & Diagnostics */}
      <SectionCard>
        <div className="flex items-center justify-between">
          <h2 className="inline-flex items-center gap-1.5 text-sm font-bold">
            <Server className="h-4 w-4 text-emerald-700" /> Backend Server & Diagnostics
          </h2>
          <button
            type="button"
            onClick={runDiagnostics}
            className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-3 py-1 text-xs font-bold"
          >
            <Activity className="h-3.5 w-3.5" /> Check Live
          </button>
        </div>

        <div className="mt-2.5 flex gap-2">
          <input
            value={backendUrl}
            onChange={(e) => setBackendUrl(e.target.value)}
            placeholder="http://127.0.0.1:8000"
            className="flex-1 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-2 text-xs"
          />
          <button
            type="button"
            onClick={async () => {
              try {
                const clean = normalizeBackendUrl(backendUrl);
                await updatePrefsLocal({ backendBaseUrl: clean, authToken: "" });
                setBackendUrl(clean);
                await runDiagnostics();
              } catch (err) {
                showToast(err instanceof Error ? err.message : "Invalid URL.", "error");
              }
            }}
            className="rounded-2xl bg-emerald-800 px-4 text-xs font-bold text-white"
          >
            Save URL
          </button>
        </div>

        <div className="mt-3 space-y-1.5 rounded-2xl bg-[var(--bg-muted)] p-3 text-xs">
          <p className="flex items-center justify-between">
            <span>Browser ONNX Crop Doctor:</span>
            <span className="font-bold">
              {modelStat.modelLoaded ? `Ready (${modelStat.numClasses} classes)` : modelStat.loadError || "Lazy-loads on scan"}
            </span>
          </p>
          <p className="flex items-center justify-between">
            <span>Pending Offline Sync Queue:</span>
            <span className="font-bold">{pendingSyncCount} item(s)</span>
          </p>
          {readiness && (
            <>
              <p className="flex items-center justify-between">
                <span>FastAPI + Database ({readiness.database_backend}):</span>
                <span className="inline-flex items-center gap-1 font-bold text-emerald-700 dark:text-emerald-300">
                  <CheckCircle2 className="h-3.5 w-3.5" /> {readiness.checks.database}
                </span>
              </p>
              <p className="flex items-center justify-between">
                <span>Mandi Feed / Weather / AI:</span>
                <span className="font-semibold">
                  {readiness.checks.market_provider} / {readiness.checks.weather_provider} / {readiness.checks.ai_provider}
                </span>
              </p>
            </>
          )}
        </div>
        {diagError && (
          <div className="mt-2">
            <StatusNotice text={diagError} tone="error" />
          </div>
        )}

        <div className="mt-3 flex flex-wrap gap-2">
          <Link
            href="/diagnostics"
            className="inline-flex items-center gap-1.5 rounded-full bg-emerald-800 px-3.5 py-1.5 text-xs font-bold text-white"
          >
            <Activity className="h-3.5 w-3.5" /> Open Live Data Source Monitor
          </Link>
          <button
            type="button"
            onClick={async () => {
              const count = await syncNow();
              if (count === 0) showToast("All local changes already synced.", "info");
            }}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] px-3.5 py-1.5 text-xs font-semibold"
          >
            <Database className="h-3.5 w-3.5" /> Sync Pending Queue
          </button>
          <button
            type="button"
            onClick={async () => {
              await localDb.clearCachedDataOnly();
              showToast("Cleared cached Weather, Mandi & Knowledge records.", "success");
            }}
            className="rounded-full border border-[var(--border-subtle)] px-3.5 py-1.5 text-xs font-semibold"
          >
            Clear Offline Cache
          </button>
        </div>
      </SectionCard>

      {/* Saved Bookmarks & MySQL Search History */}
      <SectionCard>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="inline-flex items-center gap-1.5 text-sm font-bold">
            <Bookmark className="h-4 w-4 text-emerald-700" /> Saved Bookmarks & Search History (MySQL)
          </h2>
          <DataClassificationBadge classification={prefs.authToken ? "USER-PROVIDED DATA" : "UNAVAILABLE"} />
        </div>
        {!prefs.authToken ? (
          <p className="mt-2 text-xs text-[var(--text-secondary)]">
            Sign in above to persist and inspect server-side MySQL bookmarks, saved crops, and Mandi/Weather search history.
          </p>
        ) : (
          <div className="mt-3 space-y-3 text-xs">
            <div>
              <p className="font-bold">Synced Bookmarks ({serverBookmarks.length})</p>
              {serverBookmarks.length === 0 ? (
                <p className="text-[var(--text-secondary)]">No bookmarks saved to MySQL yet.</p>
              ) : (
                <ul className="mt-1 space-y-1">
                  {serverBookmarks.slice(0, 6).map((b) => (
                    <li key={b.id} className="rounded-xl bg-[var(--bg-muted)] px-2.5 py-1.5">
                      [{b.item_kind}] {b.title}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <div className="flex items-center justify-between">
                <p className="inline-flex items-center gap-1 font-bold">
                  <History className="h-3.5 w-3.5" /> Recent Server Searches ({serverSearches.length})
                </p>
                {serverSearches.length > 0 && (
                  <button
                    type="button"
                    onClick={async () => {
                      await agriApi.clearSearchHistory();
                      setServerSearches([]);
                      showToast("Search history cleared from database.", "success");
                    }}
                    className="text-[11px] font-bold text-red-600"
                  >
                    Clear History
                  </button>
                )}
              </div>
              {serverSearches.length === 0 ? (
                <p className="text-[var(--text-secondary)]">No searches logged yet.</p>
              ) : (
                <ul className="mt-1 space-y-1">
                  {serverSearches.slice(0, 6).map((s) => (
                    <li key={s.id} className="rounded-xl bg-[var(--bg-muted)] px-2.5 py-1.5">
                      [{s.feature}] {s.query_text} • {s.created_at.slice(0, 16).replace("T", " ")}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </SectionCard>

      {/* Privacy & Destructive Account Deletion */}
      <SectionCard>
        <h2 className="text-sm font-bold">Privacy & Account Control</h2>
        <p className="mt-1 text-xs text-[var(--text-secondary)]">
          Browser ONNX scans can run entirely offline without uploading photos. You can permanently delete your server & local account data below.
        </p>
        <button
          type="button"
          onClick={() => setConfirmDelete(true)}
          className="mt-3 inline-flex items-center gap-1.5 rounded-full border border-red-400/50 px-4 py-2 text-xs font-bold text-red-600"
        >
          <Trash2 className="h-3.5 w-3.5" /> Delete My Account & Data
        </button>

        {confirmDelete && (
          <div className="mt-3 rounded-2xl border border-red-400/50 bg-red-500/10 p-3 text-xs">
            <p className="font-bold">Confirm Permanent Account Deletion</p>
            <p className="mt-1 text-[var(--text-secondary)]">
              This deletes your profile, history, alerts, and local IndexedDB data permanently.
            </p>
            <div className="mt-2.5 flex gap-2">
              <button
                type="button"
                onClick={async () => {
                  try {
                    await agriApi.deleteAccount();
                    setConfirmDelete(false);
                    showToast("Account and local records deleted.", "success");
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Could not delete remote account while offline.", "error");
                  }
                }}
                className="rounded-full bg-red-600 px-4 py-1.5 font-bold text-white"
              >
                Delete Permanently
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(false)}
                className="rounded-full border border-[var(--border-subtle)] px-4 py-1.5 font-bold"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </SectionCard>
    </div>
  );
}
