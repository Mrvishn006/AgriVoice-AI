def test_irrigation_advisor_explains_reasoning_and_flags_insufficient_info(client, auth_headers):
    r = client.post(
        "/api/v1/irrigation/advise",
        headers=auth_headers,
        json={
            "crop": "Cotton",
            "soil_type": "Black cotton soil",
            "irrigation_method": "Drip",
            "growth_stage": "Boll formation",
            "location_name": "Guntur",
            "language_code": "en",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["sufficient_info"] is True
    assert data["missing_fields"] == []
    assert data["recommendation"]
    assert len(data["reasons"]) >= 3

    r_missing = client.post(
        "/api/v1/irrigation/advise",
        headers=auth_headers,
        json={
            "crop": "",
            "soil_type": "",
            "irrigation_method": "Drip",
            "language_code": "te",
        },
    )
    assert r_missing.status_code == 200
    m = r_missing.json()
    assert m["sufficient_info"] is False
    assert m["action_status"] == "insufficient_info"
    assert set(m["missing_fields"]) == {"crop", "soil_type"}


def test_farming_knowledge_multilingual_and_search(client, auth_headers):
    r_en = client.get("/api/v1/knowledge", headers=auth_headers, params={"lang": "en"})
    assert r_en.status_code == 200
    articles = r_en.json()
    assert len(articles) >= 7

    r_te = client.get("/api/v1/knowledge", headers=auth_headers, params={"lang": "te"})
    assert r_te.status_code == 200
    assert r_te.json()[0]["language_code"] == "te"
    assert r_te.json()[0]["title"] != articles[0]["title"]

    r_hi = client.get("/api/v1/knowledge", headers=auth_headers, params={"lang": "hi"})
    assert r_hi.status_code == 200
    assert r_hi.json()[0]["language_code"] == "hi"

    r_search = client.get("/api/v1/knowledge", headers=auth_headers, params={"query": "germination", "lang": "te"})
    assert r_search.status_code == 200
    articles = r_search.json()
    assert len(articles) >= 1
    assert articles[0].get("source")
    assert articles[0].get("updated_at")


def test_government_schemes_have_verified_links_and_dates(client, auth_headers):
    r = client.get("/api/v1/schemes", headers=auth_headers)
    assert r.status_code == 200
    schemes = r.json()
    assert len(schemes) >= 5
    for s in schemes:
        assert s["official_url"].startswith("https://")
        assert s["last_verified"]
        assert len(s["eligibility"]) >= 1
        assert len(s["required_documents"]) >= 1
        assert len(s["application_steps"]) >= 1
