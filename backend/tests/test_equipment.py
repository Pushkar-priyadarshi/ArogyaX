"""Equipment reliability, inspection, technician, quarantine and recall tests."""

import io
import struct
import zlib
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import (
    AuditLog,
    Category,
    EquipmentTestResult,
    EquipmentTechnician,
    Notification,
    User,
    utcnow,
)
from app.utils.security import hash_password


def _png_bytes():
    def chunk(tag, data):
        block = tag + data
        return struct.pack(">I", len(data)) + block + struct.pack(">I", zlib.crc32(block) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    idat = zlib.compress(b"\x00\x00\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def _file_upload(name="evidence.png", field="file", data_extra=None):
    data = {field: (io.BytesIO(_png_bytes()), name, "image/png")}
    if data_extra:
        data.update(data_extra)
    return data


@pytest.fixture()
def tech(app, seeded):
    with app.app_context():
        db.session.add(
            User(
                id="u-tech-1", user_id="TECH-001", full_name="Ravi Technician", email="tech@example.in",
                password_hash=hash_password("arogyax123"), phone="9999999991", account_type="INDIVIDUAL",
                role="TECHNICIAN", city="Bhopal", state="Madhya Pradesh", is_verified=False,
            )
        )
        db.session.flush()
        db.session.add(
            EquipmentTechnician(
                id="tech-1", user_id="u-tech-1", qualification="Diploma in Biomedical Engineering",
                certification_body="Demo Board", license_number="BME-001", years_experience=5,
                status="VERIFIED", reviewed_by="u-adm-1", reviewed_at=utcnow(),
            )
        )
        db.session.add(
            Category(id="cat-6", name="Oxygen Equipment", slug="oxygen-equipment", description="Oxygen.", icon="oxygen")
        )
        db.session.commit()
    return True


def _login_seller(client):
    assert client.login("equipment@sewacare.org.in", "arogyax123").status_code == 200


def _login_admin(client):
    assert client.login("admin@arogyax.in", "admin123", mode="admin").status_code == 200


def _login_tech(client):
    assert client.login("tech@example.in", "arogyax123").status_code == 200


def _logout(client):
    client.post("/api/auth/logout")


def _register(client, listing_id="lst-1", **extra):
    payload = {
        "listingId": listing_id,
        "manufacturer": "Nirmaan",
        "modelNumber": "M-1",
        "serialNumber": "150",
        "purchaseDate": "2026-10-01",
        "accessories": "Seatbelt, Footrests",
    }
    payload.update(extra)
    res = client.post("/api/equipment", json=payload)
    assert res.status_code == 201, res.get_json()
    return res.get_json()["equipment"]


def _request_and_assign(client, equipment_id, technician_id="tech-1"):
    _login_seller(client)
    requested = client.post(f"/api/equipment/{equipment_id}/inspection-request")
    assert requested.status_code == 201, requested.get_json()
    inspection_id = requested.get_json()["inspection"]["id"]
    _logout(client)
    _login_admin(client)
    assigned = client.put(f"/api/admin/equipment/inspections/{inspection_id}/assign", json={"technicianId": technician_id})
    assert assigned.status_code == 200, assigned.get_json()
    _logout(client)
    return inspection_id


def _checklist(client, inspection_id):
    _login_tech(client)
    detail = client.get(f"/api/equipment/inspections/{inspection_id}")
    assert detail.status_code == 200, detail.get_json()
    tests = detail.get_json()["inspection"]["template"]["tests"]
    _logout(client)
    return tests


def _results_for(tests, overrides=None, instrument_id=None, numeric_actual="5.0"):
    overrides = overrides or {}
    rows = []
    for test in tests:
        row = {
            "testCode": test["code"],
            "status": "PASS",
            "actualValue": numeric_actual if test.get("requiresMeasurement") else "Checked as per manufacturer specification",
            "remarks": "Checked during inspection",
        }
        if test.get("requiresInstrument") and instrument_id:
            row["instrumentId"] = instrument_id
        if test["code"] in overrides:
            row.update(overrides[test["code"]])
        rows.append(row)
    return rows


def _run_technician(client, inspection_id, overrides=None, instrument_id=None, submit=True):
    tests = _checklist(client, inspection_id)
    _login_tech(client)
    started = client.post(f"/api/equipment/inspections/{inspection_id}/start")
    assert started.status_code == 200, started.get_json()
    results = client.post(
        f"/api/equipment/inspections/{inspection_id}/results",
        json={"results": _results_for(tests, overrides=overrides, instrument_id=instrument_id)},
    )
    assert results.status_code == 201, results.get_json()
    if not submit:
        return results.get_json()["results"]
    submitted = client.post(f"/api/equipment/inspections/{inspection_id}/submit")
    assert submitted.status_code == 200, submitted.get_json()
    return submitted.get_json()


def _full_pass(client, equipment_id, overrides=None, instrument_id=None):
    inspection_id = _request_and_assign(client, equipment_id)
    _run_technician(client, inspection_id, overrides=overrides, instrument_id=instrument_id)
    _logout(client)
    _login_admin(client)
    approved = client.put(f"/api/admin/equipment/inspections/{inspection_id}/approve")
    assert approved.status_code == 200, approved.get_json()
    _logout(client)
    return inspection_id, approved.get_json()


# --------------------------------------------------------------------------
# Registration, QR identity, dynamic templates
# --------------------------------------------------------------------------
def test_equipment_registration_and_qr_identity(client, seeded, tech):
    _login_seller(client)
    equipment = _register(client)
    assert equipment["status"] == "UNVERIFIED"
    assert equipment["reliabilityScore"] is None
    assert len(equipment["qrToken"]) > 16
    # Duplicate profile on the same listing is rejected.
    assert client.post("/api/equipment", json={"listingId": "lst-1", "manufacturer": "X", "modelNumber": "Y"}).status_code == 409
    # Another user cannot attach a profile to somebody else's listing.
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.post("/api/equipment", json={"listingId": "lst-1"}).status_code == 404
    # Public QR lookup exposes no personal data, serial number or documents.
    _logout(client)
    public = client.get(f"/api/equipment/public/{equipment['qrToken']}")
    assert public.status_code == 200
    body = public.get_json()
    summary = body["equipment"]
    serialized = str(body)
    assert "equipment@sewacare.org.in" not in serialized
    assert "9826022081" not in serialized
    assert "serialNumber" not in summary
    assert "owner" not in summary
    assert summary["verifyUrl"].endswith(equipment["qrToken"])
    # Secure random token: unknown tokens are 404, and tokens are not sequential IDs.
    assert client.get("/api/equipment/public/qr_not_a_real_token").status_code == 404
    assert not equipment["qrToken"].startswith("eq-")
    # QR image is generated.
    qr = client.get(f"/api/equipment/qr/{equipment['qrToken']}.png")
    assert qr.status_code == 200
    assert qr.mimetype == "image/png"
    assert qr.data.startswith(b"\x89PNG")


def test_dynamic_checklist_templates_and_extensible_category(client, seeded, tech, app):
    with app.app_context():
        db.session.add(Category(id="cat-lift", name="Patient Lifts", slug="patient-lifts", description="Lifts.", icon="other"))
        db.session.commit()
    _login_seller(client)
    # Listing based wheelchair equipment gets the wheelchair checklist.
    wheelchair = _register(client)
    detail = client.get(f"/api/equipment/{wheelchair['id']}").get_json()["equipment"]
    wheelchair_codes = {t["code"] for t in detail["template"]["tests"]}
    assert {"frame_integrity", "brake_locking_performance", "seatbelt_condition"} <= wheelchair_codes
    assert detail["template"]["weights"]["operational"] == 30
    # Oxygen concentrator checklist requires calibrated instrument + measurement for O2.
    oxygen = _register(client, listing_id=None, categoryId="cat-6", name="Oxygen Concentrator", manufacturer="Respire")
    o2_detail = client.get(f"/api/equipment/{oxygen['id']}").get_json()["equipment"]
    o2_tests = {t["code"]: t for t in o2_detail["template"]["tests"]}
    assert o2_tests["oxygen_concentration_measurement"]["requiresInstrument"] is True
    assert o2_tests["oxygen_concentration_measurement"]["requiresMeasurement"] is True
    assert o2_tests["oxygen_concentration_measurement"]["critical"] is True
    # A new category works without engine changes (generic fallback template).
    lift = _register(client, listing_id=None, categoryId="cat-lift", name="Patient Lift")
    lift_detail = client.get(f"/api/equipment/{lift['id']}").get_json()["equipment"]
    assert {t["code"] for t in lift_detail["template"]["tests"]} == {
        "physical_condition", "operational_function", "basic_safety_check", "accessories_complete"
    }


# --------------------------------------------------------------------------
# Technician role and verification
# --------------------------------------------------------------------------
def test_technician_verification_is_separate_and_requires_admin(client, seeded):
    # Recipient applies as technician.
    client.login("aarav.sharma@example.in", "arogyax123")
    applied = client.post(
        "/api/equipment/technician/register",
        json={"qualification": "Biomedical Technician Certificate", "yearsExperience": 3, "serviceArea": "Bhopal"},
    )
    assert applied.status_code == 201
    tech_id = applied.get_json()["technician"]["id"]
    assert applied.get_json()["technician"]["status"] == "PENDING"
    # Unverified applicant cannot view technician work or be assigned.
    assert client.get("/api/equipment/technician/inspections").status_code == 403
    # Upload credential document.
    doc = client.post(
        "/api/equipment/technician/documents",
        data=_file_upload(field="document", data_extra={"docType": "QUALIFICATION_CERTIFICATE", "note": "Diploma"}),
        content_type="multipart/form-data",
    )
    assert doc.status_code == 201, doc.get_json()
    doc_id = doc.get_json()["document"]["id"]
    # Another user cannot read the private technician document.
    _logout(client)
    _login_seller(client)
    assert client.get(f"/api/equipment/technician/documents/{doc_id}").status_code == 403
    _logout(client)
    _login_admin(client)
    assert client.get(f"/api/equipment/technician/documents/{doc_id}").status_code == 200
    # Admin verification changes the role and technician status, not seller verification flags.
    verified = client.put(f"/api/admin/equipment/technicians/{tech_id}/verify")
    assert verified.status_code == 200, verified.get_json()
    body = verified.get_json()["technician"]
    assert body["status"] == "VERIFIED"
    # Log audit entry exists.
    logs = client.get("/api/admin/audit-logs?action=TECHNICIAN_VERIFY").get_json()["items"]
    assert any(item["entityId"] == tech_id for item in logs)
    # Suspend and reinstate.
    assert client.put(f"/api/admin/equipment/technicians/{tech_id}/suspend", json={"reason": "Review"}).get_json()["technician"]["status"] == "SUSPENDED"
    assert client.put(f"/api/admin/equipment/technicians/{tech_id}/reinstate").get_json()["technician"]["status"] == "VERIFIED"
    # Role is now TECHNICIAN and technician portal works after re-login.
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/equipment/technician/inspections").status_code == 200
    assert client.get("/api/equipment/technician/me").get_json()["canSubmit"] is True


def test_technician_requires_document_and_admin_cannot_be_technician(client, seeded):
    _login_admin(client)
    assert client.post("/api/equipment/technician/register", json={"qualification": "X"}).status_code == 409
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    tech_id = client.post("/api/equipment/technician/register", json={"qualification": "Certificate"}).get_json()["technician"]["id"]
    _logout(client)
    _login_admin(client)
    # No credential document uploaded yet -> cannot verify.
    assert client.put(f"/api/admin/equipment/technicians/{tech_id}/verify").status_code == 409
    # Reject requires a reason, and rejection keeps the user role as USER.
    assert client.put(f"/api/admin/equipment/technicians/{tech_id}/reject", json={}).status_code == 400
    rejected = client.put(f"/api/admin/equipment/technicians/{tech_id}/reject", json={"reason": "Missing certificate"})
    assert rejected.status_code == 200
    assert rejected.get_json()["technician"]["status"] == "REJECTED"


# --------------------------------------------------------------------------
# Assignment and inspection submission
# --------------------------------------------------------------------------
def test_assignment_requires_admin_and_verified_technician(client, seeded, tech, app):
    _login_seller(client)
    equipment = _register(client)
    inspection_id = client.post(f"/api/equipment/{equipment['id']}/inspection-request").get_json()["inspection"]["id"]
    # Seller cannot assign themselves or the technician.
    assert client.put(f"/api/admin/equipment/inspections/{inspection_id}/assign", json={"technicianId": "tech-1"}).status_code == 403
    # Seller also cannot add results directly.
    assert client.post(f"/api/equipment/inspections/{inspection_id}/results", json={"results": []}).status_code == 403
    _logout(client)
    _login_admin(client)
    # Unverified technician cannot be assigned.
    with app.app_context():
        db.session.add(
            EquipmentTechnician(id="tech-pending", user_id="u-rec-1", qualification="Pending", status="PENDING")
        )
        db.session.commit()
    assert client.put(f"/api/admin/equipment/inspections/{inspection_id}/assign", json={"technicianId": "tech-pending"}).status_code == 409
    assigned = client.put(f"/api/admin/equipment/inspections/{inspection_id}/assign", json={"technicianId": "tech-1"})
    assert assigned.status_code == 200
    assert assigned.get_json()["inspection"]["status"] == "ASSIGNED"
    # Technician gets a notification.
    with app.app_context():
        notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-tech-1").where(Notification.type == "INSPECTION_ASSIGNED")
        ).scalars().all()
        assert len(notes) == 1


def test_operational_measurement_requires_calibrated_instrument(client, seeded, tech):
    _login_admin(client)
    instrument = client.post(
        "/api/admin/equipment/instruments",
        json={"name": "Oxygen Analyzer", "instrumentType": "oxygen analyzer", "serialNumber": "OA-100"},
    ).get_json()["instrument"]
    # Calibration in the past -> instrument is not usable for PASS measurements.
    expired = client.post(
        f"/api/admin/equipment/instruments/{instrument['id']}/calibrations",
        json={"calibratedAt": "2024-01-01", "calibrationDueAt": "2025-01-01", "provider": "Cal Lab"},
    )
    assert expired.status_code == 201
    _logout(client)
    _login_seller(client)
    oxygen = _register(client, listing_id=None, categoryId="cat-6", name="Oxygen Concentrator", manufacturer="Respire")
    _logout(client)
    inspection_id = _request_and_assign(client, oxygen["id"])
    tests = _checklist(client, inspection_id)
    _login_tech(client)
    client.post(f"/api/equipment/inspections/{inspection_id}/start")
    base = _results_for(tests, instrument_id=instrument["id"], numeric_actual="92.5")

    # PASS for O2 concentration without any instrument -> rejected.
    no_instrument = [dict(r, instrumentId=None) if r["testCode"] == "oxygen_concentration_measurement" else r for r in base]
    res = client.post(f"/api/equipment/inspections/{inspection_id}/results", json={"results": no_instrument})
    assert res.status_code == 400
    assert "calibrated instrument" in res.get_json()["error"]

    # PASS with an expired-calibration instrument -> rejected.
    res = client.post(f"/api/equipment/inspections/{inspection_id}/results", json={"results": base})
    assert res.status_code == 400
    assert "calibration" in res.get_json()["error"].lower()

    # Non-numeric measured value -> rejected.
    _logout(client)
    _login_admin(client)
    client.post(
        f"/api/admin/equipment/instruments/{instrument['id']}/calibrations",
        json={"calibratedAt": "2026-12-01", "calibrationDueAt": "2027-12-31", "provider": "Cal Lab"},
    )
    _logout(client)
    _login_tech(client)
    bad_value = [
        dict(r, actualValue="about 90 percent") if r["testCode"] == "oxygen_concentration_measurement" else r for r in base
    ]
    res = client.post(f"/api/equipment/inspections/{inspection_id}/results", json={"results": bad_value})
    assert res.status_code == 400
    assert "numeric measured value" in res.get_json()["error"]

    # Valid numeric value + calibrated instrument -> accepted and snapshots instrument details.
    res = client.post(f"/api/equipment/inspections/{inspection_id}/results", json={"results": base})
    assert res.status_code == 201, res.get_json()
    saved = [r for r in res.get_json()["results"] if r["testCode"] == "oxygen_concentration_measurement"][0]
    assert saved["unit"] == "%"
    assert saved["actualValue"] == "92.5"
    assert saved["instrumentSerial"] == "OA-100"
    assert saved["calibrationDueAt"] is not None
    submitted = client.post(f"/api/equipment/inspections/{inspection_id}/submit")
    assert submitted.status_code == 200
    assert submitted.get_json()["score"]["missingCriticalTests"] == []


# --------------------------------------------------------------------------
# Scoring, missing data and safety gates
# --------------------------------------------------------------------------
def test_reliability_score_calculation_and_breakdown(client, seeded, tech):
    _login_seller(client)
    equipment = _register(client)  # purchase 2026-10-01, complete identity
    # Add a maintenance record so maintenance component has evidence.
    mnt = client.post(
        f"/api/equipment/{equipment['id']}/maintenance",
        json={"eventType": "SERVICE", "serviceDate": "2026-11-01", "provider": "City BioMed", "description": "Servicing done"},
    )
    assert mnt.status_code == 201
    _logout(client)
    inspection_id, approved = _full_pass(client, equipment["id"])
    score = approved["score"]
    assert score["score"] == 100.0
    assert score["approved"] is True
    assert score["verificationLevel"] == "ADMIN_REVIEWED"
    assert set(score["components"].keys()) == {"operational", "physical", "safety", "maintenance", "age", "accessories"}
    assert sum(score["components"][k]["max"] for k in score["components"]) == 100
    assert score["components"]["operational"]["evidenceLevel"] == "TECHNICIAN_VERIFIED"
    assert score["components"]["age"]["evidenceLevel"] == "DONOR_DECLARED"
    assert "not a clinical suitability recommendation" in score["disclaimer"]
    eq = approved["equipment"]
    assert eq["status"] == "VERIFIED"
    assert eq["verificationLevel"] == "ADMIN_REVIEWED"
    assert eq["reliabilityScore"] == 100.0
    assert eq["lastVerifiedAt"] is not None
    assert eq["nextInspectionDueAt"] is not None
    # Score history is kept.
    _login_seller(client)
    detail = client.get(f"/api/equipment/{equipment['id']}").get_json()["equipment"]
    assert len(detail["scoreHistory"]) >= 1
    assert detail["scoreHistory"][0]["verificationLevel"] == "ADMIN_REVIEWED"


def test_missing_mandatory_test_marks_not_fully_verified(client, seeded, tech):
    _login_seller(client)
    equipment = _register(client)
    _logout(client)
    inspection_id = _request_and_assign(client, equipment["id"])
    tests = _checklist(client, inspection_id)
    # Critical brake test left NOT_TESTED, mandatory wheel test left NOT_TESTED.
    submitted = _run_technician(
        client,
        inspection_id,
        overrides={
            "brake_locking_performance": {"status": "NOT_TESTED", "actualValue": ""},
            "wheel_tyre_condition": {"status": "NOT_TESTED", "actualValue": ""},
        },
    )
    score = submitted["score"]
    assert score["fullyVerified"] is False
    assert "Brake locking performance" in score["missingCriticalTests"]
    assert any("NOT FULLY VERIFIED" in w for w in score["warnings"])
    assert any("Wheel and tyre condition" in item for item in score["missingEvidence"])
    assert score["score"] < 100.0
    _logout(client)
    _login_admin(client)
    eq = client.get(f"/api/equipment/{equipment['id']}").get_json()["equipment"]
    assert eq["status"] == "REINSPECTION_REQUIRED"
    # Missing critical data can never be approved.
    assert client.put(f"/api/admin/equipment/inspections/{inspection_id}/approve").status_code == 409
    # Missing data is never counted as passed: admin cannot verify, and equipment stays blocked.
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.post("/api/requests", json={"listingId": "lst-1"}).status_code == 409


def test_critical_failure_quarantines_and_blocks_exchange(client, seeded, tech, app):
    # Accept an existing request before quarantine, to prove handover is blocked afterwards.
    _login_seller(client)
    equipment = _register(client)
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    request_id = client.post("/api/requests", json={"listingId": "lst-1"}).get_json()["request"]["id"]
    _logout(client)
    _login_seller(client)
    client.put(f"/api/requests/{request_id}/accept")
    _logout(client)

    inspection_id = _request_and_assign(client, equipment["id"])
    submitted = _run_technician(
        client,
        inspection_id,
        overrides={"brake_locking_performance": {"status": "FAIL", "actualValue": "Brake slips", "remarks": "Locks fail"}},
    )
    score = submitted["score"]
    assert score["criticalFailure"] is True
    assert score["fullyVerified"] is False
    assert "Brake locking performance" in score["failedCriticalTests"]
    # Equipment is quarantined immediately, even though the numeric score is high.
    _logout(client)
    _login_seller(client)
    detail = client.get(f"/api/equipment/{equipment['id']}").get_json()["equipment"]
    assert detail["status"] == "QUARANTINED"
    assert detail["quarantineReason"]
    events = detail["quarantineEvents"]
    assert len(events) == 1 and events[0]["status"] == "ACTIVE"
    assert detail["reliabilityScore"] is not None  # score is shown but status blocks use
    # Donor cannot clear quarantine by editing the profile or listing status.
    edited = client.put(
        f"/api/equipment/{equipment['id']}",
        json={"status": "VERIFIED", "reliabilityScore": 100, "verificationLevel": "ADMIN_REVIEWED", "quarantineReason": ""},
    )
    assert edited.status_code == 200
    assert edited.get_json()["equipment"]["status"] == "QUARANTINED"
    assert edited.get_json()["equipment"]["reliabilityScore"] != 100
    assert client.put("/api/listings/lst-1/status", json={"status": "ACTIVE"}).status_code == 409
    # Donor cannot release quarantine.
    assert client.put(f"/api/admin/equipment/profiles/{equipment['id']}/release-quarantine", json={"correctiveAction": "x"}).status_code == 403
    _logout(client)
    # New requests are blocked.
    client.login("aarav.sharma@example.in", "arogyax123")
    blocked_request = client.post("/api/requests", json={"listingId": "lst-1"})
    assert blocked_request.status_code == 409
    assert "quarantined" in blocked_request.get_json()["error"].lower()
    # Existing accepted request cannot start a handover.
    started = client.post(f"/api/requests/{request_id}/handover")
    assert started.status_code == 409
    # Owner and administrator were notified.
    with app.app_context():
        owner_notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-sel-1").where(Notification.type == "EQUIPMENT_QUARANTINED")
        ).scalars().all()
        admin_notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-adm-1").where(Notification.type == "EQUIPMENT_QUARANTINED_ADMIN")
        ).scalars().all()
        assert len(owner_notes) == 1
        assert len(admin_notes) == 1


