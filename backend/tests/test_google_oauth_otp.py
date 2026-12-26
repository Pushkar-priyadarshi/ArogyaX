"""Google OAuth + Gmail OTP 2-step authentication tests."""

import urllib.parse


def test_google_status_and_unconfigured_redirect(client):
    status = client.get("/api/auth/google/status")
    assert status.status_code == 200
    body = status.get_json()
    assert body["oauthConfigured"] is False
    assert body["ready"] is False

    start = client.get("/api/auth/google/start?portal=seller")
    assert start.status_code == 302
    assert "/login.html" in start.headers["Location"]
    assert "google_error=" in start.headers["Location"]

    start_json = client.get("/api/auth/google/start?format=json")
    assert start_json.status_code == 503


def test_google_oauth_then_gmail_otp_creates_and_signs_in_user(app, client):
    sent_otps = []
    app.config["GOOGLE_CLIENT_ID"] = "test-client-id"
    app.config["GOOGLE_CLIENT_SECRET"] = "test-client-secret"
    app.extensions["google_oauth_exchange"] = lambda code, redirect_uri: {
        "sub": "google-sub-12345",
        "email": "priya.verma@gmail.com",
        "name": "Priya Verma",
        "email_verified": True,
    }

    def capture_otp(to_email, full_name, code, expires_minutes):
        sent_otps.append((to_email, full_name, code, expires_minutes))
        return True, ""

    app.extensions["otp_sender"] = capture_otp

    # Step 1: start OAuth -> redirects to Google with signed state cookie
    start = client.get("/api/auth/google/start?portal=seller")
    assert start.status_code == 302
    loc = start.headers["Location"]
    assert loc.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    q = urllib.parse.parse_qs(urllib.parse.urlparse(loc).query)
    state_token = q["state"][0]

    # Step 2: Google callback -> sends OTP to Gmail, does NOT log in yet
    cb = client.get(f"/api/auth/google/callback?code=auth-code-1&state={state_token}")
    assert cb.status_code == 302
    cb_loc = cb.headers["Location"]
    cb_q = urllib.parse.parse_qs(urllib.parse.urlparse(cb_loc).query)
    challenge_id = cb_q["google_otp"][0]
    assert cb_q["portal"][0] == "seller"
    assert len(sent_otps) == 1
    assert sent_otps[0][0] == "priya.verma@gmail.com"
    otp_code = sent_otps[0][2]
    assert len(otp_code) == 6 and otp_code.isdigit()

    # Must not be authenticated before OTP verification!
    assert client.get("/api/auth/me").status_code == 401

    # Step 3: wrong OTP rejected, right OTP logs in and provisions user
    bad = client.post("/api/auth/google/verify-otp", json={"challengeId": challenge_id, "otp": "000000"})
    if otp_code != "000000":
        assert bad.status_code == 401

    ok = client.post("/api/auth/google/verify-otp", json={"challengeId": challenge_id, "otp": otp_code})
    assert ok.status_code == 201
    user = ok.get_json()["user"]
    assert user["email"] == "priya.verma@gmail.com"
    assert user["authProvider"] == "GOOGLE"
    assert user["emailVerified"] is True
    assert client.get("/api/auth/me").status_code == 200

    # Reusing the consumed challenge must fail
    reuse = client.post("/api/auth/google/verify-otp", json={"challengeId": challenge_id, "otp": otp_code})
    assert reuse.status_code == 400


def test_google_otp_blocks_invalid_state_and_admin_accounts(app, client, seeded):
    app.config["GOOGLE_CLIENT_ID"] = "test-client-id"
    app.config["GOOGLE_CLIENT_SECRET"] = "test-client-secret"
    app.extensions["otp_sender"] = lambda **kw: (True, "")
    app.extensions["google_oauth_exchange"] = lambda code, redirect_uri: {
        "sub": "google-admin-sub",
        "email": "admin@arogyax.in",
        "name": "Moderation Desk",
        "email_verified": True,
    }

    bad_state = client.get("/api/auth/google/callback?code=c&state=tampered")
    assert bad_state.status_code == 302
    assert "google_error=" in bad_state.headers["Location"]

    start = client.get("/api/auth/google/start?portal=recipient")
    state_token = urllib.parse.parse_qs(urllib.parse.urlparse(start.headers["Location"]).query)["state"][0]
    cb = client.get(f"/api/auth/google/callback?code=c&state={state_token}")
    assert cb.status_code == 302
    assert "Administrator" in urllib.parse.unquote_plus(cb.headers["Location"])


def test_google_signup_then_create_username_and_password(app, client):
    sent = []
    app.config["GOOGLE_CLIENT_ID"] = "test-client-id"
    app.config["GOOGLE_CLIENT_SECRET"] = "test-client-secret"
    app.extensions["google_oauth_exchange"] = lambda code, redirect_uri: {
        "sub": "google-sub-new-user",
        "email": "new.user@gmail.com",
        "name": "New User",
        "email_verified": True,
    }
    app.extensions["otp_sender"] = lambda to_email, full_name, code, expires_minutes: (
        sent.append(code) or (True, "")
    )

    start = client.get("/api/auth/google/start?portal=recipient")
    state = urllib.parse.parse_qs(urllib.parse.urlparse(start.headers["Location"]).query)["state"][0]
    cb = client.get(f"/api/auth/google/callback?code=c&state={state}")
    challenge_id = urllib.parse.parse_qs(urllib.parse.urlparse(cb.headers["Location"]).query)["google_otp"][0]

    ok = client.post("/api/auth/google/verify-otp", json={"challengeId": challenge_id, "otp": sent[0]})
    assert ok.status_code == 201
    assert ok.get_json()["newAccount"] is True

    weak = client.post("/api/auth/complete-signup", json={"username": "me", "password": "123456"})
    assert weak.status_code == 400

    taken = client.post("/api/auth/complete-signup", json={"username": "aarav", "password": "secret123"})
    assert taken.status_code == 200

    client.post("/api/auth/logout")
    login = client.login("aarav", "secret123")
    assert login.status_code == 200
    assert login.get_json()["user"]["userId"] == "aarav"

    client.post("/api/auth/logout")
    assert client.login("aarav", "wrong-pass").status_code == 401
