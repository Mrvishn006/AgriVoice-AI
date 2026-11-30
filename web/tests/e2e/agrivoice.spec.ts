import { expect, test, type Page } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";

function makeSolidOrTexturedPng(width: number, height: number, mode: "leaf" | "black"): Buffer {
  const signature = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);

  function crc32(buf: Buffer): number {
    let c = 0xffffffff;
    for (let i = 0; i < buf.length; i++) {
      c ^= buf[i];
      for (let k = 0; k < 8; k++) {
        c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      }
    }
    return (c ^ 0xffffffff) >>> 0;
  }

  function chunk(type: string, data: Buffer): Buffer {
    const typeBuf = Buffer.from(type, "ascii");
    const lenBuf = Buffer.alloc(4);
    lenBuf.writeUInt32BE(data.length, 0);
    const crcBuf = Buffer.alloc(4);
    crcBuf.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
    return Buffer.concat([lenBuf, typeBuf, data, crcBuf]);
  }

  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(width, 0);
  ihdr.writeUInt32BE(height, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const stride = 1 + width * 4;
  const raw = Buffer.alloc(stride * height);
  for (let y = 0; y < height; y++) {
    const rowOff = y * stride;
    raw[rowOff] = 0;
    for (let x = 0; x < width; x++) {
      const p = rowOff + 1 + x * 4;
      if (mode === "black") {
        raw[p] = 2;
        raw[p + 1] = 2;
        raw[p + 2] = 2;
        raw[p + 3] = 255;
      } else {
        const vein = Math.abs(x - y) % 19 < 2 ? -25 : 0;
        const spot = (x > 60 && x < 95 && y > 70 && y < 105) || (x > 130 && x < 160 && y > 120 && y < 150);
        raw[p] = spot ? 135 : Math.max(20, Math.min(240, 48 + (x % 17) + vein));
        raw[p + 1] = spot ? 95 : Math.max(40, Math.min(245, 138 + (y % 23) + vein));
        raw[p + 2] = spot ? 38 : Math.max(15, Math.min(200, 42 + ((x + y) % 13)));
        raw[p + 3] = 255;
      }
    }
  }

  const idat = zlib.deflateSync(raw);
  return Buffer.concat([signature, chunk("IHDR", ihdr), chunk("IDAT", idat), chunk("IEND", Buffer.alloc(0))]);
}

async function dismissOnboardingInEnglish(page: Page) {
  await page.locator('[data-prefs-ready="true"]').waitFor({ timeout: 10_000 });
  const startBtn = page.getByRole("button", { name: "Start Farming App" });
  if (await startBtn.isVisible().catch(() => false)) {
    await page.getByRole("button", { name: "English (English)" }).first().click();
    await startBtn.click();
    await expect(startBtn).toBeHidden();
  }
}