def test_quarantine_release_needs_corrective_action_and_fresh_approved_inspection(client, seeded, tech, app):
    _login_seller(client)
    equipment = _register(client)
    _logout(client)
    failed_inspection = _request_and_assign(client, equipment["id"])
    _run_technician(
        client,
        failed_inspection,
        overrides={"stability_mobility_check": {"status": "FAIL", "actualValue": "Tips on ramp"}},
    )
    _logout(client)
    _login_admin(client)
    # Failed inspection cannot be approved.
    assert client.put(f"/api/admin/equipment/inspections/{failed_inspection}/approve").status_code == 409
    assert client.put(f"/api/admin/equipment/inspections/{failed_inspection}/reject", json={"reason": "Critical failure"}).status_code == 200
    # Release without any fresh approved inspection fails.
    assert client.put(
        f"/api/admin/equipment/profiles/{equipment['id']}/release-quarantine", json={"correctiveAction": "Brakes fixed"}
    ).status_code == 409
    _logout(client)

    # New inspection after correction, full pass and approval.
    new_inspection = _request_and_assign(client, equipment["id"])
    _run_technician(client, new_inspection)
    _logout(client)
    _login_admin(client)
    approved = client.put(f"/api/admin/equipment/inspections/{new_inspection}/approve")
    assert approved.status_code == 200
    # Approval alone does not release quarantine.
    assert approved.get_json()["equipment"]["status"] == "QUARANTINED"
    # Missing corrective-action note is rejected.
    assert client.put(
        f"/api/admin/equipment/profiles/{equipment['id']}/release-quarantine", json={"correctiveAction": ""}
    ).status_code == 400
    released = client.put(
        f"/api/admin/equipment/profiles/{equipment['id']}/release-quarantine",
        json={"correctiveAction": "Replaced brake assembly and re-tested", "releaseNote": "Verified on site"},
    )
    assert released.status_code == 200, released.get_json()
    body = released.get_json()
    assert body["equipment"]["status"] == "VERIFIED"
    assert body["quarantineEvent"]["status"] == "RELEASED"
    assert body["quarantineEvent"]["correctiveAction"].startswith("Replaced brake")
    logs = client.get("/api/admin/audit-logs?action=EQUIPMENT_QUARANTINE_RELEASE").get_json()["items"]
    assert any(item["entityId"] == equipment["id"] for item in logs)
    with app.app_context():
        released_notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-sel-1").where(Notification.type == "EQUIPMENT_RELEASED")
        ).scalars().all()
        assert len(released_notes) == 1


