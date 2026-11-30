"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  FileText,
  Languages,
  Loader2,
  Mic,
  MicOff,
  Pause,
  Play,
  Radio,
  Send,
  SlidersHorizontal,
  Sparkles,
  Square,
  Trash2,
  Volume2,
} from "lucide-react";
import {
  DataClassificationBadge,
  SectionCard,
  StatusNotice,
} from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { getUiCopy } from "@/lib/i18n";
import { localDb } from "@/lib/indexed-db";
import {
  bcp47ForLanguage,
  inspectAvailableFemaleVoices,
  pauseSpeaking,
  resumeSpeaking,
  speakText,
  startAudioClipRecording,
  startListening,
  stopListening,
  stopSpeaking,
  getSpeechCapabilities,
  type VoiceState,
} from "@/lib/speech";
import type {
  AssistantAskResponse,
  ConversationMessageItem,
  DataClassification,
  VoiceProfileItem,
} from "@/lib/types";

const FALLBACK_VOICES: VoiceProfileItem[] = [
  {
    voice_id: "vani_warm_te",
    display_name: "Vani — Warm Telugu & Tenglish",
    language_code: "te",
    bcp47_locale: "te-IN",
    gender: "female",
    accent: "Telangana / Andhra Indian Female",
    tone_description: "Warm, calm, conversational Telugu and natural English mix.",
    default_pace: 0.94,
    sample_greeting: "Hi! ఎలా ఉన్నారు? ఈరోజు మీకు నేను ఏ విధంగా సహాయం చేయగలను?",
  },
  {
    voice_id: "kavya_clear_en",
    display_name: "Kavya — Clear Indian English",
    language_code: "en",
    bcp47_locale: "en-IN",
    gender: "female",
    accent: "Neutral Indian English Female",
    tone_description: "Friendly, articulate, warm companion tone for science, tech, and farming.",
    default_pace: 0.97,
    sample_greeting: "Hi there! Tell me what is on your mind and we will work through it step by step.",
  },
  {
    voice_id: "ananya_hi",
    display_name: "Ananya — Calm Hindi Companion",
    language_code: "hi",
    bcp47_locale: "hi-IN",
    gender: "female",
    accent: "Standard Indian Hindi Female",
    tone_description: "Soft, reassuring Hindi female voice for clear guidance.",
    default_pace: 0.95,
    sample_greeting: "नमस्ते! मैं आपकी किस तरह मदद कर सकती हूँ?",
  },
];

const SUGGESTED_PROMPTS = [
  {
    label: "వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?",
    mode: "agriculture" as const,
  },
  {
    label: "वारंगल मंडी में कपास का भाव क्या है?",
    mode: "agriculture" as const,
  },
  {
    label: "What is the cotton price in Warangal market?",
    mode: "agriculture" as const,
  },
  {
    label: "నా వరి ఆకులు పసుపు రంగులోకి మారుతున్నాయి",
    mode: "agriculture" as const,
  },
  {
    label: "Eroju Warangal cotton mandi price entha?",
    mode: "agriculture" as const,
  },
  {
    label: "My paddy leaves are turning yellow",
    mode: "agriculture" as const,
  },
];

function formatVoiceStateLabel(state: VoiceState, paused: boolean): {
  title: string;
  subtitle: string;
  badgeColor: string;
} {
  if (paused && state === "SPEAKING") {
    return {
      title: "Paused",
      subtitle: "Playback paused. Tap Resume or Interrupt to speak.",
      badgeColor: "bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/30",
    };
  }
  switch (state) {
    case "LISTENING":
      return {
        title: "Listening...",
        subtitle: "Speak naturally in Telugu, English, Hindi, or Tenglish.",
        badgeColor: "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300 border-emerald-500/40",
      };
    case "PROCESSING":
      return {
        title: "Thinking...",
        subtitle: "Groundings tools, agronomic checks & AI reasoning active.",
        badgeColor: "bg-sky-500/15 text-sky-800 dark:text-sky-300 border-sky-500/40",
      };
    case "SPEAKING":
      return {
        title: "Vani Speaking",
        subtitle: "Tap the orb anytime to interrupt (barge-in) and ask a follow-up.",
        badgeColor: "bg-violet-500/15 text-violet-800 dark:text-violet-300 border-violet-500/40",
      };
    case "INTERRUPTED":
      return {
        title: "Interrupted",
        subtitle: "Playback stopped cleanly. Ready for your next question.",
        badgeColor: "bg-amber-500/15 text-amber-800 dark:text-amber-300 border-amber-500/40",
      };
    case "ERROR":
      return {
        title: "Mic Notice",
        subtitle: "Voice capture had an issue — retry, record clip, or type below.",
        badgeColor: "bg-red-500/15 text-red-700 dark:text-red-300 border-red-500/40",
      };
    default:
      return {
        title: "Ready to Talk",
        subtitle: "Tap the glowing voice orb to talk with Vani.",
        badgeColor: "bg-[var(--bg-muted)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
      };
  }
}

