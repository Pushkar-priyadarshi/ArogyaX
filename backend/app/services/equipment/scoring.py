"""Evidence-based reliability scoring, safety gates, quarantine and validity.

Rules:
- Scores are always calculated on the server from verified test results.
- Missing data earns zero points and is listed as missing evidence.
- A failed critical safety test quarantines the equipment, whatever the score.
- Missing critical/mandatory tests mark the equipment NOT FULLY VERIFIED.
- A score is never a clinical suitability recommendation.
"""

import json
from datetime import timedelta

from sqlalchemy import select

from ...extensions import db
from ...models import EquipmentProfile, EquipmentQuarantineEvent, EquipmentReliabilityScore, Notification, utcnow
from ...models.reliability import EquipmentInspectionTemplate
from ...utils.security import new_id
from ..alerts import notify, notify_admins, notify_once
from .templates import ensure_template

AGE_RUBRIC = ((1, 1.0), (3, 0.8), (5, 0.6), (8, 0.4))  # years -> fraction of the age component
AGE_RUBRIC_TEXT = "Age rubric: up to 1 year 100%, up to 3 years 80%, up to 5 years 60%, up to 8 years 40%, older 20%, unknown 0%."


def _as_list(value):
    if isinstance(value, list):
        return value
    return []


def latest_results(results):
    """Pick the latest result row per test code (highest round, then newest)."""
    latest = {}
    for row in results:
        current = latest.get(row.test_code)
        if current is None or (row.round, row.created_at) >= (current.round, current.created_at):
            latest[row.test_code] = row
    return latest


def score_fraction(value):
    return round(max(0.0, min(1.0, value)), 4)