def test_inspection_expiry_blocks_requests_and_notifies_once(client, seeded, tech, app):
    _login_seller(client)
    equipment = _register(client)
    _logout(client)
    _full_pass(client, equipment["id"])
    client.login("equipment@sewacare.org.in", "arogyax123")
    # Expire the validity date.
    with app.app_context():
        from app.models import EquipmentProfile

        profile = db.session.get(EquipmentProfile, equipment["id"])
        profile.next_inspection_due_at = utcnow() - timedelta(days=1)
        db.session.commit()
    mine = client.get("/api/equipment/my").get_json()["items"]
    assert mine[0]["status"] == "INSPECTION_DUE"
    # Running the refresh again does not duplicate notifications.
    client.get("/api/equipment/my")
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    blocked = client.post("/api/requests", json={"listingId": "lst-1"})
    assert blocked.status_code == 409
    assert "overdue" in blocked.get_json()["error"].lower()
    with app.app_context():
        notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-sel-1").where(Notification.type == "INSPECTION_DUE")
        ).scalars().all()
        assert len(notes) == 1
        admin_notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-adm-1").where(Notification.type == "INSPECTION_DUE_ADMIN")
        ).scalars().all()
        assert len(admin_notes) == 1


# --------------------------------------------------------------------------
# Corrective rounds, ownership and private files
# --------------------------------------------------------------------------
def test_additional_testing_creates_new_round_and_keeps_old_results(client, seeded, tech, app):
    _login_seller(client)
    equipment = _register(client)
    _logout(client)
    inspection_id = _request_and_assign(client, equipment["id"])
    _run_technician(client, inspection_id)
    _logout(client)
    _login_admin(client)
    retest = client.put(
        f"/api/admin/equipment/inspections/{inspection_id}/request-retest",
        json={"reason": "Please re-measure brake lock with evidence"},
    )
    assert retest.status_code == 200
    assert retest.get_json()["inspection"]["status"] == "CORRECTION_REQUESTED"
    assert retest.get_json()["inspection"]["round"] == 2
    with app.app_context():
        old_count = db.session.execute(
            db.select(db.func.count(EquipmentTestResult.id)).where(EquipmentTestResult.inspection_id == inspection_id)
        ).scalar()
        assert old_count > 0
    _logout(client)
    _login_tech(client)
    # Cannot edit old rows (no update endpoint).
    assert client.put(f"/api/equipment/inspections/{inspection_id}/results", json={"results": []}).status_code == 405
    # Submitting round 1 again is blocked; new round results are added.
    tests = _checklist(client, inspection_id)
    _login_tech(client)
    added = client.post(
        f"/api/equipment/inspections/{inspection_id}/results",
        json={"results": _results_for(tests, overrides={"brake_locking_performance": {"remarks": "Re-tested with video"}})},
    )
    assert added.status_code == 201
    assert all(r["round"] == 2 for r in added.get_json()["results"])
    submitted = client.post(f"/api/equipment/inspections/{inspection_id}/submit")
    assert submitted.status_code == 200
    with app.app_context():
        new_count = db.session.execute(
            db.select(db.func.count(EquipmentTestResult.id)).where(EquipmentTestResult.inspection_id == inspection_id)
        ).scalar()
        assert new_count == old_count * 2
    _logout(client)
    _login_admin(client)
    assert client.put(f"/api/admin/equipment/inspections/{inspection_id}/approve").status_code == 200


