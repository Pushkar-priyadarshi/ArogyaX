"""Shared pytest fixtures."""

import io
import struct
import zlib

import pytest

from app import create_app
from app.extensions import db
from app.models import Category, Listing, User
from app.utils.security import hash_password


def _csrf_headers(client):
    cookie = client.get_cookie("csrf_access_token")
    return {"X-CSRF-Token": cookie.value} if cookie else {}


class ApiClient:
    """Thin wrapper that attaches the JWT CSRF header automatically."""

    def __init__(self, client):
        self.client = client

    def _merge(self, kwargs):
        headers = _csrf_headers(self.client)
        headers.update(kwargs.pop("headers", {}) or {})
        kwargs["headers"] = headers
        return kwargs

    def get(self, url, **kwargs):
        return self.client.get(url, **kwargs)

    def post(self, url, **kwargs):
        return self.client.post(url, **self._merge(kwargs))

    def put(self, url, **kwargs):
        return self.client.put(url, **self._merge(kwargs))

    def delete(self, url, **kwargs):
        return self.client.delete(url, **self._merge(kwargs))

    def login(self, identifier, password, mode="people"):
        return self.post("/api/auth/login", json={"identifier": identifier, "password": password, "mode": mode})


@pytest.fixture()
def app():
    app = create_app(testing=True)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return ApiClient(app.test_client())


@pytest.fixture()
def seeded(app):
    with app.app_context():
        db.session.add_all(
            [
                Category(id="cat-1", name="Wheelchairs", slug="wheelchairs", description="Mobility.", icon="wheelchair"),
                Category(id="cat-2", name="Hospital Beds", slug="hospital-beds", description="Beds.", icon="bed"),
                User(id="u-rec-1", user_id="USR-BPL-1042", full_name="Aarav Sharma", email="aarav.sharma@example.in",
                     password_hash=hash_password("arogyax123"), phone="9826011042", account_type="INDIVIDUAL",
                     role="USER", city="Bhopal", state="Madhya Pradesh", is_verified=True),
                User(id="u-sel-1", user_id="NGO-BPL-2081", full_name="SewaCare Foundation", email="equipment@sewacare.org.in",
                     password_hash=hash_password("arogyax123"), phone="9826022081", account_type="NGO",
                     role="USER", city="Bhopal", state="Madhya Pradesh", is_verified=True),
                User(id="u-adm-1", user_id="ADM-ARX-0001", full_name="Moderation Desk", email="admin@arogyax.in",
                     password_hash=hash_password("admin123"), phone="9826000001", account_type="INDIVIDUAL",
                     role="ADMIN", city="Bhopal", state="Madhya Pradesh"),
                Listing(id="lst-1", listing_code="LST-SEED0001", seller_id="u-sel-1", category_id="cat-1",
                        title="Motorized Foldable Electric Wheelchair", brand="Bengaluru Mobility",
                        description="Electric wheelchair with foldable frame.", condition="Good", price=9500,
                        is_free=False, quantity=1, city="Bengaluru", state="Karnataka",
                        handover_preference="EITHER", status="ACTIVE", views=10),
                Listing(id="lst-2", listing_code="LST-SEED0002", seller_id="u-sel-1", category_id="cat-2",
                        title="Pending Homecare Bed", brand="Nirmaan",
                        description="Awaiting moderation.", condition="New", price=0, is_free=True, quantity=1,
                        city="Mumbai", state="Maharashtra", handover_preference="PICKUP", status="PENDING"),
            ]
        )
        db.session.commit()
    return True


def png_bytes():
    """Minimal valid 1x1 PNG payload."""
    def chunk(tag, data):
        block = tag + data
        return struct.pack(">I", len(data)) + block + struct.pack(">I", zlib.crc32(block) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def png_upload(name="device.png"):
    return {"images": (io.BytesIO(png_bytes()), name, "image/png")}


def listing_photos(count=4):
    return [(io.BytesIO(png_bytes()), f"photo{i}.png", "image/png") for i in range(count)]


@pytest.fixture(autouse=True)
def _auto_approve_photos(request, monkeypatch):
    """Skip the live Gemini photo gate in tests unless a test asks for the real gate."""
    if request.node.get_closest_marker("real_photo_gate"):
        return
    import app.routes  # noqa: F401
    from app.services.ai import listing_assistant

    monkeypatch.setattr(
        listing_assistant,
        "verify_listing_photos",
        lambda photos, context=None: {"ok": True},
    )
