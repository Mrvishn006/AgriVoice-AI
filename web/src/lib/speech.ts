"use client";

import { useCallback, useEffect, useRef, useState } from "react";

interface SpeechRecEvent {
  results: {
    [index: number]: {
      isFinal: boolean;
      [altIndex: number]: { transcript: string };
    };
    length: number;
  };
}

interface SpeechRecInstance {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  onresult: ((e: SpeechRecEvent) => void) | null;
  onerror: ((e: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}

export function getSpeechCapabilities(): { sttSupported: boolean; ttsSupported: boolean } {
  if (typeof window === "undefined") {
    return { sttSupported: false, ttsSupported: false };
  }
  const win = window as unknown as {
    SpeechRecognition?: new () => SpeechRecInstance;
    webkitSpeechRecognition?: new () => SpeechRecInstance;
  };
  return {
    sttSupported: Boolean(win.SpeechRecognition || win.webkitSpeechRecognition),
    ttsSupported: typeof window.speechSynthesis !== "undefined",
  };
}

export function useBrowserSpeech() {
  const [listening, setListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [partialText, setPartialText] = useState("");
  const [speechError, setSpeechError] = useState<string | null>(null);
  const [caps, setCaps] = useState({ sttSupported: false, ttsSupported: false });
  const recRef = useRef<SpeechRecInstance | null>(null);

  useEffect(() => {
    setCaps(getSpeechCapabilities());
    return () => {
      try {
        recRef.current?.abort();
      } catch {
        // Ignore cleanup errors
      }
      if (typeof window !== "undefined" && typeof window.speechSynthesis !== "undefined") {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const stopListening = useCallback(() => {
    try {
      recRef.current?.stop();
    } catch {
      // ignore
    }
    setListening(false);
  }, []);

  const startListening = useCallback(
    (bcp47Locale: string, onFinalTranscript: (text: string) => void) => {
      setSpeechError(null);
      setPartialText("");
      if (typeof window === "undefined") return;
      const win = window as unknown as {
        SpeechRecognition?: new () => SpeechRecInstance;
        webkitSpeechRecognition?: new () => SpeechRecInstance;
      };
      const Rec = win.SpeechRecognition || win.webkitSpeechRecognition;
      if (!Rec) {
        setSpeechError("Browser speech recognition is unavailable here. Type your question or record an audio clip.");
        return;
      }
      try {
        recRef.current?.abort();
      } catch {
        // ignore
      }
      const rec = new Rec();
      rec.lang = bcp47Locale;
      rec.interimResults = true;
      rec.maxAlternatives = 1;
      rec.continuous = false;
      rec.onresult = (event) => {
        let finalTranscript = "";
        let interim = "";
        for (let i = 0; i < event.results.length; i++) {
          const item = event.results[i];
          const text = item?.[0]?.transcript || "";
          if (item.isFinal) finalTranscript += text;
          else interim += text;
        }
        if (interim) setPartialText(interim);
        if (finalTranscript.trim()) {
          setPartialText("");
          setListening(false);
          onFinalTranscript(finalTranscript.trim());
        }
      };
      rec.onerror = (ev) => {
        setListening(false);
        const msg =
          ev.error === "not-allowed"
            ? "Microphone permission was denied. Allow mic access in browser settings or type below."
            : ev.error === "no-speech"
              ? "No speech detected. Tap microphone and speak clearly, or type below."
              : ev.error === "network"
                ? "Browser speech service requires network connectivity. Type your question offline."
                : `Voice recognition interrupted (${ev.error}). You can type below.`;
        setSpeechError(msg);
      };
      rec.onend = () => {
        setListening(false);
      };
      recRef.current = rec;
      setListening(true);
      try {
        rec.start();
      } catch {
        setListening(false);
        setSpeechError("Could not start microphone recognition. Please type your question.");
      }
    },
    []
  );

  const stopSpeaking = useCallback(() => {
    if (typeof window !== "undefined" && typeof window.speechSynthesis !== "undefined") {
      window.speechSynthesis.cancel();
    }
    setSpeaking(false);
  }, []);

  const speak = useCallback((text: string, bcp47Locale: string, rate = 0.95) => {
    if (typeof window === "undefined" || typeof window.speechSynthesis === "undefined") {
      return false;
    }
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = bcp47Locale;
    utter.rate = Math.min(1.4, Math.max(0.7, rate));
    const voices = window.speechSynthesis.getVoices();
    const matched = voices.find((v) => v.lang.toLowerCase().startsWith(bcp47Locale.slice(0, 2).toLowerCase()));
    if (matched) utter.voice = matched;
    utter.onstart = () => setSpeaking(true);
    utter.onend = () => setSpeaking(false);
    utter.onerror = () => setSpeaking(false);
    window.speechSynthesis.speak(utter);
    return true;
  }, []);

  return {
    ...caps,
    listening,
    speaking,
    partialText,
    speechError,
    clearSpeechError: () => setSpeechError(null),
    startListening,
    stopListening,
    speak,
    stopSpeaking,
  };
}
