import io
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageFilter, ImageOps, ImageStat, UnidentifiedImageError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.diagnostics import get_diagnostics_registry
from app.db.models import CropAnalysisRecord, User
from app.providers.ai_provider import ConfigurableAIProvider, VisionAnalysisResult
from app.providers.languages import get_language_spec
from ml.inference.disease_engine import get_crop_doctor_engine, get_disease_registry


DISCLAIMER_BY_LANG = {
    "te": "ముఖ్య గమనిక: ఇది AI ఆధారిత ప్రాథమిక అంచనా మాత్రమే, తుది నిర్ధారణ కాదు. రసాయన మందుల మోతాదు కోసం దయచేసి మీ సమీప కృషి విజ్ఞాన కేంద్రం (KVK) లేదా వ్యవసాయ అధికారిని సంప్రదించండి.",
    "hi": "महत्वपूर्ण सूचना: यह केवल AI आधारित प्रारंभिक जांच है, पक्का निदान नहीं। किसी भी कीटनाशक की मात्रा के लिए कृपया नजदीकी कृषि विज्ञान केंद्र (KVK) या कृषि अधिकारी से सलाह लें।",
    "en": "Important Notice: This is a preliminary AI-assisted triage, NOT a confirmed diagnosis. Never apply chemical pesticides without consulting a local Krishi Vigyan Kendra (KVK) or certified agronomist for verified crop-specific dosages.",
}


