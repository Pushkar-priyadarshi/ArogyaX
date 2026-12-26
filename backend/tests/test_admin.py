"""Administrator authorisation, category CRUD and report resolution tests."""


def test_admin_endpoints_forbid_regular_users(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/admin/dashboard").status_code == 403
    assert client.get("/api/admin/users").status_code == 403
    assert client.put("/api/admin/listings/lst-2/approve").status_code == 403
    assert client.get("/api/admin/dashboard", ).status_code == 403


def test_admin_endpoints_require_login(client, seeded):
    assert client.get("/api/admin/dashboard").status_code == 401


def test_dashboard_aggregates(client, seeded):
    client.login("admin@arogyax.in", "admin123", mode="admin")
    body = client.get("/api/admin/dashboard").get_json()
    assert body["users"] == 3
    assert body["activeListings"] == 1
    assert body["pendingListings"] == 1
    assert any(row["name"] == "Wheelchairs" for row in body["distribution"])


def test_suspend_and_reactivate(client, seeded):
    client.login("admin@arogyax.in", "admin123", mode="admin")
    assert client.put("/api/admin/users/u-rec-1/suspend").get_json()["user"]["isActive"] is False
    assert client.put("/api/admin/users/u-rec-1/reactivate").get_json()["user"]["isActive"] is True
    assert client.put("/api/admin/users/u-adm-1/suspend").status_code == 409
    assert client.put("/api/admin/users/u-rec-1/verify").get_json()["user"]["isVerified"] is False


def test_category_crud_and_guards(client, seeded):
    client.login("admin@arogyax.in", "admin123", mode="admin")

    blocked = client.post("/api/admin/categories", json={"name": "Antibiotic Tablets"})
    assert blocked.status_code == 400

    created = client.post("/api/admin/categories", json={"name": "Patient Lifts", "description": "Hoists."})
    assert created.status_code == 200
    category_id = created.get_json()["category"]["id"]

    updated = client.put(f"/api/admin/categories/{category_id}", json={"name": "Patient Lifts & Hoists"})
    assert updated.status_code == 200

    in_use = client.delete("/api/admin/categories/cat-1")
    assert in_use.status_code == 409

    assert client.delete(f"/api/admin/categories/{category_id}").status_code == 200


def test_report_resolve_flow(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    report = client.post("/api/reports", json={"listingId": "lst-1", "reason": "Unsafe wiring", "description": "Frayed cable."})
    assert report.status_code == 201
    report_id = report.get_json()["report"]["id"]

    # Reporter is not admin.
    assert client.put(f"/api/admin/reports/{report_id}/resolve", json={"actionTaken": "warned"}).status_code == 403

    client.post("/api/auth/logout")
    client.login("admin@arogyax.in", "admin123", mode="admin")
    missing = client.put(f"/api/admin/reports/{report_id}/resolve", json={"actionTaken": ""})
    assert missing.status_code == 400

    resolved = client.put(f"/api/admin/reports/{report_id}/resolve",
                          json={"actionTaken": "Listing removed after inspection.", "alsoRejectListing": True})
    assert resolved.status_code == 200
    assert resolved.get_json()["report"]["status"] == "RESOLVED"

    listing = client.get("/api/admin/listings").get_json()["items"]
    target = [l for l in listing if l["id"] == "lst-1"][0]
    assert target["status"] == "REJECTED"
