"""AI feature tests: honest degradation without Gemini/ML models, permissions, and core flows."""


def test_ai_status_reports_unconfigured_gemini(client, seeded):
    res = client.get("/api/ai/status")
    assert res.status_code == 200
    data = res.get_json()
    assert data["gemini"]["configured"] is False
    assert "GEMINI_API_KEY" in data["gemini"]["reason"]
    assert data["embeddingModel"]["available"] is False
    assert data["mlRanking"] is not None


def test_search_keyword_fallback_is_honest(client, seeded):
    res = client.post("/api/ai/search", json={"query": "wheelchair"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["semantic"] is False  # embedding model unavailable -> never claims semantic
    assert any(item["listing"]["id"] == "lst-1" for item in data["items"])

    empty = client.post("/api/ai/search", json={"query": "  "})
    assert empty.status_code == 400


def test_recommendations_and_preferences(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")

    before = client.get("/api/ai/preferences").get_json()
    assert before["preference"] is None
    assert abs(sum(before["weights"].values()) - 1.0) < 1e-6

    saved = client.post(
        "/api/ai/preferences",
        json={
            "preferredCategories": ["cat-1", "bogus-cat"],
            "preferredState": "Karnataka",
            "maximumBudget": 12000,
            "freeEquipmentOnly": False,
            "preferredConditions": ["Good", "Broken"],
            "verifiedDonorOnly": True,
            "matchAlertsEnabled": True,
        },
    )
    assert saved.status_code == 200
    pref = saved.get_json()["preference"]
    assert pref["preferredCategories"] == ["cat-1"]  # invalid ids filtered
    assert pref["preferredConditions"] == ["Good"]  # whitelist enforced
    assert pref["maximumBudget"] == 12000

    recs = client.get("/api/ai/recommendations").get_json()
    meta = recs["meta"]
    assert meta["mlApplied"] is False  # no real interaction data -> no pretend ML
    assert meta["preferenceSaved"] is True
    assert all(item["score"] >= 0 for item in recs["items"])
    assert all(item["listing"]["sellerId"] != "u-rec-1" for item in recs["items"])


def test_feedback_validation(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    ok = client.post("/api/ai/feedback", json={"listingId": "lst-1", "feedbackType": "CLICK", "matchScore": 81.5})
    assert ok.status_code == 200
    bad = client.post("/api/ai/feedback", json={"listingId": "lst-1", "feedbackType": "LOVE"})
    assert bad.status_code == 400
    anon = client.client.get("/api/ai/feedback")  # GET not allowed
    assert anon.status_code == 405


def test_chat_refuses_medical_and_reports_missing_key(client, seeded):
    res = client.post("/api/ai/chat", json={"message": "What dose of paracetamol should I take?", "sessionId": "s-1"})
    assert res.status_code == 200
    data = res.get_json()
    assert data["model"] == "safety-guard"
    assert "doctor" in data["reply"].lower()

    res2 = client.post("/api/ai/chat", json={"message": "How do I request a wheelchair?", "sessionId": "s-1"})
    assert res2.status_code == 503
    body = res2.get_json()
    assert body["reply"] is None  # never simulate an API response
    assert "GEMINI_API_KEY" in body["error"]

    history = client.get("/api/ai/chat/history?sessionId=s-1").get_json()
    assert [m["role"] for m in history["messages"]] == ["user", "assistant"]

    cleared = client.delete("/api/ai/chat/history?sessionId=s-1").get_json()
    assert cleared["deleted"] == 2


def test_description_template_fallback(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    res = client.post(
        "/api/ai/listing/generate-description",
        json={"title": "Hospital bed", "categoryId": "cat-2", "condition": "GOOD", "notes": "Side rails included."},
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["generatedBy"] == "template"
    assert "GEMINI_API_KEY" in data["reason"]
    assert "Hospital bed" in data["description"]
    assert "Side rails included." in data["description"]

    empty = client.post("/api/ai/listing/generate-description", json={})
    assert empty.status_code == 400


def test_analyse_image_opencv_only(client, seeded):
    import io

    from tests.conftest import png_bytes

    client.login("equipment@sewacare.org.in", "arogyax123")
    res = client.post(
        "/api/ai/listing/analyse-image",
        data={"image": (io.BytesIO(png_bytes()), "device.png", "image/png")},
        content_type="multipart/form-data",
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data["ok"] is True
    assert data["quality"]["width"] > 0
    assert data["detection"]["available"] is False  # no YOLO weights -> honest skip
    assert data["vlm"]["available"] is False
    assert "GEMINI_API_KEY" in data["vlm"]["reason"]
    assert data["draft"]["title"] == ""  # nothing invented


def test_admin_ai_permissions_and_insights(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/admin/ai/demand/overview").status_code == 403
    assert client.get("/api/admin/ai/fraud-flags").status_code == 403
    client.post("/api/auth/logout")

    assert client.client.get("/api/admin/ai/demand/overview").status_code == 401

    client.login("admin@arogyax.in", "admin123", mode="admin")
    overview = client.get("/api/admin/ai/demand/overview").get_json()
    assert overview["totalRequests"] == 0
    assert "dataSource" in overview

    regions = client.get("/api/admin/ai/demand/regions").get_json()
    assert regions["available"] is False  # only 2 seeded states, needs >=3
    assert "reason" in regions

    forecast = client.post("/api/admin/ai/demand/forecast", json={"months": 2}).get_json()
    assert forecast["forecasts"] == []  # no request history -> nothing fabricated
    assert any("No equipment request history" in note for note in forecast["limitations"])

    shortages = client.get("/api/admin/ai/demand/shortages").get_json()
    assert all(row["demand"] == 0 and row["unfulfilled"] == 0 for row in shortages["rows"])

    flags = client.get("/api/admin/ai/fraud-flags").get_json()
    assert flags["flags"] == []

    summary = client.get("/api/admin/ai/feedback/summary").get_json()
    assert summary["mlRankingEligible"] is False


def test_match_alerts_fire_on_approval(client, seeded):
    # Recipient saves preferences, admin approves pending listing -> MATCH_ALERT notification.
    client.login("aarav.sharma@example.in", "arogyax123")
    client.post(
        "/api/ai/preferences",
        json={"preferredCategories": ["cat-2"], "preferredState": "Maharashtra", "matchAlertsEnabled": True},
    )
    client.post("/api/auth/logout")

    client.login("admin@arogyax.in", "admin123", mode="admin")
    approved = client.put("/api/admin/listings/lst-2/approve")
    assert approved.status_code == 200
    client.post("/api/auth/logout")

    client.login("aarav.sharma@example.in", "arogyax123")
    bootstrap = client.get("/api/bootstrap").get_json()
    alerts = [n for n in bootstrap["notifications"] if n["type"] == "MATCH_ALERT"]
    assert any(n["link"] == "match:lst-2" for n in alerts)

    # Re-activation must not create a duplicate alert.
    client.post("/api/auth/logout")
    client.login("equipment@sewacare.org.in", "arogyax123")
    client.put("/api/listings/lst-2/status", json={"status": "UNAVAILABLE"})
    client.put("/api/listings/lst-2/status", json={"status": "ACTIVE"})
    client.post("/api/auth/logout")
    client.login("aarav.sharma@example.in", "arogyax123")
    bootstrap2 = client.get("/api/bootstrap").get_json()
    alerts2 = [n for n in bootstrap2["notifications"] if n["link"] == "match:lst-2"]
    assert len(alerts2) == 1
