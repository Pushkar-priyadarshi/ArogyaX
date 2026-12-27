"""Database initialisation + demo seed.

Usage (PowerShell):
    cd backend
    python seed.py            # create tables and seed demo data (idempotent)
    python seed.py --reset    # drop everything first, then re-seed
"""

import sys

from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (  # noqa: E402
    Category,
    Conversation,
    EquipmentProfile,
    EquipmentQrCode,
    EquipmentTechnician,
    EquipmentRequest,
    Listing,
    Message,
    Notification,
    User,
)
from app.utils.security import hash_password  # noqa: E402

CATEGORIES = [
    ("cat-1", "Wheelchairs", "wheelchairs", "Manual, folding, and transit wheelchairs for temporary or long-term mobility.", "wheelchair"),
    ("cat-2", "Walkers & Walking Aids", "walkers-walking-aids", "Foldable walkers, rollators, and quad walking sticks.", "walker"),
    ("cat-3", "Crutches", "crutches", "Underarm and elbow crutches in adjustable heights.", "crutches"),
    ("cat-4", "Hospital Beds", "hospital-beds", "Manual/semi-Fowler homecare beds with side rails and mattresses.", "bed"),
    ("cat-5", "Nebulizers", "nebulizers", "Compressor and mesh nebulizer units (reusable hardware only).", "nebulizer"),
    ("cat-6", "Oxygen Equipment", "oxygen-equipment", "Portable and stationary oxygen concentrators and cylinder stands.", "oxygen"),
    ("cat-7", "Mobility Accessories", "mobility-accessibility", "Commode chairs, wheelchair cushions, ramps, and transfer boards.", "mobility"),
    ("cat-8", "Other Medical Equipment", "other-medical-equipment", "Suction machines, patient lifts, IV stands, and BP monitors.", "other"),
]

USERS = [
    dict(id="u-rec-1", user_id="USR-BPL-1042", full_name="Aarav Sharma", email="aarav.sharma@example.in",
         password="arogyax123", phone="9826011042", account_type="INDIVIDUAL", role="USER",
         city="Bhopal", state="Madhya Pradesh", is_verified=True),
    dict(id="u-sel-1", user_id="NGO-BPL-2081", full_name="SewaCare Foundation", email="equipment@sewacare.org.in",
         password="arogyax123", phone="9826022081", account_type="NGO", role="USER",
         organisation_name="SewaCare Foundation", city="Bhopal", state="Madhya Pradesh", is_verified=True),
    dict(id="u-sel-2", user_id="ORG-IND-3110", full_name="Narmada Multispeciality Clinic", email="assets@narmadaclinic.in",
         password="arogyax123", phone="9826033110", account_type="ORGANISATION", role="USER",
         organisation_name="Narmada Multispeciality Clinic", city="Indore", state="Madhya Pradesh", is_verified=True),
    dict(id="u-adm-1", user_id="ADM-ARX-0001", full_name="ArogyaX Moderation Desk", email="admin@arogyax.in",
         password="admin123", phone="9826000001", account_type="INDIVIDUAL", role="ADMIN",
         city="Bhopal", state="Madhya Pradesh", is_verified=True),
    dict(id="u-tech-1", user_id="TECH-BPL-4001", full_name="Rohit Verma (Biomedical Technician)", email="tech@arogyax.in",
         password="arogyax123", phone="9826044001", account_type="INDIVIDUAL", role="TECHNICIAN",
         city="Bhopal", state="Madhya Pradesh", is_verified=True),
]