def test_donor_cannot_inspect_own_equipment_or_access_private_documents(client, seeded, tech, app):
    _login_seller(client)
    equipment = _register(client)
    attachment = client.post(
        f"/api/equipment/{equipment['id']}/attachments",
        data=_file_upload(data_extra={"kind": "EVIDENCE"}),
        content_type="multipart/form-data",
    )
    assert attachment.status_code == 201, attachment.get_json()
    attachment_id = attachment.get_json()["attachment"]["id"]
    # Another logged-in user cannot read the private equipment file.
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get(f"/api/equipment/attachments/{attachment_id}").status_code == 403
    assert client.get(f"/api/equipment/{equipment['id']}").status_code == 403
    # Unauthenticated access is refused.
    _logout(client)
    assert client.get(f"/api/equipment/attachments/{attachment_id}").status_code == 401
    # Owner can read their own file.
    _login_seller(client)
    assert client.get(f"/api/equipment/attachments/{attachment_id}").status_code == 200


def test_technician_cannot_be_assigned_to_own_equipment(client, seeded, tech, app):
    with app.app_context():
        db.session.add(EquipmentTechnician(id="tech-owner", user_id="u-sel-1", qualification="Owner", status="VERIFIED"))
        db.session.commit()
    _login_seller(client)
    equipment = _register(client)
    inspection_id = client.post(f"/api/equipment/{equipment['id']}/inspection-request").get_json()["inspection"]["id"]
    _logout(client)
    _login_admin(client)
    res = client.put(f"/api/admin/equipment/inspections/{inspection_id}/assign", json={"technicianId": "tech-owner"})
    assert res.status_code == 409
    assert "own equipment" in res.get_json()["error"].lower()


