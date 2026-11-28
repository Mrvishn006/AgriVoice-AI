import io
from PIL import Image


def _make_sample_jpeg() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (128, 128), color=(65, 130, 55))
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_crop_doctor_rejects_non_image(client, auth_headers):
    r = client.post(
        "/api/v1/crop-doctor/analyze",
        headers=auth_headers,
        files={"image": ("not_an_image.txt", b"hello world", "text/plain")},
        data={"crop_type": "Cotton", "language_code": "en"},
    )
    assert r.status_code == 400


def test_crop_doctor_safe_triage_history_and_escalation(client, auth_headers):
    img_bytes = _make_sample_jpeg()
    r = client.post(
        "/api/v1/crop-doctor/analyze",
        headers=auth_headers,
        files={"image": ("leaf.jpg", img_bytes, "image/jpeg")},
        data={
            "crop_type": "Cotton",
            "crop_age_days": "45",
            "symptoms": "Yellowing lower leaves",
            "affected_area": "Patch in corner",
            "language_code": "en",
        },
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["confidence_level"] == "low"
    assert data["recommend_expert"] is True
    assert data["is_live_ai"] is False
    assert "NOT a confirmed diagnosis" in data["disclaimer"]
    assert len(data["possible_causes"]) >= 1
    assert len(data["follow_up_questions"]) >= 3

    r_hist = client.get("/api/v1/crop-doctor/history", headers=auth_headers)
    assert r_hist.status_code == 200
    assert len(r_hist.json()) == 1
    assert r_hist.json()[0]["analysis_id"] == data["analysis_id"]
    assert data["image_retained"] is True
    assert data["image_quality_note"]


def test_crop_doctor_privacy_retention_delete_and_live_vision_failover(client, auth_headers, monkeypatch):
    from pathlib import Path
    from app.db.database import SessionLocal
    from app.db.models import CropAnalysisRecord

    dark_buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(10, 10, 10)).save(dark_buf, format="JPEG")

    r_priv = client.post(
        "/api/v1/crop-doctor/analyze",
        headers=auth_headers,
        files={"image": ("dark_leaf.jpg", dark_buf.getvalue(), "image/jpeg")},
        data={"language_code": "en", "retain_image": "false"},
    )
    assert r_priv.status_code == 200, r_priv.text
    priv = r_priv.json()
    assert priv["image_retained"] is False
    assert "very low" in priv["image_quality_note"].lower() or "dark" in priv["image_quality_note"].lower()

    with SessionLocal() as db:
        row = db.query(CropAnalysisRecord).filter(CropAnalysisRecord.id == priv["analysis_id"]).first()
        assert row is not None
        assert row.image_path == "[deleted_by_privacy_setting]"

    # Delete history record
    r_del = client.delete(f"/api/v1/crop-doctor/history/{priv['analysis_id']}", headers=auth_headers)
    assert r_del.status_code == 200
    assert r_del.json()["deleted"] if "deleted" in r_del.json() else r_del.json()["status"] == "deleted"

    # Mocked Gemini Vision response -> crop identification & live triage
    async def fake_vision(self, image_bytes, mime_type, crop_type, crop_age_days, symptoms, affected_area, language_code):
        from app.providers.ai_provider import VisionAnalysisResult
        return VisionAnalysisResult(
            possible_causes=[{"name": "Early Blight", "likelihood": "High", "reasoning": "Concentric leaf rings"}],
            confidence_level="medium",
            confidence_score=0.78,
            follow_up_questions=["Did rain precede these spots?"],
            safe_next_steps=["Remove severely spotted lower leaves and consult KVK."],
            prevention_guidance=["Avoid overhead evening irrigation."],
            recommend_expert=True,
            provider_used="gemini_vision",
            is_live_ai=True,
            identified_crop="Tomato",
        )

    from app.providers.ai_provider import ConfigurableAIProvider
    monkeypatch.setattr(ConfigurableAIProvider, "analyze_crop_image", fake_vision)
    r_live = client.post(
        "/api/v1/crop-doctor/analyze",
        headers=auth_headers,
        files={"image": ("tomato.jpg", _make_sample_jpeg(), "image/jpeg")},
        data={"language_code": "en", "retain_image": "true"},
    )
    assert r_live.status_code == 200, r_live.text
    live = r_live.json()
    assert live["is_live_ai"] is True
    assert live["crop_type"] == "Tomato"
    assert live["provider_used"] == "gemini_vision"
    with SessionLocal() as db:
        row = db.query(CropAnalysisRecord).filter(CropAnalysisRecord.id == live["analysis_id"]).first()
        if row and row.image_path and Path(row.image_path).exists():
            Path(row.image_path).unlink(missing_ok=True)


