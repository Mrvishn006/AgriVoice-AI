"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { agriApi } from "./api-client";

export type VoiceState =
  | "IDLE"
  | "LISTENING"
  | "PROCESSING"
  | "SPEAKING"
  | "INTERRUPTED"
  | "ERROR";

interface BrowserSpeechRecognitionAlternative {
  transcript: string;
  confidence: number;
}

interface BrowserSpeechRecognitionResult {
  isFinal: boolean;
  length: number;
  [index: number]: BrowserSpeechRecognitionAlternative;
}

interface BrowserSpeechRecognitionEvent {
  resultIndex: number;
  results: {
    length: number;
    [index: number]: BrowserSpeechRecognitionResult;
  };
}

interface BrowserSpeechRecognitionErrorEvent {
  error: string;
  message?: string;
}

interface BrowserSpeechRecognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  onstart: (() => void) | null;
  onresult: ((event: BrowserSpeechRecognitionEvent) => void) | null;
  onerror: ((event: BrowserSpeechRecognitionErrorEvent) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

type SpeechCtor = new () => BrowserSpeechRecognition;

const FEMALE_NAME_HINTS = [
  "shruti",
  "neerja",
  "swara",
  "heera",
  "kavya",
  "ananya",
  "vani",
  "kalpana",
  "aditi",
  "raveena",
  "priya",
  "leela",
  "female",
  "woman",
  "natural",
  "neural",
  "google हिन्दी",
  "google తెలుగు",
  "google uk english female",
];

const MALE_NAME_HINTS = [
  "ravi",
  "prabhat",
  "madhur",
  "mohan",
  "hemant",
  "david",
  "mark",
  "george",
  "daniel",
  "alex",
  "fred",
  "male",
  "man",
];

function getRecognitionCtor(): SpeechCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: SpeechCtor;
    webkitSpeechRecognition?: SpeechCtor;
  };
  return w.SpeechRecognition || w.webkitSpeechRecognition || null;
}

export function getSpeechCapabilities() {
  const hasSpeechRecognition = Boolean(getRecognitionCtor());
  const hasSpeechSynthesis =
    typeof window !== "undefined" && "speechSynthesis" in window;
  const hasMediaRecorder =
    typeof window !== "undefined" &&
    typeof navigator !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    "MediaRecorder" in window;
  return { hasSpeechRecognition, hasSpeechSynthesis, hasMediaRecorder };
}

export function bcp47ForLanguage(langCode: string, fallback = "en-IN"): string {
  const lower = (langCode || "auto").toLowerCase();
  if (lower.startsWith("te")) return "te-IN";
  if (lower.startsWith("hi")) return "hi-IN";
  if (lower.startsWith("en")) return "en-IN";
  return fallback;
}

function getVoicesSync(): SpeechSynthesisVoice[] {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return [];
  return window.speechSynthesis.getVoices() || [];
}

async function waitForVoices(): Promise<SpeechSynthesisVoice[]> {
  const initial = getVoicesSync();
  if (initial.length > 0 || typeof window === "undefined" || !("speechSynthesis" in window)) {
    return initial;
  }
  return new Promise((resolve) => {
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      resolve(getVoicesSync());
    };
    const prev = window.speechSynthesis.onvoiceschanged;
    window.speechSynthesis.onvoiceschanged = (ev) => {
      if (typeof prev === "function") prev.call(window.speechSynthesis, ev);
      finish();
    };
    setTimeout(finish, 400);
  });
}

function scoreFemaleVoice(voice: SpeechSynthesisVoice, targetLang: string): number {
  const name = (voice.name || "").toLowerCase();
  const vLang = (voice.lang || "").toLowerCase();
  const baseLang = targetLang.toLowerCase().split("-")[0];

  if (MALE_NAME_HINTS.some((m) => new RegExp(`\\b${m}\\b`, "i").test(name))) {
    return -100;
  }

  let score = 0;
  if (vLang === targetLang.toLowerCase()) score += 60;
  else if (vLang.startsWith(baseLang)) score += 45;
  else if (vLang.endsWith("-in")) score += 20;

  if (FEMALE_NAME_HINTS.some((f) => name.includes(f))) score += 50;
  if (name.includes("online") || name.includes("natural") || name.includes("neural")) score += 25;
  if (name.includes("google")) score += 15;
  if (name.includes("microsoft")) score += 10;
  if (voice.localService === false) score += 5;
  return score;
}

export function pickBestFemaleVoice(
  voices: SpeechSynthesisVoice[],
  languageCode: string
): SpeechSynthesisVoice | null {
  if (!voices.length) return null;
  const target = bcp47ForLanguage(languageCode, "en-IN");
  const scored = voices
    .map((v) => ({ v, score: scoreFemaleVoice(v, target) }))
    .sort((a, b) => b.score - a.score);
  return scored[0]?.score > -50 ? scored[0].v : voices[0];
}

