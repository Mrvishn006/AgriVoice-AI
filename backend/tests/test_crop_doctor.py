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
