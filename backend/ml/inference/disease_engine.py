from __future__ import annotations

import io
import json
import logging
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import numpy as np
from PIL import Image, ImageFilter, ImageOps, ImageStat

try:
    import onnxruntime as ort
except ImportError:  # pragma: no cover
    ort = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

ML_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_PATH = ML_ROOT / "models" / "crop_doctor_mobilenetv3.onnx"
DEFAULT_CLASS_MAP_PATH = ML_ROOT / "disease_class_map.json"
DEFAULT_REGISTRY_PATH = ML_ROOT / "model_registry" / "disease_knowledge_registry.json"
DEFAULT_EVAL_REPORT_PATH = ML_ROOT / "evaluation" / "eval_report.json"

IMAGENET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(1, 3, 1, 1)
IMAGENET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(1, 3, 1, 1)

LOW_CONFIDENCE_MSG = "Unable to identify the disease reliably. Please upload a clearer image or consult your nearest KVK."


@dataclass
class CandidatePrediction:
    class_id: str
    crop: str
    disease_name: str
    confidence: float
    registry_id: Optional[str] = None


@dataclass
class LocalVisionInference:
    model_available: bool
    identified_crop: Optional[str]
    top_candidates: list[CandidatePrediction] = field(default_factory=list)
    confidence_level: str = "low"
    confidence_score: float = 0.0
    is_uncertain: bool = True
    is_healthy: bool = False
    unsupported_crop: bool = False
    uncertainty_reason: Optional[str] = None
    matched_registry_entry: Optional[dict[str, Any]] = None
    inference_ms: float = 0.0
    model_version: str = "unavailable"


def inspect_image_quality(rgb_image: Image.Image) -> dict[str, Any]:
    """Compute objective resolution, brightness, edge sharpness, and foliage presence."""
    width, height = rgb_image.size
    thumb = rgb_image.copy()
    thumb.thumbnail((160, 160))
    pixel_getter = getattr(thumb, "get_flattened_data", thumb.getdata)
    pixels = list(pixel_getter())
    total = max(1, len(pixels))
    green_count = 0
    yellow_brown_count = 0
    for r, g, b in pixels:
        if g > r + 8 and g > b + 8 and g >= 45:
            green_count += 1
        elif r >= 95 and g >= 65 and b <= g * 0.78 and abs(r - g) <= 65:
            yellow_brown_count += 1

    gray = thumb.convert("L")
    brightness = float(ImageStat.Stat(gray).mean[0])
    sharpness = float(ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES)).stddev[0])

    green_pct = round((green_count / total) * 100.0, 1)
    yellow_pct = round((yellow_brown_count / total) * 100.0, 1)
    warnings: list[str] = []
    if min(width, height) < 100:
        warnings.append("Image resolution is very low; capture a closer leaf view if possible.")
    if brightness < 42.0:
        warnings.append("Photo is quite dark; shoot in natural daylight without flash glare.")
    elif brightness > 235.0:
        warnings.append("Photo appears overexposed; avoid harsh direct reflection on leaves.")
    if sharpness < 6.0 and max(width, height) >= 200:
        warnings.append("Leaf edges appear slightly blurry; hold steady and tap to focus on affected tissue.")
    if green_pct < 3.0 and yellow_pct < 3.0:
        warnings.append("Minimal plant foliage color detected; ensure crop leaves or stems fill the frame.")

    return {
        "width": width,
        "height": height,
        "brightness": round(brightness, 1),
        "sharpness": round(sharpness, 1),
        "green_foliage_pct": green_pct,
        "yellow_brown_pct": yellow_pct,
        "quality_warning": " ".join(warnings) if warnings else None,
        "quality_note": (
            " ".join(warnings)
            if warnings
            else f"Clean EXIF-stripped photo ({width}x{height}, green foliage ~{green_pct}%)."
        ),
    }


def _softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    t = max(0.1, float(temperature))
    scaled = logits / t
    shifted = scaled - np.max(scaled)
    exp_vals = np.exp(shifted)
    return exp_vals / np.sum(exp_vals)