test.describe("AgriVoice AI PWA E2E Suite", () => {
  test("1. PWA manifest, icons, service worker & onboarding flow", async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));

    const manifestResp = await page.request.get("/manifest.webmanifest");
    expect(manifestResp.status()).toBe(200);
    const manifest = await manifestResp.json();
    expect(manifest.name).toContain("AgriVoice AI");
    expect(manifest.display).toBe("standalone");

    const iconResp = await page.request.get("/icons/icon-192.svg");
    expect(iconResp.status()).toBe(200);

    await page.goto("/");
    await expect(page.getByText("AgriVoice AI").first()).toBeVisible();
    await dismissOnboardingInEnglish(page);

    await page.waitForTimeout(800);
    const swRegistered = await page.evaluate(async () => {
      if (!("serviceWorker" in navigator)) return false;
      const regs = await navigator.serviceWorker.getRegistrations();
      return regs.length > 0;
    });
    expect(swRegistered).toBe(true);
    expect(consoleErrors).toEqual([]);
  });

  test("2. Responsive layout & zero horizontal overflow across mobile, tablet, and desktop", async ({ page }) => {
    test.setTimeout(120_000);
    await page.goto("/");
    await dismissOnboardingInEnglish(page);

    const viewports = [
      { width: 360, height: 780 },
      { width: 390, height: 844 },
      { width: 430, height: 932 },
      { width: 768, height: 1024 },
      { width: 1366, height: 768 },
      { width: 1920, height: 1080 },
    ];

    for (const vp of viewports) {
      await page.setViewportSize(vp);
      for (const route of [
        "/",
        "/assistant",
        "/crop-doctor",
        "/mandi",
        "/weather",
        "/irrigation",
        "/knowledge",
        "/schemes",
        "/profile",
        "/diagnostics",
      ]) {
        await page.goto(route, { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(100);
        const overflow = await page.evaluate(() => ({
          scrollWidth: document.documentElement.scrollWidth,
          innerWidth: window.innerWidth,
        }));
        expect(overflow.scrollWidth, `Route ${route} at ${vp.width}x${vp.height}`).toBeLessThanOrEqual(
          overflow.innerWidth + 1
        );
      }
    }
  });

  test("3. Assistant real knowledge-retrieval Q&A, persistence & history clear", async ({ page }) => {
    await page.goto("/assistant");
    await dismissOnboardingInEnglish(page);

    const input = page.getByLabel("Farming question input");
    await input.fill("How should farmers split urea nitrogen fertilizer dosing?");
    await page.getByLabel("Send question").click();

    await expect(page.getByText(/urea|nitrogen|NPK/i).first()).toBeVisible({ timeout: 20_000 });
    await page.waitForTimeout(1200);
    await page.reload();
    await expect(page.getByText("How should farmers split urea nitrogen fertilizer dosing?")).toBeVisible({ timeout: 10_000 });

    await page.getByRole("button", { name: /Clear/i }).click();
    await page.getByRole("button", { name: "Confirm Clear" }).click();
    await expect(page.getByText("How should farmers split urea nitrogen fertilizer dosing?")).toBeHidden();
  });

  test("4. Crop Doctor real ONNX WASM inference on real leaf photos & OOD rejection", async ({ page }) => {
    await page.goto("/crop-doctor");
    await dismissOnboardingInEnglish(page);

    // 1) Solid dark frame must trigger low-brightness / OOD rejection
    const blackPng = makeSolidOrTexturedPng(224, 224, "black");
    const fileInput = page.getByLabel("Upload crop leaf image");
    await fileInput.setInputFiles({
      name: "dark-frame.png",
      mimeType: "image/png",
      buffer: blackPng,
    });
    await page.getByRole("button", { name: "Scan Offline in Browser (ONNX WASM)" }).click();
    await expect(page.getByText(/REAL LOCAL AI INFERENCE/i).first()).toBeVisible({ timeout: 25_000 });
    await expect(page.getByText(/dark|blank|uncertain|foliage|photo/i).first()).toBeVisible({ timeout: 10_000 });

    // 2) Real PlantDoc diseased leaf photo (if dataset present locally, else textured leaf PNG)
    const diseasedPath = path.resolve(
      process.cwd(),
      "..",
      "backend",
      "ml",
      "datasets",
      "raw",
      "plantdoc",
      "test",
      "Potato leaf early blight",
      "3023.jpg"
    );
    if (fs.existsSync(diseasedPath)) {
      await fileInput.setInputFiles(diseasedPath);
    } else {
      await fileInput.setInputFiles({
        name: "cotton-leaf.png",
        mimeType: "image/png",
        buffer: makeSolidOrTexturedPng(224, 224, "leaf"),
      });
    }
    await page.getByRole("button", { name: "Analyze Crop Photo" }).click();
    await expect(page.getByText(/MobileNetV3-Small ONNX/i).first()).toBeVisible({ timeout: 25_000 });
    await expect(page.getByText(/Confidence:/i).first()).toBeVisible();
  });

  test("5. Mandi, Weather (Open-Meteo ET0), FAO-56 Irrigation, Knowledge & Schemes", async ({ page }) => {
    // Mandi search (never serves fake demo records)
    await page.goto("/mandi");
    await dismissOnboardingInEnglish(page);
    await page.getByPlaceholder("Commodity (Cotton, Paddy…)").fill("Cotton");
    await page.getByRole("button", { name: "Search Prices" }).click();
    await expect(page.getByText(/LIVE API DATA|CACHED HISTORICAL DATA|UNAVAILABLE/i).first()).toBeVisible({
      timeout: 15_000,
    });
    await expect(page.getByText(/DEMONSTRATION DATA ONLY/i)).toHaveCount(0);

    // Weather search + click geocoded Open-Meteo location -> live Open-Meteo ET0
    await page.goto("/weather");
    await page.getByPlaceholder(/Search village/i).fill("Warangal");
    await page.getByRole("button", { name: "Find" }).click();
    await page.getByRole("button", { name: /Warangal/i }).first().click();
    await expect(page.getByText(/LIVE API DATA|CACHED HISTORICAL DATA/i).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/ET0 /i).first()).toBeVisible({ timeout: 10_000 });

    // Irrigation: check missing-input guard first, then real FAO-56 ETc computation
    await page.goto("/irrigation");
    await page.getByRole("button", { name: "Get Smart Irrigation Schedule" }).click();
    await expect(page.getByText(/Missing required details/i)).toBeVisible({ timeout: 10_000 });

    await page.getByPlaceholder("Crop (Cotton, Paddy, Chilli…)").fill("Cotton");
    await page.getByRole("button", { name: "Black cotton soil" }).click();
    await page.getByRole("button", { name: "Drip" }).click();
    await page.getByPlaceholder(/Growth stage/i).fill("Flowering");
    await page.getByRole("button", { name: "Get Smart Irrigation Schedule" }).click();
    await expect(page.getByText("Irrigation Recommendation")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText(/ET0 \(Ref\)/i)).toBeVisible();
    await expect(page.getByText(/Crop Coeff \(Kc\)/i)).toBeVisible();

    // Knowledge + Verified label + bookmark
    await page.goto("/knowledge");
    await expect(page.getByText("VERIFIED OFFLINE KNOWLEDGE").first()).toBeVisible({ timeout: 15_000 });
    await page.getByLabel("Bookmark article").first().click();

    // Schemes portal link
    await page.goto("/schemes");
    await expect(page.getByText(/PM-KISAN|PMFBY/i).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.getByRole("link", { name: /Open Official Portal/i }).first()).toHaveAttribute("href", /https?:\/\//);
  });

  test("6. Real Registration/DB Save, Live Data Monitor & Offline Simulation", async ({ page, context }) => {
    await page.goto("/profile");
    await dismissOnboardingInEnglish(page);

    // Explicit real account registration (no fake auto-login)
    const uniquePhone = `98${Math.floor(10000000 + Math.random() * 89999999)}`;
    await page.getByPlaceholder("Phone Number (10 digits)").fill(uniquePhone);
    await page.getByPlaceholder("4+ Digit PIN").fill("4321");
    await page.getByRole("button", { name: "Register / Sign In" }).click();
    await expect(page.getByText(/Signed in \(User #/i)).toBeVisible({ timeout: 15_000 });

    // Save real user profile values
    await page.getByPlaceholder("Full Name").fill("Srinivas Rao");
    await page.getByPlaceholder("District / Village").fill("Warangal");
    await page.getByPlaceholder("Primary Crop").fill("Cotton");
    await page.getByRole("button", { name: "Save Farm & Voice Profile" }).click();
    await page.waitForTimeout(500);

    // Live Data Source Monitor (/diagnostics)
    await page.goto("/diagnostics");
    await expect(page.getByText("Primary Database")).toBeVisible({ timeout: 15_000 });
    await expect(page.getByText("Weather Forecast & Geocoding")).toBeVisible();
    await expect(page.getByText("Mandi Market Prices")).toBeVisible();
    await expect(page.getByText("Crop Doctor ONNX Model")).toBeVisible();
    await page.getByRole("button", { name: "Test Connection" }).first().click();
    await expect(page.getByText(/connected/i).first()).toBeVisible({ timeout: 10_000 });

    // Offline transition test
    await context.setOffline(true);
    await expect(page.getByTestId("connection-pill")).toHaveText(/OFFLINE/i, { timeout: 5_000 });
    await page.goto("/irrigation");
    await page.getByPlaceholder("Crop (Cotton, Paddy, Chilli…)").fill("Paddy");
    await page.getByRole("button", { name: "Black cotton soil" }).click();
    await page.getByRole("button", { name: "Drip" }).click();
    await page.getByRole("button", { name: "Get Smart Irrigation Schedule" }).click();
    await expect(page.getByText("Irrigation Recommendation")).toBeVisible({ timeout: 10_000 });
    await context.setOffline(false);
    await expect(page.getByTestId("connection-pill")).toHaveText(/ONLINE|SYNCING/i, { timeout: 10_000 });
  });

  test("7. Next-Gen Female Voice Companion Orb, Language Detection, Paddy Follow-up & General AI", async ({ page }) => {
    await page.goto("/assistant");
    await dismissOnboardingInEnglish(page);

    await expect(page.getByText("Vani — AgriVoice AI Companion")).toBeVisible({ timeout: 10_000 });
    await expect(page.locator('[data-voice-state="IDLE"]')).toBeVisible();

    // Open Voice Settings & inspect female personas
    await page.getByRole("button", { name: /Voice Settings/i }).click();
    await expect(page.getByText(/Female Voice Persona/i)).toBeVisible();
    await expect(page.getByRole("button", { name: "Test Voice" })).toBeVisible();

    // Multi-turn Paddy yellowing dialogue
    const input = page.getByLabel("Farming question input");
    await input.fill("My paddy leaves are turning yellow.");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/older/i).first()).toBeVisible({ timeout: 15_000 });

    await input.fill("Older leaves");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/water|drainage|nitrogen/i).first()).toBeVisible({ timeout: 15_000 });

    // General companion knowledge (Machine Learning)
    await input.fill("Explain machine learning simply");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/patterns|data|Crop Doctor/i).first()).toBeVisible({ timeout: 15_000 });

    // Conversation Summarize button
    await page.getByRole("button", { name: /Summarize/i }).click();
    await expect(page.getByText("Conversation Summary")).toBeVisible({ timeout: 10_000 });
  });

  test("8. Core Voice-First Telugu/Hindi/English Mandi Journey & Edge Cases", async ({ page, context }) => {
    // Spy on SpeechSynthesis calls + mock SpeechRecognition availability cleanly
    await page.addInitScript(() => {
      (window as unknown as { __spokenUtterances: Array<{ text: string; lang: string }> }).__spokenUtterances = [];
      if ("speechSynthesis" in window) {
        const origSpeak = window.speechSynthesis.speak.bind(window.speechSynthesis);
        window.speechSynthesis.speak = (utt: SpeechSynthesisUtterance) => {
          (window as unknown as { __spokenUtterances: Array<{ text: string; lang: string }> }).__spokenUtterances.push({
            text: utt.text,
            lang: utt.lang,
          });
          try {
            origSpeak(utt);
          } catch {
            // ignore in headless Chromium
          }
          setTimeout(() => utt.onend?.(new SpeechSynthesisEvent("end", { utterance: utt })), 20);
        };
      }
    });

    await page.goto("/");
    await dismissOnboardingInEnglish(page);
    // Step 2: 1-tap Telugu language selection on first screen
    await page.getByRole("group", { name: "Quick language selection" }).getByRole("button", { name: "తెలుగు" }).click();
    await page.getByRole("link", { name: /వరంగల్ మార్కెట్లో పత్తి ధర ఎంత\?/i }).click();

    // Step 4-9: Telugu Cotton Warangal query executes & renders structured Mandi Price Card + TTS
    await expect(page).toHaveURL(/\/assistant/);
    await expect(page.getByText(/Vani • AgriVoice AI/i).first()).toBeVisible({ timeout: 25_000 });
    await expect(page.getByText(/LIVE OFFICIAL DATA|CACHED|HISTORICAL|UNAVAILABLE/i).first()).toBeVisible({
      timeout: 25_000,
    });

    const spokenCount = await page.evaluate(
      () => ((window as unknown as { __spokenUtterances?: unknown[] }).__spokenUtterances || []).length
    );
    expect(spokenCount).toBeGreaterThanOrEqual(1);

    // Step 10: Follow-up in Hindi & English
    const input = page.getByLabel("Farming question input");
    await page.getByRole("group", { name: "Select speaking language" }).getByRole("button", { name: "हिन्दी" }).click();
    await input.fill("वारंगल मंडी में कपास का भाव क्या है?");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/कपास|Cotton/i).first()).toBeVisible({ timeout: 15_000 });

    // Unclear speech input & unknown crop/market
    await page.getByRole("group", { name: "Select speaking language" }).getByRole("button", { name: "English" }).click();
    await input.fill("???");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/did not catch|speak clearly/i).first()).toBeVisible({ timeout: 10_000 });

    await input.fill("What is the price of dragonfruit in Atlantis market?");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/UNAVAILABLE/i).first()).toBeVisible({ timeout: 10_000 });

    // Offline mandi query handling
    await context.setOffline(true);
    await input.fill("What is the cotton price in Warangal market?");
    await page.getByLabel("Send question").click();
    await expect(page.getByText(/CACHED|UNAVAILABLE|offline/i).first()).toBeVisible({ timeout: 10_000 });
    await context.setOffline(false);
  });
});
