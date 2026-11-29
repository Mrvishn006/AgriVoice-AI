"use client";

import React, { useEffect, useRef, useState } from "react";
import { Mic, MicOff, Send, Square, Trash2, Volume2 } from "lucide-react";
import { SectionCard, StatusNotice } from "@/components/UiPrimitives";
import { useAgri } from "@/context/AgriContext";
import { agriApi } from "@/lib/api-client";
import { CORE_LANGUAGES, findLanguageSpec, getUiCopy } from "@/lib/i18n";
import { localDb } from "@/lib/indexed-db";
import { useBrowserSpeech } from "@/lib/speech";
import type { ConversationMessageItem } from "@/lib/types";

const QUICK_PROMPTS: Record<string, string[]> = {
  te: ["నమస్కారం", "వరి పంటకు ఎంత నీరు అవసరం?", "పత్తి ఆకులు పసుపు రంగులోకి మారాయి"],
  hi: ["नमस्ते", "धान की फसल को कितना पानी चाहिए?", "कपास के पत्ते पीले हो रहे हैं"],
  en: ["How much water does paddy need?", "Cotton lower leaves are turning yellow", "PM-KISAN scheme eligibility"],
};

export default function AssistantPage() {
  const { prefs, updatePrefsLocal, refreshPendingCount, showToast } = useAgri();
  const copy = getUiCopy(prefs.preferredLanguage);
  const langSpec = findLanguageSpec(prefs.preferredLanguage);
  const speech = useBrowserSpeech();

  const [messages, setMessages] = useState<ConversationMessageItem[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [confirmClear, setConfirmClear] = useState(false);
  const sessionRef = useRef(`web_${Date.now()}`);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    localDb.getConversations().then((rows) => {
      setMessages(rows);
      if (rows.length > 0) sessionRef.current = rows[rows.length - 1].session_id;
    });
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const submitQuestion = async (rawText: string, mode: "voice" | "text") => {
    const clean = rawText.trim();
    if (!clean || sending) return;
    setErrorMsg(null);
    setSending(true);
    const optimisticMsg: ConversationMessageItem = {
      id: `opt_${Date.now()}`,
      session_id: sessionRef.current,
      role: "user",
      language_code: prefs.preferredLanguage,
      message_text: clean,
      input_mode: mode,
      follow_up_questions: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticMsg]);
    try {
      const outcome = await agriApi.askAssistant(clean, prefs.preferredLanguage, sessionRef.current, mode);
      sessionRef.current = outcome.data.session_id;
      const updated = await localDb.getConversations();
      setMessages(updated);
      if (prefs.autoSpeakResponses && speech.ttsSupported) {
        speech.speak(outcome.data.answer_text, outcome.data.bcp47_locale || langSpec.bcp47Locale, prefs.voiceSpeed);
      }
    } catch (err) {
      const updated = await localDb.getConversations();
      setMessages(updated);
      await refreshPendingCount();
      setErrorMsg(err instanceof Error ? err.message : "Could not reach assistant; question queued for sync.");
    } finally {
      setSending(false);
    }
  };

  const prompts = QUICK_PROMPTS[prefs.preferredLanguage] || QUICK_PROMPTS.en;

  return (
    <div className="flex flex-col space-y-3">
      {/* Header & Language Switcher */}
      <SectionCard>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-lg font-bold">AgriVoice {copy.navAssistant}</h1>
            <p className="text-xs text-[var(--text-secondary)]">
              Speaking & typing in {langSpec.nativeName} ({langSpec.englishName})
            </p>
          </div>
          <div className="flex items-center gap-1.5">
            {speech.speaking && (
              <button
                type="button"
                onClick={speech.stopSpeaking}
                className="inline-flex items-center gap-1 rounded-full bg-amber-500/20 px-3 py-1.5 text-xs font-bold text-amber-800 dark:text-amber-300"
              >
                <Square className="h-3 w-3" /> Stop Audio
              </button>
            )}
            <button
              type="button"
              onClick={() => setConfirmClear(true)}
              aria-label={copy.clearHistory}
              className="inline-flex items-center gap-1 rounded-full border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-medium text-red-600 dark:text-red-400"
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear
            </button>
          </div>
        </div>

        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {CORE_LANGUAGES.slice(0, 3).map((l) => (
            <button
              key={l.code}
              type="button"
              onClick={() => updatePrefsLocal({ preferredLanguage: l.code })}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                prefs.preferredLanguage === l.code
                  ? "bg-emerald-800 text-white"
                  : "bg-[var(--bg-muted)] text-[var(--text-secondary)]"
              }`}
            >
              {l.nativeName}
            </button>
          ))}
        </div>

        {!speech.sttSupported && (
          <div className="mt-2.5">
            <StatusNotice
              text="Browser SpeechRecognition is unavailable in this browser. You can type your question or tap suggested farming prompts below."
              tone="warning"
            />
          </div>
        )}
      </SectionCard>

      {confirmClear && (
        <SectionCard className="border-red-400/50 bg-red-500/10">
          <p className="text-sm font-bold">Clear all conversation history?</p>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Removes saved chat history from this device and your backend session.
          </p>
          <div className="mt-3 flex gap-2">
            <button
              type="button"
              onClick={async () => {
                await agriApi.clearAssistantHistory();
                setMessages([]);
                setConfirmClear(false);
                showToast("Conversation cleared.", "success");
              }}
              className="rounded-full bg-red-600 px-4 py-1.5 text-xs font-bold text-white"
            >
              Confirm Clear
            </button>
            <button
              type="button"
              onClick={() => setConfirmClear(false)}
              className="rounded-full border border-[var(--border-subtle)] px-4 py-1.5 text-xs font-bold"
            >
              Cancel
            </button>
          </div>
        </SectionCard>
      )}

      {/* Quick Prompts */}
      <div className="flex gap-2 overflow-x-auto pb-1">
        {prompts.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => submitQuestion(p, "text")}
            className="shrink-0 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3.5 py-1.5 text-xs font-medium hover:border-emerald-600"
          >
            {p}
          </button>
        ))}
      </div>

      {/* Chat Messages */}
      <SectionCard className="min-h-[280px] space-y-3">
        {messages.length === 0 ? (
          <div className="py-10 text-center text-xs text-[var(--text-secondary)]">
            Ask a question in Telugu, Hindi, or English by voice or text.
          </div>
        ) : (
          messages.map((m) => (
            <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm ${
                  m.role === "user"
                    ? "bg-emerald-800 text-white"
                    : "bg-[var(--bg-muted)] text-[var(--text-primary)]"
                }`}
              >
                <p className="whitespace-pre-wrap leading-relaxed">{m.message_text}</p>
                {m.role === "assistant" && (
                  <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-1.5 text-[11px] text-[var(--text-secondary)]">
                    <span>{m.confidence_note || "Agronomy guidance"}</span>
                    {speech.ttsSupported && (
                      <button
                        type="button"
                        onClick={() => speech.speak(m.message_text, langSpec.bcp47Locale, prefs.voiceSpeed)}
                        className="inline-flex items-center gap-1 font-bold text-emerald-700 dark:text-emerald-400"
                      >
                        <Volume2 className="h-3.5 w-3.5" /> Speak
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
        <div ref={endRef} />
      </SectionCard>

      {speech.listening && (
        <StatusNotice
          text={`${copy.listeningPrompt}${speech.partialText ? ` — "${speech.partialText}"` : ""}`}
          tone="info"
        />
      )}
      {(speech.speechError || errorMsg) && (
        <StatusNotice text={speech.speechError || errorMsg || ""} tone="error" />
      )}

      {/* Voice + Text Composer */}
      <SectionCard>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const val = input;
            setInput("");
            submitQuestion(val, "text");
          }}
          className="flex items-center gap-2"
        >
          <button
            type="button"
            disabled={!speech.sttSupported || sending}
            onClick={() => {
              if (speech.listening) speech.stopListening();
              else speech.startListening(langSpec.bcp47Locale, (text) => submitQuestion(text, "voice"));
            }}
            aria-label={speech.listening ? "Stop voice input" : "Start voice input"}
            className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-white transition ${
              !speech.sttSupported
                ? "cursor-not-allowed bg-gray-400"
                : speech.listening
                  ? "bg-red-600"
                  : "bg-emerald-800 hover:bg-emerald-700"
            }`}
          >
            {speech.listening && <span className="mic-pulse absolute inset-0 rounded-full bg-red-500/40" />}
            {speech.listening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
          </button>

          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={copy.speakOrType}
            aria-label="Farming question input"
            className="h-11 min-w-0 flex-1 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-app)] px-3.5 text-sm outline-none focus:border-emerald-700"
          />

          <button
            type="submit"
            disabled={sending || !input.trim()}
            aria-label="Send question"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-emerald-800 text-white disabled:opacity-40"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </SectionCard>
    </div>
  );
}