export function splitNaturalSpeechChunks(text: string): string[] {
  const clean = text
    .replace(/\*\*/g, "")
    .replace(/`+/g, "")
    .replace(/\s+/g, " ")
    .trim();
  if (!clean) return [];
  const raw = clean
    .split(/(?<=[.!?।\n])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const chunks: string[] = [];
  for (const part of raw) {
    if (part.length <= 210) {
      chunks.push(part);
    } else {
      const subParts = part.split(/(?<=[,;:])\s+/);
      let cur = "";
      for (const sp of subParts) {
        if ((cur + " " + sp).trim().length > 210 && cur) {
          chunks.push(cur.trim());
          cur = sp;
        } else {
          cur = cur ? `${cur} ${sp}` : sp;
        }
      }
      if (cur.trim()) chunks.push(cur.trim());
    }
  }
  return chunks.length ? chunks : [clean];
}

let activeToken = 0;
let activeAudioEl: HTMLAudioElement | null = null;
let isCurrentlyPaused = false;
let activeRecognition: BrowserSpeechRecognition | null = null;

export function isSpeakingNow(): boolean {
  if (typeof window === "undefined") return false;
  const synthSpeaking = "speechSynthesis" in window && window.speechSynthesis.speaking;
  const audioPlaying = Boolean(activeAudioEl && !activeAudioEl.paused && !activeAudioEl.ended);
  return synthSpeaking || audioPlaying;
}

export function isSpeechPaused(): boolean {
  return isCurrentlyPaused;
}

export function pauseSpeaking(): boolean {
  isCurrentlyPaused = true;
  if (activeAudioEl && !activeAudioEl.paused) {
    activeAudioEl.pause();
    return true;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.pause();
    return true;
  }
  return false;
}

export function resumeSpeaking(): boolean {
  isCurrentlyPaused = false;
  if (activeAudioEl && activeAudioEl.paused) {
    void activeAudioEl.play();
    return true;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    window.speechSynthesis.resume();
    return true;
  }
  return false;
}

export function stopSpeaking(): void {
  activeToken += 1;
  isCurrentlyPaused = false;
  if (activeAudioEl) {
    try {
      activeAudioEl.pause();
      activeAudioEl.src = "";
    } catch {
      // ignore audio teardown errors
    }
    activeAudioEl = null;
  }
  if (typeof window !== "undefined" && "speechSynthesis" in window) {
    try {
      window.speechSynthesis.cancel();
    } catch {
      // ignore synthesis cancel errors
    }
  }
}

export function stopListening(): void {
  if (activeRecognition) {
    try {
      activeRecognition.stop();
    } catch {
      // ignore
    }
    activeRecognition = null;
  }
}

export interface SpeakOptions {
  languageCode: string;
  voiceId?: string;
  rate?: number;
  volume?: number;
  preferServerNeural?: boolean;
  onStart?: (voiceUsedLabel: string) => void;
  onEnd?: () => void;
  onError?: (reason: string) => void;
}

export async function speakText(text: string, opts: SpeakOptions): Promise<void> {
  if (typeof window === "undefined") return;
  const clean = text.trim();
  if (!clean) return;

  stopSpeaking();
  const myToken = ++activeToken;
  const rate = Math.min(1.4, Math.max(0.7, opts.rate ?? 0.96));
  const volume = Math.min(1.0, Math.max(0.0, opts.volume ?? 1.0));
  const langCode = opts.languageCode || "te";
  const voiceId = opts.voiceId || "vani_warm_te";

  // 1. Try server-side female neural TTS first when configured & online
  if (opts.preferServerNeural !== false && clean.length <= 650 && navigator.onLine !== false) {
    try {
      const synth = await agriApi.synthesizeVoiceAudio(clean, langCode, voiceId, rate);
      if (myToken !== activeToken) return;
      if (synth.is_available && synth.audio_base64) {
        const mime = synth.mime_type || "audio/wav";
        const dataUrl = `data:${mime};base64,${synth.audio_base64}`;
        const audio = new Audio(dataUrl);
        audio.volume = volume;
        audio.playbackRate = 1.0;
        activeAudioEl = audio;
        await new Promise<void>((resolve) => {
          audio.onplay = () => opts.onStart?.(`${synth.provider_used} (${synth.voice_id})`);
          audio.onended = () => {
            if (activeAudioEl === audio) activeAudioEl = null;
            if (myToken === activeToken) opts.onEnd?.();
            resolve();
          };
          audio.onerror = () => {
            if (activeAudioEl === audio) activeAudioEl = null;
            if (myToken === activeToken) opts.onError?.("Audio playback interrupted.");
            resolve();
          };
          void audio.play().catch(() => {
            if (activeAudioEl === audio) activeAudioEl = null;
            resolve();
          });
        });
        return;
      }
    } catch {
      // Quietly fall through to browser SpeechSynthesis female voice engine
    }
  }

  if (myToken !== activeToken) return;
  if (!("speechSynthesis" in window)) {
    opts.onError?.("Browser speech synthesis is not supported on this device.");
    return;
  }

  const voices = await waitForVoices();
  if (myToken !== activeToken) return;

  const chosenVoice = pickBestFemaleVoice(voices, langCode);
  const chosenLabel = chosenVoice
    ? `Browser Female TTS (${chosenVoice.name})`
    : `Browser TTS (${bcp47ForLanguage(langCode)})`;
  const hasDedicatedFemaleName = chosenVoice
    ? FEMALE_NAME_HINTS.some((f) => chosenVoice.name.toLowerCase().includes(f))
    : false;
  const pitch = hasDedicatedFemaleName ? 1.03 : 1.08;

  const chunks = splitNaturalSpeechChunks(clean);
  opts.onStart?.(chosenLabel);

  for (let i = 0; i < chunks.length; i += 1) {
    if (myToken !== activeToken) return;
    await new Promise<void>((resolve) => {
      const utt = new SpeechSynthesisUtterance(chunks[i]);
      utt.lang = chosenVoice?.lang || bcp47ForLanguage(langCode, "en-IN");
      if (chosenVoice) utt.voice = chosenVoice;
      utt.rate = rate;
      utt.pitch = pitch;
      utt.volume = volume;
      utt.onend = () => resolve();
      utt.onerror = () => resolve();
      window.speechSynthesis.speak(utt);
    });
    if (i < chunks.length - 1 && myToken === activeToken) {
      await new Promise((r) => setTimeout(r, 75));
    }
  }

  if (myToken === activeToken) {
    opts.onEnd?.();
  }
}

export async function inspectAvailableFemaleVoices(): Promise<{
  totalVoices: number;
  teluguVoice: string | null;
  englishIndiaVoice: string | null;
  hindiVoice: string | null;
}> {
  const voices = await waitForVoices();
  return {
    totalVoices: voices.length,
    teluguVoice: pickBestFemaleVoice(voices, "te")?.name || null,
    englishIndiaVoice: pickBestFemaleVoice(voices, "en")?.name || null,
    hindiVoice: pickBestFemaleVoice(voices, "hi")?.name || null,
  };
}

export function startListening(opts: {
  languageCode: string;
  onStart?: () => void;
  onInterim: (text: string) => void;
  onFinal: (text: string) => void;
  onError: (friendlyMessage: string, errorCode?: string) => void;
  onEnd?: () => void;
}): () => void {
  const Ctor = getRecognitionCtor();
  if (!Ctor) {
    opts.onError(
      "Live browser speech recognition is unavailable here. Use Record Voice Clip or type your message below.",
      "unsupported"
    );
    return () => {};
  }

  stopListening();
  stopSpeaking();

  const rec = new Ctor();
  activeRecognition = rec;
  rec.lang = opts.languageCode === "auto" ? "en-IN" : bcp47ForLanguage(opts.languageCode, "en-IN");
  rec.interimResults = true;
  rec.continuous = false;
  rec.maxAlternatives = 1;

  let finalized = false;

  rec.onstart = () => {
    opts.onStart?.();
  };

  rec.onresult = (event) => {
    let interim = "";
    let finalChunk = "";
    for (let i = event.resultIndex; i < event.results.length; i += 1) {
      const r = event.results[i];
      const txt = r[0]?.transcript || "";
      if (r.isFinal) {
        finalChunk += txt;
      } else {
        interim += txt;
      }
    }
    if (interim.trim()) opts.onInterim(interim.trim());
    if (finalChunk.trim() && !finalized) {
      finalized = true;
      opts.onFinal(finalChunk.trim());
    }
  };

  rec.onerror = (ev) => {
    const code = ev.error || "unknown";
    if (code === "not-allowed" || code === "service-not-allowed") {
      opts.onError(
        "Microphone permission was denied. Allow mic access in your browser lock icon and tap the orb again.",
        code
      );
    } else if (code === "no-speech") {
      opts.onError("No voice was detected. Speak a little closer to the mic or type below.", code);
    } else if (code === "audio-capture") {
      opts.onError("No working microphone device was detected on this device.", code);
    } else if (code === "aborted") {
      // Clean barge-in or user stop — do not show scary error
      return;
    } else {
      opts.onError(`Voice capture paused (${code}). You can type or try Record Clip.`, code);
    }
  };

  rec.onend = () => {
    if (activeRecognition === rec) activeRecognition = null;
    opts.onEnd?.();
  };

  try {
    rec.start();
  } catch (err) {
    opts.onError(err instanceof Error ? err.message : "Could not start microphone.", "start_failed");
  }

  return () => {
    try {
      rec.stop();
    } catch {
      // ignore
    }
    if (activeRecognition === rec) activeRecognition = null;
  };
}

export async function startAudioClipRecording(): Promise<{
  stop: () => Promise<Blob>;
  cancel: () => void;
}> {
  if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
    throw new Error("Audio recording is not supported in this browser.");
  }
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const recorder = new MediaRecorder(stream);
  const chunks: BlobPart[] = [];
  recorder.ondataavailable = (ev) => {
    if (ev.data && ev.data.size > 0) chunks.push(ev.data);
  };
  recorder.start();

  const stopTracks = () => {
    stream.getTracks().forEach((t) => t.stop());
  };

  return {
    stop: () =>
      new Promise<Blob>((resolve) => {
        recorder.onstop = () => {
          stopTracks();
          resolve(new Blob(chunks, { type: recorder.mimeType || "audio/webm" }));
        };
        if (recorder.state !== "inactive") recorder.stop();
        else {
          stopTracks();
          resolve(new Blob(chunks, { type: recorder.mimeType || "audio/webm" }));
        }
      }),
    cancel: () => {
      try {
        if (recorder.state !== "inactive") recorder.stop();
      } catch {
        // ignore
      }
      stopTracks();
    },
  };
}

export function useBrowserSpeech() {
  const [ttsSupported, setTtsSupported] = useState(false);
  const [sttSupported, setSttSupported] = useState(false);
  const [mediaRecorderSupported, setMediaRecorderSupported] = useState(false);
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [paused, setPaused] = useState(false);
  const [partialText, setPartialText] = useState("");
  const [speechError, setSpeechError] = useState<string | null>(null);
  const [activeVoiceLabel, setActiveVoiceLabel] = useState<string>("");
  const stopRecRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    const caps = getSpeechCapabilities();
    setTtsSupported(caps.hasSpeechSynthesis);
    setSttSupported(caps.hasSpeechRecognition);
    setMediaRecorderSupported(caps.hasMediaRecorder);
    return () => {
      stopRecRef.current?.();
      stopSpeaking();
    };
  }, []);

  const clearSpeechError = useCallback(() => setSpeechError(null), []);

  const stopListeningHandler = useCallback(() => {
    stopRecRef.current?.();
    stopListening();
    setListening(false);
  }, []);

  const stopSpeakingHandler = useCallback(() => {
    stopSpeaking();
    setSpeaking(false);
    setPaused(false);
  }, []);

  const pauseSpeakingHandler = useCallback(() => {
    if (pauseSpeaking()) setPaused(true);
  }, []);

  const resumeSpeakingHandler = useCallback(() => {
    if (resumeSpeaking()) setPaused(false);
  }, []);

  const speak = useCallback(
    (
      text: string,
      localeOrLang: string,
      speed = 0.96,
      voiceId = "vani_warm_te",
      volume = 1.0,
      onDone?: () => void
    ) => {
      setSpeechError(null);
      setPaused(false);
      void speakText(text, {
        languageCode: localeOrLang,
        voiceId,
        rate: speed,
        volume,
        onStart: (label) => {
          setSpeaking(true);
          setActiveVoiceLabel(label);
        },
        onEnd: () => {
          setSpeaking(false);
          setPaused(false);
          onDone?.();
        },
        onError: (reason) => {
          setSpeaking(false);
          setPaused(false);
          setSpeechError(reason);
        },
      });
    },
    []
  );

  const startListeningHandler = useCallback(
    (localeOrLang: string, onFinal: (text: string) => void) => {
      setSpeechError(null);
      setPartialText("");
      setSpeaking(false);
      setPaused(false);
      stopRecRef.current = startListening({
        languageCode: localeOrLang,
        onStart: () => setListening(true),
        onInterim: (txt) => setPartialText(txt),
        onFinal: (txt) => {
          setPartialText("");
          setListening(false);
          onFinal(txt);
        },
        onError: (friendly) => {
          setListening(false);
          setSpeechError(friendly);
        },
        onEnd: () => setListening(false),
      });
    },
    []
  );

  return {
    ttsSupported,
    sttSupported,
    mediaRecorderSupported,
    listening,
    speaking,
    paused,
    partialText,
    speechError,
    activeVoiceLabel,
    clearSpeechError,
    speak,
    pauseSpeaking: pauseSpeakingHandler,
    resumeSpeaking: resumeSpeakingHandler,
    stopSpeaking: stopSpeakingHandler,
    startListening: startListeningHandler,
    stopListening: stopListeningHandler,
  };
}