class DiseaseRegistryStore:
    def __init__(self, registry_path: Path = DEFAULT_REGISTRY_PATH) -> None:
        self.registry_path = registry_path
        self._items: list[dict[str, Any]] = []
        self._by_id: dict[str, dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        if self.registry_path.exists():
            data = json.loads(self.registry_path.read_text(encoding="utf-8"))
            self._items = list(data)
            self._by_id = {str(x["id"]): x for x in self._items}
        else:
            self._items = []
            self._by_id = {}

    def list_all(self, *, crop: Optional[str] = None, model_supported: Optional[bool] = None) -> list[dict[str, Any]]:
        rows = self._items
        if crop and crop.strip():
            c_low = crop.strip().lower()
            rows = [r for r in rows if c_low in str(r.get("crop", "")).lower()]
        if model_supported is not None:
            rows = [r for r in rows if bool(r.get("model_supported")) == model_supported]
        return rows

    def get_by_id(self, disease_id: str) -> Optional[dict[str, Any]]:
        return self._by_id.get(disease_id)

    def list_crops(self) -> list[dict[str, Any]]:
        by_crop: dict[str, dict[str, Any]] = {}
        for item in self._items:
            c = str(item.get("crop", "Unknown"))
            cur = by_crop.setdefault(
                c,
                {"crop": c, "total_entries": 0, "visual_model_classes": 0, "advisory_only_classes": 0},
            )
            cur["total_entries"] += 1
            if item.get("model_supported"):
                cur["visual_model_classes"] += 1
            else:
                cur["advisory_only_classes"] += 1
        return sorted(by_crop.values(), key=lambda x: x["crop"])


class CropDoctorOnnxEngine:
    """Offline zero-key ONNX Runtime MobileNetV3 crop disease classifier with calibrated rejection."""

    def __init__(
        self,
        model_path: Path = DEFAULT_MODEL_PATH,
        class_map_path: Path = DEFAULT_CLASS_MAP_PATH,
        registry: Optional[DiseaseRegistryStore] = None,
    ) -> None:
        self.model_path = model_path
        self.class_map_path = class_map_path
        self.registry = registry or DiseaseRegistryStore()
        self.session: Any = None
        self.input_name: str = "input"
        self.class_map: dict[str, Any] = {}
        self.classes: list[dict[str, Any]] = []
        self.supported_crops_lower: set[str] = set()
        self.temperature: float = 1.0
        self.confidence_threshold: float = 0.45
        self.margin_threshold: float = 0.12
        self._load()

    def _load(self) -> None:
        if self.class_map_path.exists():
            self.class_map = json.loads(self.class_map_path.read_text(encoding="utf-8"))
            self.classes = list(self.class_map.get("classes", []))
            self.temperature = float(self.class_map.get("temperature", 1.0))
            self.confidence_threshold = float(self.class_map.get("confidence_threshold", 0.45))
            self.margin_threshold = float(self.class_map.get("margin_threshold", 0.12))
            self.supported_crops_lower = {
                str(c.get("crop", "")).strip().lower() for c in self.classes if c.get("crop")
            }
            # Include common Indian synonyms for crop matching
            if "paddy (rice)" in self.supported_crops_lower:
                self.supported_crops_lower.update({"paddy", "rice"})
            if "maize (corn)" in self.supported_crops_lower:
                self.supported_crops_lower.update({"maize", "corn"})
            if "bell pepper / capsicum" in self.supported_crops_lower:
                self.supported_crops_lower.update({"bell pepper", "capsicum"})
            if "soybean" in self.supported_crops_lower:
                self.supported_crops_lower.update({"soybean", "soyabean"})

        if ort is not None and self.model_path.exists() and self.classes:
            try:
                opts = ort.SessionOptions()
                opts.intra_op_num_threads = 2
                self.session = ort.InferenceSession(
                    str(self.model_path),
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )
                self.input_name = self.session.get_inputs()[0].name
            except Exception as exc:
                logger.warning("Failed loading ONNX model at %s: %s", self.model_path, exc)
                self.session = None

    def is_ready(self) -> bool:
        return self.session is not None and bool(self.classes)

    def _is_crop_supported_visually(self, crop_type: Optional[str]) -> bool:
        if not crop_type or not crop_type.strip():
            return True
        c_low = crop_type.strip().lower()
        return any(sup in c_low or c_low in sup for sup in self.supported_crops_lower)

    def model_info(self) -> dict[str, Any]:
        eval_summary: dict[str, Any] = {}
        if DEFAULT_EVAL_REPORT_PATH.exists():
            try:
                eval_summary = json.loads(DEFAULT_EVAL_REPORT_PATH.read_text(encoding="utf-8"))
            except Exception:
                eval_summary = {}
        size_bytes = self.model_path.stat().st_size if self.model_path.exists() else 0
        return {
            "model_available": self.is_ready(),
            "architecture": self.class_map.get("architecture", "MobileNetV3-Small (ImageNet Transfer Learning)"),
            "runtime": "onnxruntime",
            "model_file": self.model_path.name if self.model_path.exists() else None,
            "model_size_bytes": size_bytes,
            "num_classes": len(self.classes),
            "supported_visual_crops": sorted({c.get("crop", "") for c in self.classes if c.get("crop")}),
            "temperature": self.temperature,
            "confidence_threshold": self.confidence_threshold,
            "evaluation_summary": eval_summary.get("overall", {}),
            "datasets": eval_summary.get("datasets", []),
        }

    def predict(
        self,
        image_bytes: bytes,
        *,
        crop_type: Optional[str] = None,
        quality_meta: Optional[dict[str, Any]] = None,
    ) -> LocalVisionInference:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgb = ImageOps.exif_transpose(img).convert("RGB")
        q_meta = quality_meta or inspect_image_quality(rgb)

        if not self._is_crop_supported_visually(crop_type):
            return LocalVisionInference(
                model_available=self.is_ready(),
                identified_crop=crop_type.strip() if crop_type else None,
                confidence_level="low",
                confidence_score=0.0,
                is_uncertain=True,
                unsupported_crop=True,
                uncertainty_reason=(
                    f"Visual disease model was not trained on {crop_type}; showing curated ICAR/KVK advisory guidance instead of guessing."
                ),
                model_version=str(self.class_map.get("version", "unavailable")),
            )

        if not self.is_ready():
            return LocalVisionInference(
                model_available=False,
                identified_crop=crop_type.strip() if crop_type else None,
                confidence_level="low",
                confidence_score=0.0,
                is_uncertain=True,
                uncertainty_reason="Local ONNX disease model weights are not yet loaded on server.",
                model_version="unavailable",
            )

        # Preprocess 224x224 center-cropped/resized RGB tensor matching torchvision evaluation transform
        resized = rgb.resize((224, 224), Image.Resampling.BILINEAR)
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        chw = np.transpose(arr, (2, 0, 1))[None, ...]
        inp = (chw - IMAGENET_MEAN) / IMAGENET_STD

        t0 = time.perf_counter()
        logits = self.session.run(None, {self.input_name: inp})[0][0]
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        probs = _softmax(np.asarray(logits, dtype=np.float64), temperature=self.temperature)
        ranked_idx = np.argsort(-probs)[:3]
        candidates: list[CandidatePrediction] = []
        for idx in ranked_idx:
            meta = self.classes[int(idx)]
            candidates.append(
                CandidatePrediction(
                    class_id=str(meta["class_id"]),
                    crop=str(meta["crop"]),
                    disease_name=str(meta["disease_name"]),
                    confidence=round(float(probs[int(idx)]), 4),
                    registry_id=meta.get("registry_id"),
                )
            )

        top1 = candidates[0]
        top2_prob = candidates[1].confidence if len(candidates) > 1 else 0.0
        margin = top1.confidence - top2_prob
        entropy = float(-np.sum(probs * np.log(np.clip(probs, 1e-12, 1.0))))
        max_entropy = math.log(max(2, len(probs)))
        norm_entropy = entropy / max(1e-6, max_entropy)

        # Out-of-distribution / low quality / low confidence rejection
        no_foliage = float(q_meta.get("green_foliage_pct", 10.0)) < 2.5 and float(q_meta.get("yellow_brown_pct", 10.0)) < 2.5
        too_dark_or_blurry = float(q_meta.get("brightness", 100.0)) < 35.0 or (
            float(q_meta.get("sharpness", 15.0)) < 4.5 and min(q_meta.get("width", 224), q_meta.get("height", 224)) >= 120
        )

        is_uncertain = False
        reason: Optional[str] = None
        if no_foliage:
            is_uncertain = True
            reason = "Out-of-distribution image: minimal leaf/foliage features detected. " + LOW_CONFIDENCE_MSG
        elif too_dark_or_blurry:
            is_uncertain = True
            reason = "Image is too dark or blurry for reliable symptom detection. " + LOW_CONFIDENCE_MSG
        elif top1.confidence < self.confidence_threshold or (top1.confidence < 0.60 and margin < self.margin_threshold) or norm_entropy > 0.78:
            is_uncertain = True
            reason = LOW_CONFIDENCE_MSG

        conf_level = "low" if is_uncertain else ("high" if top1.confidence >= 0.78 else "medium")
        matched_entry = self.registry.get_by_id(top1.registry_id) if (not is_uncertain and top1.registry_id) else None
        is_healthy = (not is_uncertain) and ("healthy" in top1.disease_name.lower())

        return LocalVisionInference(
            model_available=True,
            identified_crop=top1.crop if not is_uncertain else (crop_type.strip() if crop_type else top1.crop),
            top_candidates=candidates,
            confidence_level=conf_level,
            confidence_score=top1.confidence,
            is_uncertain=is_uncertain,
            is_healthy=is_healthy,
            unsupported_crop=False,
            uncertainty_reason=reason,
            matched_registry_entry=matched_entry,
            inference_ms=elapsed_ms,
            model_version=str(self.class_map.get("version", "1.0.0")),
        )


_registry_store = DiseaseRegistryStore()
_onnx_engine = CropDoctorOnnxEngine(registry=_registry_store)


def get_disease_registry() -> DiseaseRegistryStore:
    return _registry_store


def get_crop_doctor_engine() -> CropDoctorOnnxEngine:
    return _onnx_engine

