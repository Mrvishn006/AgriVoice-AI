import { describe, expect, it } from "vitest";
import {
  answerOfflineAgronomy,
  detectClientLanguage,
  parseMandiVoiceQuery,
} from "@/lib/offline-engine";
import {
  pickBestFemaleVoice,
  splitNaturalSpeechChunks,
} from "@/lib/speech";

describe("Female Voice Engine & Multilingual Companion Logic", () => {
  it("picks female Indian voices ahead of generic male voices", () => {
    const mockVoices = [
      { name: "Microsoft Ravi Desktop", lang: "en-IN", localService: true },
      { name: "Microsoft Neerja Online (Natural) - English (India)", lang: "en-IN", localService: false },
      { name: "Microsoft Shruti Online (Natural) - Telugu (India)", lang: "te-IN", localService: false },
      { name: "Microsoft Mohan", lang: "te-IN", localService: true },
    ] as unknown as SpeechSynthesisVoice[];

    expect(pickBestFemaleVoice(mockVoices, "te")?.name).toContain("Shruti");
    expect(pickBestFemaleVoice(mockVoices, "en")?.name).toContain("Neerja");
  });

  it("splits long answers into natural speech chunks cleanly", () => {
    const text =
      "Hi! Don't worry, let us check your paddy crop step by step. First observe whether older lower leaves are yellowing. Next verify standing water drainage.";
    const chunks = splitNaturalSpeechChunks(text);
    expect(chunks.length).toBeGreaterThanOrEqual(2);
    expect(chunks.every((c) => c.length <= 215)).toBe(true);
  });

  it("detects Telugu, Hindi, and Tenglish code-switching accurately", () => {
    expect(detectClientLanguage("నా వరి ఆకులు పసుపు రంగులోకి మారుతున్నాయి", "auto")).toBe("te");
    expect(detectClientLanguage("Eroju cotton dhara entha Warangal mandi lo?", "auto")).toBe("te");
    expect(detectClientLanguage("Explain machine learning simply", "auto")).toBe("en");
  });

  it("handles offline multi-turn paddy yellowing and verified general knowledge", () => {
    const t1 = answerOfflineAgronomy("My paddy leaves are turning yellow.", "en", "s1", null, []);
    expect(t1?.answer_text.toLowerCase()).toContain("older");

    const t2 = answerOfflineAgronomy("Older leaves are turning yellow first.", "en", "s1", null, [
      { role: "user", message_text: "My paddy leaves are turning yellow." },
      { role: "assistant", message_text: t1!.answer_text },
    ]);
    expect(t2?.answer_text.toLowerCase()).toContain("water");

    const ml = answerOfflineAgronomy("Explain machine learning simply", "en", "s2", null, []);
    expect(ml?.assistant_mode_used).toBe("general");
    expect(ml?.data_classification).toBe("VERIFIED OFFLINE KNOWLEDGE");
  });

  it("parses Telugu, Hindi, and English Warangal cotton mandi queries accurately", () => {
    expect(parseMandiVoiceQuery("వరంగల్ మార్కెట్లో పత్తి ధర ఎంత?")).toEqual({
      commodity: "Cotton",
      state: "Telangana",
      market: "Warangal",
    });
    expect(parseMandiVoiceQuery("वारंगल मंडी में कपास का भाव क्या है?")).toEqual({
      commodity: "Cotton",
      state: "Telangana",
      market: "Warangal",
    });
    expect(parseMandiVoiceQuery("What is the cotton price in Warangal market?")).toEqual({
      commodity: "Cotton",
      state: "Telangana",
      market: "Warangal",
    });
  });
});