LISTINGS = [
    dict(id="lst-1", seller="u-sel-1", category="cat-4", title="Five-Function ICU Homecare Bed with Air Mattress",
         brand="Nirmaan Healthtech", condition="Like New", price=0, is_free=True, quantity=1,
         city="Mumbai", state="Maharashtra", status="ACTIVE", views=245,
         description="Semi-Fowler homecare bed with side rails, crank handles and a pressure-relief air mattress. Sanitised and service-checked."),
    dict(id="lst-2", seller="u-sel-1", category="cat-1", title="Motorized Foldable Electric Wheelchair",
         brand="Bengaluru Mobility", condition="Good", price=9500, is_free=False, quantity=1,
         city="Bengaluru", state="Karnataka", status="ACTIVE", views=194,
         description="Electric wheelchair with 20 km range, foldable frame and new batteries fitted last quarter."),
    dict(id="lst-3", seller="u-sel-2", category="cat-6", title="Portable 5L Pulse-Dose Oxygen Concentrator",
         brand="Respire India", condition="Like New", price=6000, is_free=False, quantity=1,
         city="New Delhi", state="Delhi", status="ACTIVE", views=163,
         description="Pulse-dose portable concentrator with cylinder stand, calibrated and flow-tested."),
    dict(id="lst-4", seller="u-sel-2", category="cat-3", title="Pair of Ergonomic Forearm Elbow Crutches",
         brand="Unbranded", condition="New", price=400, is_free=False, quantity=2,
         city="Indore", state="Madhya Pradesh", status="ACTIVE", views=64,
         description="Unused adjustable forearm crutches with padded cuffs; height adjustable 120-150 cm."),
    dict(id="lst-5", seller="u-sel-1", category="cat-2", title="Adjustable Aluminium Reciprocal Walker",
         brand="Vissco Rehab", condition="Like New", price=0, is_free=True, quantity=1,
         city="Bhopal", state="Madhya Pradesh", status="ACTIVE", views=89,
         description="Reciprocal folding walker with padded grip and height lock; ideal for post-surgery recovery."),
    dict(id="lst-6", seller="u-sel-2", category="cat-7", title="Portable Folding Wheelchair Ramp (4 Feet)",
         brand="Jaipur Footworks", condition="Good", price=1800, is_free=False, quantity=1,
         city="Jaipur", state="Rajasthan", status="PENDING", views=0,
         description="Four-foot folding aluminium ramp rated to 250 kg for doorstep and vehicle access."),
]


def seed_reliability():
    """Idempotent demo data for the reliability system (technician + equipment profiles)."""
    from datetime import date as _date

    added = False
    if not db.session.get(User, "u-tech-1"):
        db.session.add(
            User(
                id="u-tech-1", user_id="TECH-BPL-4001", full_name="Rohit Verma (Biomedical Technician)",
                email="tech@arogyax.in", password_hash=hash_password("arogyax123"), phone="9826044001",
                account_type="INDIVIDUAL", role="TECHNICIAN", city="Bhopal", state="Madhya Pradesh", is_verified=True,
            )
        )
        db.session.flush()
        added = True
    if not db.session.get(EquipmentTechnician, "tech-seed-1") and db.session.get(User, "u-tech-1"):
        db.session.add(
            EquipmentTechnician(
                id="tech-seed-1", user_id="u-tech-1", qualification="Diploma in Biomedical Engineering",
                certification_body="State Medical Equipment Testing Board (demo record)",
                license_number="BME-DEMO-0001", years_experience=6,
                specializations="Wheelchairs, Hospital Beds, Nebulizers, Oxygen Concentrators",
                service_area="Bhopal, Indore, Mumbai, Bengaluru",
                bio="Demo technician account. Replace with real verified credentials before production use.",
                status="VERIFIED", reviewed_by="u-adm-1",
            )
        )
        added = True
    seed_equipment = [
        ("lst-1", "cat-4", "Five-Function ICU Homecare Bed", "Nirmaan Healthtech", "NH-5F-2022", "", "2024-06-15", "Side rails, air mattress, crank handles"),
        ("lst-2", "cat-1", "Motorized Foldable Electric Wheelchair", "Bengaluru Mobility", "BM-EW-20", "SN-EW-1001", "2025-01-10", "Seatbelt, footrests, charger"),
        ("lst-3", "cat-6", "Portable 5L Pulse-Dose Oxygen Concentrator", "Respire India", "RI-P5", "SN-O2-2040", "2025-08-01", "Nasal cannula, tubing, filter"),
        ("lst-4", "cat-3", "Ergonomic Forearm Elbow Crutches", "Unbranded", "", "", "2026-01-20", "Pair of crutches"),
        ("lst-5", "cat-2", "Adjustable Aluminium Reciprocal Walker", "Vissco Rehab", "VR-RW-1", "", "2025-11-05", "Grip pads"),
    ]
    for idx, (listing_id, cat_id, name, maker, model, serial, purchased, accessories) in enumerate(seed_equipment, 1):
        if db.session.get(Listing, listing_id) is None:
            continue
        existing = db.session.execute(
            db.select(EquipmentProfile).where(EquipmentProfile.listing_id == listing_id)
        ).scalar_one_or_none()
        if existing:
            continue
        profile = EquipmentProfile(
            id=f"eq-seed-{idx}",
            equipment_uid=f"AXEQ-DEMO-{idx:04d}",
            listing_id=listing_id,
            owner_id="u-sel-1" if idx in (1, 2, 5) else "u-sel-2",
            category_id=cat_id,
            name=name,
            manufacturer=maker,
            model_number=model,
            serial_number=serial,
            purchase_date=_date.fromisoformat(purchased),
            usage_history="Demo seeded equipment. Inspection not yet completed.",
            accessories=accessories,
            status="UNVERIFIED",
            verification_level="UNVERIFIED",
        )
        db.session.add(profile)
        db.session.flush()
        db.session.add(EquipmentQrCode(id=f"qr-seed-{idx}", equipment_id=profile.id, token=f"qr_demo_seed_{idx}"))
        added = True
    if added:
        db.session.commit()
    return added