def test_maintenance_is_append_only_and_history_is_chronological(client, seeded, tech):
    _login_seller(client)
    equipment = _register(client)
    first = client.post(
        f"/api/equipment/{equipment['id']}/maintenance",
        json={"eventType": "SERVICE", "serviceDate": "2026-11-20", "provider": "Provider A", "description": "Replaced wheel bearings"},
    )
    assert first.status_code == 201
    second = client.post(
        f"/api/equipment/{equipment['id']}/maintenance",
        json={"eventType": "REPAIR", "serviceDate": "2026-12-01", "provider": "Provider B", "description": "Brake adjustment"},
    )
    assert second.status_code == 201
    # No edit or delete endpoints: history is append-only.
    assert client.put(f"/api/equipment/{equipment['id']}/maintenance", json={}).status_code == 405
    assert client.delete(f"/api/equipment/{equipment['id']}/maintenance").status_code == 405
    listed = client.get(f"/api/equipment/{equipment['id']}/maintenance").get_json()["items"]
    assert [m["eventType"] for m in listed] == ["REPAIR", "SERVICE"]
    history = client.get(f"/api/equipment/{equipment['id']}/history").get_json()["items"]
    types = [h["type"] for h in history]
    assert "MAINTENANCE" in types
    # Another user cannot add maintenance to this equipment.
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.post(
        f"/api/equipment/{equipment['id']}/maintenance", json={"description": "Injected"}
    ).status_code == 403