def evaluate_inspection(equipment, inspection, results, approved=False):
    """Calculate the score breakdown and safety flags for an inspection."""
    template = inspection.template or ensure_template(equipment.category)
    weights = template.weights()
    tests = template.tests()
    latest = latest_results(results)

    components = {}
    missing_all = []
    failed_tests = []
    failed_critical = []
    missing_critical = []
    missing_mandatory = []

    by_type = {}
    for test in tests:
        test_type = str(test.get("testType") or "PHYSICAL").upper()
        by_type.setdefault(test_type, []).append(test)

    approved_level = "TECHNICIAN_VERIFIED" if approved else "UNVERIFIED"
    for comp_key, comp_type in (("operational", "OPERATIONAL"), ("physical", "PHYSICAL"), ("safety", "SAFETY")):
        comp_tests = by_type.get(comp_type, [])
        passed = 0
        details = []
        missing = []
        failed = []
        for test in comp_tests:
            code = test["code"]
            row = latest.get(code)
            status = row.status if row else "NOT_TESTED"
            if status == "PASS":
                passed += 1
            else:
                missing.append(f"{test.get('name', code)}: {'failed' if status == 'FAIL' else 'not tested'}")
                if status == "FAIL":
                    failed.append(test.get("name", code))
                    failed_tests.append(test.get("name", code))
                    if test.get("critical"):
                        failed_critical.append(test.get("name", code))
                else:
                    if test.get("critical"):
                        missing_critical.append(test.get("name", code))
                    if test.get("mandatory"):
                        missing_mandatory.append(test.get("name", code))
            details.append(
                {
                    "testCode": code,
                    "name": test.get("name", code),
                    "status": status,
                    "actualValue": row.actual_value if row else "",
                    "unit": row.unit if row else test.get("unit", ""),
                    "isCritical": bool(test.get("critical")),
                    "isMandatory": bool(test.get("mandatory")),
                }
            )
        fraction = score_fraction(passed / len(comp_tests)) if comp_tests else 0.0
        max_points = weights.get(comp_key, 0.0)
        components[comp_key] = {
            "earned": round(max_points * fraction, 2),
            "max": max_points,
            "fraction": fraction,
            "status": "VERIFIED" if approved and fraction == 1.0 else ("PARTIAL" if fraction > 0 else "MISSING"),
            "evidenceLevel": approved_level if comp_tests else "MISSING",
            "tests": details,
            "missing": missing,
            "failed": failed,
        }
        missing_all.extend(missing)

    # Maintenance component: transparent evidence checklist.
    maintenance_records = list(equipment.maintenance or [])
    now = utcnow()
    identity_complete = bool(equipment.manufacturer and equipment.model_number)
    has_service = len(maintenance_records) > 0
    latest_service_date = None
    for record in maintenance_records:
        if record.service_date and (latest_service_date is None or record.service_date > latest_service_date):
            latest_service_date = record.service_date
    recent_service = bool(latest_service_date and (now.date() - latest_service_date).days <= 365)
    purchases_known = bool(equipment.purchase_date)
    new_purchase_recent = bool(equipment.purchase_date and (now.date() - equipment.purchase_date).days <= 365)
    service_recent = recent_service or new_purchase_recent
    maintenance_items = [
        ("identity_complete", "Manufacturer and model number provided", identity_complete),
        ("service_record", "At least one documented service or repair record", has_service),
        (
            "recent_service",
            "Service record within 12 months, or purchased new within 12 months",
            service_recent,
        ),
    ]
    met = sum(1 for _, _, ok in maintenance_items if ok)
    maint_missing = [label for _, label, ok in maintenance_items if not ok]
    technician_maintenance = any(r.recorded_role in ("TECHNICIAN", "ADMIN") for r in maintenance_records)
    components["maintenance"] = {
        "earned": round(weights.get("maintenance", 0.0) * score_fraction(met / len(maintenance_items)), 2),
        "max": weights.get("maintenance", 0.0),
        "fraction": score_fraction(met / len(maintenance_items)),
        "status": "VERIFIED" if approved and met == len(maintenance_items) and technician_maintenance else ("PARTIAL" if met else "MISSING"),
        "evidenceLevel": "TECHNICIAN_VERIFIED" if (approved and technician_maintenance) else "DONOR_DECLARED",
        "items": [{"code": c, "label": label, "met": ok} for c, label, ok in maintenance_items],
        "missing": maint_missing,
    }
    missing_all.extend(maint_missing)

    # Age component (documented rubric, not a safety threshold).
    age_days = None
    age_fraction = 0.0
    age_missing = []
    if equipment.purchase_date:
        age_days = max(0, (now.date() - equipment.purchase_date).days)
        age_years = age_days / 365.25
        age_fraction = 0.2
        for limit_years, fraction in AGE_RUBRIC:
            if age_years <= limit_years:
                age_fraction = fraction
                break
        age_reason = AGE_RUBRIC_TEXT
    else:
        age_missing.append("Purchase or manufacturing date not provided")
        missing_all.extend(age_missing)
        age_reason = "Purchase date missing. " + AGE_RUBRIC_TEXT
    components["age"] = {
        "earned": round(weights.get("age", 0.0) * age_fraction, 2),
        "max": weights.get("age", 0.0),
        "fraction": score_fraction(age_fraction),
        "status": "DONOR_DECLARED" if equipment.purchase_date else "MISSING",
        "evidenceLevel": "DONOR_DECLARED",
        "ageYears": round(age_days / 365.25, 1) if age_days is not None else None,
        "reason": age_reason,
        "missing": age_missing,
    }

    # Accessories component: only technician-confirmed completeness earns points.
    accessories_test = (by_type.get("ACCESSORIES") or [None])[0]
    accessories_missing = []
    accessories_status = "NOT_TESTED"
    if accessories_test:
        row = latest.get(accessories_test["code"])
        accessories_status = row.status if row else "NOT_TESTED"
    accessories_ok = accessories_status == "PASS"
    if not accessories_ok:
        accessories_missing.append("Accessories completeness not verified by technician")
        missing_all.extend(accessories_missing)
    components["accessories"] = {
        "earned": weights.get("accessories", 0.0) if accessories_ok else 0.0,
        "max": weights.get("accessories", 0.0),
        "fraction": 1.0 if accessories_ok else 0.0,
        "status": "VERIFIED" if (approved and accessories_ok) else ("PARTIAL" if accessories_ok else "MISSING"),
        "evidenceLevel": "TECHNICIAN_VERIFIED" if (approved and accessories_ok) else "UNVERIFIED",
        "expectedAccessories": template.expected_accessories(),
        "technicianStatus": accessories_status,
        "missing": accessories_missing,
    }

    total_weight = sum(float(weights.get(key, 0.0)) for key in ("operational", "physical", "safety", "maintenance", "age", "accessories"))
    earned_total = sum(float(components[key]["earned"]) for key in components)
    score = round(100.0 * earned_total / total_weight, 1) if total_weight > 0 else 0.0
    score = max(0.0, min(100.0, score))

    fully_verified = bool(
        approved and not failed_critical and not failed_tests and not missing_critical and not missing_mandatory
    )
    warnings = []
    if failed_critical:
        warnings.append("CRITICAL SAFETY TEST FAILED: " + ", ".join(failed_critical))
    if failed_tests and not failed_critical:
        warnings.append("Failed tests: " + ", ".join(failed_tests))
    if missing_critical:
        warnings.append("NOT FULLY VERIFIED: critical tests not passed: " + ", ".join(missing_critical))
    if missing_mandatory:
        warnings.append("NOT FULLY VERIFIED: mandatory tests not passed: " + ", ".join(missing_mandatory))
    warnings.append("AI photo checks are AI-assisted only. Operational safety needs qualified human testing.")

    return {
        "score": score,
        "maxScore": 100,
        "weights": weights,
        "components": components,
        "missingEvidence": list(dict.fromkeys(missing_all)),
        "failedTests": failed_tests,
        "failedCriticalTests": failed_critical,
        "missingCriticalTests": missing_critical,
        "missingMandatoryTests": missing_mandatory,
        "fullyVerified": fully_verified,
        "criticalFailure": bool(failed_critical),
        "approved": bool(approved),
        "verificationLevel": "ADMIN_REVIEWED" if approved else "PENDING_ADMIN_REVIEW",
        "warnings": warnings,
        "disclaimer": (
            "This score is an evidence-based platform indicator, not a clinical suitability "
            "recommendation and not a medical device certification."
        ),
        "rubric": {
            "weights": "Weights are configurable per category.",
            "missingData": "Missing data earns zero points; it is never treated as a passed test.",
            "age": AGE_RUBRIC_TEXT,
            "maintenance": "Maintenance: equal shares for identity data, a documented service record, and a service within 12 months (or purchase as new within 12 months).",
            "accessories": "Accessories points need technician confirmation.",
        },
    }


