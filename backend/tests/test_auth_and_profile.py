def test_health_check(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "version" in body

    r_live = client.get("/health/live")
    assert r_live.status_code == 200
    assert r_live.json()["status"] == "live"

    r_ready = client.get("/health/ready")
    assert r_ready.status_code in (200, 503)
    ready_body = r_ready.json()
    assert ready_body["checks"]["database"] == "ok"
    serialized = str(ready_body).lower()
    assert "secret_key" not in serialized
    assert "resend_api_key" not in serialized


def test_register_login_refresh_and_duplicate_conflict(client):
    payload = {
        "phone_number": "9123456789",
        "pin": "4321",
        "full_name": "Sita Devi",
        "preferred_language": "hi",
    }
    r1 = client.post("/api/v1/auth/register", json=payload)
    assert r1.status_code == 201
    assert r1.json()["preferred_language"] == "hi"

    r_dup = client.post("/api/v1/auth/register", json=payload)
    assert r_dup.status_code == 409

    r_login = client.post(
        "/api/v1/auth/login",
        json={"phone_number": "9123456789", "pin": "4321"},
    )
    assert r_login.status_code == 200
    token = r_login.json()["access_token"]
    assert token

    r_refresh = client.post(
        "/api/v1/auth/refresh",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert r_refresh.status_code == 200
    assert r_refresh.json()["access_token"]

    r_bad = client.post(
        "/api/v1/auth/login",
        json={"phone_number": "9123456789", "pin": "9999"},
    )
    assert r_bad.status_code == 401


def test_languages_include_all_22_scheduled_plus_english(client):
    r = client.get("/api/v1/profile/languages")
    assert r.status_code == 200
    langs = r.json()
    assert len(langs) == 23
    priority = {l["code"] for l in langs if l["priority_tested"]}
    assert priority == {"te", "hi", "en"}


def test_profile_update_crops_alerts_and_delete_account(client, auth_headers):
    r_unauth = client.get("/api/v1/profile/me")
    assert r_unauth.status_code == 401

    r_me = client.get("/api/v1/profile/me", headers=auth_headers)
    assert r_me.status_code == 200
    assert r_me.json()["full_name"] == "Ramesh Reddy"

    r_upd = client.put(
        "/api/v1/profile/me",
        headers=auth_headers,
        json={
            "preferred_language": "hi",
            "soil_type": "Black cotton soil",
            "primary_crops": ["Cotton", "Chilli"],
            "location_consent": True,
        },
    )
    assert r_upd.status_code == 200
    data = r_upd.json()
    assert data["preferred_language"] == "hi"
    assert data["soil_type"] == "Black cotton soil"
    assert data["primary_crops"] == ["Cotton", "Chilli"]
    assert data["location_consent"] is True

    # Crops endpoint
    r_crops = client.get("/api/v1/crops", headers=auth_headers)
    assert r_crops.status_code == 200
    assert len(r_crops.json()) >= 6

    # Alerts create, list, mark read
    r_alert = client.post(
        "/api/v1/alerts",
        headers=auth_headers,
        json={
            "alert_type": "irrigation",
            "severity": "advisory",
            "title": "Irrigation check",
            "message": "Check root moisture tomorrow morning.",
            "language_code": "en",
        },
    )
    assert r_alert.status_code == 201
    alert_id = r_alert.json()["id"]

    r_read = client.patch(f"/api/v1/alerts/{alert_id}/read", headers=auth_headers)
    assert r_read.status_code == 200
    assert r_read.json()["is_read"] is True

    # Delete account
    r_del = client.delete("/api/v1/profile/me", headers=auth_headers)
    assert r_del.status_code == 200
    assert r_del.json()["status"] == "deleted"

    # Old token should now fail
    r_after = client.get("/api/v1/profile/me", headers=auth_headers)
    assert r_after.status_code == 401


def test_rate_limiter_enforces_429_and_concurrent_health_checks(client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    def hit_health(_):
        return client.get("/health/live").status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        codes = list(pool.map(hit_health, range(12)))
    assert all(c == 200 for c in codes)

    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "3")
    for _ in range(3):
        r = client.get("/api/v1/profile/languages")
        assert r.status_code == 200
    r_limited = client.get("/api/v1/profile/languages")
    assert r_limited.status_code == 429
    assert int(r_limited.headers["Retry-After"]) >= 1