def seed(app):
    with app.app_context():
        if db.session.get(User, "u-rec-1"):
            if seed_reliability():
                print("Demo reliability data added (technician + equipment profiles).")
            else:
                print("Seed data already present; skipping. Use --reset to rebuild.")
            return

        for cid, name, slug, description, icon in CATEGORIES:
            db.session.add(Category(id=cid, name=name, slug=slug, description=description, icon=icon))

        for raw_spec in USERS:
            spec = dict(raw_spec)
            password = spec.pop("password")
            db.session.add(User(password_hash=hash_password(password), **spec))
        db.session.flush()

        for raw_spec in LISTINGS:
            spec = dict(raw_spec)
            seller = spec.pop("seller")
            category = spec.pop("category")
            db.session.add(
                Listing(
                    listing_code=spec["id"].upper().replace("LST", "LST"),
                    seller_id=seller,
                    category_id=category,
                    brand=spec.pop("brand", "Unbranded"),
                    handover_preference="EITHER",
                    **spec,
                )
            )
        db.session.flush()

        seed_reliability()

        db.session.add(
            EquipmentRequest(
                id="req-1", request_code="REQ-SEED0001", listing_id="lst-2", recipient_id="u-rec-1",
                seller_id="u-sel-1", message="Needed for my father's post-surgery mobility.", status="PENDING",
            )
        )
        db.session.add(
            Conversation(id="conv-1", listing_id="lst-1", participant_a="u-rec-1", participant_b="u-sel-1")
        )
        db.session.flush()
        db.session.add(
            Message(
                id="msg-1", conversation_id="conv-1", sender_id="u-sel-1", receiver_id="u-rec-1",
                listing_id="lst-1", message_text="The bed is available; pickup can be arranged this week.",
            )
        )
        db.session.add(
            Notification(
                id="not-1", user_id="u-rec-1", type="WELCOME", title="Welcome to ArogyaX",
                message="Your account ID is USR-BPL-1042. You can now request or donate durable medical equipment.",
                link="browse",
            )
        )
        db.session.commit()
        print("Seed complete: categories, users, listings, request, conversation, message, notification.")


def main():
    app = create_app()
    with app.app_context():
        if "--reset" in sys.argv:
            db.drop_all()
        db.create_all()
    seed(app)


if __name__ == "__main__":
    main()
