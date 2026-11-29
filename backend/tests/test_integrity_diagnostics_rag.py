def test_irrigation_fao56_et0_and_missing_input_rejection(client):
    # Missing required inputs must refuse to fabricate advice
    r_missing = client.post(
        "/api/v1/irrigation/advise",
        json={"crop": "", "soil_type": "Black cotton soil", "irrigation_method": "Drip"},
    )
    assert r_missing.status_code == 200
    b_miss = r_missing.json()
    assert b_miss["sufficient_info"] is False
    assert b_miss["data_classification"] == "UNAVAILABLE"
    assert "crop" in b_miss["missing_fields"]

    # Complete inputs return traceable FAO-56 ETc = Kc * ET0 formulas
    r_ok = client.post(
        "/api/v1/irrigation/advise",
        json={
            "crop": "Cotton",
            "soil_type": "Black cotton soil",
            "irrigation_method": "Drip",
            "growth_stage": "Flowering",
            "language_code": "en",
        },
    )
    assert r_ok.status_code == 200
    b_ok = r_ok.json()
    assert b_ok["sufficient_info"] is True
    assert "FAO-56" in b_ok["formula_method"]
    est = b_ok["calculated_estimate"]
    assert est["et0_mm_day"] > 0
    assert est["kc"] == 1.15
    assert est["etc_mm_day"] > 0
    assert est["application_efficiency"] == 0.9
    assert len(b_ok["assumptions"]) >= 2
    assert len(b_ok["limitations"]) >= 2


def test_assistant_retrieval_grounded_in_verified_knowledge(client, auth_headers):
    r = client.post(
        "/api/v1/assistant/ask",
        headers=auth_headers,
        json={"question": "How should farmers split urea nitrogen fertilizer dosing?", "language_code": "en"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["provider_used"] == "verified_knowledge_retrieval"
    assert "urea" in body["answer_text"].lower() or "nitrogen" in body["answer_text"].lower()
    assert "VERIFIED OFFLINE KNOWLEDGE" in body["confidence_note"]


def test_bookmarks_search_history_and_diagnostics_endpoints(client, auth_headers):
    # Bookmark create, list, delete
    r_bm = client.post(
        "/api/v1/profile/bookmarks",
        headers=auth_headers,
        json={"item_id": "fertilizer_01", "item_kind": "knowledge", "title": "Balanced NPK & Split Nitrogen"},
    )
    assert r_bm.status_code == 201
    r_bm_list = client.get("/api/v1/profile/bookmarks", headers=auth_headers)
    assert len(r_bm_list.json()) == 1
    client.delete("/api/v1/profile/bookmarks/knowledge/fertilizer_01", headers=auth_headers)
    assert client.get("/api/v1/profile/bookmarks", headers=auth_headers).json() == []

    # Search history record + list + clear
    r_sh = client.post(
        "/api/v1/profile/search-history",
        headers=auth_headers,
        json={"feature": "mandi", "query_text": "Cotton Warangal"},
    )
    assert r_sh.status_code == 201
    assert len(client.get("/api/v1/profile/search-history", headers=auth_headers).json()) == 1
    client.delete("/api/v1/profile/search-history", headers=auth_headers)
    assert client.get("/api/v1/profile/search-history", headers=auth_headers).json() == []

    # Live data source monitor endpoints (no secrets exposed)
    r_diag = client.get("/api/v1/diagnostics")
    assert r_diag.status_code == 200
    services = {item["service_id"]: item for item in r_diag.json()}
    assert {"database", "weather", "mandi", "crop_doctor", "ai_provider", "email"}.issubset(services.keys())

    r_test_db = client.post("/api/v1/diagnostics/test/database")
    assert r_test_db.status_code == 200
    assert r_test_db.json()["connection_status"] == "connected"
