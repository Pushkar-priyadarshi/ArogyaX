"""Backend hardening tests: MySQL config, health check, error handling, validation, security."""

from app.config import build_mysql_uri


def test_mysql_uri_builder_handles_special_password_chars():
    uri = build_mysql_uri(
        host="db.example.internal",
        port=3307,
        user="arogyax_app",
        password="p@ss:w/ord#123%",
        database="arogyax",
        driver="pymysql",
    )
    rendered = uri.render_as_string(hide_password=False)
    assert rendered.startswith("mysql+pymysql://arogyax_app:")
    assert "db.example.internal:3307/arogyax" in rendered
    assert "charset=utf8mb4" in rendered
    # Password must be URL-encoded so '@' and '/' do not break host parsing.
    assert uri.host == "db.example.internal"
    assert uri.password == "p@ss:w/ord#123%"


def test_health_endpoint_and_security_headers(client, seeded):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["database"]["ok"] is True
    assert body["database"]["dialect"] == "sqlite"
    assert body["uploadsReady"] is True

    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_invalid_numeric_params_return_400_instead_of_500(client, seeded):
    assert client.get("/api/listings?minPrice=notanumber").status_code == 400
    assert client.get("/api/listings?maxPrice=abc").status_code == 400
    assert client.get("/api/listings?page=xyz").status_code == 400
    assert client.get("/api/listings?pageSize=bad").status_code == 400

    assert client.post("/api/ai/search", json={"query": "chair", "limit": "many"}).status_code == 400

    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/ai/recommendations?limit=ten").status_code == 400
    assert client.post("/api/ai/feedback", json={"listingId": "lst-1", "feedbackType": "CLICK", "matchScore": "high"}).status_code == 400

    client.post("/api/auth/logout")
    client.login("admin@arogyax.in", "admin123", mode="admin")
    assert client.post("/api/admin/ai/demand/forecast", json={"months": "soon"}).status_code == 400


def test_deleted_user_jwt_returns_401_not_500(client, seeded, app):
    from app.extensions import db
    from app.models import User

    client.login("aarav.sharma@example.in", "arogyax123")
    with app.app_context():
        user = db.session.get(User, "u-rec-1")
        db.session.delete(user)
        db.session.commit()

    assert client.get("/api/listings/my-listings").status_code == 401
    assert client.get("/api/requests/sent").status_code == 401
    assert client.get("/api/wishlist").status_code == 401
    assert client.get("/api/messages/conversations").status_code == 401
    assert client.get("/api/reports/mine").status_code == 401
    assert client.get("/api/ai/recommendations").status_code == 401


def test_suspended_user_blocked_from_messaging_and_reporting(client, seeded, app):
    from app.extensions import db
    from app.models import User

    client.login("aarav.sharma@example.in", "arogyax123")
    with app.app_context():
        user = db.session.get(User, "u-rec-1")
        user.is_suspended = True
        db.session.commit()

    msg_res = client.post("/api/messages/ensure", json={"listingId": "lst-1"})
    assert msg_res.status_code == 403

    rep_res = client.post("/api/reports", json={"listingId": "lst-1", "reason": "Test"})
    assert rep_res.status_code == 403


def test_update_listing_validates_category_and_image_limit(client, seeded):
    import io

    from tests.conftest import png_bytes

    client.login("equipment@sewacare.org.in", "arogyax123")
    bad_cat = client.put(
        "/api/listings/lst-1",
        json={
            "title": "Updated Wheelchair",
            "description": "Serviced wheelchair.",
            "categoryId": "non-existent-cat",
            "condition": "Good",
            "isFree": False,
            "price": 5000,
            "quantity": 1,
            "city": "Bengaluru",
            "state": "Karnataka",
            "pickupOrDelivery": "EITHER",
        },
    )
    assert bad_cat.status_code == 400

    too_many = client.put(
        "/api/listings/lst-1",
        data={
            "title": "Updated Wheelchair",
            "description": "Serviced wheelchair.",
            "categoryId": "cat-1",
            "condition": "Good",
            "isFree": "false",
            "price": "5000",
            "quantity": "1",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pickupOrDelivery": "EITHER",
            "images": [(io.BytesIO(png_bytes()), f"img{i}.png", "image/png") for i in range(6)],
        },
        content_type="multipart/form-data",
    )
    assert too_many.status_code == 400


def test_frontend_static_whitelist_never_exposes_backend_files(app):
    from app.routes.bootstrap import register_frontend_routes

    app.config["SERVE_FRONTEND"] = True
    register_frontend_routes(app)
    c = app.test_client()

    assert c.get("/").status_code == 200
    assert c.get("/api.js").status_code == 200
    assert c.get("/.env").status_code == 404
    assert c.get("/backend/.env").status_code == 404
    assert c.get("/verify_environment.py").status_code == 404