def _safe_triage_fallback(
    crop_type: Optional[str],
    crop_age_days: Optional[int],
    symptoms: Optional[str],
    affected_area: Optional[str],
    language_code: str,
) -> VisionAnalysisResult:
    """
    Honest fallback when no cloud vision API key is configured.
    Never invents a fake disease identification from a raw file; clearly sets
    confidence_level='low' and guides the farmer with safe scouting & KVK escalation.
    """
    lang = get_language_spec(language_code).code
    sym_lower = (symptoms or "").lower()
    crop_label = crop_type or "Crop"

    causes: list[dict[str, str]] = []
    if any(k in sym_lower for k in ["yellow", "పసుపు", "पील"]):
        causes.append(
            {
                "name": "Possible nutrient deficiency (Nitrogen / Magnesium) or root waterlogging",
                "likelihood": "Possible (unverified visually)",
                "reasoning": "Yellowing reported in symptoms; exact visual confirmation requires Vision AI key or expert inspection.",
            }
        )
        causes.append(
            {
                "name": "Possible sucking pest stress (Whitefly / Aphids / Thrips)",
                "likelihood": "Possible (unverified visually)",
                "reasoning": "Sucking pests frequently cause chlorosis and curling on cotton, chilli, and vegetables.",
            }
        )
    elif any(k in sym_lower for k in ["spot", "blight", "మచ్చ", "दाग", "धब्ब"]):
        causes.append(
            {
                "name": "Possible fungal or bacterial leaf spot / early blight",
                "likelihood": "Possible (unverified visually)",
                "reasoning": "Spot symptoms reported; humid conditions increase fungal leaf spot risk.",
            }
        )
    else:
        causes.append(
            {
                "name": f"Visual assessment unavailable without Vision AI key ({crop_label})",
                "likelihood": "Low confidence – requires expert or Vision AI",
                "reasoning": "Your photo was received safely, but automated cloud vision analysis is not configured on this server.",
            }
        )

    if lang == "te":
        follow_ups = [
            "ఇది ఏ పంట మరియు విత్తిన తర్వాత ఎన్ని రోజులు అయ్యాయి?",
            "ఈ సమస్య కొత్త పై ఆకులపై ఉందా లేక పాత కింది ఆకులపై ఉందా?",
            "పొలంలో నీరు నిలవడం లేదా వర్షం ఎక్కువగా పడటం జరిగిందా?",
            "ఆకుల వెనుక భాగంలో చిన్న పురుగులు లేదా బూజు కనిపిస్తున్నాయా?",
        ]
        next_steps = [
            "ప్రభావితమైన ఆకుల దగ్గరి ఫోటోలను మంచి వెలుతురులో తీసి దగ్గరలోని KVK / రైతు సేవా కేంద్రంలో చూపించండి.",
            "పొలంలో మురుగునీరు నిలవకుండా కాలువలు శుభ్రం చేయండి.",
            "నిర్ధారణ లేకుండా ఎరువులు లేదా పురుగుమందులు పిచికారీ చేయవద్దు.",
        ]
        prevention = [
            "పంట మార్పిడి మరియు శుభ్రమైన విత్తనాలను ఉపయోగించండి.",
            "పొలంలో కలుపు మొక్కలను తొలగించి గాలి ప్రసరణ ఉండేలా చూడండి.",
            "పసుపు/నీలం అంటుకునే ట్రాప్‌లతో రసం పీల్చే పురుగులను గమనించండి.",
        ]
    elif lang == "hi":
        follow_ups = [
            "यह कौन-सी फसल है और बुवाई को कितने दिन हुए हैं?",
            "लक्षण ऊपर की नई पत्तियों पर हैं या नीचे की पुरानी पत्तियों पर?",
            "क्या हाल में खेत में पानी जमा हुआ था या अधिक सिंचाई हुई?",
            "क्या पत्तियों के नीचे छोटे कीड़े या सफेद चूर्ण दिख रहा है?",
        ]
        next_steps = [
            "दिन की साफ रोशनी में पास से ली गई फोटो नजदीकी कृषि विज्ञान केंद्र (KVK) या कृषि अधिकारी को दिखाएं।",
            "यदि खेत में पानी जमा है तो जल निकासी की व्यवस्था करें।",
            "पक्की जांच के बिना किसी रासायनिक कीटनाशक का छिड़काव न करें।",
        ]
        prevention = [
            "फसल चक्र अपनाएं और प्रमाणित स्वस्थ बीज का उपयोग करें।",
            "खेत से खरपतवार हटाएं और पौधों के बीच हवा का प्रवाह बनाए रखें।",
            "रस चूसने वाले कीटों की निगरानी के लिए पीले/नीले स्टिकी ट्रैप लगाएं।",
        ]
    else:
        follow_ups = [
            "What is the exact crop name and how many days old is the crop?",
            "Are the symptoms on older lower leaves or newer upper leaves?",
            "How much of the field is affected (a few plants, patches, or whole plot)?",
            "Have you noticed waterlogging, insects under the leaves, or recent sprayings?",
        ]
        next_steps = [
            "Share clear daylight close-up photos with your local Krishi Vigyan Kendra (KVK) or State Agriculture Officer.",
            "Ensure excess rainwater drains out of the root zone if soil is saturated.",
            "Avoid spraying unverified pesticide mixtures until the cause is confirmed.",
        ]
        prevention = [
            "Use certified disease-free seeds and follow recommended plant spacing.",
            "Keep field bunds weed-free to reduce pest shelter.",
            "Use yellow/blue sticky traps or pheromone traps for early pest monitoring.",
        ]

    # Slightly higher confidence only if rich metadata was supplied, still kept strictly low without Vision AI
    score = 0.25 if (crop_type and symptoms) else 0.15
    return VisionAnalysisResult(
        possible_causes=causes,
        confidence_level="low",
        confidence_score=score,
        follow_up_questions=follow_ups,
        safe_next_steps=next_steps,
        prevention_guidance=prevention,
        recommend_expert=True,
        provider_used="safe_triage_no_vision_key",
    )


def _sanitize_and_inspect_image(image_bytes: bytes) -> tuple[bytes, str, str, dict[str, Any]]:
    """
    Validate raster image integrity, strip EXIF/GPS privacy metadata via RGB re-encoding,
    and compute objective visual quality & foliage metrics (never fabricating diagnoses).
    """
    with Image.open(io.BytesIO(image_bytes)) as img:
        img.verify()

    with Image.open(io.BytesIO(image_bytes)) as raw_img:
        fmt = (raw_img.format or "JPEG").upper()
        oriented = ImageOps.exif_transpose(raw_img)
        rgb = oriented.convert("RGB")
        width, height = rgb.size
        # Downsample thumbnail purely for fast brightness / sharpness / foliage-presence check
        thumb = rgb.copy()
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

        clean_buf = io.BytesIO()
        if fmt == "PNG":
            rgb.save(clean_buf, format="PNG", optimize=True)
            ext = "png"
            mime_type = "image/png"
        else:
            rgb.save(clean_buf, format="JPEG", quality=88, optimize=True)
            ext = "jpg"
            mime_type = "image/jpeg"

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

    quality_note = (
        " ".join(warnings)
        if warnings
        else f"Clean EXIF-stripped photo ({width}x{height}, green foliage ~{green_pct}%)."
    )
    return (
        clean_buf.getvalue(),
        ext,
        mime_type,
        {
            "format": ext.upper(),
            "width": width,
            "height": height,
            "brightness": round(brightness, 1),
            "sharpness": round(sharpness, 1),
            "green_foliage_pct": green_pct,
            "yellow_brown_pct": yellow_pct,
            "quality_warning": " ".join(warnings) if warnings else None,
            "quality_note": quality_note,
        },
    )


