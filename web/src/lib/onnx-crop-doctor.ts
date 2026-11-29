import type { CropDoctorCandidate, CropDoctorResponse, DiseaseKnowledgeEntry, PossibleCause } from "./types";

interface LabelClassSpec {
  index: number;
  class_id: string;
  crop: string;
  disease_name: string;
  registry_id?: string | null;
}

interface LabelMapAsset {
  version: string;
  architecture?: string;
  temperature: number;
  confidence_threshold: number;
  margin_threshold: number;
  classes: LabelClassSpec[];
}

export interface BrowserModelStatus {
  modelLoaded: boolean;
  loading: boolean;
  numClasses: number;
  version: string;
  lastInferenceMs: number | null;
  loadError: string | null;
}

const IMAGENET_MEAN = [0.485, 0.456, 0.406] as const;
const IMAGENET_STD = [0.229, 0.224, 0.225] as const;

let cachedLabels: LabelMapAsset | null = null;
let cachedRegistry: DiseaseKnowledgeEntry[] = [];
let cachedSession: import("onnxruntime-web").InferenceSession | null = null;
let loadErrorMsg: string | null = null;
let lastInferMs: number | null = null;
let isLoadingModel = false;

export function rgbaPixelsToNormalizedNchw(rgba: Uint8ClampedArray, width = 224, height = 224): Float32Array {
  const plane = width * height;
  const out = new Float32Array(3 * plane);
  for (let i = 0; i < plane; i++) {
    const base = i * 4;
    const r = rgba[base] / 255.0;
    const g = rgba[base + 1] / 255.0;
    const b = rgba[base + 2] / 255.0;
    out[i] = (r - IMAGENET_MEAN[0]) / IMAGENET_STD[0];
    out[plane + i] = (g - IMAGENET_MEAN[1]) / IMAGENET_STD[1];
    out[2 * plane + i] = (b - IMAGENET_MEAN[2]) / IMAGENET_STD[2];
  }
  return out;
}

export function softmaxCalibrated(logits: Float32Array | number[], temperature = 1.0): number[] {
  const t = Math.max(0.1, temperature);
  const scaled = Array.from(logits, (v) => v / t);
  const maxVal = Math.max(...scaled);
  let sum = 0;
  const exps = scaled.map((v) => {
    const e = Math.exp(Math.min(50, v - maxVal));
    sum += e;
    return e;
  });
  const safeSum = Math.max(1e-12, sum);
  return exps.map((e) => e / safeSum);
}

export function inspectRgbaQuality(
  rgba: Uint8ClampedArray,
  origWidth: number,
  origHeight: number
): { meanLuma: number; greenPct: number; yellowPct: number; message: string } {
  const count = Math.max(1, rgba.length / 4);
  let sumLuma = 0;
  let green = 0;
  let yellow = 0;
  for (let i = 0; i < rgba.length; i += 4) {
    const r = rgba[i];
    const g = rgba[i + 1];
    const b = rgba[i + 2];
    sumLuma += 0.299 * r + 0.587 * g + 0.114 * b;
    if (g > r + 8 && g > b + 8 && g >= 45) green++;
    else if (r >= 95 && g >= 65 && b <= g * 0.78) yellow++;
  }
  const meanLuma = sumLuma / count;
  const greenPct = (green * 100) / count;
  const yellowPct = (yellow * 100) / count;
  const message = `Browser check (${origWidth}x${origHeight}, brightness ${Math.round(meanLuma)}, foliage ~${Math.round(greenPct)}%).`;
  return { meanLuma, greenPct, yellowPct, message };
}

function buildSupportedCropSet(classes: LabelClassSpec[]): Set<string> {
  const base = new Set(classes.map((c) => c.crop.toLowerCase()));
  if (Array.from(base).some((c) => c.includes("paddy"))) {
    base.add("paddy");
    base.add("rice");
  }
  if (Array.from(base).some((c) => c.includes("maize"))) {
    base.add("maize");
    base.add("corn");
  }
  if (Array.from(base).some((c) => c.includes("pepper"))) {
    base.add("bell pepper");
    base.add("capsicum");
  }
  if (Array.from(base).some((c) => c.includes("soy"))) {
    base.add("soybean");
    base.add("soyabean");
  }
  return base;
}