export default function AssistantPage() {
  const { prefs, updatePrefsLocal, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);

  const [sessionId, setSessionId] = useState("default_session");
  const [messages, setMessages] = useState<ConversationMessageItem[]>([]);
  const [input, setInput] = useState("");
  const [voiceState, setVoiceState] = useState<VoiceState>("IDLE");
  const [paused, setPaused] = useState(false);
  const [interimText, setInterimText] = useState("");
  const [streamingAnswer, setStreamingAnswer] = useState("");
  const [activeVoiceEngineLabel, setActiveVoiceEngineLabel] = useState<string>("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const [showStudio, setShowStudio] = useState(false);

  const [voiceProfiles, setVoiceProfiles] = useState<VoiceProfileItem[]>(FALLBACK_VOICES);
  const [browserVoiceReport, setBrowserVoiceReport] = useState<{
    totalVoices: number;
    teluguVoice: string | null;
    englishIndiaVoice: string | null;
    hindiVoice: string | null;
  } | null>(null);
  const [caps, setCaps] = useState({
    hasSpeechRecognition: false,
    hasSpeechSynthesis: false,
    hasMediaRecorder: false,
  });

  const [recordingClip, setRecordingClip] = useState(false);
  const [summaryText, setSummaryText] = useState<string | null>(null);
  const [summarizing, setSummarizing] = useState(false);

  // Assistant-specific UI language mode ("auto" respects auto-detection, or manual override)
  const [voiceLangMode, setVoiceLangMode] = useState<"auto" | "te" | "en" | "hi">(
    prefs.autoDetectLanguage ? "auto" : ((prefs.preferredLanguage as "te" | "en" | "hi") || "te")
  );
  const [lastResponseMeta, setLastResponseMeta] = useState<Partial<AssistantAskResponse> | null>(null);

  const listEndRef = useRef<HTMLDivElement | null>(null);
  const stopRecRef = useRef<(() => void) | null>(null);
  const clipRecorderRef = useRef<{ stop: () => Promise<Blob>; cancel: () => void } | null>(null);
  const streamAbortRef = useRef<AbortController | null>(null);
  const autoQueryFiredRef = useRef(false);
  const messagesRef = useRef<ConversationMessageItem[]>([]);
  messagesRef.current = messages;

  const selectedProfile = useMemo(
    () =>
      voiceProfiles.find((v) => v.voice_id === prefs.voiceId) || voiceProfiles[0] || FALLBACK_VOICES[0],
    [voiceProfiles, prefs.voiceId]
  );

  // Sync voiceLangMode with autoDetectLanguage preference
  useEffect(() => {
    setVoiceLangMode(
      prefs.autoDetectLanguage ? "auto" : ((prefs.preferredLanguage as "te" | "en" | "hi") || "te")
    );
  }, [prefs.autoDetectLanguage, prefs.preferredLanguage]);

  // Initialize capabilities, female browser voices, server voice profiles, and local history
  useEffect(() => {
    setCaps(getSpeechCapabilities());
    void inspectAvailableFemaleVoices().then(setBrowserVoiceReport);
    void agriApi
      .getVoiceProfiles()
      .then((list) => {
        if (list.length > 0) setVoiceProfiles(list);
      })
      .catch(() => {
        // Offline fallback voices remain ready
      });

    let cancelled = false;
    (async () => {
      const local = await localDb.getConversations();
      if (!cancelled && local.length > 0) {
        setMessages(local.slice(-60));
        setSessionId(local[local.length - 1].session_id || "default_session");
      } else {
        setSessionId(`web_${Date.now()}`);
      }
      if (prefs.authToken) {
        try {
          const remote = await agriApi.getAssistantHistory(60);
          if (!cancelled && remote.length > 0) {
            setMessages(remote);
          }
        } catch {
          // Use IndexedDB cache gracefully when offline
        }
      }
    })();

    return () => {
      cancelled = true;
      stopRecRef.current?.();
      clipRecorderRef.current?.cancel();
      streamAbortRef.current?.abort();
      stopSpeaking();
    };
  }, [prefs.authToken]);

  useEffect(() => {
    listEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length, streamingAnswer, interimText]);

  const speakResponseText = useCallback(
    (text: string, langCode: string, allowAutoListenNext: boolean) => {
      if (!caps.hasSpeechSynthesis && !navigator.onLine) {
        setVoiceState("IDLE");
        return;
      }
      setPaused(false);
      void speakText(text, {
        languageCode: langCode,
        voiceId: prefs.voiceId || "vani_warm_te",
        rate: prefs.voiceSpeed || selectedProfile.default_pace || 0.96,
        volume: prefs.voiceVolume ?? 1.0,
        onStart: (label) => {
          setActiveVoiceEngineLabel(label);
          setVoiceState("SPEAKING");
        },
        onEnd: () => {
          setPaused(false);
          setVoiceState((cur) => (cur === "INTERRUPTED" ? "INTERRUPTED" : "IDLE"));
          if (allowAutoListenNext && prefs.continuousConversation && caps.hasSpeechRecognition) {
            setTimeout(() => {
              beginVoiceListening();
            }, 320);
          }
        },
        onError: (reason) => {
          setPaused(false);
          setVoiceState("IDLE");
          setErrorMsg(reason);
        },
      });
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [caps.hasSpeechSynthesis, caps.hasSpeechRecognition, prefs.voiceId, prefs.voiceSpeed, prefs.voiceVolume, prefs.continuousConversation, selectedProfile.default_pace]
  );

  const submitQuestion = useCallback(
    async (
      rawText: string,
      mode: "voice" | "text",
      overrideAssistantMode?: "auto" | "agriculture" | "general"
    ) => {
      const q = rawText.trim();
      if (!q || voiceState === "PROCESSING") return;

      stopSpeaking();
      setErrorMsg(null);
      setInput("");
      setInterimText("");
      setStreamingAnswer("");
      setSummaryText(null);
      setVoiceState("PROCESSING");

      const nowIso = new Date().toISOString();
      const tempUserMsg: ConversationMessageItem = {
        id: `temp_u_${Date.now()}`,
        session_id: sessionId,
        role: "user",
        language_code: voiceLangMode,
        message_text: q,
        input_mode: mode,
        follow_up_questions: [],
        created_at: nowIso,
      };
      setMessages((prev) => [...prev, tempUserMsg]);

      const historyForGuest = messagesRef.current
        .slice(-10)
        .map((m) => ({ role: m.role, message_text: m.message_text }));

      streamAbortRef.current?.abort();
      const abortCtrl = new AbortController();
      streamAbortRef.current = abortCtrl;

      try {
        const outcome = await agriApi.askAssistantStream(q, voiceLangMode, sessionId, mode, {
          assistantMode: overrideAssistantMode || prefs.assistantMode || "auto",
          responseStyle: prefs.responseStyle || "balanced",
          clientHistory: historyForGuest,
          signal: abortCtrl.signal,
          onChunk: (_chunk, acc) => {
            setStreamingAnswer(acc);
          },
        });

        setStreamingAnswer("");
        setLastResponseMeta(outcome.data);
        setSessionId(outcome.data.session_id || sessionId);

        const botMsg: ConversationMessageItem = {
          id: `a_${Date.now()}`,
          session_id: outcome.data.session_id,
          role: "assistant",
          language_code: outcome.data.detected_language || outcome.data.language_code,
          message_text: outcome.data.answer_text,
          input_mode: mode,
          intent: outcome.data.intent,
          follow_up_questions: outcome.data.follow_up_questions,
          confidence_note: outcome.data.confidence_note,
          data_classification: outcome.data.data_classification || null,
          mandi_results: outcome.data.mandi_results || [],
          mandi_meta: outcome.data.mandi_meta || null,
          created_at: outcome.data.created_at,
        };
        setMessages((prev) => [...prev, botMsg]);

        if (outcome.fromCache && outcome.cacheNotice) {
          showToast(outcome.cacheNotice, "info");
        }

        const spokenLang =
          outcome.data.detected_language || outcome.data.language_code || prefs.preferredLanguage || "en";
        if (prefs.autoSpeakResponses) {
          speakResponseText(outcome.data.answer_text, spokenLang, mode === "voice");
        } else {
          setVoiceState("IDLE");
        }
      } catch (err) {
        setStreamingAnswer("");
        if (err instanceof DOMException && err.name === "AbortError") {
          setVoiceState("INTERRUPTED");
          return;
        }
        setVoiceState("ERROR");
        setErrorMsg(
          err instanceof Error
            ? err.message
            : "Assistant could not answer right now. Check connection or try again."
        );
      }
    },
    [
      voiceState,
      sessionId,
      voiceLangMode,
      prefs.assistantMode,
      prefs.responseStyle,
      prefs.autoSpeakResponses,
      prefs.preferredLanguage,
      showToast,
      speakResponseText,
    ]
  );

  // Check URL ?question= deep link once on mount
  useEffect(() => {
    if (autoQueryFiredRef.current || typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const q = params.get("question");
    if (q && q.trim()) {
      autoQueryFiredRef.current = true;
      void submitQuestion(q, "text");
    }
  }, [submitQuestion]);

  const beginVoiceListening = useCallback(() => {
    stopSpeaking();
    stopRecRef.current?.();
    setErrorMsg(null);
    setInterimText("");

    const recogLang =
      voiceLangMode === "auto"
        ? bcp47ForLanguage(prefs.preferredLanguage || "en", "en-IN")
        : bcp47ForLanguage(voiceLangMode, "en-IN");

    stopRecRef.current = startListening({
      languageCode: recogLang,
      onStart: () => setVoiceState("LISTENING"),
      onInterim: (txt) => setInterimText(txt),
      onFinal: (finalText) => {
        setInterimText("");
        void submitQuestion(finalText, "voice");
      },
      onError: (friendly) => {
        setInterimText("");
        setVoiceState("ERROR");
        setErrorMsg(friendly);
      },
      onEnd: () => {
        setVoiceState((cur) => (cur === "LISTENING" ? "IDLE" : cur));
      },
    });
  }, [voiceLangMode, prefs.preferredLanguage, submitQuestion]);

  function handleMainOrbClick() {
    if (voiceState === "PROCESSING") {
      // Cancel in-flight processing gracefully (barge-in interrupt)
      streamAbortRef.current?.abort();
      setStreamingAnswer("");
      setVoiceState("INTERRUPTED");
      return;
    }
    if (voiceState === "SPEAKING") {
      // True Barge-In: stop Vani mid-sentence and immediately listen to the user
      stopSpeaking();
      setPaused(false);
      setVoiceState("INTERRUPTED");
      setTimeout(() => beginVoiceListening(), 120);
      return;
    }
    if (voiceState === "LISTENING") {
      stopRecRef.current?.();
      stopListening();
      setVoiceState("IDLE");
      return;
    }
    beginVoiceListening();
  }

  async function handleToggleClipRecording() {
    if (recordingClip && clipRecorderRef.current) {
      setRecordingClip(false);
      setVoiceState("PROCESSING");
      try {
        const blob = await clipRecorderRef.current.stop();
        clipRecorderRef.current = null;
        const lang = voiceLangMode === "auto" ? prefs.preferredLanguage || "te" : voiceLangMode;
        const tr = await agriApi.transcribeVoiceAudio(blob, lang);
        if (tr.is_available && tr.transcript.trim()) {
          await submitQuestion(tr.transcript.trim(), "voice");
        } else {
          setVoiceState("ERROR");
          setErrorMsg(
            "Server speech transcription needs SARVAM_API_KEY or OPENAI_API_KEY in backend .env. Use the browser mic button or type below."
          );
        }
      } catch (err) {
        setVoiceState("ERROR");
        setErrorMsg(err instanceof Error ? err.message : "Could not transcribe voice clip.");
      }
      return;
    }

    try {
      stopSpeaking();
      const rec = await startAudioClipRecording();
      clipRecorderRef.current = rec;
      setRecordingClip(true);
      setVoiceState("LISTENING");
      setErrorMsg(null);
    } catch (err) {
      setVoiceState("ERROR");
      setErrorMsg(
        err instanceof Error ? err.message : "Microphone access failed for clip recording."
      );
    }
  }

  async function handleSummarize() {
    setSummarizing(true);
    try {
      const lang =
        voiceLangMode === "auto" ? prefs.preferredLanguage || "en" : voiceLangMode;
      const res = await agriApi.summarizeAssistant(sessionId, lang);
      setSummaryText(res.summary);
    } catch {
      const recent = messagesRef.current.slice(-4);
      if (recent.length === 0) {
        setSummaryText("No messages in this conversation yet.");
      } else {
        setSummaryText(
          `Offline summary (${recent.length} recent turns): ${recent
            .filter((m) => m.role === "user")
            .map((m) => m.message_text.slice(0, 60))
            .join("; ")}`
        );
      }
    } finally {
      setSummarizing(false);
    }
  }

  function handleTestVoice() {
    const sampleLang = selectedProfile.language_code || "en";
    speakResponseText(selectedProfile.sample_greeting, sampleLang, false);
  }

  const stateUi = formatVoiceStateLabel(voiceState, paused);

  return (
    <div className="space-y-4">
      {/* Hero Interactive Female Voice Orb Console */}
      <SectionCard className="relative overflow-hidden border-[var(--border-subtle)] bg-gradient-to-br from-[var(--bg-card)] via-[var(--bg-card)] to-[var(--bg-muted)]">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--border-subtle)]">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-600/15 text-emerald-700 dark:text-emerald-300">
              <Sparkles className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-base font-bold leading-tight text-[var(--text-primary)]">
                Vani — AgriVoice AI Companion
              </h1>
              <p className="text-xs text-[var(--text-secondary)]">
                {selectedProfile.display_name} • {voiceLangMode === "auto" ? "Auto Telugu/English/Hindi" : voiceLangMode.toUpperCase()} • {prefs.assistantMode.toUpperCase()}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowStudio((v) => !v)}
              aria-expanded={showStudio}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-1.5 text-xs font-semibold hover:bg-[var(--bg-muted)]"
            >
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Voice Settings
            </button>
            <button
              type="button"
              onClick={handleSummarize}
              disabled={summarizing || messages.length === 0}
              className="inline-flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-1.5 text-xs font-semibold disabled:opacity-45"
            >
              <FileText className="h-3.5 w-3.5" />
              {summarizing ? "Summarizing..." : "Summarize"}
            </button>
            {messages.length > 0 && !confirmClear && (
              <button
                type="button"
                onClick={() => setConfirmClear(true)}
                className="inline-flex items-center gap-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-1.5 text-xs font-semibold text-red-600 dark:text-red-400"
              >
                <Trash2 className="h-3.5 w-3.5" />
                {copy.clearHistory}
              </button>
            )}
          </div>
        </div>

        {/* Confirm Clear Strip */}
        {confirmClear && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-red-400/40 bg-red-500/10 px-3 py-2 text-xs">
            <span>Delete saved voice & text chat messages from this device and your account?</span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={async () => {
                  await agriApi.clearAssistantHistory();
                  setMessages([]);
                  setSummaryText(null);
                  setConfirmClear(false);
                  showToast("Conversation cleared.", "success");
                }}
                className="rounded-lg bg-red-600 px-3 py-1 font-semibold text-white"
              >
                Confirm Clear
              </button>
              <button
                type="button"
                onClick={() => setConfirmClear(false)}
                className="rounded-lg border border-[var(--border-subtle)] px-3 py-1"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {/* 1-Tap Accessible Language Selector Bar (Step 2) */}
        <div
          className="mt-3 flex flex-wrap items-center justify-center gap-2"
          role="group"
          aria-label="Select speaking language"
        >
          {[
            { code: "te" as const, label: "తెలుగు", voice: "vani_warm_te" },
            { code: "hi" as const, label: "हिन्दी", voice: "ananya_hi" },
            { code: "en" as const, label: "English", voice: "kavya_clear_en" },
            { code: "auto" as const, label: "Auto Detect", voice: prefs.voiceId || "vani_warm_te" },
          ].map((item) => {
            const active = voiceLangMode === item.code;
            return (
              <button
                key={item.code}
                type="button"
                onClick={() => {
                  setVoiceLangMode(item.code);
                  if (item.code === "auto") {
                    void updatePrefsLocal({ autoDetectLanguage: true });
                  } else {
                    void updatePrefsLocal({
                      autoDetectLanguage: false,
                      preferredLanguage: item.code,
                      voiceId: item.voice,
                    });
                  }
                }}
                className={`min-h-[40px] rounded-full px-4 py-1.5 text-xs font-bold transition ${
                  active
                    ? "bg-emerald-700 text-white shadow-sm"
                    : "border border-[var(--border-subtle)] bg-[var(--bg-app)] text-[var(--text-primary)] hover:bg-[var(--bg-muted)]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </div>

        {/* Voice Orb + Waveform Centerpiece */}
        <div className="mt-3 flex flex-col items-center justify-center gap-3 py-2 text-center">
          <span
            data-voice-state={voiceState}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${stateUi.badgeColor}`}
          >
            <Radio className="h-3.5 w-3.5" />
            {stateUi.title}
          </span>

          <div className="relative flex items-center justify-center">
            {voiceState === "LISTENING" && (
              <>
                <span className="mic-pulse absolute h-28 w-28 rounded-full bg-emerald-500/35" />
                <span className="mic-pulse absolute h-32 w-32 rounded-full bg-emerald-400/20" />
              </>
            )}
            {voiceState === "SPEAKING" && !paused && (
              <span className="mic-pulse absolute h-28 w-28 rounded-full bg-violet-500/30" />
            )}

            <button
              type="button"
              onClick={handleMainOrbClick}
              aria-label={
                voiceState === "SPEAKING"
                  ? "Interrupt Vani and speak"
                  : voiceState === "LISTENING"
                    ? "Stop listening"
                    : "Tap to speak with Vani"
              }
              className={`orb-breathe relative z-10 flex h-24 w-24 flex-col items-center justify-center rounded-full shadow-lg transition-all focus:outline-none focus:ring-4 focus:ring-emerald-500/30 ${
                voiceState === "LISTENING"
                  ? "bg-gradient-to-br from-emerald-500 to-teal-600 text-white"
                  : voiceState === "PROCESSING"
                    ? "bg-gradient-to-br from-sky-500 to-indigo-600 text-white"
                    : voiceState === "SPEAKING"
                      ? "bg-gradient-to-br from-violet-500 via-fuchsia-500 to-rose-500 text-white"
                      : voiceState === "INTERRUPTED"
                        ? "bg-gradient-to-br from-amber-500 to-orange-500 text-white"
                        : voiceState === "ERROR"
                          ? "bg-gradient-to-br from-rose-600 to-red-600 text-white"
                          : "bg-gradient-to-br from-[var(--accent-primary)] via-emerald-600 to-teal-500 text-white hover:scale-105"
              }`}
            >
              {voiceState === "PROCESSING" ? (
                <Loader2 className="h-8 w-8 animate-spin" />
              ) : voiceState === "SPEAKING" ? (
                <div className="flex h-8 items-center gap-1" aria-hidden="true">
                  <span className="orb-bar h-5 w-1.5 rounded-full bg-white" />
                  <span className="orb-bar h-8 w-1.5 rounded-full bg-white [animation-delay:0.15s]" />
                  <span className="orb-bar h-6 w-1.5 rounded-full bg-white [animation-delay:0.3s]" />
                  <span className="orb-bar h-8 w-1.5 rounded-full bg-white [animation-delay:0.45s]" />
                  <span className="orb-bar h-5 w-1.5 rounded-full bg-white [animation-delay:0.2s]" />
                </div>
              ) : voiceState === "LISTENING" ? (
                <MicOff className="h-8 w-8" />
              ) : (
                <Mic className="h-8 w-8" />
              )}
              <span className="mt-1 text-[10px] font-bold uppercase tracking-wider">
                {voiceState === "SPEAKING"
                  ? "Interrupt"
                  : voiceState === "LISTENING"
                    ? "Stop"
                    : voiceState === "PROCESSING"
                      ? "Cancel"
                      : "Speak"}
              </span>
            </button>
          </div>

          <p className="max-w-md text-xs text-[var(--text-secondary)]">{stateUi.subtitle}</p>

          {/* Audio Playback Controls (shown when speaking/paused) */}
          {voiceState === "SPEAKING" && (
            <div className="flex flex-wrap items-center justify-center gap-2">
              {paused ? (
                <button
                  type="button"
                  onClick={() => {
                    if (resumeSpeaking()) setPaused(false);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                >
                  <Play className="h-3.5 w-3.5" />
                  Resume
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    if (pauseSpeaking()) setPaused(true);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 py-1.5 text-xs font-semibold"
                >
                  <Pause className="h-3.5 w-3.5" />
                  Pause
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  stopSpeaking();
                  setPaused(false);
                  setVoiceState("IDLE");
                }}
                className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-3 py-1.5 text-xs font-semibold text-white"
              >
                <Square className="h-3.5 w-3.5" />
                Stop Voice
              </button>
            </div>
          )}

          {/* Fallback Audio Clip Recorder if Browser SpeechRecognition absent or desired */}
          {(!caps.hasSpeechRecognition || recordingClip) && caps.hasMediaRecorder && (
            <button
              type="button"
              onClick={handleToggleClipRecording}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold ${
                recordingClip
                  ? "bg-red-600 text-white"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-app)] text-[var(--text-primary)]"
              }`}
            >
              <Mic className="h-3.5 w-3.5" />
              {recordingClip ? "Stop Clip & Transcribe" : "Record Voice Clip (Fallback)"}
            </button>
          )}
        </div>

        {/* Voice Studio & Companion Settings Drawer */}
        {showStudio && (
          <div className="mt-4 space-y-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] p-3.5 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-bold text-[var(--text-primary)]">
                Female Voice Companion & Language Controls
              </p>
              <button
                type="button"
                onClick={handleTestVoice}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[var(--accent-primary)] px-3 py-1.5 text-xs font-semibold text-white"
              >
                <Volume2 className="h-3.5 w-3.5" />
                Test Voice
              </button>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <label className="space-y-1">
                <span className="font-semibold text-[var(--text-secondary)]">Female Voice Persona</span>
                <select
                  value={prefs.voiceId}
                  onChange={(e) => {
                    const nextId = e.target.value;
                    const prof = voiceProfiles.find((v) => v.voice_id === nextId);
                    void updatePrefsLocal({
                      voiceId: nextId,
                      voiceSpeed: prof?.default_pace ?? prefs.voiceSpeed,
                    });
                  }}
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
                >
                  {voiceProfiles.map((v) => (
                    <option key={v.voice_id} value={v.voice_id}>
                      {v.display_name} ({v.bcp47_locale})
                    </option>
                  ))}
                </select>
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-[var(--text-secondary)]">Spoken Language</span>
                <select
                  value={voiceLangMode}
                  onChange={(e) => {
                    const val = e.target.value as "auto" | "te" | "en" | "hi";
                    setVoiceLangMode(val);
                    if (val === "auto") {
                      void updatePrefsLocal({ autoDetectLanguage: true });
                    } else {
                      void updatePrefsLocal({ autoDetectLanguage: false, preferredLanguage: val });
                    }
                  }}
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
                >
                  <option value="auto">Auto Detect (Telugu / English / Hindi)</option>
                  <option value="te">తెలుగు (Telugu + Tenglish)</option>
                  <option value="en">English (India)</option>
                  <option value="hi">हिन्दी (Hindi)</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-[var(--text-secondary)]">Assistant Expertise Mode</span>
                <select
                  value={prefs.assistantMode}
                  onChange={(e) =>
                    void updatePrefsLocal({
                      assistantMode: e.target.value as "auto" | "agriculture" | "general",
                    })
                  }
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
                >
                  <option value="auto">Smart Auto (Agri + General AI)</option>
                  <option value="agriculture">Agriculture & Mandi Specialist</option>
                  <option value="general">General Knowledge & Tech Companion</option>
                </select>
              </label>

              <label className="space-y-1">
                <span className="font-semibold text-[var(--text-secondary)]">Reply Length Style</span>
                <select
                  value={prefs.responseStyle}
                  onChange={(e) =>
                    void updatePrefsLocal({
                      responseStyle: e.target.value as "short" | "balanced" | "detailed",
                    })
                  }
                  className="w-full rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-2.5 py-2 text-xs"
                >
                  <option value="short">Short (Fast Voice Replies)</option>
                  <option value="balanced">Balanced (Warm & Clear)</option>
                  <option value="detailed">Detailed (Step-by-Step)</option>
                </select>
              </label>
            </div>

            <div className="grid gap-3 pt-1 sm:grid-cols-2">
              <label className="space-y-1">
                <div className="flex justify-between">
                  <span className="font-semibold text-[var(--text-secondary)]">Voice Speed</span>
                  <span>{prefs.voiceSpeed.toFixed(2)}x</span>
                </div>
                <input
                  type="range"
                  min={0.75}
                  max={1.3}
                  step={0.05}
                  value={prefs.voiceSpeed}
                  onChange={(e) => void updatePrefsLocal({ voiceSpeed: Number(e.target.value) })}
                  className="w-full accent-[var(--accent-primary)]"
                />
              </label>

              <label className="space-y-1">
                <div className="flex justify-between">
                  <span className="font-semibold text-[var(--text-secondary)]">Audio Volume</span>
                  <span>{Math.round((prefs.voiceVolume ?? 1) * 100)}%</span>
                </div>
                <input
                  type="range"
                  min={0.1}
                  max={1}
                  step={0.05}
                  value={prefs.voiceVolume ?? 1}
                  onChange={(e) => void updatePrefsLocal({ voiceVolume: Number(e.target.value) })}
                  className="w-full accent-[var(--accent-primary)]"
                />
              </label>
            </div>

            <div className="flex flex-wrap gap-4 pt-1">
              <label className="inline-flex items-center gap-2 font-medium">
                <input
                  type="checkbox"
                  checked={prefs.autoSpeakResponses}
                  onChange={(e) => void updatePrefsLocal({ autoSpeakResponses: e.target.checked })}
                />
                Auto-speak Vani replies aloud
              </label>
              <label className="inline-flex items-center gap-2 font-medium">
                <input
                  type="checkbox"
                  checked={prefs.continuousConversation}
                  onChange={(e) => void updatePrefsLocal({ continuousConversation: e.target.checked })}
                />
                Continuous turn-taking (re-open mic after speaking)
              </label>
            </div>

            <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-2 text-[11px] text-[var(--text-secondary)]">
              <p>
                <strong>Active TTS Voice:</strong>{" "}
                {activeVoiceEngineLabel ||
                  browserVoiceReport?.teluguVoice ||
                  browserVoiceReport?.englishIndiaVoice ||
                  "Device SpeechSynthesis fallback"}
              </p>
              {browserVoiceReport && !browserVoiceReport.teluguVoice && (
                <p className="mt-0.5 text-amber-700 dark:text-amber-300">
                  Device browser has no dedicated Telugu (`te-IN`) OS voice pack ({browserVoiceReport.totalVoices} total system voices found). Add a server neural key (`SARVAM_API_KEY` or `AZURE_SPEECH_KEY`) in backend `.env` or install OS Telugu voice for native Telugu neural speech.
                </p>
              )}
            </div>
          </div>
        )}
      </SectionCard>

      {/* Honest Device Voice Notices */}
      {!caps.hasSpeechRecognition && (
        <StatusNotice
          text="Live browser SpeechRecognition is not supported in this browser engine. Type your message below or use Record Voice Clip."
          tone="warning"
        />
      )}

      {lastResponseMeta?.detected_language && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-muted)] px-2.5 py-1 font-medium text-[var(--text-secondary)]">
            <Languages className="h-3.5 w-3.5" />
            Detected: {lastResponseMeta.detected_language.toUpperCase()}
            {lastResponseMeta.code_switched ? " (Code-switched)" : ""}
          </span>
          {lastResponseMeta.assistant_mode_used && (
            <span className="rounded-full bg-[var(--bg-muted)] px-2.5 py-1 font-medium text-[var(--text-secondary)]">
              Mode: {lastResponseMeta.assistant_mode_used}
            </span>
          )}
          {lastResponseMeta.data_classification && (
            <DataClassificationBadge
              classification={lastResponseMeta.data_classification as DataClassification}
            />
          )}
        </div>
      )}

      {summaryText && (
        <SectionCard className="border-emerald-500/30 bg-emerald-500/5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-300">
                Conversation Summary
              </p>
              <p className="mt-1 text-sm leading-relaxed text-[var(--text-primary)]">{summaryText}</p>
            </div>
            <button
              type="button"
              onClick={() => setSummaryText(null)}
              className="text-xs font-semibold text-[var(--text-secondary)] hover:underline"
            >
              Dismiss
            </button>
          </div>
        </SectionCard>
      )}

      {/* Quick Prompts (Farming + General Companion) */}
      <div className="flex gap-2 overflow-x-auto pb-1">
        {SUGGESTED_PROMPTS.map((item) => (
          <button
            key={item.label}
            type="button"
            disabled={voiceState === "PROCESSING"}
            onClick={() => submitQuestion(item.label, "text", item.mode)}
            className="shrink-0 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 text-xs font-medium hover:bg-[var(--bg-muted)] disabled:opacity-50"
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* Conversation Feed */}
      <div className="space-y-3 min-h-[260px]">
        {messages.length === 0 && !streamingAnswer && (
          <SectionCard className="text-center py-8">
            <p className="text-base font-semibold text-[var(--text-primary)]">
              Hi! ఎలా ఉన్నారు? I am Vani.
            </p>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">
              Ask me anything — crop leaves, Warangal mandi rates, weather, machine learning, coding, or everyday questions in Telugu, Tenglish, English, or Hindi.
            </p>
          </SectionCard>
        )}

        {messages.map((m) => {
          const isUser = m.role === "user";
          return (
            <div key={m.id} className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[88%] md:max-w-[78%] rounded-2xl px-4 py-3 shadow-sm ${
                  isUser
                    ? "bg-[var(--accent-primary)] text-white rounded-br-sm"
                    : "bg-[var(--bg-card)] border border-[var(--border-subtle)] rounded-bl-sm"
                }`}
              >
                <div className="flex items-center justify-between gap-3 mb-1">
                  <span className="text-[11px] font-semibold uppercase tracking-wide opacity-80">
                    {isUser ? "You" : "Vani • AgriVoice AI"}
                  </span>
                  {!isUser && caps.hasSpeechSynthesis && (
                    <button
                      type="button"
                      onClick={() => speakResponseText(m.message_text, m.language_code || "en", false)}
                      className="inline-flex items-center gap-1 rounded-lg bg-[var(--bg-muted)] px-2 py-0.5 text-[11px] font-semibold text-[var(--text-primary)]"
                    >
                      <Volume2 className="h-3 w-3" />
                      Listen
                    </button>
                  )}
                </div>

                <p className="whitespace-pre-wrap text-sm leading-relaxed">{m.message_text}</p>

                {/* Structured Mandi Result Card (Step 7) */}
                {!isUser && m.mandi_results && m.mandi_results.length > 0 && (
                  <div className="mt-3 space-y-2 rounded-xl border border-emerald-600/25 bg-[var(--bg-app)] p-3 text-xs">
                    {m.mandi_meta?.match_scope && m.mandi_meta.match_scope !== "exact_match" && m.mandi_meta.requested_market && (
                      <p className="rounded-lg bg-amber-500/15 px-2.5 py-1.5 text-[11px] font-medium text-amber-800 dark:text-amber-300">
                        No direct arrivals reported in {m.mandi_meta.requested_market} right now — showing nearest verified AGMARKNET rate.
                      </p>
                    )}
                    {m.mandi_results.slice(0, 2).map((row, idx) => (
                      <div
                        key={`${row.commodity}-${row.market_name}-${row.price_date}-${idx}`}
                        className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-bold text-[var(--text-primary)]">
                              {row.commodity}
                              {row.variety ? ` (${row.variety})` : ""}
                            </p>
                            <p className="text-[11px] text-[var(--text-secondary)]">
                              {row.market_name}, {row.district}, {row.state}
                            </p>
                          </div>
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wide ${
                              row.source_status === "LIVE OFFICIAL DATA" || row.source_status === "PUBLIC DATA"
                                ? "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
                                : row.source_status === "CACHED" || row.source_status === "HISTORICAL"
                                  ? "bg-amber-500/15 text-amber-800 dark:text-amber-300"
                                  : "bg-red-500/15 text-red-700 dark:text-red-300"
                            }`}
                          >
                            {row.source_status}
                          </span>
                        </div>

                        <div className="mt-2 grid grid-cols-3 gap-2 text-center">
                          <div className="rounded-lg bg-[var(--bg-muted)] px-2 py-1.5">
                            <p className="text-[10px] font-semibold text-[var(--text-secondary)]">Min</p>
                            <p className="text-xs font-bold">₹{Math.round(row.min_price_inr)}</p>
                          </div>
                          <div className="rounded-lg bg-emerald-600/15 px-2 py-1.5">
                            <p className="text-[10px] font-semibold text-emerald-800 dark:text-emerald-300">Modal</p>
                            <p className="text-sm font-extrabold text-emerald-800 dark:text-emerald-300">
                              ₹{Math.round(row.modal_price_inr)}
                            </p>
                          </div>
                          <div className="rounded-lg bg-[var(--bg-muted)] px-2 py-1.5">
                            <p className="text-[10px] font-semibold text-[var(--text-secondary)]">Max</p>
                            <p className="text-xs font-bold">₹{Math.round(row.max_price_inr)}</p>
                          </div>
                        </div>

                        <div className="mt-2 flex flex-wrap items-center justify-between gap-1 text-[10px] text-[var(--text-secondary)]">
                          <span>Date: <strong>{row.price_date}</strong> • Unit: ₹/{row.unit}</span>
                          <span>Source: <strong>{row.data_source}</strong></span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {!isUser && m.intent === "market_price" && (!m.mandi_results || m.mandi_results.length === 0) && m.mandi_meta?.status === "UNAVAILABLE" && (
                  <div className="mt-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-900 dark:text-amber-200">
                    <strong>Status: UNAVAILABLE</strong> • Source: {m.mandi_meta.data_source || "AGMARKNET / data.gov.in"}
                    {m.mandi_meta.notice ? ` — ${m.mandi_meta.notice}` : ""}
                  </div>
                )}

                {!isUser && m.confidence_note && (
                  <p className="mt-2 border-t border-[var(--border-subtle)] pt-1.5 text-[11px] text-[var(--text-secondary)]">
                    {m.confidence_note}
                  </p>
                )}

                {!isUser && m.follow_up_questions && m.follow_up_questions.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {m.follow_up_questions.map((fq) => (
                      <button
                        key={fq}
                        type="button"
                        disabled={voiceState === "PROCESSING"}
                        onClick={() => submitQuestion(fq, "text")}
                        className="rounded-full border border-[var(--border-subtle)] bg-[var(--bg-muted)] px-2.5 py-1 text-[11px] font-medium hover:brightness-95"
                      >
                        {fq}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {/* Real-time Streaming Draft Bubble */}
        {streamingAnswer && (
          <div className="flex justify-start">
            <div className="max-w-[88%] md:max-w-[78%] rounded-2xl rounded-bl-sm border border-sky-500/30 bg-[var(--bg-card)] px-4 py-3 shadow-sm">
              <div className="mb-1 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-sky-700 dark:text-sky-300">
                <Loader2 className="h-3 w-3 animate-spin" />
                Vani is replying...
              </div>
              <p className="whitespace-pre-wrap text-sm leading-relaxed">{streamingAnswer}</p>
            </div>
          </div>
        )}
        <div ref={listEndRef} />
      </div>

      {/* Live Interim Transcript Banner */}
      {interimText && (
        <StatusNotice text={`Hearing: "${interimText}"`} tone="info" />
      )}

      {/* Error Recovery Banner */}
      {errorMsg && (
        <StatusNotice text={errorMsg} tone="error" />
      )}

      {/* Text + Voice Input Bar */}
      <div className="sticky bottom-16 md:bottom-2 z-20 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-card)] p-2 shadow-lg">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void submitQuestion(input, "text");
          }}
          className="flex items-center gap-2"
        >
          <button
            type="button"
            onClick={handleMainOrbClick}
            disabled={!caps.hasSpeechRecognition && voiceState !== "LISTENING" && voiceState !== "SPEAKING"}
            aria-label={voiceState === "LISTENING" ? "Stop voice input" : "Start voice input"}
            className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-white transition-all ${
              !caps.hasSpeechRecognition && voiceState === "IDLE"
                ? "bg-slate-400 cursor-not-allowed"
                : voiceState === "LISTENING"
                  ? "bg-emerald-600"
                  : voiceState === "SPEAKING"
                    ? "bg-violet-600"
                    : "bg-[var(--accent-primary)] hover:brightness-110"
            }`}
          >
            {voiceState === "LISTENING" ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
          </button>

          <input
            type="text"
            aria-label="Farming question input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask Vani in తెలుగు, English, हिन्दी, or Tenglish..."
            className="h-11 flex-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3 text-sm focus:border-[var(--accent-primary)] focus:outline-none"
          />

          <button
            type="submit"
            disabled={!input.trim() || voiceState === "PROCESSING"}
            aria-label="Send question"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[var(--accent-primary)] text-white disabled:opacity-45"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