class CropDoctorService:
    """Validates uploaded crop images, strips EXIF, runs configured vision/ML triage, and enforces retention."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.ai_provider = ConfigurableAIProvider()

    async def analyze_upload(
        self,
        db: Session,
        user: Optional[User],
        image_bytes: bytes,
        original_filename: str,
        crop_type: Optional[str],
        crop_age_days: Optional[int],
        symptoms: Optional[str],
        affected_area: Optional[str],
        language_code: str,
        retain_image: bool = True,
    ) -> dict[str, Any]:
        max_bytes = self.settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
        if not image_bytes:
            raise ValueError("Uploaded image file is empty.")
        if len(image_bytes) > max_bytes:
            raise ValueError(f"Image exceeds maximum allowed size of {self.settings.MAX_IMAGE_SIZE_MB} MB.")

        try:
            clean_bytes, ext, mime_type, quality_meta = _sanitize_and_inspect_image(image_bytes)
        except (UnidentifiedImageError, Exception) as exc:
            raise ValueError("Invalid image file. Please upload a valid JPEG or PNG crop photograph.") from exc

        uid_label = str(user.id) if user is not None else "guest"
        safe_name = f"user_{uid_label}_{uuid.uuid4().hex}.{ext}"
        save_path: Path = self.settings.upload_path / safe_name
        stored_path = "[deleted_by_privacy_setting]"
        if retain_image and user is not None:
            save_path.write_bytes(clean_bytes)
            stored_path = str(save_path)

        lang_spec = get_language_spec(language_code)
        local_res = get_crop_doctor_engine().predict(
            clean_bytes,
            crop_type=crop_type,
            quality_meta=quality_meta,
        )
        if local_res.model_available:
            get_diagnostics_registry().record_success(
                "crop_doctor",
                data_source="MobileNetV3-Small ONNX (Server ONNX Runtime)",
                api_response_status="LOCAL_ONNX_INFERENCE",
                cache_status="model_loaded",
                records_retrieved=len(local_res.top_candidates),
                updated_data=False,
            )
        else:
            get_diagnostics_registry().record_failure(
                "crop_doctor",
                error="Local ONNX model file unavailable",
                connection_status="degraded",
                api_response_status="MODEL_UNAVAILABLE",
                cache_status="missing_weights",
            )

        vision_res: Optional[VisionAnalysisResult] = None
        top_candidates_payload = [
            {
                "class_id": c.class_id,
                "crop": c.crop,
                "disease_name": c.disease_name,
                "confidence": c.confidence,
                "registry_id": c.registry_id,
            }
            for c in local_res.top_candidates
        ]

        if local_res.model_available and not local_res.is_uncertain and local_res.matched_registry_entry:
            entry = local_res.matched_registry_entry
            top1 = local_res.top_candidates[0]
            causes = [
                {
                    "name": f"{entry['crop']} — {entry['disease_name']}",
                    "likelihood": f"Calibrated confidence {int(top1.confidence * 100)}% (Offline Open-Source Model)",
                    "reasoning": f"{entry['visual_symptoms']} Scientific: {entry.get('scientific_name') or 'N/A'}. Reference: {', '.join(entry.get('references', [])[:2])}.",
                }
            ]
            for alt in local_res.top_candidates[1:]:
                causes.append(
                    {
                        "name": f"{alt.crop} — {alt.disease_name}",
                        "likelihood": f"Secondary candidate ({int(alt.confidence * 100)}%)",
                        "reasoning": "Included among top-3 calibrated predictions for differential verification.",
                    }
                )
            vision_res = VisionAnalysisResult(
                possible_causes=causes,
                confidence_level=local_res.confidence_level,
                confidence_score=local_res.confidence_score,
                follow_up_questions=[
                    "Are symptoms mainly on older lower leaves or young upper shoots?",
                    "Have you observed insects underneath leaves or recent rain/waterlogging?",
                    "How much of the field shows similar leaf patterns?",
                ],
                safe_next_steps=[
                    entry["safe_management_guidance"],
                    f"Visual signs to confirm: {entry['common_symptoms']}",
                ],
                prevention_guidance=list(entry.get("preventive_measures", [])),
                recommend_expert=(not local_res.is_healthy) or local_res.confidence_level != "high",
                provider_used="local_onnx_mobilenetv3",
                is_live_ai=False,
                identified_crop=local_res.identified_crop,
            )

        if vision_res is None:
            vision_res = await self.ai_provider.analyze_crop_image(
                image_bytes=clean_bytes,
                mime_type=mime_type,
                crop_type=crop_type,
                crop_age_days=crop_age_days,
                symptoms=symptoms,
                affected_area=affected_area,
                language_code=lang_spec.code,
            )

        if vision_res is None:
            vision_res = _safe_triage_fallback(
                crop_type=crop_type,
                crop_age_days=crop_age_days,
                symptoms=symptoms,
                affected_area=affected_area,
                language_code=lang_spec.code,
            )
            if local_res.unsupported_crop and crop_type:
                advisory_matches = get_disease_registry().list_all(crop=crop_type.strip())
                if advisory_matches:
                    m = advisory_matches[0]
                    vision_res.possible_causes.insert(
                        0,
                        {
                            "name": f"{m['crop']} — {m['disease_name']} (ICAR Advisory Reference)",
                            "likelihood": "Advisory guidance only (crop outside visual ML weights)",
                            "reasoning": m["common_symptoms"],
                        },
                    )
                    vision_res.safe_next_steps.insert(0, m["safe_management_guidance"])
            elif local_res.model_available and local_res.uncertainty_reason:
                vision_res.safe_next_steps.insert(0, local_res.uncertainty_reason)
                if local_res.top_candidates:
                    top_hint = ", ".join(f"{c.crop} {c.disease_name} ({int(c.confidence * 100)}%)" for c in local_res.top_candidates)
                    vision_res.possible_causes.append(
                        {
                            "name": "Low-confidence visual candidates (unconfirmed)",
                            "likelihood": "Rejected below certainty threshold",
                            "reasoning": f"Tentative candidates ({top_hint}) did not pass calibration/quality checks.",
                        }
                    )

        effective_crop_type = (crop_type.strip() if crop_type else None) or vision_res.identified_crop
        next_steps = list(vision_res.safe_next_steps)
        if quality_meta.get("quality_warning"):
            next_steps.insert(0, f"Photo quality tip: {quality_meta['quality_warning']}")

        disclaimer = DISCLAIMER_BY_LANG.get(lang_spec.code, DISCLAIMER_BY_LANG["en"])

        now_utc = datetime.now(timezone.utc)
        analysis_id = 0
        created_at = now_utc
        if user is not None:
            record = CropAnalysisRecord(
                user_id=user.id,
                image_path=stored_path,
                crop_type=effective_crop_type,
                crop_age_days=crop_age_days,
                reported_symptoms=symptoms,
                affected_area=affected_area,
                language_code=lang_spec.code,
                possible_causes=vision_res.possible_causes,
                confidence_level=vision_res.confidence_level,
                confidence_score=vision_res.confidence_score,
                follow_up_questions=vision_res.follow_up_questions,
                safe_next_steps=next_steps,
                prevention_guidance=vision_res.prevention_guidance,
                recommend_expert=vision_res.recommend_expert,
                disclaimer=disclaimer,
                provider_used=vision_res.provider_used,
            )
            db.add(record)
            db.commit()
            db.refresh(record)
            analysis_id = record.id
            created_at = record.created_at

        is_uncertain_final = bool(
            (not vision_res.is_live_ai and (local_res.is_uncertain or local_res.unsupported_crop or not local_res.model_available))
            or vision_res.confidence_level == "low"
        )
        uncertainty_reason_final = (
            local_res.uncertainty_reason
            if (not vision_res.is_live_ai and (local_res.is_uncertain or local_res.unsupported_crop))
            else None
        )

        return {
            "analysis_id": analysis_id,
            "crop_type": effective_crop_type,
            "crop_age_days": crop_age_days,
            "possible_causes": vision_res.possible_causes,
            "top_candidates": top_candidates_payload,
            "confidence_level": vision_res.confidence_level,
            "confidence_score": vision_res.confidence_score,
            "is_uncertain": is_uncertain_final,
            "is_healthy": local_res.is_healthy if vision_res.provider_used == "local_onnx_mobilenetv3" else False,
            "unsupported_crop": local_res.unsupported_crop if not vision_res.is_live_ai else False,
            "uncertainty_reason": uncertainty_reason_final,
            "follow_up_questions": vision_res.follow_up_questions or [],
            "safe_next_steps": next_steps,
            "prevention_guidance": vision_res.prevention_guidance,
            "recommend_expert": vision_res.recommend_expert,
            "disclaimer": disclaimer,
            "provider_used": vision_res.provider_used,
            "model_version": "MobileNetV3-Small ONNX v1.0 (35 classes, 15 crops; 63.53% held-out top-1)",
            "inference_mode": (
                "LIVE API DATA (Cloud Vision AI)"
                if vision_res.is_live_ai
                else "REAL LOCAL AI INFERENCE (Server ONNX Runtime)"
                if vision_res.provider_used == "local_onnx_mobilenetv3"
                else "UNVERIFIED TRIAGE (Local ONNX uncertain/OOD & no cloud vision key)"
            ),
            "image_metadata": {
                "format": quality_meta.get("format"),
                "width": quality_meta.get("width"),
                "height": quality_meta.get("height"),
                "size_bytes": len(image_bytes),
            },
            "is_live_ai": vision_res.is_live_ai,
            "image_retained": bool(retain_image and user is not None),
            "image_quality_note": quality_meta.get("quality_note"),
            "created_at": created_at,
        }

    @staticmethod
    def list_history(db: Session, user_id: int, limit: int = 20) -> list[dict[str, Any]]:
        rows = (
            db.query(CropAnalysisRecord)
            .filter(CropAnalysisRecord.user_id == user_id)
            .order_by(CropAnalysisRecord.created_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "analysis_id": r.id,
                "crop_type": r.crop_type,
                "crop_age_days": r.crop_age_days,
                "possible_causes": r.possible_causes,
                "confidence_level": r.confidence_level,
                "confidence_score": r.confidence_score,
                "follow_up_questions": r.follow_up_questions or [],
                "safe_next_steps": r.safe_next_steps,
                "prevention_guidance": r.prevention_guidance,
                "recommend_expert": r.recommend_expert,
                "disclaimer": r.disclaimer,
                "provider_used": r.provider_used,
                "is_live_ai": str(r.provider_used).endswith("_vision") or r.provider_used == "huggingface_plant_disease_cv",
                "image_retained": not str(r.image_path).startswith("[deleted"),
                "image_quality_note": None,
                "created_at": r.created_at,
            }
            for r in rows
        ]

    @staticmethod
    def delete_record(db: Session, user_id: int, analysis_id: int) -> bool:
        row = (
            db.query(CropAnalysisRecord)
            .filter(CropAnalysisRecord.id == analysis_id, CropAnalysisRecord.user_id == user_id)
            .first()
        )
        if not row:
            return False
        if row.image_path and not str(row.image_path).startswith("[deleted"):
            try:
                Path(row.image_path).unlink(missing_ok=True)
            except OSError:
                pass
        db.delete(row)
        db.commit()
        return True

    @staticmethod
    def purge_expired_images(db: Session, retention_days: int) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max(1, retention_days))
        rows = (
            db.query(CropAnalysisRecord)
            .filter(CropAnalysisRecord.created_at < cutoff)
            .all()
        )
        purged = 0
        for row in rows:
            if row.image_path and not str(row.image_path).startswith("[deleted"):
                try:
                    Path(row.image_path).unlink(missing_ok=True)
                except OSError:
                    pass
                row.image_path = "[deleted_by_retention_policy]"
                purged += 1
        if purged:
            db.commit()
        return purged