def store_score(equipment, inspection, breakdown, verification_level):
    """Save a score history row and update the equipment snapshot."""
    row = EquipmentReliabilityScore(
        id=new_id("scr"),
        equipment_id=equipment.id,
        inspection_id=inspection.id if inspection else None,
        score=breakdown["score"],
        breakdown_json=json.dumps(breakdown),
        verification_level=verification_level,
    )
    db.session.add(row)
    equipment.reliability_score = breakdown["score"]
    equipment.score_breakdown_json = json.dumps(breakdown)
    equipment.verification_level = verification_level
    return row


def quarantine_equipment(equipment, inspection, failed_tests, reason, actor_id=None):
    """Create a quarantine event and block exchanges. Transaction-safe (commit by caller)."""
    now = utcnow()
    event = EquipmentQuarantineEvent(
        id=new_id("qrn"),
        equipment_id=equipment.id,
        inspection_id=inspection.id if inspection else None,
        failed_test_code=",".join([str(x) for x in failed_tests])[:80],
        reason=reason,
        status="ACTIVE",
        triggered_by=actor_id,
        created_at=now,
    )
    db.session.add(event)
    equipment.status = "QUARANTINED"
    equipment.quarantine_reason = reason
    equipment.quarantined_at = now
    title = f"Equipment quarantined: {equipment.name}"
    notify(
        equipment.owner_id,
        "EQUIPMENT_QUARANTINED",
        title,
        f'{equipment.name} failed a critical safety test ({", ".join(failed_tests)}). New requests and handovers are blocked. Corrective action and a fresh inspection are required.',
        "equipment",
    )
    notify_once(
        _admin_ids(),
        "EQUIPMENT_QUARANTINED_ADMIN",
        "Critical Safety Failure – Equipment Quarantined",
        f'{equipment.name} was quarantined after failed critical test(s): {", ".join(failed_tests)}.',
        "equipment",
        dedupe_key=equipment.id,
    )
    return event


def _admin_ids():
    from ...models import User

    return list(db.session.execute(select(User.id).where(User.role == "ADMIN")).scalars().all())


def latest_quarantine(equipment_id):
    return db.session.execute(
        select(EquipmentQuarantineEvent)
        .where(EquipmentQuarantineEvent.equipment_id == equipment_id)
        .where(EquipmentQuarantineEvent.status == "ACTIVE")
        .order_by(EquipmentQuarantineEvent.created_at.desc())
    ).scalars().first()


def check_equipment_validity(equipment, notify_change=True):
    """Move VERIFIED equipment to INSPECTION_DUE when its inspection has expired."""
    if equipment.status == "VERIFIED" and equipment.is_expired():
        equipment.status = "INSPECTION_DUE"
        if notify_change:
            notify_once(
                equipment.owner_id,
                "INSPECTION_DUE",
                "Inspection Due",
                f'The inspection for "{equipment.name}" has expired. New requests are blocked until a technician completes a new inspection.',
                "equipment",
                dedupe_key=equipment.id + ":" + (equipment.next_inspection_due_at.date().isoformat() if equipment.next_inspection_due_at else ""),
            )
            notify_once(
                _admin_ids(),
                "INSPECTION_DUE_ADMIN",
                "Equipment Inspection Overdue",
                f'"{equipment.name}" passed its inspection validity date and is now blocked from new requests.',
                "equipment",
                dedupe_key=equipment.id + ":" + (equipment.next_inspection_due_at.date().isoformat() if equipment.next_inspection_due_at else ""),
            )
        return True
    return False


def refresh_equipment_statuses():
    """Check all verified profiles for expiry. Returns number of changed profiles."""
    rows = db.session.execute(select(EquipmentProfile).where(EquipmentProfile.status == "VERIFIED")).scalars().all()
    changed = 0
    for profile in rows:
        if check_equipment_validity(profile):
            changed += 1
    if changed:
        db.session.commit()
    return changed


def equipment_for_listing(listing_id):
    if not listing_id:
        return None
    from ...models import EquipmentProfile as Profile

    return db.session.execute(select(Profile).where(Profile.listing_id == listing_id)).scalar_one_or_none()


def equipment_exchange_error(profile):
    """Return a blocking message for a listing's equipment profile, if any."""
    if not profile:
        return ""
    check_equipment_validity(profile)
    return profile.blocks_exchange()
