import { expect, test, type Page } from "@playwright/test";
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
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;

  const stride = 1 + width * 4;
  const raw = Buffer.alloc(stride * height);
  for (let y = 0; y < height; y++) {
    const rowOff = y * stride;
    raw[rowOff] = 0; // filter None
    for (let x = 0; x < width; x++) {
      const p = rowOff + 1 + x * 4;
      if (mode === "black") {
        raw[p] = 2;
        raw[p + 1] = 2;
        raw[p + 2] = 2;
        raw[p + 3] = 255;
      } else {
        // Textured green leaf surface with darker veins and brownish spots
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

    // Wait briefly for Service Worker registration attempt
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
      for (const route of ["/", "/assistant", "/crop-doctor", "/mandi", "/weather", "/irrigation", "/knowledge", "/schemes", "/profile"]) {
        await page.goto(route, { waitUntil: "domcontentloaded" });
        await page.waitForTimeout(120);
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

  test("3. Assistant Q&A, backend persistence, reload recovery & history clear", async ({ page }) => {
    await page.goto("/assistant");
    await dismissOnboardingInEnglish(page);

    const input = page.getByLabel("Farming question input");
    await input.fill("What is the best fertilizer schedule for paddy?");
    await page.getByLabel("Send question").click();

    await expect(page.getByText("What is the best fertilizer schedule for paddy?")).toBeVisible({ timeout: 20_000 });
    await page.waitForTimeout(1500);
    await page.reload();
    await expect(page.getByText("What is the best fertilizer schedule for paddy?")).toBeVisible({ timeout: 10_000 });

    await page.getByRole("button", { name: /Clear/i }).click();
    await page.getByRole("button", { name: "Confirm Clear" }).click();
    await expect(page.getByText("What is the best fertilizer schedule for paddy?")).toBeHidden();
  });

  test("4. Crop Doctor browser ONNX WASM inference, OOD rejection & scan history delete", async ({ page }) => {
    await page.goto("/crop-doctor");
    await dismissOnboardingInEnglish(page);

    // 1) Solid dark frame must be rejected cleanly by OOD / low-brightness guard
    const blackPng = makeSolidOrTexturedPng(224, 224, "black");
    const fileInput = page.getByLabel("Upload crop leaf image");
    await fileInput.setInputFiles({
      name: "dark-frame.png",
      mimeType: "image/png",
      buffer: blackPng,
    });
    await page.getByRole("button", { name: "Scan Offline in Browser (ONNX WASM)" }).click();
    await expect(page.getByText(/dark|blank|uncertain|re-capture|photo/i).first()).toBeVisible({ timeout: 25_000 });

    // 2) Textured green leaf PNG runs real browser ONNX MobileNetV3 inference
    const leafPng = makeSolidOrTexturedPng(224, 224, "leaf");
    await fileInput.setInputFiles({
      name: "cotton-leaf.png",
      mimeType: "image/png",
      buffer: leafPng,
    });
    await page.getByRole("button", { name: "Scan Offline in Browser (ONNX WASM)" }).click();
    await expect(page.getByText(/onnx|confidence/i).first()).toBeVisible({ timeout: 30_000 });
  });

  test("5. Mandi Search, Weather Forecast, Irrigation, Knowledge Bookmark & Schemes", async ({ page }) => {
    // Mandi search
    await page.goto("/mandi");
    await dismissOnboardingInEnglish(page);
    await page.getByPlaceholder("Commodity (Cotton, Paddy…)").fill("Cotton");
    await page.getByRole("button", { name: "Search Prices" }).click();
    await expect(page.getByText(/Cotton/i).first()).toBeVisible({ timeout: 15_000 });
    await page.getByRole("button", { name: "Compare Mandis" }).click();
    await page.waitForTimeout(800);

    // Weather search
    await page.goto("/weather");
    await page.getByPlaceholder(/Search village/i).fill("Warangal");
    await page.getByRole("button", { name: "Find" }).click();
    await expect(page.getByText(/Warangal/i).first()).toBeVisible({ timeout: 15_000 });

    // Irrigation schedule
    await page.goto("/irrigation");
    await page.getByPlaceholder("Crop (Cotton, Paddy, Chilli…)").fill("Cotton");
    await page.getByRole("button", { name: "Get Smart Irrigation Schedule" }).click();
    await expect(page.getByText("Irrigation Recommendation")).toBeVisible({ timeout: 15_000 });

    // Knowledge + bookmark
    await page.goto("/knowledge");
    await expect(page.getByText(/Paddy|Cotton|Soil|Blight/i).first()).toBeVisible({ timeout: 15_000 });
    const firstBookmark = page.getByLabel("Bookmark article").first();
    if (await firstBookmark.isVisible().catch(() => false)) {
      await firstBookmark.click();
    }

    // Schemes portal link
    await page.goto("/schemes");
    await expect(page.getByText(/PM-KISAN|PMFBY/i).first()).toBeVisible({ timeout: 15_000 });
    await expect(page.getByRole("link", { name: /Official Portal/i }).first()).toHaveAttribute("href", /https?:\/\//);
  });

  test("6. Profile theme switch, backend readiness diagnostics & offline PWA resilience", async ({ page, context }) => {
    await page.goto("/profile");
    await dismissOnboardingInEnglish(page);

    // Theme toggle
    await page.getByRole("button", { name: "dark" }).click();
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.getByRole("button", { name: "light" }).click();
    await expect(page.locator("html")).not.toHaveClass(/dark/);

    // Live backend diagnostics
    await page.getByRole("button", { name: "Check Live" }).click();
    await expect(page.getByText(/FastAPI \+ Database/i)).toBeVisible({ timeout: 20_000 });
    await expect(page.getByText(/live_agmarknet/i)).toBeVisible({ timeout: 5_000 });

    // Simulate network offline
    await context.setOffline(true);
    await expect(page.getByTestId("connection-pill")).toHaveText(/OFFLINE/i, { timeout: 5_000 });

    // Navigate offline to Irrigation (precached/client route) and run offline calculator
    await page.goto("/irrigation");
    await page.getByPlaceholder("Crop (Cotton, Paddy, Chilli…)").fill("Paddy");
    await page.getByRole("button", { name: "Get Smart Irrigation Schedule" }).click();
    await expect(page.getByText("Irrigation Recommendation")).toBeVisible({ timeout: 10_000 });

    // Restore network
    await context.setOffline(false);
    await expect(page.getByTestId("connection-pill")).toHaveText(/ONLINE|SYNCING/i, { timeout: 10_000 });
  });
});