export async function ensureBrowserModelLoaded(): Promise<boolean> {
  if (typeof window === "undefined") return false;
  if (cachedSession && cachedLabels) return true;
  if (isLoadingModel) {
    for (let i = 0; i < 40; i++) {
      await new Promise((r) => setTimeout(r, 150));
      if (!isLoadingModel) break;
    }
    return Boolean(cachedSession && cachedLabels);
  }
  isLoadingModel = true;
  loadErrorMsg = null;
  try {
    const [labelsRes, regRes] = await Promise.all([
      fetch("/ml/crop_doctor_labels.json"),
      fetch("/ml/disease_knowledge_registry.json"),
    ]);
    if (!labelsRes.ok) throw new Error(`Labels HTTP ${labelsRes.status}`);
    cachedLabels = (await labelsRes.json()) as LabelMapAsset;
    if (regRes.ok) {
      cachedRegistry = (await regRes.json()) as DiseaseKnowledgeEntry[];
    }

    const ort = await import("onnxruntime-web");
    ort.env.wasm.wasmPaths = "/ort/";
    ort.env.wasm.numThreads = 1;

    const modelRes = await fetch("/ml/crop_doctor_model.onnx");
    if (!modelRes.ok) throw new Error(`ONNX model HTTP ${modelRes.status}`);
    const modelBytes = new Uint8Array(await modelRes.arrayBuffer());
    cachedSession = await ort.InferenceSession.create(modelBytes, {
      executionProviders: ["wasm"],
    });
    return true;
  } catch (err) {
    loadErrorMsg = err instanceof Error ? err.message : "Failed loading browser ONNX model.";
    cachedSession = null;
    return false;
  } finally {
    isLoadingModel = false;
  }
}

export async function getDiseaseRegistryList(): Promise<DiseaseKnowledgeEntry[]> {
  if (cachedRegistry.length > 0) return cachedRegistry;
  if (typeof window === "undefined") return [];
  try {
    const res = await fetch("/ml/disease_knowledge_registry.json");
    if (res.ok) {
      cachedRegistry = (await res.json()) as DiseaseKnowledgeEntry[];
    }
  } catch {
    // Ignore when offline before precache completes
  }
  return cachedRegistry;
}

export function getBrowserModelStatus(): BrowserModelStatus {
  return {
    modelLoaded: Boolean(cachedSession && cachedLabels),
    loading: isLoadingModel,
    numClasses: cachedLabels?.classes.length ?? 0,
    version: cachedLabels?.version ?? "unavailable",
    lastInferenceMs: lastInferMs,
    loadError: loadErrorMsg,
  };
}

function buildDisclaimer(lang: string): string {
  switch (lang.toLowerCase()) {
    case "te":
      return "ముఖ్య గమనిక: ఇది బ్రౌజర్ AI ఆధారిత ప్రాథమిక అంచనా మాత్రమే, తుది నిర్ధారణ కాదు. రసాయన మందుల మోతాదు కోసం సమీప KVK ని సంప్రదించండి.";
    case "hi":
      return "महत्वपूर्ण सूचना: यह केवल ब्राउज़र AI आधारित प्रारंभिक जांच है, पक्का निदान नहीं। किसी भी दवा की मात्रा के लिए नज़दीकी KVK से सलाह लें।";
    default:
      return "Important Notice: Preliminary in-browser ONNX AI screening only, NOT a confirmed lab diagnosis. Consult your local KVK before spraying pesticides.";
  }
}

function buildOfflineSafeTriage(
  cropType: string | null,
  cropAgeDays: number | null,
  languageCode: string,
  qualityNote: string,
  unsupportedCrop: boolean
): CropDoctorResponse {
  const advisory = cropType
    ? cachedRegistry.find((e) => e.crop.toLowerCase().includes(cropType.trim().toLowerCase()))
    : undefined;
  const reason =
    unsupportedCrop && cropType
      ? `Visual ONNX model was not trained on ${cropType}; showing ICAR/KVK advisory guidance instead of guessing.`
      : "Unable to identify the disease reliably. Please upload a clearer daylight leaf photo or consult your nearest KVK.";

  const causes: PossibleCause[] = advisory
    ? [
        {
          name: `${advisory.crop} — ${advisory.disease_name} (ICAR Reference)`,
          likelihood: unsupportedCrop ? "Unsupported visual crop; reference advisory" : "Offline safe triage",
          reasoning: advisory.common_symptoms,
        },
      ]
    : [
        {
          name: `Offline safe triage (${cropType || "Crop"})`,
          likelihood: "Low confidence — KVK verification advised",
          reasoning: unsupportedCrop ? `Visual model does not cover ${cropType} leaves.` : "Capture a sharp close-up leaf photo in daylight.",
        },
      ];

  return {
    analysis_id: -Date.now(),
    crop_type: cropType,
    crop_age_days: cropAgeDays,
    possible_causes: causes,
    top_candidates: [],
    confidence_level: "low",
    confidence_score: 0.2,
    is_uncertain: true,
    is_healthy: false,
    unsupported_crop: unsupportedCrop,
    uncertainty_reason: reason,
    follow_up_questions: ["Are symptoms stronger on lower older leaves or new upper shoots?", "Have you noticed insects under leaves or waterlogging?"],
    safe_next_steps: advisory?.safe_management_guidance ? [reason, advisory.safe_management_guidance] : [reason],
    prevention_guidance: advisory?.preventive_measures.length ? advisory.preventive_measures : ["Use certified seeds and good field drainage."],
    recommend_expert: true,
    disclaimer: buildDisclaimer(languageCode),
    provider_used: "browser_offline_safe_triage",
    is_live_ai: false,
    image_retained: false,
    image_quality_note: qualityNote,
    created_at: new Date().toISOString(),
    from_cache: true,
  };
}

