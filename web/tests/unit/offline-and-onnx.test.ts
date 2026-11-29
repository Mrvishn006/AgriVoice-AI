import { describe, expect, it } from "vitest";
import { localDb } from "@/lib/indexed-db";
import {
  answerOfflineAgronomy,
  bundledKnowledgeBaseline,
  bundledSchemesBaseline,
  calculateIrrigationOffline,
  parseMandiVoiceQuery,
} from "@/lib/offline-engine";
import {
  inspectRgbaQuality,
  rgbaPixelsToNormalizedNchw,
  softmaxCalibrated,
} from "@/lib/onnx-crop-doctor";

describe("Browser ONNX Preprocessing & Agronomy Offline Engine", () => {
  it("normalizes RGBA pixels into exact ImageNet CHW Float32 tensor", () => {
    // 2x2 image: [white, pure-green, black, red]
    const rgba = new Uint8ClampedArray([
      255, 255, 255, 255,
      0, 255, 0, 255,
      0, 0, 0, 255,
      255, 0, 0, 255,
    ]);
    const chw = rgbaPixelsToNormalizedNchw(rgba, 2, 2);
    expect(chw.length).toBe(12);
    // White R, G, B at index 0, 4, 8
    expect(chw[0]).toBeCloseTo((1 - 0.485) / 0.229, 4);
    expect(chw[4]).toBeCloseTo((1 - 0.456) / 0.224, 4);
    expect(chw[8]).toBeCloseTo((1 - 0.406) / 0.225, 4);
    // Pure green pixel at idx=1 -> R=0, G=1, B=0
    expect(chw[1]).toBeCloseTo(-0.485 / 0.229, 4);
    expect(chw[5]).toBeCloseTo((1 - 0.456) / 0.224, 4);
  });

  it("computes temperature-calibrated softmax summing to 1 and detects dark non-foliage photos", () => {
    const probs = softmaxCalibrated([2.0, 1.0, 0.0], 1.0);
    expect(probs.reduce((a, b) => a + b, 0)).toBeCloseTo(1.0, 6);
    expect(probs[0]).toBeGreaterThan(probs[1]);

    const dark = new Uint8ClampedArray(16 * 16 * 4).fill(10);
    const q = inspectRgbaQuality(dark, 16, 16);
    expect(q.meanLuma).toBeLessThan(20);
    expect(q.greenPct).toBe(0);
  });

  it("parses Telugu/English mandi voice queries and computes offline agronomy & irrigation", () => {
    const parsed = parseMandiVoiceQuery("Warangal lo patti dhara entha?");
    expect(parsed.commodity).toBe("Cotton");
    expect(parsed.market).toBe("Warangal");
    expect(parsed.state).toBe("Telangana");

    const ans = answerOfflineAgronomy("How much water does paddy need?", "en", "sess-1");
    expect(ans).not.toBeNull();
    expect(ans?.intent).toBe("irrigation");
    expect(ans?.is_live_ai).toBe(false);

    const irr = calculateIrrigationOffline({
      crop: "Cotton",
      soil_type: "Black cotton soil",
      irrigation_method: "Drip",
      growth_stage: "Flowering",
      language_code: "en",
    });
    expect(irr.sufficient_info).toBe(true);
    expect(irr.reasons.length).toBeGreaterThan(0);

    expect(bundledKnowledgeBaseline("te").length).toBeGreaterThan(0);
    expect(bundledSchemesBaseline().every((s) => s.official_url.startsWith("https://"))).toBe(true);
  });

  it("persists prefs, crop scans, bookmarks, and pending sync in IndexedDB", async () => {
    await localDb.savePrefs({ fullName: "Ramesh", preferredLanguage: "te", onboardingCompleted: true });
    const loaded = await localDb.loadPrefs();
    expect(loaded.fullName).toBe("Ramesh");
    expect(loaded.onboardingCompleted).toBe(true);

    const savedBookmark = await localDb.toggleBookmark("pm_kisan_offline", "scheme", "PM-KISAN");
    expect(savedBookmark).toBe(true);
    expect((await localDb.getBookmarks()).length).toBe(1);

    await localDb.enqueuePendingSync("profile_update", { district: "Warangal" });
    const pending = await localDb.getPendingSync();
    expect(pending.length).toBeGreaterThan(0);
  });
});