# --------------------------------------------------------------------------
# AI visual scan, recalls, templates, dashboard
# --------------------------------------------------------------------------
def test_ai_visual_scan_is_labelled_ai_assisted_and_never_changes_status(client, seeded, tech):
    _login_seller(client)
    equipment = _register(client)
    attachment = client.post(
        f"/api/equipment/{equipment['id']}/attachments",
        data=_file_upload(data_extra={"kind": "EVIDENCE"}),
        content_type="multipart/form-data",
    ).get_json()["attachment"]
    scan = client.post(
        f"/api/equipment/{equipment['id']}/ai-scan", json={"attachmentIds": [attachment["id"]]}
    )
    assert scan.status_code == 201, scan.get_json()
    report = scan.get_json()["scan"]["report"]
    assert report["label"] == "AI-ASSISTED"
    assert report["requiresHumanReview"] is True
    assert report["safetyStatusUnchanged"] is True
    assert "Photos cannot prove operational safety" in report["disclaimer"]
    # No trained model / Gemini key in tests: honest model-unavailable status, no fake findings.
    assert report["yolo"]["available"] is False
    assert report["yolo"]["status"] == "MODEL_UNAVAILABLE"
    assert report["gemini"]["available"] is False
    assert report["gemini"]["status"] == "MODEL_UNAVAILABLE"
    assert report["opencv"]["available"] is True
    # Score and status unchanged by AI.
    detail = client.get(f"/api/equipment/{equipment['id']}").get_json()["equipment"]
    assert detail["status"] == "UNVERIFIED"
    assert detail["reliabilityScore"] is None


