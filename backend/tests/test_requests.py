"""Equipment request lifecycle tests."""


def test_request_requires_active_listing_and_not_own(client, seeded):
    client.login("equipment@sewacare.org.in", "arogyax123")
    own = client.post("/api/requests", json={"listingId": "lst-1", "message": "mine"})
    assert own.status_code == 409

    pending = client.post("/api/requests", json={"listingId": "lst-2", "message": "please"})
    assert pending.status_code == 404


def test_request_flow_and_transitions(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    created = client.post("/api/requests", json={"listingId": "lst-1", "message": "Needed urgently."})
    assert created.status_code == 201
    request_id = created.get_json()["request"]["id"]

    duplicate = client.post("/api/requests", json={"listingId": "lst-1", "message": "again"})
    assert duplicate.status_code == 409

    # Recipient cannot accept their own request.
    assert client.put(f"/api/requests/{request_id}/accept").status_code == 403
    # Recipient can cancel while PENDING.
    assert client.put(f"/api/requests/{request_id}/cancel").status_code == 200
    # Cancelled cannot be completed.
    assert client.put(f"/api/requests/{request_id}/complete").status_code == 409


def test_accept_creates_conversation_and_blocks_invalid_chain(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    request_id = client.post("/api/requests", json={"listingId": "lst-1"}).get_json()["request"]["id"]

    client.post("/api/auth/logout")
    client.login("equipment@sewacare.org.in", "arogyax123")
    accepted = client.put(f"/api/requests/{request_id}/accept")
    assert accepted.status_code == 200

    # Already ACCEPTED: accepting again is an invalid transition.
    assert client.put(f"/api/requests/{request_id}/accept").status_code == 409
    assert client.put(f"/api/requests/{request_id}/complete").status_code == 200

    conversations = client.get("/api/messages/conversations").get_json()["items"]
    assert any(c["listingId"] == "lst-1" for c in conversations)


def test_sent_and_received_views(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    client.post("/api/requests", json={"listingId": "lst-1"})
    assert len(client.get("/api/requests/sent").get_json()["items"]) == 1

    client.post("/api/auth/logout")
    client.login("equipment@sewacare.org.in", "arogyax123")
    assert len(client.get("/api/requests/received").get_json()["items"]) == 1
