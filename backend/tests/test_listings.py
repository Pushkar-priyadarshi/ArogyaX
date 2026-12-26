"""Listing creation, moderation visibility, filters and ownership tests."""

VALID_LISTING = {
    "title": "Transit Wheelchair",
    "description": "Lightweight transit wheelchair, recently serviced.",
    "categoryId": "cat-1",
    "condition": "Good",
    "isFree": False,
    "price": 1200,
    "quantity": 1,
    "city": "Bhopal",
    "state": "Madhya Pradesh",
    "pickupOrDelivery": "PICKUP",
}


def test_public_listings_show_only_active(client, seeded):
    body = client.get("/api/listings").get_json()
    assert [item["id"] for item in body["items"]] == ["lst-1"]
    assert body["total"] == 1


def test_listing_filters_and_pagination(client, seeded):
    body = client.get("/api/listings?q=wheelchair").get_json()
    assert body["total"] == 1
    body = client.get("/api/listings?state=Maharashtra").get_json()
    assert body["total"] == 0
    body = client.get("/api/listings?pricing=free").get_json()
    assert body["total"] == 0
    body = client.get("/api/listings?minPrice=5000&maxPrice=10000").get_json()
    assert body["total"] == 1
    body = client.get("/api/listings?verifiedOnly=true").get_json()
    assert body["total"] == 1


def test_create_listing_requires_auth(client, seeded):
    assert client.post("/api/listings", json=VALID_LISTING).status_code == 401


def test_create_listing_enters_pending(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    res = client.post("/api/listings", json=VALID_LISTING)
    assert res.status_code == 201
    listing = res.get_json()["listing"]
    assert listing["status"] == "PENDING"

    public = client.get("/api/listings").get_json()
    assert listing["id"] not in [item["id"] for item in public["items"]]


def test_medicine_terms_blocked_server_side(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    payload = dict(VALID_LISTING, title="Paracetamol tablet bundle", description="Fever relief tablets.")
    res = client.post("/api/listings", json=payload)
    assert res.status_code == 400
    assert "Blocked term" in res.get_json()["error"]


def test_approval_makes_listing_public(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    listing = client.post("/api/listings", json=VALID_LISTING).get_json()["listing"]

    approve = client.put(f"/api/admin/listings/{listing['id']}/approve")
    assert approve.status_code == 403  # seller is not admin

    client.post("/api/auth/logout")
    client.login("admin@arogyax.in", "admin123", mode="admin")
    assert client.put(f"/api/admin/listings/{listing['id']}/approve").status_code == 200

    client.post("/api/auth/logout")
    public = client.get("/api/listings").get_json()
    assert listing["id"] in [item["id"] for item in public["items"]]


def test_reject_requires_reason(client, seeded):
    client.login("admin@arogyax.in", "admin123", mode="admin")
    res = client.put("/api/admin/listings/lst-2/reject", json={"reason": ""})
    assert res.status_code == 400
    res = client.put("/api/admin/listings/lst-2/reject", json={"reason": "Incomplete sanitisation records."})
    assert res.status_code == 200
    assert res.get_json()["listing"]["status"] == "REJECTED"


def test_other_seller_cannot_update(client, seeded, app):
    from app.extensions import db
    from app.models import User
    from app.utils.security import hash_password

    with app.app_context():
        db.session.add(User(id="u-sel-9", user_id="ORG-XXX-9999", full_name="Other NGO", email="other@example.in",
                           password_hash=hash_password("arogyax123"), phone="1", account_type="NGO", role="USER",
                           city="C", state="S"))
        db.session.commit()

    client.login("other@example.in", "arogyax123")
    res = client.put("/api/listings/lst-1", json=VALID_LISTING)
    assert res.status_code == 404


def test_status_transition_rules(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    res = client.put("/api/listings/lst-2/status", json={"status": "ACTIVE"})
    assert res.status_code == 409  # PENDING cannot be self-activated
    res = client.put("/api/listings/lst-1/status", json={"status": "UNAVAILABLE"})
    assert res.status_code == 200
    assert res.get_json()["listing"]["status"] == "UNAVAILABLE"


def test_detail_view_increments_views(client, seeded):
    before = client.get("/api/listings/lst-1").get_json()["listing"]["views"]
    after = client.get("/api/listings/lst-1").get_json()["listing"]["views"]
    assert after == before + 1


def test_image_upload_rejects_bad_mime(client, seeded):
    import io

    client.login("equipment@sewacare.org.in", "arogyax123")
    data = {k: str(v) for k, v in VALID_LISTING.items()}
    data["images"] = (io.BytesIO(b"GIF89a fake gif bytes"), "evil.gif", "image/gif")
    res = client.post("/api/listings", data=data, content_type="multipart/form-data")
    assert res.status_code == 400