def test_recall_alert_matches_equipment_and_notifies_once(client, seeded, tech, app):
    _login_seller(client)
    matching = _register(client)  # manufacturer Nirmaan, model M-1, serial 150
    with app.app_context():
        from app.models import EquipmentProfile, EquipmentQrCode

        other = EquipmentProfile(
            id="eq-other", equipment_uid="AXEQ-OTHER0001", owner_id="u-sel-1", category_id="cat-1",
            name="Other Chair", manufacturer="Nirmaan", model_number="M-1", serial_number="999",
            status="UNVERIFIED", verification_level="UNVERIFIED",
        )
        db.session.add(other)
        db.session.flush()
        db.session.add(EquipmentQrCode(id="qr-other", equipment_id=other.id, token="qr_other_token_123456"))
        db.session.commit()
    _logout(client)
    _login_admin(client)
    # Source reference is required.
    assert client.post(
        "/api/admin/equipment/alerts",
        json={"title": "Recall", "manufacturer": "Nirmaan", "description": "Issue"},
    ).status_code == 400
    created = client.post(
        "/api/admin/equipment/alerts",
        json={
            "title": "Brake cable recall",
            "manufacturer": "Nirmaan",
            "modelPattern": "M-1",
            "serialStart": "100",
            "serialEnd": "200",
            "description": "Brake cable may slip.",
            "sourceName": "Manufacturer safety notice",
            "sourceUrl": "https://example.in/recall/1",
            "severity": "CRITICAL",
            "publicationDate": "2026-12-01",
        },
    )
    assert created.status_code == 201
    alert_id = created.get_json()["alert"]["id"]
    assert created.get_json()["alert"]["status"] == "DRAFT"
    verified = client.put(f"/api/admin/equipment/alerts/{alert_id}/verify")
    assert verified.status_code == 200, verified.get_json()
    assert verified.get_json()["affectedCount"] == 1
    assert verified.get_json()["affectedEquipment"] == [matching["id"]]
    # Verification is one-time and notification is not duplicated.
    assert client.put(f"/api/admin/equipment/alerts/{alert_id}/verify").status_code == 409
    with app.app_context():
        owner_notes = db.session.execute(
            db.select(Notification).where(Notification.user_id == "u-sel-1").where(Notification.type == "EQUIPMENT_RECALL")
        ).scalars().all()
        assert len(owner_notes) == 1
    # Public QR page shows the verified alert and its source.
    _logout(client)
    public = client.get(f"/api/equipment/public/{matching['qrToken']}").get_json()
    assert public["alerts"][0]["title"] == "Brake cable recall"
    assert public["alerts"][0]["sourceUrl"] == "https://example.in/recall/1"


