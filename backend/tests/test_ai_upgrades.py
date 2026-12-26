"""Tests for backend profile/audit APIs and AI search/feedback/assistant upgrades."""


def test_user_profile_get_and_update(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    cur = client.get("/api/auth/profile")
    assert cur.status_code == 200
    assert cur.get_json()["user"]["city"] == "Bhopal"

    upd = client.put("/api/auth/profile", json={"city": "Pune", "state": "Maharashtra", "pincode": "411001"})
    assert upd.status_code == 200
    user = upd.get_json()["user"]
    assert user["city"] == "Pune"
    assert user["state"] == "Maharashtra"
    assert user["pincode"] == "411001"

    bad = client.put("/api/auth/profile", json={"name": "   "})
    assert bad.status_code == 400


def test_admin_audit_logs_api(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/admin/audit-logs").status_code == 403
    client.post("/api/auth/logout")

    client.login("admin@arogyax.in", "admin123", mode="admin")
    client.put("/api/admin/listings/lst-2/approve")
    logs = client.get("/api/admin/audit-logs?action=LISTING_APPROVE")
    assert logs.status_code == 200
    items = logs.get_json()["items"]
    assert len(items) == 1
    assert items[0]["entityId"] == "lst-2"

    assert client.get("/api/admin/audit-logs?limit=bad").status_code == 400


def test_request_lifecycle_records_ml_feedback_signals(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    req = client.post("/api/requests", json={"listingId": "lst-1", "message": "Need wheelchair"})
    assert req.status_code == 201
    req_id = req.get_json()["request"]["id"]
    client.post("/api/auth/logout")

    client.login("equipment@sewacare.org.in", "arogyax123")
    assert client.put(f"/api/requests/{req_id}/accept").status_code == 200
    assert client.put(f"/api/requests/{req_id}/complete").status_code == 200
    client.post("/api/auth/logout")

    client.login("admin@arogyax.in", "admin123", mode="admin")
    summary = client.get("/api/admin/ai/feedback/summary").get_json()
    assert summary["byType"].get("REQUEST", 0) >= 1
    assert summary["byType"].get("COMPLETED", 0) >= 1


def test_smart_search_typos_and_nl_hints(client, seeded):
    typo = client.post("/api/ai/search", json={"query": "wheelchsir"})
    assert typo.status_code == 200
    assert any(item["listing"]["id"] == "lst-1" for item in typo.get_json()["items"])

    under_budget = client.post("/api/ai/search", json={"query": "wheelchair under 5000"})
    assert under_budget.status_code == 200
    body = under_budget.get_json()
    assert body["parsedHints"]["maxPrice"] == 5000.0
    assert body["items"] == []  # lst-1 is 9500 > 5000


def test_ai_description_blocks_prohibited_medicine(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    res = client.post(
        "/api/ai/listing/generate-description",
        json={"title": "Insulin syringe pack", "notes": "Unopened box"},
    )
    assert res.status_code == 400
    assert "Blocked term" in res.get_json()["error"]


def test_verified_donor_only_filters_recommendations(client, seeded, app):
    from app.extensions import db
    from app.models import Category, Listing, User
    from app.utils.security import hash_password

    with app.app_context():
        db.session.add(
            User(
                id="u-unverified-1",
                user_id="USR-BPL-9001",
                full_name="Unverified Donor",
                email="unverified@example.in",
                password_hash=hash_password("arogyax123"),
                phone="9800000099",
                account_type="INDIVIDUAL",
                role="USER",
                city="Bhopal",
                state="Madhya Pradesh",
                is_verified=False,
            )
        )
        db.session.add(
            Listing(
                id="lst-unverified",
                listing_code="LST-UNVER0001",
                seller_id="u-unverified-1",
                category_id="cat-1",
                title="Manual Wheelchair Unverified Donor",
                brand="Local",
                description="Basic folding wheelchair from an unverified donor.",
                condition="Good",
                price=0,
                is_free=True,
                quantity=1,
                city="Bhopal",
                state="Madhya Pradesh",
                handover_preference="PICKUP",
                status="ACTIVE",
                views=0,
            )
        )
        db.session.commit()

    client.login("aarav.sharma@example.in", "arogyax123")
    client.post("/api/ai/preferences", json={"verifiedDonorOnly": False})
    loose_ids = {i["listing"]["id"] for i in client.get("/api/ai/recommendations").get_json()["items"]}
    assert "lst-unverified" in loose_ids

    client.post("/api/ai/preferences", json={"verifiedDonorOnly": True})
    strict_ids = {i["listing"]["id"] for i in client.get("/api/ai/recommendations").get_json()["items"]}
    assert "lst-unverified" not in strict_ids


def test_admin_fraud_flag_list_returns_user_full_name(client, seeded, app):
    from app.extensions import db
    from app.models import FraudFlag

    with app.app_context():
        db.session.add(
            FraudFlag(
                id="ff-test-1",
                user_id="u-rec-1",
                risk_score=70.0,
                detection_type="SCAM_MESSAGE",
                evidence="test flag",
                status="OPEN",
            )
        )
        db.session.commit()

    client.login("admin@arogyax.in", "admin123", mode="admin")
    res = client.get("/api/admin/ai/fraud-flags")
    assert res.status_code == 200
    body = res.get_json()
    assert any(f["id"] == "ff-test-1" for f in body["flags"])
    assert body["users"]["u-rec-1"]["name"] == "Aarav Sharma"
    assert body["users"]["u-rec-1"]["email"] == "aarav.sharma@example.in"
