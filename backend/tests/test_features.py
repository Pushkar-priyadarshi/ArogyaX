"""Community feature tests: handover, reviews, verification, saved searches, analytics, bulk actions."""

import io

from app.extensions import db
from app.models import Listing, User


def _accept_flow(client):
    """Recipient requests lst-1, seller accepts; returns request id."""
    client.login("aarav.sharma@example.in", "arogyax123")
    request_id = client.post("/api/requests", json={"listingId": "lst-1"}).get_json()["request"]["id"]
    client.post("/api/auth/logout")
    client.login("equipment@sewacare.org.in", "arogyax123")
    assert client.put(f"/api/requests/{request_id}/accept").status_code == 200
    return request_id


def test_handover_requires_both_confirmations_and_completes_exchange(client, seeded):
    request_id = _accept_flow(client)

    # Seller starts handover.
    started = client.post(f"/api/requests/{request_id}/handover")
    assert started.status_code == 201
    handover = started.get_json()["handover"]
    assert len(handover["code"]) == 6
    handover_id = handover["id"]

    # Duplicate start returns the same handover.
    again = client.post(f"/api/requests/{request_id}/handover")
    assert again.status_code == 200
    assert again.get_json()["handover"]["id"] == handover_id

    # Wrong code is rejected.
    assert client.post(f"/api/handovers/{handover_id}/confirm", json={"code": "000000"}).status_code == 400
    # Seller confirms with correct code.
    first = client.post(f"/api/handovers/{handover_id}/confirm", json={"code": handover["code"]})
    assert first.status_code == 200
    body = first.get_json()
    assert body["handover"]["sellerConfirmed"] is True
    assert body["handover"]["recipientConfirmed"] is False
    assert body["request"]["status"] == "ACCEPTED"
    # Same side cannot confirm twice.
    assert client.post(f"/api/handovers/{handover_id}/confirm", json={"code": handover["code"]}).status_code == 409

    # Recipient confirms with the same code -> completed.
    client.post("/api/auth/logout")
    client.login("aarav.sharma@example.in", "arogyax123")
    second = client.post(f"/api/handovers/{handover_id}/confirm", json={"code": handover["code"]})
    assert second.status_code == 200
    done = second.get_json()
    assert done["handover"]["status"] == "COMPLETED"
    assert done["request"]["status"] == "COMPLETED"


def test_handover_rejects_non_participant_and_pending_request(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    request_id = client.post("/api/requests", json={"listingId": "lst-1"}).get_json()["request"]["id"]
    # Still PENDING: cannot start handover.
    assert client.post(f"/api/requests/{request_id}/handover").status_code == 409

    client.post("/api/auth/logout")
    client.login("equipment@sewacare.org.in", "arogyax123")
    client.put(f"/api/requests/{request_id}/accept")
    handover_id = client.post(f"/api/requests/{request_id}/handover").get_json()["handover"]["id"]

    # Admin is not a participant.
    client.post("/api/auth/logout")
    client.login("admin@arogyax.in", "admin123", mode="admin")
    assert client.post(f"/api/handovers/{handover_id}/confirm", json={"code": "123456"}).status_code == 403

    # Cancel from a participant works.
    client.post("/api/auth/logout")
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.put(f"/api/handovers/{handover_id}/cancel").status_code == 200


def test_reviews_only_after_completed_handover_and_update_rating(client, seeded):
    request_id = _accept_flow(client)
    # Not completed yet: review blocked.
    assert client.post(f"/api/requests/{request_id}/reviews", json={"rating": 5}).status_code == 409
    client.put(f"/api/requests/{request_id}/complete")

    bad = client.post(f"/api/requests/{request_id}/reviews", json={"rating": 9})
    assert bad.status_code == 400
    created = client.post(
        f"/api/requests/{request_id}/reviews", json={"rating": 4, "comment": "Smooth handover."}
    )
    assert created.status_code == 201
    assert created.get_json()["review"]["reviewerName"] == "SewaCare Foundation"
    assert client.post(f"/api/requests/{request_id}/reviews", json={"rating": 5}).status_code == 409

    # Recipient reviews the seller.
    client.post("/api/auth/logout")
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.post(
        f"/api/requests/{request_id}/reviews", json={"rating": 5, "comment": "Great donor."}
    ).status_code == 201

    reviews = client.get("/api/users/u-sel-1/reviews").get_json()["items"]
    assert len(reviews) == 1 and reviews[0]["rating"] == 5
    client.get("/api/bootstrap")
    user = User.query.filter_by(id="u-sel-1").first()
    assert user.rating_summary() == (5.0, 1)


def test_verification_upload_and_admin_review(client, seeded):
    from conftest import png_bytes

    def doc_upload(name="id.png"):
        return {"document": (io.BytesIO(png_bytes()), name, "image/png")}

    # Recipient (already verified) cannot submit.
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.post("/api/verification", data={"docType": "ID_PROOF"}).status_code == 409

    # Unverified user (u-adm-1 already admin; create via register endpoint).
    client.post("/api/auth/logout")
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "New Donor",
            "email": "newdonor@example.in",
            "password": "secret123",
            "mobile": "9826012345",
            "city": "Bhopal",
            "state": "Madhya Pradesh",
            "userType": "INDIVIDUAL",
            "acceptedTerms": True,
        },
    )
    assert reg.status_code in (200, 201)

    # Reject fake file type.
    bad = client.post(
        "/api/verification",
        data={"docType": "ID_PROOF", "document": (io.BytesIO(b"hello"), "note.txt", "text/plain")},
        content_type="multipart/form-data",
    )
    assert bad.status_code == 400

    upload = client.post(
        "/api/verification",
        data={"docType": "ID_PROOF", "note": "Aadhaar copy", **doc_upload("id.png")},
        content_type="multipart/form-data",
    )
    assert upload.status_code == 201
    ver_id = upload.get_json()["verification"]["id"]
    # Second pending request blocked.
    assert (
        client.post(
            "/api/verification",
            data={"docType": "ID_PROOF", **doc_upload()},
            content_type="multipart/form-data",
        ).status_code
        == 409
    )
    assert len(client.get("/api/verification/mine").get_json()["items"]) == 1

    client.post("/api/auth/logout")
    client.login("admin@arogyax.in", "admin123", mode="admin")
    pending = client.get("/api/admin/verifications?status=PENDING").get_json()["items"]
    assert any(v["id"] == ver_id for v in pending)
    approved = client.put(f"/api/admin/verifications/{ver_id}/approve")
    assert approved.status_code == 200
    assert approved.get_json()["user"]["isVerified"] is True
    # Already closed.
    assert client.put(f"/api/admin/verifications/{ver_id}/approve").status_code == 409