def test_template_weights_and_validity_are_configurable(client, seeded, tech):
    _login_admin(client)
    updated = client.put(
        "/api/admin/equipment/templates/cat-1",
        json={"validityDays": 30, "weights": {"accessories": 10, "age": 5}},
    )
    assert updated.status_code == 200, updated.get_json()
    template = updated.get_json()["template"]
    assert template["validityDays"] == 30
    assert template["weights"]["accessories"] == 10
    assert template["weights"]["age"] == 5
    _logout(client)
    _login_seller(client)
    equipment = _register(client)
    _logout(client)
    inspection_id = _request_and_assign(client, equipment["id"])
    _run_technician(client, inspection_id)
    _logout(client)
    _login_admin(client)
    approved = client.put(f"/api/admin/equipment/inspections/{inspection_id}/approve")
    assert approved.status_code == 200, approved.get_json()
    body = approved.get_json()
    assert body["score"]["weights"]["accessories"] == 10
    # Total weight changed to 105, so score scales on the configured total.
    assert body["score"]["score"] <= 100
    from datetime import datetime

    due = datetime.fromisoformat(body["equipment"]["nextInspectionDueAt"])
    verified_at = datetime.fromisoformat(body["equipment"]["lastVerifiedAt"])
    assert 29 <= (due - verified_at).days <= 30


def test_admin_dashboard_and_audit_logs(client, seeded, tech):
    _login_admin(client)
    dashboard = client.get("/api/admin/equipment/dashboard")
    assert dashboard.status_code == 200
    body = dashboard.get_json()
    assert body["totalEquipment"] == 0
    assert body["pendingTechnicians"] == 0
    assert len(body["reliabilityScoreDistribution"]) == 4
    assert any(row["categoryId"] == "cat-1" for row in body["categoryCondition"])
    # Seller requests equipment + inspection; admin dashboard shows pending work.
    _logout(client)
    _login_seller(client)
    equipment = _register(client)
    client.post(f"/api/equipment/{equipment['id']}/inspection-request")
    _logout(client)
    _login_admin(client)
    body = client.get("/api/admin/equipment/dashboard").get_json()
    assert body["totalEquipment"] == 1
    assert body["unverifiedEquipment"] + body["pendingInspections"] >= 1
    profiles = client.get("/api/admin/equipment/profiles").get_json()["items"]
    assert profiles[0]["owner"]["name"] == "SewaCare Foundation"
    assert "serialNumber" in profiles[0]
    inspections = client.get("/api/admin/equipment/inspections").get_json()["items"]
    assert len(inspections) == 1 and inspections[0]["status"] == "REQUESTED"
    # Non-admin is refused.
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    assert client.get("/api/admin/equipment/dashboard").status_code == 403
    assert client.post("/api/admin/equipment/instruments", json={"name": "X"}).status_code == 403


def test_unverified_equipment_keeps_existing_request_and_handover_workflow(client, seeded, tech):
    _login_seller(client)
    equipment = _register(client)
    assert equipment["status"] == "UNVERIFIED"
    _logout(client)
    client.login("aarav.sharma@example.in", "arogyax123")
    created = client.post("/api/requests", json={"listingId": "lst-1"})
    assert created.status_code == 201
    request_id = created.get_json()["request"]["id"]
    _logout(client)
    _login_seller(client)
    assert client.put(f"/api/requests/{request_id}/accept").status_code == 200
    handover = client.post(f"/api/requests/{request_id}/handover")
    assert handover.status_code == 201
    # Public listing shows the unverified equipment summary, not a certified label.
    listing = client.get("/api/listings/lst-1").get_json()["listing"]
    assert listing["equipment"]["safetyStatus"] == "UNVERIFIED"
    assert listing["equipment"]["reliabilityScore"] is None
    assert "not a clinical suitability recommendation" in listing["equipment"]["disclaimer"]