async function decodeFileTo224Rgba(
  file: File
): Promise<{ rgba: Uint8ClampedArray; origW: number; origH: number; format: string }> {
  const MAX_BYTES = 10 * 1024 * 1024;
  if (!file || file.size <= 0) {
    throw new Error("Uploaded image file is empty.");
  }
  if (file.size > MAX_BYTES) {
    throw new Error("Image exceeds maximum allowed size of 10 MB.");
  }
  const allowedMimes = ["image/jpeg", "image/jpg", "image/png", "image/webp"];
  if (file.type && !allowedMimes.includes(file.type.toLowerCase())) {
    throw new Error(`Unsupported image format (${file.type}). Upload a valid JPEG, PNG, or WEBP leaf photo.`);
  }

  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error("Invalid or corrupted image file. Could not decode."));
      el.src = url;
    });
    const origW = img.naturalWidth || img.width;
    const origH = img.naturalHeight || img.height;
    if (origW < 32 || origH < 32) {
      throw new Error(`Image dimensions too small (${origW}x${origH}). Capture at least 32x32 pixels.`);
    }
    const canvas = document.createElement("canvas");
    canvas.width = 224;
    canvas.height = 224;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas 2D context unavailable.");
    ctx.drawImage(img, 0, 0, 224, 224);
    const data = ctx.getImageData(0, 0, 224, 224).data;
    const format = (file.type ? file.type.split("/")[1] : file.name.split(".").pop() || "IMAGE").toUpperCase();
    return { rgba: data, origW, origH, format };
  } finally {
    URL.revokeObjectURL(url);
  }
}