def test_crop_doctor_registry_model_info_health_and_unsupported_crop(client, auth_headers):
    r_crops = client.get("/api/v1/crop-doctor/crops", headers=auth_headers)
    assert r_crops.status_code == 200
    crop_names = {c["crop"] for c in r_crops.json()}
    assert {"Tomato", "Chilli", "Paddy (Rice)", "Maize (Corn)", "Cotton", "Wheat"}.issubset(crop_names)

    r_dis = client.get("/api/v1/crop-doctor/diseases", headers=auth_headers, params={"crop": "Chilli"})
    assert r_dis.status_code == 200
    assert len(r_dis.json()) >= 4

    r_det = client.get("/api/v1/crop-doctor/diseases/rice_bacterial_leaf_blight", headers=auth_headers)
    assert r_det.status_code == 200
    assert r_det.json()["crop"] == "Paddy (Rice)"
    assert r_det.json()["model_supported"] is True

    r_404 = client.get("/api/v1/crop-doctor/diseases/non_existent_disease_id", headers=auth_headers)
    assert r_404.status_code == 404

    r_info = client.get("/api/v1/crop-doctor/model-info", headers=auth_headers)
    assert r_info.status_code == 200
    assert "architecture" in r_info.json()

    r_health = client.get("/api/v1/crop-doctor/health", headers=auth_headers)
    assert r_health.status_code == 200
    assert r_health.json()["registry_diseases_count"] >= 20

    # Unsupported crop detection must NOT invent a false disease prediction
    r_unsup = client.post(
        "/api/v1/crop-doctor/analyze",
        headers=auth_headers,
        files={"image": ("banana.jpg", _make_sample_jpeg(), "image/jpeg")},
        data={"crop_type": "Banana", "language_code": "en", "retain_image": "false"},
    )
    assert r_unsup.status_code == 200
    u_body = r_unsup.json()
    assert u_body["is_uncertain"] is True
    assert u_body["confidence_level"] == "low"
    assert u_body["recommend_expert"] is True


def test_crop_doctor_local_onnx_inference_and_ood_rejection(client, auth_headers):
    import json
    from pathlib import Path

    r_info = client.get("/api/v1/crop-doctor/model-info", headers=auth_headers)
    assert r_info.status_code == 200
    info = r_info.json()
    assert info["model_available"] is True
    assert info["num_classes"] == 35
    assert info["architecture"].startswith("MobileNetV3")

    # Dark / blank OOD image must trigger safe low-confidence rejection
    blank_buf = io.BytesIO()
    Image.new("RGB", (224, 224), color=(15, 15, 15)).save(blank_buf, format="JPEG")
    r_ood = client.post(
        "/api/v1/crop-doctor/analyze",
        headers=auth_headers,
        files={"image": ("dark_blank.jpg", blank_buf.getvalue(), "image/jpeg")},
        data={"crop_type": "Chilli", "language_code": "en", "retain_image": "false"},
    )
    assert r_ood.status_code == 200, r_ood.text
    ood = r_ood.json()
    assert ood["is_uncertain"] is True
    assert ood["confidence_level"] == "low"
    assert "Unable to identify the disease reliably" in (ood.get("uncertainty_reason") or "")

    # If the local test dataset split is present, run a real held-out Chilli test image end-to-end
    splits_path = Path(__file__).resolve().parents[1] / "ml" / "datasets" / "processed_splits.json"
    if splits_path.exists():
        splits = json.loads(splits_path.read_text(encoding="utf-8"))
        chilli_samples = [s for s in splits.get("test", []) if s.get("dataset") == "chilli_leaf" and Path(s["path"]).exists()]
        if chilli_samples:
            sample_bytes = Path(chilli_samples[0]["path"]).read_bytes()
            r_real = client.post(
                "/api/v1/crop-doctor/analyze",
                headers=auth_headers,
                files={"image": ("chilli_test.jpg", sample_bytes, "image/jpeg")},
                data={"crop_type": "Chilli", "language_code": "te", "retain_image": "false"},
            )
            assert r_real.status_code == 200, r_real.text
            real_body = r_real.json()
            assert real_body["provider_used"] == "local_onnx_mobilenetv3"
            assert real_body["crop_type"] == "Chilli"
            assert len(real_body["possible_causes"]) >= 1
            assert len(real_body["top_candidates"]) >= 1