def test_saved_search_alerts_on_listing_activation(client, seeded, app):
    client.login("aarav.sharma@example.in", "arogyax123")
    saved = client.post(
        "/api/saved-searches",
        json={"name": "Beds in Mumbai", "filters": {"categoryId": "cat-2", "city": "Mumbai"}},
    )
    assert saved.status_code == 201
    search_id = saved.get_json()["savedSearch"]["id"]
    assert len(client.get("/api/saved-searches").get_json()["items"]) == 1
    # Empty filters blocked.
    assert client.post("/api/saved-searches", json={"filters": {}}).status_code == 400

    with app.app_context():
        from app.services.community import notify_saved_search_matches

        result = notify_saved_search_matches("lst-2")  # PENDING listing ignored
        assert result["notified"] == 0
        listing = db.session.get(Listing, "lst-2")
        listing.status = "ACTIVE"
        db.session.commit()
        assert notify_saved_search_matches("lst-2")["notified"] == 1
        # Duplicate run does not notify again.
        assert notify_saved_search_matches("lst-2")["notified"] == 0

    data = client.get("/api/bootstrap").get_json()
    assert any(n["type"] == "SAVED_SEARCH_MATCH" for n in data["notifications"])

    assert client.delete(f"/api/saved-searches/{search_id}").status_code == 200
    assert client.get("/api/saved-searches").get_json()["items"] == []


def test_report_user_from_chat(client, seeded):
    request_id = _accept_flow(client)
    client.post(f"/api/requests/{request_id}/handover")
    # Seller reports the recipient (reported user differs from listing owner).
    res = client.post(
        "/api/reports",
        json={
            "listingId": "lst-1",
            "reportedUserId": "u-rec-1",
            "reason": "USER_CONDUCT",
            "description": "Rude messages in chat.",
        },
    )
    assert res.status_code == 201
    assert res.get_json()["report"]["reportedUserId"] == "u-rec-1"
    # Seller cannot report themselves through the listing.
    client.post("/api/auth/logout")
    client.login("aarav.sharma@example.in", "arogyax123")
    own = client.post(
        "/api/reports",
        json={"listingId": "lst-1", "reportedUserId": "u-rec-1", "reason": "SPAM"},
    )
    assert own.status_code == 409


def test_admin_bulk_moderation_and_analytics(client, seeded):
    client.login("admin@arogyax.in", "admin123", mode="admin")

    bulk = client.post("/api/admin/listings/bulk", json={"ids": ["lst-2"], "action": "APPROVE"})
    assert bulk.status_code == 200
    body = bulk.get_json()
    assert body["updated"] == 1
    assert body["items"][0]["status"] == "ACTIVE"

    no_reason = client.post("/api/admin/listings/bulk", json={"ids": ["lst-2"], "action": "REJECT"})
    assert no_reason.status_code == 400
    rejected = client.post(
        "/api/admin/listings/bulk", json={"ids": ["lst-2", "lst-missing"], "action": "REJECT", "reason": "Unsafe"}
    )
    assert rejected.status_code == 200
    assert rejected.get_json()["skipped"] == 1
    assert rejected.get_json()["items"][0]["status"] == "REJECTED"

    analytics = client.get("/api/admin/analytics")
    assert analytics.status_code == 200
    data = analytics.get_json()
    assert len(data["listingsByMonth"]) == 6
    assert len(data["usersByMonth"]) == 6
    assert data["listingsByCategory"]
    assert "requestsByStatus" in data and "topViewed" in data
