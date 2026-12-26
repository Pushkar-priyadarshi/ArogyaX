"""Authentication and authorisation tests."""


def test_register_creates_user_and_logs_in(client):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Test Donor",
            "email": "donor@example.in",
            "mobile": "9800000001",
            "city": "Pune",
            "state": "Maharashtra",
            "password": "secret123",
            "userType": "NGO",
            "acceptedTerms": True,
        },
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["user"]["email"] == "donor@example.in"
    assert body["user"]["userId"].startswith("NGO-")
    assert "password" not in body["user"]

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "donor@example.in"


def test_register_rejects_weak_password_and_missing_terms(client):
    res = client.post(
        "/api/auth/register",
        json={"name": "X", "email": "x@example.in", "mobile": "1", "city": "C", "state": "S",
              "password": "123", "acceptedTerms": True},
    )
    assert res.status_code == 400
    res = client.post(
        "/api/auth/register",
        json={"name": "X", "email": "x@example.in", "mobile": "1", "city": "C", "state": "S",
              "password": "123456", "acceptedTerms": False},
    )
    assert res.status_code == 400


def test_register_rejects_duplicate_email(client):
    payload = {"name": "Dup", "email": "dup@example.in", "mobile": "1", "city": "C", "state": "S",
               "password": "123456", "acceptedTerms": True}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_login_success_and_invalid_credentials(client, seeded):
    ok = client.login("aarav.sharma@example.in", "arogyax123")
    assert ok.status_code == 200
    assert ok.get_json()["user"]["userId"] == "USR-BPL-1042"

    bad = client.login("aarav.sharma@example.in", "wrong-pass")
    assert bad.status_code == 401

    by_human_id = client.login("USR-BPL-1042", "arogyax123")
    assert by_human_id.status_code == 200


def test_login_mode_guards(client, seeded):
    admin_as_people = client.login("admin@arogyax.in", "admin123", mode="people")
    assert admin_as_people.status_code == 400

    user_as_admin = client.login("aarav.sharma@example.in", "arogyax123", mode="admin")
    assert user_as_admin.status_code == 403


def test_suspended_user_cannot_login(client, seeded, app):
    from app.extensions import db
    from app.models import User

    with app.app_context():
        user = db.session.get(User, "u-rec-1")
        user.is_suspended = True
        db.session.commit()
    assert client.login("aarav.sharma@example.in", "arogyax123").status_code == 403


def test_me_requires_auth(client):
    assert client.get("/api/auth/me").status_code == 401


def test_logout_clears_session(client, seeded):
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/auth/me").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