export async function analyzeImageInBrowserOnnx(
  file: File,
  options: { cropType?: string | null; cropAgeDays?: number | null; languageCode: string }
): Promise<CropDoctorResponse> {
  const { cropType, cropAgeDays = null, languageCode } = options;
  const cleanCrop = cropType?.trim() || null;

  const { rgba, origW, origH, format } = await decodeFileTo224Rgba(file);
  const quality = inspectRgbaQuality(rgba, origW, origH);
  const lowFoliage = quality.greenPct < 2.5 && quality.yellowPct < 2.5;
  const darkOrOver = quality.meanLuma < 35 || quality.meanLuma > 240;

  const loaded = await ensureBrowserModelLoaded();
  if (!loaded || !cachedSession || !cachedLabels) {
    throw new Error(
      loadErrorMsg ||
        "Crop Doctor ONNX model failed to load in browser. Ensure /ml/crop_doctor_model.onnx and /ort/ WASM assets are accessible, or use server-side inference."
    );
  }

  const supportedSet = buildSupportedCropSet(cachedLabels.classes);
  if (
    cleanCrop &&
    !Array.from(supportedSet).some((s) => s.includes(cleanCrop.toLowerCase()) || cleanCrop.toLowerCase().includes(s))
  ) {
    return buildOfflineSafeTriage(cleanCrop, cropAgeDays, languageCode, quality.message, true);
  }

  const nchw = rgbaPixelsToNormalizedNchw(rgba, 224, 224);
  const ort = await import("onnxruntime-web");
  const tensor = new ort.Tensor("float32", nchw, [1, 3, 224, 224]);
  const inputName = cachedSession.inputNames[0] || "input";
  const outputName = cachedSession.outputNames[0] || "logits";

  const t0 = performance.now();
  const outMap = await cachedSession.run({ [inputName]: tensor });
  lastInferMs = Math.round((performance.now() - t0) * 10) / 10;

  const rawLogits = outMap[outputName]?.data as Float32Array;
  const probs = softmaxCalibrated(rawLogits, cachedLabels.temperature);

  const ranked = probs
    .map((p, i) => ({ i, p }))
    .sort((a, b) => b.p - a.p)
    .slice(0, 3);

  const topCandidates: CropDoctorCandidate[] = ranked.map(({ i, p }) => {
    const cls = cachedLabels!.classes[i];
    return {
      class_id: cls.class_id,
      crop: cls.crop,
      disease_name: cls.disease_name,
      confidence: Number(p.toFixed(4)),
      registry_id: cls.registry_id,
    };
  });

  const top1 = topCandidates[0];
  const top2Conf = topCandidates[1]?.confidence ?? 0;
  const margin = top1.confidence - top2Conf;
  const entropy = -probs.reduce((acc, p) => (p > 1e-9 ? acc + p * Math.log(p) : acc), 0);
  const normEntropy = entropy / Math.max(1e-6, Math.log(probs.length));

  const uncertain =
    lowFoliage ||
    darkOrOver ||
    top1.confidence < cachedLabels.confidence_threshold ||
    (top1.confidence < 0.6 && margin < cachedLabels.margin_threshold) ||
    normEntropy > 0.78;

  const regEntry =
    !uncertain && top1.registry_id ? cachedRegistry.find((r) => r.id === top1.registry_id) : undefined;
  const isHealthy = !uncertain && top1.disease_name.toLowerCase().includes("healthy");

  const uncertaintyMsg = lowFoliage
    ? "Minimal plant foliage detected in photo. Unable to identify the disease reliably. Please upload a clearer image or consult your nearest KVK."
    : uncertain
      ? "Unable to identify the disease reliably. Please upload a clearer image or consult your nearest KVK."
      : null;

  const possibleCauses: PossibleCause[] =
    !uncertain && regEntry
      ? [
          {
            name: `${regEntry.crop} — ${regEntry.disease_name}`,
            likelihood: `Calibrated ${Math.round(top1.confidence * 100)}% (Browser ONNX WASM)`,
            reasoning: `${regEntry.visual_symptoms} Reference: ${regEntry.references[0] || "ICAR/KVK"}.`,
          },
          ...topCandidates.slice(1).map((alt) => ({
            name: `${alt.crop} — ${alt.disease_name}`,
            likelihood: `Differential (${Math.round(alt.confidence * 100)}%)`,
            reasoning: "Verify distinct field lesions before acting.",
          })),
        ]
      : !uncertain
        ? topCandidates.map((c) => ({
            name: `${c.crop} — ${c.disease_name}`,
            likelihood: `Calibrated ${Math.round(c.confidence * 100)}% (Browser ONNX WASM)`,
            reasoning: "Visual pattern matched locally via MobileNetV3 ONNX.",
          }))
        : [
            {
              name: "Low-confidence visual screening",
              likelihood: `Unable to confirm (${Math.round(top1.confidence * 100)}%)`,
              reasoning: "Visual evidence did not pass confidence calibration threshold.",
            },
          ];

  const safeNextSteps: string[] = [];
  if (uncertaintyMsg) safeNextSteps.push(uncertaintyMsg);
  if (regEntry?.safe_management_guidance) safeNextSteps.push(regEntry.safe_management_guidance);
  if (safeNextSteps.length === 0) {
    safeNextSteps.push("Share clear daylight leaf close-ups with your local Krishi Vigyan Kendra (KVK).");
  }

  return {
    analysis_id: -Date.now(),
    crop_type: !uncertain ? top1.crop : cleanCrop || top1.crop,
    crop_age_days: cropAgeDays,
    possible_causes: possibleCauses,
    top_candidates: topCandidates,
    confidence_level: uncertain ? "low" : top1.confidence >= 0.78 ? "high" : "medium",
    confidence_score: top1.confidence,
    is_uncertain: uncertain,
    is_healthy: isHealthy,
    unsupported_crop: false,
    uncertainty_reason: uncertaintyMsg,
    follow_up_questions: [
      "Are symptoms on lower older leaves or young upper shoots?",
      "Have you observed whiteflies, thrips, or mites on leaf undersides?",
    ],
    safe_next_steps: safeNextSteps,
    prevention_guidance:
      regEntry?.preventive_measures.length
        ? regEntry.preventive_measures
        : ["Use certified disease-free seed, proper drainage, and sticky traps."],
    recommend_expert: uncertain || !isHealthy,
    disclaimer: buildDisclaimer(languageCode),
    provider_used: "browser_onnx_mobilenetv3_wasm",
    model_version: "MobileNetV3-Small ONNX v1.0 (35 classes, 15 crops; 63.53% held-out top-1)",
    inference_mode: "REAL LOCAL AI INFERENCE (Browser ONNX Runtime Web WASM)",
    image_metadata: {
      format,
      width: origW,
      height: origH,
      size_bytes: file.size,
    },
    is_live_ai: false,
    image_retained: false,
    image_quality_note: `${quality.message}${lastInferMs != null ? ` ONNX runtime ${lastInferMs} ms.` : ""}`,
    created_at: new Date().toISOString(),
    from_cache: false,
  };
}
