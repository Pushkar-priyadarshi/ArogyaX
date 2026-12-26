"""Wishlist and messaging permission tests."""


def test_wishlist_add_duplicate_remove(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.post("/api/wishlist/lst-1").status_code == 201
    assert client.post("/api/wishlist/lst-1").status_code == 409
    items = client.get("/api/wishlist").get_json()["items"]
    assert [w["listingId"] for w in items] == ["lst-1"]
    assert client.delete("/api/wishlist/lst-1").status_code == 200
    assert client.get("/api/wishlist").get_json()["items"] == []


def test_wishlist_requires_auth(client, seeded):
    assert client.get("/api/wishlist").status_code == 401


def test_message_requires_participation(client, seeded):
    from app.extensions import db
    from app.models import Conversation

    from app import create_app  # noqa: F401

    with client.client.application.app_context():
        db.session.add(Conversation(id="conv-x", listing_id="lst-1", participant_a="u-sel-1", participant_b="u-adm-1"))
        db.session.commit()

    client.login("aarav.sharma@example.in", "arogyax123")
    res = client.post("/api/messages", json={"conversationId": "conv-x", "content": "sneaky"})
    assert res.status_code == 403

    res = client.get("/api/messages/conversation/conv-x")
    assert res.status_code == 403


def test_message_send_and_read(client, seeded):
    from app.extensions import db
    from app.models import Conversation

    with client.client.application.app_context():
        db.session.add(Conversation(id="conv-1", listing_id="lst-1", participant_a="u-rec-1", participant_b="u-sel-1"))
        db.session.commit()

    client.login("aarav.sharma@example.in", "arogyax123")
    sent = client.post("/api/messages", json={"conversationId": "conv-1", "content": "Is the wheelchair available?"})
    assert sent.status_code == 201
    message_id = sent.get_json()["message"]["id"]

    empty = client.post("/api/messages", json={"conversationId": "conv-1", "content": "   "})
    assert empty.status_code == 400

    # Sender cannot mark their own outgoing message as read.
    assert client.put(f"/api/messages/{message_id}/read").status_code == 404

    client.post("/api/auth/logout")
    client.login("equipment@sewacare.org.in", "arogyax123")
    thread = client.get("/api/messages/conversation/conv-1").get_json()
    assert len(thread["items"]) == 1
    assert client.put("/api/messages/conversation/conv-1/read").get_json()["updated"] == 1
