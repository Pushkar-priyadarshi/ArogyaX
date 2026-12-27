"""Equipment reliability APIs: profiles, inspections, technicians, scoring,
quarantine, maintenance, QR identity, recalls, AI visual scans and admin tools.

All scores, statuses and authorisations are decided on the server. Client
payloads can never set a score, verification level or role.
"""

import io
import json
import secrets
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import jwt_required
from sqlalchemy import func, select

from ..extensions import db
from ..models import (
    Category,
    EquipmentAiScan,
    EquipmentAttachment,
    EquipmentCertificate,
    EquipmentInspection,
    EquipmentInspectionTemplate,
    EquipmentInstrument,
    EquipmentInstrumentCalibration,
    EquipmentMaintenance,
    EquipmentProfile,
    EquipmentQrCode,
    EquipmentQuarantineEvent,
    EquipmentReliabilityScore,
    EquipmentSafetyAlert,
    EquipmentTechnician,
    EquipmentTechnicianDocument,
    EquipmentTestResult,
    Listing,
    ListingImage,
    Notification,
    User,
    utcnow,
)
from ..models.reliability import ATTACHMENT_KINDS, SAFETY_STATUSES, TEST_STATUSES
from ..services.ai import equipment_vision
from ..services.alerts import log_audit, notify, notify_admins, notify_once
from ..services.equipment.files import (
    TECHNICIAN_DOC_TYPES,
    attachment_path,
    save_equipment_attachment,
    save_technician_document,
)
from ..services.equipment.scoring import (
    check_equipment_validity,
    equipment_for_listing,
    evaluate_inspection,
    latest_quarantine,
    quarantine_equipment,
    refresh_equipment_statuses,
    store_score,
)
from ..services.equipment.templates import ensure_template
from ..utils.security import new_id, require_active_user
from ..utils.validation import clean_str

equipment_bp = Blueprint("equipment", __name__, url_prefix="/api/equipment")
admin_equipment_bp = Blueprint("admin_equipment", __name__, url_prefix="/api/admin/equipment")


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _is_admin(user):
    return bool(user and user.role == "ADMIN")


def _tech_profile_for(user):
    if not user:
        return None
    return db.session.execute(
        select(EquipmentTechnician).where(EquipmentTechnician.user_id == user.id)
    ).scalar_one_or_none()


def _verified_technician(user):
    profile = _tech_profile_for(user)
    if not profile or profile.status != "VERIFIED" or user.is_suspended:
        return None
    return profile


def _assigned_to(profile, user):
    for inspection in profile.inspections:
        if inspection.technician_id == user.id:
            return True
    return False


def _can_view_equipment(user, profile):
    if not user:
        return False
    return _is_admin(user) or profile.owner_id == user.id or _assigned_to(profile, user)


def _owned_profile(user, equipment_id):
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return None, (jsonify({"error": "Equipment profile not found."}), 404)
    if profile.owner_id != user.id and not _is_admin(user):
        return None, (jsonify({"error": "Only the equipment owner can do this."}), 403)
    return profile, None


def _admin_required(fn):
    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = db.session.get(User, _identity())
        if not user or user.role != "ADMIN" or user.is_suspended:
            return jsonify({"error": "Administrator authorisation required."}), 403
        return fn(*args, **kwargs)

    return wrapper


def _identity():
    from flask_jwt_extended import get_jwt_identity

    return get_jwt_identity()


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_datetime(value):
    if not value:
        return None
    text = str(value).strip().replace("Z", "")
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(text[: len(datetime(2000, 1, 1).strftime(fmt))], fmt)
        except ValueError:
            continue
    return None


def _attachment_for(attachment_id, equipment_id):
    if not attachment_id:
        return None
    attachment = db.session.get(EquipmentAttachment, str(attachment_id))
    if not attachment or attachment.equipment_id != equipment_id:
        return None
    return attachment


def _equipment_detail(profile, viewer, full=True):
    data = profile.to_client(include_owner=_is_admin(viewer) or profile.owner_id == viewer.id)
    if not full:
        return data
    template = ensure_template(profile.category)
    data["scoreBreakdown"] = profile.score_breakdown()
    data["template"] = template.to_client()
    data["maintenance"] = [m.to_client() for m in profile.maintenance]
    privileged = _is_admin(viewer) or _assigned_to(profile, viewer)

    def visible_results(inspection):
        return privileged or inspection.status in ("SUBMITTED", "APPROVED", "REJECTED", "CORRECTION_REQUESTED")

    inspections = []
    for inspection in profile.inspections:
        row = inspection.to_client(include_results=visible_results(inspection))
        inspections.append(row)
    data["inspections"] = inspections
    data["scoreHistory"] = [
        s.to_client()
        for s in db.session.execute(
            select(EquipmentReliabilityScore)
            .where(EquipmentReliabilityScore.equipment_id == profile.id)
            .order_by(EquipmentReliabilityScore.calculated_at.desc())
        ).scalars()
    ]
    data["quarantineEvents"] = [
        e.to_client()
        for e in db.session.execute(
            select(EquipmentQuarantineEvent)
            .where(EquipmentQuarantineEvent.equipment_id == profile.id)
            .order_by(EquipmentQuarantineEvent.created_at.desc())
        ).scalars()
    ]
    data["attachments"] = [
        a.to_client()
        for a in db.session.execute(
            select(EquipmentAttachment)
            .where(EquipmentAttachment.equipment_id == profile.id)
            .order_by(EquipmentAttachment.created_at.desc())
        ).scalars()
    ]
    data["aiScans"] = [
        s.to_client()
        for s in db.session.execute(
            select(EquipmentAiScan)
            .where(EquipmentAiScan.equipment_id == profile.id)
            .order_by(EquipmentAiScan.created_at.desc())
        ).scalars()
    ]
    data["alerts"] = [a["public"] for a in _alerts_for_profile(profile)]
    return data


def _norm_serial(value):
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def _serial_in_range(serial, start, end):
    start = (start or "").strip()
    end = (end or "").strip()
    if not start and not end:
        return True
    if not serial:
        return False
    if start.isdigit() and end.isdigit() and serial.strip().isdigit():
        low = int(start)
        high = int(end)
        return low <= int(serial.strip()) <= high
    candidate = _norm_serial(serial)
    if start and candidate < _norm_serial(start):
        return False
    if end and candidate > _norm_serial(end):
        return False
    return True


def _alert_matches(alert, profile):
    if alert.manufacturer and alert.manufacturer.strip().lower() not in (profile.manufacturer or "").lower():
        return False
    if alert.model_pattern and alert.model_pattern.strip().lower() not in (profile.model_number or "").lower():
        return False
    if not alert.manufacturer and not alert.model_pattern:
        return False
    return _serial_in_range(profile.serial_number, alert.serial_start, alert.serial_end)


def _alerts_for_profile(profile):
    rows = db.session.execute(
        select(EquipmentSafetyAlert).where(EquipmentSafetyAlert.status == "VERIFIED")
    ).scalars().all()
    result = []
    for alert in rows:
        if _alert_matches(alert, profile):
            public = {
                "title": alert.title,
                "manufacturer": alert.manufacturer,
                "modelPattern": alert.model_pattern,
                "description": alert.description,
                "sourceName": alert.source_name,
                "sourceUrl": alert.source_url,
                "publicationDate": alert.publication_date.isoformat() if alert.publication_date else None,
                "severity": alert.severity,
            }
            result.append({"id": alert.id, "public": public})
    return result


# --------------------------------------------------------------------------
# Seller / owner equipment endpoints
# --------------------------------------------------------------------------
@equipment_bp.get("/my")
@jwt_required()
def my_equipment():
    user, err = require_active_user()
    if err:
        return err
    refresh_equipment_statuses()
    rows = db.session.execute(
        select(EquipmentProfile).where(EquipmentProfile.owner_id == user.id).order_by(EquipmentProfile.created_at.desc())
    ).scalars().all()
    items = []
    for profile in rows:
        check_equipment_validity(profile)
        data = profile.to_client()
        data["activeInspections"] = [
            i.to_client()
            for i in profile.inspections
            if i.status in ("REQUESTED", "ASSIGNED", "IN_PROGRESS", "SUBMITTED", "CORRECTION_REQUESTED")
        ]
        data["failedTests"] = [
            r.to_client()
            for i in profile.inspections
            for r in i.results
            if r.status == "FAIL"
        ][:20]
        data["maintenanceCount"] = len(profile.maintenance)
        items.append(data)
    db.session.commit()
    return jsonify({"items": items, "categories": [c.to_client() for c in db.session.execute(select(Category)).scalars()]})


@equipment_bp.post("")
@jwt_required()
def register_equipment():
    user, err = require_active_user()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    listing_id = clean_str(data.get("listingId"), 64) or None
    listing = None
    if listing_id:
        listing = db.session.get(Listing, listing_id)
        if not listing or listing.seller_id != user.id:
            return jsonify({"error": "Listing not found or not owned by you."}), 404
        existing = db.session.execute(
            select(EquipmentProfile).where(EquipmentProfile.listing_id == listing.id)
        ).scalar_one_or_none()
        if existing:
            return jsonify({"error": "This listing already has an equipment profile.", "equipmentId": existing.id}), 409
    category_id = clean_str(data.get("categoryId"), 64) or (listing.category_id if listing else "")
    category = db.session.get(Category, category_id) if category_id else None
    if not category:
        return jsonify({"error": "A valid equipment category is required."}), 400
    name = clean_str(data.get("name"), 180) or (listing.title if listing else "")
    if not name:
        return jsonify({"error": "Equipment name is required."}), 400
    purchase_date = _parse_date(data.get("purchaseDate"))
    if data.get("purchaseDate") and not purchase_date:
        return jsonify({"error": "Purchase date must be YYYY-MM-DD."}), 400

    ensure_template(category)
    profile = EquipmentProfile(
        id=new_id("eq"),
        equipment_uid="AXEQ-" + secrets.token_urlsafe(15).replace("-", "x").replace("_", "y"),
        listing_id=listing.id if listing else None,
        owner_id=user.id,
        category_id=category.id,
        name=name,
        manufacturer=clean_str(data.get("manufacturer"), 160),
        model_number=clean_str(data.get("modelNumber"), 120),
        serial_number=clean_str(data.get("serialNumber"), 120),
        purchase_date=purchase_date,
        usage_history=clean_str(data.get("usageHistory"), 2000),
        accessories=clean_str(data.get("accessories"), 1000),
        status="UNVERIFIED",
        verification_level="UNVERIFIED",
    )
    db.session.add(profile)
    db.session.flush()
    db.session.add(
        EquipmentQrCode(
            id=new_id("qr"),
            equipment_id=profile.id,
            token="qr_" + secrets.token_urlsafe(18).replace("-", "A").replace("_", "B"),
        )
    )
    db.session.commit()
    return jsonify({"equipment": _equipment_detail(profile, user)}), 201


@equipment_bp.get("/<equipment_id>")
@jwt_required()
def get_equipment(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    if not _can_view_equipment(user, profile):
        return jsonify({"error": "You cannot view this equipment profile."}), 403
    changed = check_equipment_validity(profile)
    if changed:
        db.session.commit()
    return jsonify({"equipment": _equipment_detail(profile, user)})


@equipment_bp.put("/<equipment_id>")
@jwt_required()
def update_equipment(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile, error = _owned_profile(user, equipment_id)
    if error:
        return error
    data = request.get_json(silent=True) or {}
    locked = any(i.status in ("SUBMITTED", "APPROVED") for i in profile.inspections)
    if "categoryId" in data and data.get("categoryId") != profile.category_id:
        if locked:
            return jsonify({"error": "Category cannot be changed after an inspection is submitted."}), 409
        category = db.session.get(Category, clean_str(data.get("categoryId"), 64))
        if not category:
            return jsonify({"error": "Unknown equipment category."}), 400
        profile.category_id = category.id
        ensure_template(category)
    for field, attr, limit in (
        ("name", "name", 180),
        ("manufacturer", "manufacturer", 160),
        ("modelNumber", "model_number", 120),
        ("serialNumber", "serial_number", 120),
        ("usageHistory", "usage_history", 2000),
        ("accessories", "accessories", 1000),
    ):
        if field in data:
            value = clean_str(data.get(field), limit)
            if attr == "name" and not value:
                return jsonify({"error": "Equipment name cannot be empty."}), 400
            setattr(profile, attr, value)
    if "purchaseDate" in data:
        if data.get("purchaseDate"):
            parsed = _parse_date(data.get("purchaseDate"))
            if not parsed:
                return jsonify({"error": "Purchase date must be YYYY-MM-DD."}), 400
            profile.purchase_date = parsed
        else:
            profile.purchase_date = None
    # Status, score and quarantine are never accepted from the client.
    db.session.commit()
    return jsonify({"equipment": _equipment_detail(profile, user)})


@equipment_bp.post("/<equipment_id>/inspection-request")
@jwt_required()
def request_inspection(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile, error = _owned_profile(user, equipment_id)
    if error:
        return error
    open_inspection = next(
        (
            i
            for i in profile.inspections
            if i.status in ("REQUESTED", "ASSIGNED", "IN_PROGRESS", "SUBMITTED", "CORRECTION_REQUESTED")
        ),
        None,
    )
    if open_inspection:
        return jsonify({"error": "An inspection request is already open for this equipment.", "inspection": open_inspection.to_client()}), 409
    template = ensure_template(profile.category)
    inspection = EquipmentInspection(
        id=new_id("ins"),
        equipment_id=profile.id,
        template_id=template.id,
        requested_by=user.id,
        status="REQUESTED",
        notes=clean_str((request.get_json(silent=True) or {}).get("notes"), 500),
        round=1,
    )
    db.session.add(inspection)
    if profile.status in ("UNVERIFIED", "INSPECTION_DUE", "REINSPECTION_REQUIRED"):
        profile.status = "INSPECTION_PENDING"
    notify_admins(
        "INSPECTION_REQUESTED",
        "New Inspection Request",
        f'{user.full_name} requested an inspection for "{profile.name}".',
        "equipment",
    )
    db.session.commit()
    return jsonify({"inspection": inspection.to_client()}), 201


@equipment_bp.post("/<equipment_id>/maintenance")
@jwt_required()
def add_maintenance(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    is_owner = profile.owner_id == user.id
    is_admin = _is_admin(user)
    is_tech = bool(_verified_technician(user) and _assigned_to(profile, user))
    if not (is_owner or is_admin or is_tech):
        return jsonify({"error": "Only the owner, assigned technician or an administrator can add maintenance records."}), 403
    data = request.get_json(silent=True) or {}
    event_type = str(data.get("eventType") or "SERVICE").strip().upper()
    if event_type not in ("PURCHASE", "SERVICE", "REPAIR", "COMPONENT", "OTHER"):
        return jsonify({"error": "Unknown maintenance event type."}), 400
    description = clean_str(data.get("description"), 2000)
    if not description:
        return jsonify({"error": "Maintenance description is required."}), 400
    service_date = None
    if data.get("serviceDate"):
        service_date = _parse_date(data.get("serviceDate"))
        if not service_date:
            return jsonify({"error": "Service date must be YYYY-MM-DD."}), 400
    attachment = _attachment_for(data.get("reportAttachmentId"), profile.id)
    if data.get("reportAttachmentId") and not attachment:
        return jsonify({"error": "Report attachment not found for this equipment."}), 400
    record = EquipmentMaintenance(
        id=new_id("mnt"),
        equipment_id=profile.id,
        event_type=event_type,
        service_date=service_date or utcnow().date(),
        provider=clean_str(data.get("provider"), 200),
        description=description,
        components_replaced=clean_str(data.get("componentsReplaced"), 1000),
        report_attachment_id=attachment.id if attachment else None,
        recorded_by=user.id,
        recorded_role="ADMIN" if is_admin else ("TECHNICIAN" if is_tech else "OWNER"),
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({"maintenance": record.to_client()}), 201


@equipment_bp.get("/<equipment_id>/maintenance")
@jwt_required()
def list_maintenance(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    if not _can_view_equipment(user, profile):
        return jsonify({"error": "You cannot view this equipment profile."}), 403
    rows = sorted(profile.maintenance, key=lambda m: (m.service_date or date.min, m.created_at))
    return jsonify({"items": [m.to_client() for m in reversed(rows)]})


@equipment_bp.get("/<equipment_id>/history")
@jwt_required()
def equipment_history(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    if not _can_view_equipment(user, profile):
        return jsonify({"error": "You cannot view this equipment profile."}), 403
    events = []
    for inspection in profile.inspections:
        events.append(
            {
                "type": "INSPECTION",
                "at": inspection.created_at.isoformat() if inspection.created_at else None,
                "status": inspection.status,
                "inspectionId": inspection.id,
                "summary": f"Inspection {inspection.status.lower().replace('_', ' ')} (round {inspection.round})",
            }
        )
        if inspection.submitted_at:
            events.append(
                {
                    "type": "INSPECTION_SUBMITTED",
                    "at": inspection.submitted_at.isoformat(),
                    "inspectionId": inspection.id,
                    "summary": "Technician submitted inspection results",
                }
            )
        if inspection.reviewed_at:
            events.append(
                {
                    "type": "INSPECTION_REVIEWED",
                    "at": inspection.reviewed_at.isoformat(),
                    "inspectionId": inspection.id,
                    "status": inspection.status,
                    "summary": f"Administrator marked inspection {inspection.status.lower()}",
                }
            )
    for record in profile.maintenance:
        events.append(
            {
                "type": "MAINTENANCE",
                "at": (record.service_date.isoformat() if record.service_date else record.created_at.isoformat()),
                "summary": f"{record.event_type.title()}: {record.description[:120]}",
                "maintenanceId": record.id,
            }
        )
    for event in db.session.execute(
        select(EquipmentQuarantineEvent).where(EquipmentQuarantineEvent.equipment_id == profile.id)
    ).scalars():
        events.append(
            {
                "type": "QUARANTINE",
                "at": event.created_at.isoformat() if event.created_at else None,
                "status": event.status,
                "summary": f"Quarantine {event.status.lower()}: {event.reason[:160]}",
            }
        )
        if event.released_at:
            events.append(
                {
                    "type": "QUARANTINE_RELEASED",
                    "at": event.released_at.isoformat(),
                    "summary": "Administrator released quarantine after corrective action and reinspection",
                }
            )
    for scan in db.session.execute(select(EquipmentAiScan).where(EquipmentAiScan.equipment_id == profile.id)).scalars():
        events.append(
            {
                "type": "AI_VISUAL_SCAN",
                "at": scan.created_at.isoformat() if scan.created_at else None,
                "summary": "AI-assisted visual scan completed (needs human review)",
            }
        )
    events.sort(key=lambda e: e.get("at") or "", reverse=True)
    return jsonify({"items": events})


@equipment_bp.post("/<equipment_id>/attachments")
@jwt_required()
def upload_attachment(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    is_owner = profile.owner_id == user.id
    is_admin = _is_admin(user)
    is_tech = bool(_verified_technician(user) and _assigned_to(profile, user))
    if not (is_owner or is_admin or is_tech):
        return jsonify({"error": "You cannot upload files for this equipment."}), 403
    kind = str(request.form.get("kind") or "EVIDENCE").strip().upper()
    if kind not in ATTACHMENT_KINDS:
        kind = "EVIDENCE"
    if not is_admin and kind == "TECHNICIAN_DOCUMENT":
        return jsonify({"error": "Unknown attachment kind."}), 400
    storage = request.files.get("file")
    attachment, error = save_equipment_attachment(
        storage,
        profile.id,
        user.id,
        kind=kind,
        inspection_id=clean_str(request.form.get("inspectionId"), 64) or None,
    )
    if error:
        db.session.rollback()
        return jsonify({"error": error}), 400
    db.session.commit()
    return jsonify({"attachment": attachment.to_client()}), 201


@equipment_bp.get("/attachments/<attachment_id>")
@jwt_required()
def get_attachment(attachment_id):
    user, err = require_active_user()
    if err:
        return err
    attachment = db.session.get(EquipmentAttachment, attachment_id)
    if not attachment:
        return jsonify({"error": "File not found."}), 404
    profile = db.session.get(EquipmentProfile, attachment.equipment_id)
    allowed = (
        _is_admin(user)
        or attachment.uploaded_by == user.id
        or (profile and profile.owner_id == user.id)
        or (profile and _assigned_to(profile, user))
    )
    if not allowed:
        return jsonify({"error": "You cannot access this file."}), 403
    path = attachment_path(attachment)
    if not path.is_file():
        return jsonify({"error": "File not found."}), 404
    return send_file(path, mimetype=attachment.mime or "application/octet-stream", conditional=True)


@equipment_bp.post("/<equipment_id>/ai-scan")
@jwt_required()
def ai_visual_scan(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    if not _can_view_equipment(user, profile):
        return jsonify({"error": "You cannot run a scan for this equipment."}), 403
    data = request.get_json(silent=True) or {}
    upload_root = current_app.config["UPLOAD_FOLDER"]
    from pathlib import Path

    root = Path(upload_root).resolve()
    current_paths = []
    for attachment_id in data.get("attachmentIds") or []:
        attachment = _attachment_for(attachment_id, profile.id)
        if attachment and attachment.mime.startswith("image/"):
            current_paths.append(str(attachment_path(attachment)))
    if not current_paths and profile.listing:
        current_paths = [
            str((root / image.image_path).resolve())
            for image in sorted(profile.listing.images, key=lambda i: i.position)
            if image.image_path
        ][:5]
    current_paths = [p for p in current_paths if Path(p).is_file()]
    if not current_paths:
        return jsonify({"error": "No equipment photos found. Add photos to the listing or upload evidence first."}), 400
    previous_paths = []
    approved = sorted(
        (i for i in profile.inspections if i.status == "APPROVED" and i.submitted_at), key=lambda i: i.submitted_at
    )
    if approved:
        for attachment in db.session.execute(
            select(EquipmentAttachment)
            .where(EquipmentAttachment.inspection_id == approved[-1].id)
            .where(EquipmentAttachment.kind == "EVIDENCE")
        ).scalars():
            previous_paths.append(str(attachment_path(attachment)))
    previous_paths = [p for p in previous_paths if Path(p).is_file()]
    report = equipment_vision.run_visual_scan(profile, current_paths, previous_paths)
    scan = EquipmentAiScan(
        id=new_id("aisc"),
        equipment_id=profile.id,
        requested_by=user.id,
        status="COMPLETED",
        report_json=json.dumps(report),
    )
    db.session.add(scan)
    # AI findings never change the score, verification level or safety status.
    db.session.commit()
    return jsonify({"scan": scan.to_client()}), 201


@equipment_bp.get("/<equipment_id>/ai-scans")
@jwt_required()
def list_ai_scans(equipment_id):
    user, err = require_active_user()
    if err:
        return err
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    if not _can_view_equipment(user, profile):
        return jsonify({"error": "You cannot view scans for this equipment."}), 403
    rows = db.session.execute(
        select(EquipmentAiScan).where(EquipmentAiScan.equipment_id == profile.id).order_by(EquipmentAiScan.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [s.to_client() for s in rows]})


# --------------------------------------------------------------------------
# Technician endpoints
# --------------------------------------------------------------------------
@equipment_bp.get("/technician/me")
@jwt_required()
def technician_me():
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    if user.role == "ADMIN":
        return jsonify({"error": "Administrator accounts do not use the technician portal."}), 403
    profile = _tech_profile_for(user)
    return jsonify(
        {
            "technician": profile.to_client() if profile else None,
            "user": user.to_client(),
            "canSubmit": bool(profile and profile.status == "VERIFIED" and not user.is_suspended),
        }
    )


@equipment_bp.post("/technician/register")
@jwt_required()
def technician_register():
    user, err = require_active_user()
    if err:
        return err
    if user.role == "ADMIN":
        return jsonify({"error": "Administrator accounts cannot register as technicians."}), 409
    existing = _tech_profile_for(user)
    if existing:
        return jsonify({"error": "You already have a technician profile.", "technician": existing.to_client()}), 409
    data = request.get_json(silent=True) or {}
    qualification = clean_str(data.get("qualification"), 255)
    if not qualification:
        return jsonify({"error": "Qualification is required."}), 400
    try:
        years = int(data.get("yearsExperience") or 0)
    except (TypeError, ValueError):
        return jsonify({"error": "Years of experience must be a number."}), 400
    if years < 0 or years > 70:
        return jsonify({"error": "Years of experience must be between 0 and 70."}), 400
    profile = EquipmentTechnician(
        id=new_id("tech"),
        user_id=user.id,
        qualification=qualification,
        certification_body=clean_str(data.get("certificationBody"), 200),
        license_number=clean_str(data.get("licenseNumber"), 120),
        years_experience=years,
        specializations=clean_str(data.get("specializations"), 255),
        service_area=clean_str(data.get("serviceArea"), 160),
        bio=clean_str(data.get("bio"), 2000),
        status="PENDING",
    )
    db.session.add(profile)
    notify_admins(
        "TECHNICIAN_VERIFICATION_REQUESTED",
        "New Technician Verification Request",
        f"{user.full_name} submitted a technician profile for review.",
        "equipment",
    )
    db.session.commit()
    return jsonify({"technician": profile.to_client()}), 201


@equipment_bp.put("/technician/me")
@jwt_required()
def technician_update():
    user, err = require_active_user()
    if err:
        return err
    profile = _tech_profile_for(user)
    if not profile:
        return jsonify({"error": "Register as a technician first."}), 404
    if profile.status == "SUSPENDED":
        return jsonify({"error": "Your technician account is suspended."}), 403
    data = request.get_json(silent=True) or {}
    for field, attr, limit in (
        ("qualification", "qualification", 255),
        ("certificationBody", "certification_body", 200),
        ("licenseNumber", "license_number", 120),
        ("specializations", "specializations", 255),
        ("serviceArea", "service_area", 160),
        ("bio", "bio", 2000),
    ):
        if field in data:
            value = clean_str(data.get(field), limit)
            if attr == "qualification" and not value:
                return jsonify({"error": "Qualification cannot be empty."}), 400
            setattr(profile, attr, value)
    if "yearsExperience" in data:
        try:
            years = int(data.get("yearsExperience") or 0)
        except (TypeError, ValueError):
            return jsonify({"error": "Years of experience must be a number."}), 400
        if years < 0 or years > 70:
            return jsonify({"error": "Years of experience must be between 0 and 70."}), 400
        profile.years_experience = years
    if profile.status == "VERIFIED":
        # Verified credentials change only after admin review again.
        profile.status = "PENDING"
    db.session.commit()
    return jsonify({"technician": profile.to_client()})


@equipment_bp.post("/technician/documents")
@jwt_required()
def technician_upload_document():
    user, err = require_active_user()
    if err:
        return err
    profile = _tech_profile_for(user)
    if not profile:
        return jsonify({"error": "Register as a technician first."}), 404
    if profile.status == "SUSPENDED":
        return jsonify({"error": "Your technician account is suspended."}), 403
    if len(profile.documents) >= 10:
        return jsonify({"error": "You can upload up to 10 documents."}), 409
    storage = request.files.get("document")
    doc_type = str(request.form.get("docType") or "OTHER").strip().upper()
    note = clean_str(request.form.get("note"), 500)
    document, error = save_technician_document(storage, profile, doc_type, note)
    if error:
        db.session.rollback()
        return jsonify({"error": error}), 400
    db.session.commit()
    return jsonify({"document": profile.docs_client()[0]}), 201


@equipment_bp.get("/technician/documents/<document_id>")
@jwt_required()
def technician_get_document(document_id):
    user, err = require_active_user(allow_suspended=True)
    if err:
        return err
    document = db.session.get(EquipmentTechnicianDocument, document_id)
    if not document:
        return jsonify({"error": "Document not found."}), 404
    profile = db.session.get(EquipmentTechnician, document.technician_id)
    allowed = _is_admin(user) or (profile and profile.user_id == user.id)
    if not allowed:
        return jsonify({"error": "You cannot access this document."}), 403
    from pathlib import Path

    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    path = (root / document.doc_path).resolve()
    if not path.is_file() or not str(path).startswith(str(root)):
        return jsonify({"error": "Document not found."}), 404
    return send_file(path, mimetype=document.mime or "application/octet-stream", conditional=True)


@equipment_bp.get("/technician/inspections")
@jwt_required()
def technician_inspections():
    user, err = require_active_user()
    if err:
        return err
    if user.role != "TECHNICIAN" or not _verified_technician(user):
        return jsonify({"error": "A verified technician account is required."}), 403
    rows = db.session.execute(
        select(EquipmentInspection)
        .where(EquipmentInspection.technician_id == user.id)
        .order_by(EquipmentInspection.created_at.desc())
    ).scalars().all()
    return jsonify({"items": [i.to_client() for i in rows]})


@equipment_bp.get("/instruments")
@jwt_required()
def list_instruments():
    user, err = require_active_user()
    if err:
        return err
    if user.role not in ("TECHNICIAN", "ADMIN"):
        return jsonify({"error": "Technician or administrator access required."}), 403
    rows = db.session.execute(select(EquipmentInstrument).where(EquipmentInstrument.is_active.is_(True))).scalars().all()
    return jsonify({"items": [i.to_client() for i in rows]})


@equipment_bp.get("/inspections/<inspection_id>")
@jwt_required()
def get_inspection(inspection_id):
    user, err = require_active_user()
    if err:
        return err
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return jsonify({"error": "Inspection not found."}), 404
    profile = inspection.equipment
    is_tech = inspection.technician_id == user.id
    if not (_is_admin(user) or is_tech or profile.owner_id == user.id):
        return jsonify({"error": "You cannot view this inspection."}), 403
    template = inspection.template or ensure_template(profile.category)
    data = inspection.to_client(include_results=_is_admin(user) or is_tech or inspection.status in ("SUBMITTED", "APPROVED", "REJECTED", "CORRECTION_REQUESTED"))
    data["equipment"] = profile.to_client()
    data["template"] = template.to_client()
    data["checklist"] = _checklist_for(inspection, template)
    return jsonify({"inspection": data})


def _checklist_for(inspection, template):
    from ..services.equipment.scoring import latest_results

    latest = latest_results([r for r in inspection.results if r.round == inspection.round])
    items = []
    for test in template.tests():
        row = latest.get(test["code"])
        items.append(
            {
                **test,
                "latestResult": row.to_client() if row else None,
            }
        )
    return items


# --------------------------------------------------------------------------
# Inspection workflow (technician)
# --------------------------------------------------------------------------
def _assigned_inspection(user, inspection_id):
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return None, (jsonify({"error": "Inspection not found."}), 404)
    if inspection.technician_id != user.id:
        return None, (jsonify({"error": "This inspection is not assigned to you."}), 403)
    tech_profile = _verified_technician(user)
    if not tech_profile:
        return None, (jsonify({"error": "Only a verified, active technician can work on inspections."}), 403)
    if inspection.equipment.owner_id == user.id:
        return None, (jsonify({"error": "You cannot inspect your own equipment."}), 409)
    return inspection, None


@equipment_bp.post("/inspections/<inspection_id>/start")
@jwt_required()
def start_inspection(inspection_id):
    user, err = require_active_user()
    if err:
        return err
    inspection, error = _assigned_inspection(user, inspection_id)
    if error:
        return error
    if inspection.status not in ("ASSIGNED", "IN_PROGRESS"):
        return jsonify({"error": f"Cannot start an inspection in status {inspection.status}."}), 409
    inspection.status = "IN_PROGRESS"
    profile = inspection.equipment
    if profile.status in ("UNVERIFIED", "INSPECTION_PENDING", "INSPECTION_DUE", "REINSPECTION_REQUIRED"):
        profile.status = "INSPECTION_PENDING"
    db.session.commit()
    return jsonify({"inspection": inspection.to_client()})


@equipment_bp.post("/inspections/<inspection_id>/results")
@jwt_required()
def submit_results(inspection_id):
    user, err = require_active_user()
    if err:
        return err
    inspection, error = _assigned_inspection(user, inspection_id)
    if error:
        return error
    if inspection.status not in ("ASSIGNED", "IN_PROGRESS", "CORRECTION_REQUESTED"):
        return jsonify({"error": f"Results cannot be added in status {inspection.status}."}), 409
    data = request.get_json(silent=True) or {}
    rows = data.get("results")
    if not isinstance(rows, list) or not rows:
        return jsonify({"error": "Provide a list of test results."}), 400
    profile = inspection.equipment
    template = inspection.template or ensure_template(profile.category)
    test_map = {t["code"]: t for t in template.tests()}
    created = []
    for index, entry in enumerate(rows, 1):
        if not isinstance(entry, dict):
            return jsonify({"error": f"Result {index} is invalid."}), 400
        code = clean_str(entry.get("testCode"), 80)
        test = test_map.get(code)
        if not test:
            return jsonify({"error": f"Unknown test code: {code}"}), 400
        status = str(entry.get("status") or "NOT_TESTED").strip().upper()
        if status not in TEST_STATUSES:
            return jsonify({"error": f"Result {index}: status must be PASS, FAIL or NOT_TESTED."}), 400
        actual_value = clean_str(entry.get("actualValue"), 255)
        remarks = clean_str(entry.get("remarks"), 1000)
        unit = clean_str(entry.get("unit"), 32) or str(test.get("unit") or "")
        expected = clean_str(entry.get("expectedValue"), 255) or str(test.get("expected") or "")

        instrument = None
        if entry.get("instrumentId"):
            instrument = db.session.get(EquipmentInstrument, clean_str(entry.get("instrumentId"), 64))
            if not instrument or not instrument.is_active:
                return jsonify({"error": f"Result {index}: instrument not found or inactive."}), 400
            if not instrument.calibration_valid():
                return jsonify({"error": f"Result {index}: instrument calibration is expired or missing."}), 400
        if status == "PASS" and test.get("requiresInstrument") and not instrument:
            return jsonify(
                {"error": f"Result {index} ({test['name']}): a calibrated instrument is required. Select an instrument."}
            ), 400
        if status == "PASS" and test.get("requiresMeasurement"):
            try:
                float(str(actual_value).replace(",", "."))
            except (TypeError, ValueError):
                return jsonify(
                    {"error": f"Result {index} ({test['name']}): enter a numeric measured value with unit '{unit or test.get('unit', '')}'."}
                ), 400
            if not unit:
                return jsonify({"error": f"Result {index} ({test['name']}): unit is required."}), 400

        attachment = None
        if entry.get("evidenceAttachmentId"):
            attachment = _attachment_for(entry.get("evidenceAttachmentId"), profile.id)
            if not attachment:
                return jsonify({"error": f"Result {index}: evidence attachment not found for this equipment."}), 400
            if attachment.inspection_id is None:
                attachment.inspection_id = inspection.id

        tested_at = _parse_datetime(entry.get("testedAt")) or utcnow()
        row = EquipmentTestResult(
            id=new_id("res"),
            inspection_id=inspection.id,
            test_code=code,
            test_name=test.get("name", code),
            test_type=str(test.get("testType") or "PHYSICAL").upper(),
            expected_value=expected,
            actual_value=actual_value,
            unit=unit,
            status=status,
            is_critical=bool(test.get("critical")),
            is_mandatory=bool(test.get("mandatory")),
            evidence_attachment_id=attachment.id if attachment else None,
            remarks=remarks,
            tested_at=tested_at,
            instrument_id=instrument.id if instrument else None,
            instrument_name=instrument.name if instrument else "",
            instrument_serial=instrument.serial_number if instrument else "",
            calibration_due_at=instrument.calibration_due_at if instrument else None,
            round=inspection.round,
            created_by=user.id,
        )
        db.session.add(row)
        created.append(row)
    if inspection.status in ("ASSIGNED", "CORRECTION_REQUESTED"):
        inspection.status = "IN_PROGRESS"
    db.session.commit()
    return jsonify({"results": [r.to_client() for r in created]}), 201


@equipment_bp.post("/inspections/<inspection_id>/submit")
@jwt_required()
def submit_inspection(inspection_id):
    user, err = require_active_user()
    if err:
        return err
    inspection, error = _assigned_inspection(user, inspection_id)
    if error:
        return error
    if inspection.status not in ("ASSIGNED", "IN_PROGRESS", "CORRECTION_REQUESTED"):
        return jsonify({"error": f"Cannot submit an inspection in status {inspection.status}."}), 409
    if not any(r.round == inspection.round for r in inspection.results):
        return jsonify({"error": "Enter test results before submitting the inspection."}), 400
    profile = inspection.equipment
    template = inspection.template or ensure_template(profile.category)
    inspection.template_id = template.id
    breakdown = evaluate_inspection(profile, inspection, inspection.results, approved=False)
    now = utcnow()

    if breakdown["criticalFailure"]:
        existing = latest_quarantine(profile.id)
        if not existing or existing.inspection_id != inspection.id:
            quarantine_equipment(
                profile,
                inspection,
                breakdown["failedCriticalTests"],
                "Critical safety test failed: " + ", ".join(breakdown["failedCriticalTests"]),
                actor_id=user.id,
            )
        notify(
            profile.owner_id,
            "INSPECTION_FAILED",
            "Inspection Failed – Critical Safety Test",
            f'Inspection for "{profile.name}" failed a critical safety test: {", ".join(breakdown["failedCriticalTests"])}. The equipment is quarantined.',
            "equipment",
        )
    elif breakdown["failedTests"] or breakdown["missingCriticalTests"] or breakdown["missingMandatoryTests"]:
        if profile.status != "QUARANTINED":
            profile.status = "REINSPECTION_REQUIRED"
        notify(
            profile.owner_id,
            "INSPECTION_SUBMITTED",
            "Inspection Needs Reinspection",
            f'Inspection for "{profile.name}" was submitted but some mandatory tests are not passed. Reinspection is required.',
            "equipment",
        )
    else:
        if profile.status != "QUARANTINED":
            profile.status = "INSPECTION_PENDING"
        notify(
            profile.owner_id,
            "INSPECTION_COMPLETED",
            "Inspection Submitted for Review",
            f'Inspection for "{profile.name}" was submitted and is waiting for administrator review.',
            "equipment",
        )

    inspection.status = "SUBMITTED"
    inspection.submitted_at = now
    store_score(profile, inspection, breakdown, "PENDING_ADMIN_REVIEW" if not breakdown["criticalFailure"] else "TECHNICIAN_SUBMITTED")
    notify_admins(
        "INSPECTION_SUBMITTED_REVIEW",
        "Inspection Waiting for Review",
        f'{user.full_name} submitted the inspection for "{profile.name}".',
        "equipment",
    )
    db.session.commit()
    return jsonify({"inspection": inspection.to_client(), "score": breakdown})


@equipment_bp.get("/inspections/<inspection_id>/report")
@jwt_required()
def inspection_report(inspection_id):
    user, err = require_active_user()
    if err:
        return err
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return jsonify({"error": "Inspection not found."}), 404
    profile = inspection.equipment
    is_tech = inspection.technician_id == user.id
    if not (_is_admin(user) or is_tech or profile.owner_id == user.id):
        return jsonify({"error": "You cannot view this report."}), 403
    if profile.owner_id == user.id and inspection.status not in ("SUBMITTED", "APPROVED", "REJECTED", "CORRECTION_REQUESTED"):
        return jsonify({"error": "This inspection has not been submitted yet."}), 409
    approved = inspection.status == "APPROVED"
    breakdown = evaluate_inspection(profile, inspection, inspection.results, approved=approved)
    return jsonify(
        {
            "inspection": inspection.to_client(include_results=True),
            "equipment": profile.to_client(),
            "breakdown": breakdown,
            "disclaimer": equipment_vision.DISCLAIMER,
        }
    )


# --------------------------------------------------------------------------
# Public QR verification
# --------------------------------------------------------------------------
def _profile_by_qr(token):
    qr = db.session.execute(select(EquipmentQrCode).where(EquipmentQrCode.token == token)).scalar_one_or_none()
    if not qr:
        return None
    return db.session.get(EquipmentProfile, qr.equipment_id)


@equipment_bp.get("/public/<token>")
def public_equipment(token):
    profile = _profile_by_qr(token)
    if not profile:
        return jsonify({"error": "Equipment not found."}), 404
    if check_equipment_validity(profile):
        db.session.commit()
    summary = profile.public_summary()
    inspections = [
        {
            "date": (i.reviewed_at or i.submitted_at).isoformat() if (i.reviewed_at or i.submitted_at) else None,
            "status": i.status,
            "round": i.round,
        }
        for i in profile.inspections
        if i.status in ("APPROVED", "REJECTED")
    ]
    maintenance = [
        {
            "eventType": m.event_type,
            "serviceDate": m.service_date.isoformat() if m.service_date else None,
            "componentsReplaced": m.components_replaced,
        }
        for m in profile.maintenance
    ]
    scores = [
        {"score": s.score, "verificationLevel": s.verification_level, "calculatedAt": s.calculated_at.isoformat() if s.calculated_at else None}
        for s in db.session.execute(
            select(EquipmentReliabilityScore)
            .where(EquipmentReliabilityScore.equipment_id == profile.id)
            .where(EquipmentReliabilityScore.verification_level == "ADMIN_REVIEWED")
            .order_by(EquipmentReliabilityScore.calculated_at.desc())
            .limit(5)
        ).scalars()
    ]
    return jsonify(
        {
            "equipment": summary,
            "inspectionHistory": inspections,
            "maintenanceSummary": maintenance,
            "verifiedScores": scores,
            "alerts": [a["public"] for a in _alerts_for_profile(profile)],
            "aiNotice": "AI photo checks are AI-assisted only and need human review.",
        }
    )


@equipment_bp.get("/qr/<token>.png")
def qr_image(token):
    profile = _profile_by_qr(token)
    if not profile:
        return jsonify({"error": "QR code not found."}), 404
    try:
        import qrcode
    except Exception:  # noqa: BLE001
        return jsonify({"error": "QR image generation is not available on this server."}), 503
    verify_url = request.host_url.rstrip("/") + f"/verify.html?t={token}"
    image = qrcode.make(verify_url)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return send_file(buffer, mimetype="image/png")


# --------------------------------------------------------------------------
# Administrator: equipment safety dashboard and workflows
# --------------------------------------------------------------------------
@admin_equipment_bp.get("/dashboard")
@_admin_required
def admin_dashboard():
    refresh_equipment_statuses()
    total = db.session.execute(select(func.count(EquipmentProfile.id))).scalar() or 0
    by_status = dict(
        (status, db.session.execute(select(func.count(EquipmentProfile.id)).where(EquipmentProfile.status == status)).scalar() or 0)
        for status in SAFETY_STATUSES
    )
    pending_inspections = db.session.execute(
        select(func.count(EquipmentInspection.id)).where(
            EquipmentInspection.status.in_(("REQUESTED", "ASSIGNED", "IN_PROGRESS", "SUBMITTED"))
        )
    ).scalar() or 0
    failed_inspection_ids = db.session.execute(
        select(EquipmentTestResult.inspection_id).where(EquipmentTestResult.status == "FAIL").distinct()
    ).scalars().all()
    pending_tech = db.session.execute(
        select(func.count(EquipmentTechnician.id)).where(EquipmentTechnician.status == "PENDING")
    ).scalar() or 0
    verified_tech = db.session.execute(
        select(func.count(EquipmentTechnician.id)).where(EquipmentTechnician.status == "VERIFIED")
    ).scalar() or 0
    active_alerts = db.session.execute(
        select(func.count(EquipmentSafetyAlert.id)).where(EquipmentSafetyAlert.status == "VERIFIED")
    ).scalar() or 0
    scores = db.session.execute(
        select(EquipmentProfile.reliability_score).where(EquipmentProfile.reliability_score.isnot(None))
    ).scalars().all()
    buckets = {"0-25": 0, "26-50": 0, "51-75": 0, "76-100": 0}
    for value in scores:
        if value <= 25:
            buckets["0-25"] += 1
        elif value <= 50:
            buckets["26-50"] += 1
        elif value <= 75:
            buckets["51-75"] += 1
        else:
            buckets["76-100"] += 1
    categories = db.session.execute(select(Category).order_by(Category.name)).scalars().all()
    category_condition = []
    for category in categories:
        profiles = db.session.execute(
            select(EquipmentProfile).where(EquipmentProfile.category_id == category.id)
        ).scalars().all()
        cat_scores = [p.reliability_score for p in profiles if p.reliability_score is not None]
        category_condition.append(
            {
                "categoryId": category.id,
                "name": category.name,
                "total": len(profiles),
                "verified": sum(1 for p in profiles if p.status == "VERIFIED"),
                "quarantined": sum(1 for p in profiles if p.status == "QUARANTINED"),
                "unverified": sum(1 for p in profiles if p.status == "UNVERIFIED"),
                "averageScore": round(sum(cat_scores) / len(cat_scores), 1) if cat_scores else None,
            }
        )
    return jsonify(
        {
            "totalEquipment": total,
            "verifiedEquipment": by_status.get("VERIFIED", 0),
            "pendingInspections": pending_inspections,
            "failedInspections": len(failed_inspection_ids),
            "quarantinedEquipment": by_status.get("QUARANTINED", 0),
            "inspectionsDue": by_status.get("INSPECTION_DUE", 0),
            "reinspectionRequired": by_status.get("REINSPECTION_REQUIRED", 0),
            "unverifiedEquipment": by_status.get("UNVERIFIED", 0),
            "pendingTechnicians": pending_tech,
            "verifiedTechnicians": verified_tech,
            "activeSafetyAlerts": active_alerts,
            "reliabilityScoreDistribution": [{"range": k, "count": v} for k, v in buckets.items()],
            "categoryCondition": category_condition,
            "statusCounts": by_status,
        }
    )


@admin_equipment_bp.get("/profiles")
@_admin_required
def admin_profiles():
    refresh_equipment_statuses()
    stmt = select(EquipmentProfile)
    status = (request.args.get("status") or "").strip().upper()
    if status in SAFETY_STATUSES:
        stmt = stmt.where(EquipmentProfile.status == status)
    if request.args.get("categoryId"):
        stmt = stmt.where(EquipmentProfile.category_id == request.args["categoryId"])
    rows = db.session.execute(stmt.order_by(EquipmentProfile.created_at.desc())).scalars().all()
    items = []
    owner_ids = {p.owner_id for p in rows}
    owners = {
        u.id: u
        for u in db.session.execute(select(User).where(User.id.in_(owner_ids))).scalars()
    } if owner_ids else {}
    for profile in rows:
        data = profile.to_client(include_owner=True)
        owner = owners.get(profile.owner_id)
        if owner:
            data["owner"] = {"id": owner.id, "name": owner.full_name, "email": owner.email, "userId": owner.user_id}
        active_quarantine = latest_quarantine(profile.id)
        data["activeQuarantine"] = active_quarantine.to_client() if active_quarantine else None
        items.append(data)
    return jsonify({"items": items})


@admin_equipment_bp.get("/inspections")
@_admin_required
def admin_inspections():
    stmt = select(EquipmentInspection)
    status = (request.args.get("status") or "").strip().upper()
    if status:
        stmt = stmt.where(EquipmentInspection.status == status)
    rows = db.session.execute(stmt.order_by(EquipmentInspection.created_at.desc())).scalars().all()
    items = []
    for inspection in rows:
        data = inspection.to_client(include_results=request.args.get("includeResults") == "1")
        data["equipmentStatus"] = inspection.equipment.status if inspection.equipment else ""
        data["technicianStatus"] = (
            (_tech_profile_for(inspection.technician).status if inspection.technician and _tech_profile_for(inspection.technician) else "")
        )
        items.append(data)
    return jsonify({"items": items})


@admin_equipment_bp.put("/inspections/<inspection_id>/assign")
@_admin_required
def admin_assign(inspection_id):
    admin = db.session.get(User, _identity())
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return jsonify({"error": "Inspection not found."}), 404
    if inspection.status not in ("REQUESTED", "ASSIGNED"):
        return jsonify({"error": f"Cannot assign an inspection in status {inspection.status}."}), 409
    data = request.get_json(silent=True) or {}
    tech_id = clean_str(data.get("technicianId"), 64)
    tech = db.session.get(EquipmentTechnician, tech_id) if tech_id else None
    if not tech:
        # Accept a technician user id as a convenience.
        tech = db.session.execute(
            select(EquipmentTechnician).where(EquipmentTechnician.user_id == tech_id)
        ).scalar_one_or_none()
    if not tech:
        return jsonify({"error": "Technician not found."}), 404
    if tech.status != "VERIFIED":
        return jsonify({"error": "Only a verified technician can be assigned."}), 409
    tech_user = db.session.get(User, tech.user_id)
    if not tech_user or tech_user.is_suspended:
        return jsonify({"error": "This technician account is suspended."}), 409
    if tech.user_id == inspection.equipment.owner_id:
        return jsonify({"error": "Technicians cannot inspect their own equipment."}), 409
    inspection.technician_id = tech.user_id
    inspection.status = "ASSIGNED"
    profile = inspection.equipment
    if profile.status in ("UNVERIFIED", "INSPECTION_PENDING", "INSPECTION_DUE", "REINSPECTION_REQUIRED"):
        profile.status = "INSPECTION_PENDING"
    notify(
        tech.user_id,
        "INSPECTION_ASSIGNED",
        "New Inspection Assigned",
        f'You were assigned to inspect "{profile.name}". Open the Technician Portal to start.',
        "technician",
    )
    log_audit(admin.id, "INSPECTION_ASSIGN", "equipment_inspection", inspection.id, f"{profile.name} -> {tech_user.full_name}")
    db.session.commit()
    return jsonify({"inspection": inspection.to_client()})


@admin_equipment_bp.put("/inspections/<inspection_id>/approve")
@_admin_required
def admin_approve(inspection_id):
    admin = db.session.get(User, _identity())
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return jsonify({"error": "Inspection not found."}), 404
    if inspection.status != "SUBMITTED":
        return jsonify({"error": "Only a submitted inspection can be approved."}), 409
    if not inspection.technician_id or not _verified_technician(db.session.get(User, inspection.technician_id)):
        return jsonify({"error": "Inspection was not submitted by a verified technician."}), 409
    profile = inspection.equipment
    breakdown = evaluate_inspection(profile, inspection, inspection.results, approved=True)
    if breakdown["criticalFailure"]:
        return jsonify(
            {
                "error": "Critical safety test failed. This inspection cannot be approved. Release requires corrective action and a fresh inspection.",
                "failedCriticalTests": breakdown["failedCriticalTests"],
            }
        ), 409
    if not breakdown["fullyVerified"]:
        return jsonify(
            {
                "error": "Mandatory tests are failed or missing. Reject the inspection or request additional testing.",
                "missingMandatoryTests": breakdown["missingMandatoryTests"],
                "missingCriticalTests": breakdown["missingCriticalTests"],
                "failedTests": breakdown["failedTests"],
            }
        ), 409
    now = utcnow()
    template = inspection.template or ensure_template(profile.category)
    validity_days = template.validity_days or current_app.config["EQUIPMENT_DEFAULT_VALIDITY_DAYS"]
    inspection.status = "APPROVED"
    inspection.reviewed_by = admin.id
    inspection.reviewed_at = now
    store_score(profile, inspection, breakdown, "ADMIN_REVIEWED")
    active_quarantine = latest_quarantine(profile.id)
    if active_quarantine:
        # Approval is recorded, but quarantine stays until the release workflow.
        profile.status = "QUARANTINED"
    else:
        profile.status = "VERIFIED"
        profile.last_verified_at = now
        profile.next_inspection_due_at = now + timedelta(days=int(validity_days))
        profile.quarantine_reason = ""
    notify(
        profile.owner_id,
        "INSPECTION_APPROVED",
        "Inspection Approved",
        f'Inspection for "{profile.name}" was approved. Reliability score: {breakdown["score"]}/100.',
        "equipment",
    )
    log_audit(admin.id, "INSPECTION_APPROVE", "equipment_inspection", inspection.id, f'score={breakdown["score"]}')
    db.session.commit()
    return jsonify({"inspection": inspection.to_client(), "equipment": profile.to_client(), "score": breakdown})


@admin_equipment_bp.put("/inspections/<inspection_id>/reject")
@_admin_required
def admin_reject_inspection(inspection_id):
    admin = db.session.get(User, _identity())
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return jsonify({"error": "Inspection not found."}), 404
    if inspection.status != "SUBMITTED":
        return jsonify({"error": "Only a submitted inspection can be rejected."}), 409
    reason = clean_str((request.get_json(silent=True) or {}).get("reason"), 1000)
    if not reason:
        return jsonify({"error": "Please give a reason for rejecting the inspection."}), 400
    inspection.status = "REJECTED"
    inspection.admin_notes = reason
    inspection.reviewed_by = admin.id
    inspection.reviewed_at = utcnow()
    profile = inspection.equipment
    if profile.status != "QUARANTINED":
        profile.status = "REINSPECTION_REQUIRED"
    notify(
        inspection.technician_id or profile.owner_id,
        "INSPECTION_REJECTED",
        "Inspection Rejected",
        f'Inspection for "{profile.name}" was rejected: {reason}',
        "equipment",
    )
    notify(
        profile.owner_id,
        "INSPECTION_REJECTED_OWNER",
        "Inspection Not Approved",
        f'Inspection for "{profile.name}" was not approved: {reason}',
        "equipment",
    )
    log_audit(admin.id, "INSPECTION_REJECT", "equipment_inspection", inspection.id, reason)
    db.session.commit()
    return jsonify({"inspection": inspection.to_client(), "equipment": profile.to_client()})


@admin_equipment_bp.put("/inspections/<inspection_id>/request-retest")
@_admin_required
def admin_request_retest(inspection_id):
    admin = db.session.get(User, _identity())
    inspection = db.session.get(EquipmentInspection, inspection_id)
    if not inspection:
        return jsonify({"error": "Inspection not found."}), 404
    if inspection.status != "SUBMITTED":
        return jsonify({"error": "Additional testing can be requested only on a submitted inspection."}), 409
    reason = clean_str((request.get_json(silent=True) or {}).get("reason"), 1000)
    if not reason:
        return jsonify({"error": "Please describe the additional testing needed."}), 400
    inspection.status = "CORRECTION_REQUESTED"
    inspection.round += 1
    inspection.admin_notes = reason
    profile = inspection.equipment
    if profile.status != "QUARANTINED":
        profile.status = "REINSPECTION_REQUIRED"
    if inspection.technician_id:
        notify(
            inspection.technician_id,
            "INSPECTION_RETEST_REQUESTED",
            "Additional Testing Requested",
            f'Additional testing is needed for "{profile.name}": {reason}',
            "technician",
        )
    notify(
        profile.owner_id,
        "REINSPECTION_REQUIRED",
        "Reinspection Required",
        f'Additional testing is required for "{profile.name}". New requests are blocked until approval.',
        "equipment",
    )
    log_audit(admin.id, "INSPECTION_REQUEST_RETEST", "equipment_inspection", inspection.id, reason)
    db.session.commit()
    return jsonify({"inspection": inspection.to_client()})


@admin_equipment_bp.put("/profiles/<equipment_id>/quarantine")
@_admin_required
def admin_quarantine(equipment_id):
    admin = db.session.get(User, _identity())
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    if profile.status == "RETIRED":
        return jsonify({"error": "Retired equipment cannot be quarantined."}), 409
    reason = clean_str((request.get_json(silent=True) or {}).get("reason"), 1000)
    if not reason:
        return jsonify({"error": "Please give a reason for quarantine."}), 400
    if profile.status == "QUARANTINED" and latest_quarantine(profile.id):
        return jsonify({"error": "Equipment is already quarantined."}), 409
    quarantine_equipment(profile, None, ["MANUAL_ADMIN_QUARANTINE"], reason, actor_id=admin.id)
    log_audit(admin.id, "EQUIPMENT_QUARANTINE", "equipment_profile", profile.id, reason)
    db.session.commit()
    return jsonify({"equipment": profile.to_client()})


@admin_equipment_bp.put("/profiles/<equipment_id>/release-quarantine")
@_admin_required
def admin_release_quarantine(equipment_id):
    admin = db.session.get(User, _identity())
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    event = latest_quarantine(profile.id)
    if profile.status != "QUARANTINED" or not event:
        return jsonify({"error": "Equipment is not quarantined."}), 409
    data = request.get_json(silent=True) or {}
    corrective_action = clean_str(data.get("correctiveAction"), 2000)
    if not corrective_action:
        return jsonify({"error": "Document the corrective action before releasing quarantine."}), 400
    # Fresh approved inspection after the quarantine event started.
    inspection = db.session.execute(
        select(EquipmentInspection)
        .where(EquipmentInspection.equipment_id == profile.id)
        .where(EquipmentInspection.status == "APPROVED")
        .where(EquipmentInspection.reviewed_at > event.created_at)
        .order_by(EquipmentInspection.reviewed_at.desc())
    ).scalars().first()
    if not inspection:
        return jsonify(
            {"error": "A fresh inspection approved after the quarantine event is required before release."}
        ), 409
    breakdown = evaluate_inspection(profile, inspection, inspection.results, approved=True)
    if breakdown["criticalFailure"] or not breakdown["fullyVerified"]:
        return jsonify({"error": "The fresh inspection does not pass all mandatory and critical tests."}), 409
    now = utcnow()
    event.status = "RELEASED"
    event.released_by = admin.id
    event.release_note = clean_str(data.get("releaseNote"), 1000)
    event.corrective_action = corrective_action
    event.released_at = now
    template = inspection.template or ensure_template(profile.category)
    base_time = inspection.reviewed_at or now
    profile.status = "VERIFIED"
    profile.verification_level = "ADMIN_REVIEWED"
    profile.last_verified_at = base_time
    profile.next_inspection_due_at = base_time + timedelta(
        days=int(template.validity_days or current_app.config["EQUIPMENT_DEFAULT_VALIDITY_DAYS"])
    )
    profile.quarantine_reason = ""
    store_score(profile, inspection, breakdown, "ADMIN_REVIEWED")
    notify(
        profile.owner_id,
        "EQUIPMENT_RELEASED",
        "Equipment Released from Quarantine",
        f'"{profile.name}" passed reinspection and was released from quarantine.',
        "equipment",
    )
    log_audit(admin.id, "EQUIPMENT_QUARANTINE_RELEASE", "equipment_profile", profile.id, corrective_action[:300])
    db.session.commit()
    return jsonify({"equipment": profile.to_client(), "quarantineEvent": event.to_client()})


@admin_equipment_bp.put("/profiles/<equipment_id>/retire")
@_admin_required
def admin_retire(equipment_id):
    admin = db.session.get(User, _identity())
    profile = db.session.get(EquipmentProfile, equipment_id)
    if not profile:
        return jsonify({"error": "Equipment profile not found."}), 404
    profile.status = "RETIRED"
    log_audit(admin.id, "EQUIPMENT_RETIRE", "equipment_profile", profile.id, profile.name)
    notify(
        profile.owner_id,
        "EQUIPMENT_RETIRED",
        "Equipment Retired",
        f'"{profile.name}" was retired by an administrator and cannot be requested.',
        "equipment",
    )
    db.session.commit()
    return jsonify({"equipment": profile.to_client()})


# --------------------------------------------------------------------------
# Administrator: technician verification
# --------------------------------------------------------------------------
@admin_equipment_bp.get("/technicians")
@_admin_required
def admin_technicians():
    stmt = select(EquipmentTechnician)
    status = (request.args.get("status") or "").strip().upper()
    if status:
        stmt = stmt.where(EquipmentTechnician.status == status)
    rows = db.session.execute(stmt.order_by(EquipmentTechnician.created_at.desc())).scalars().all()
    return jsonify({"items": [t.to_client(include_user=True) for t in rows]})


@admin_equipment_bp.put("/technicians/<technician_id>/verify")
@_admin_required
def admin_verify_technician(technician_id):
    admin = db.session.get(User, _identity())
    tech = db.session.get(EquipmentTechnician, technician_id)
    if not tech:
        return jsonify({"error": "Technician not found."}), 404
    if tech.status not in ("PENDING", "REJECTED"):
        return jsonify({"error": f"Cannot verify a technician in status {tech.status}."}), 409
    if not tech.documents:
        return jsonify({"error": "Technician must upload at least one credential document before verification."}), 409
    tech.status = "VERIFIED"
    tech.reviewed_by = admin.id
    tech.reviewed_at = utcnow()
    tech.admin_notes = ""
    user = db.session.get(User, tech.user_id)
    if user:
        user.role = "TECHNICIAN"
        user.is_suspended = False
    notify(
        tech.user_id,
        "TECHNICIAN_VERIFIED",
        "Technician Account Verified",
        "Your technician credentials were approved. You can now receive and complete inspection assignments.",
        "technician",
    )
    log_audit(admin.id, "TECHNICIAN_VERIFY", "equipment_technician", tech.id, tech.user.user_id if tech.user else "")
    db.session.commit()
    return jsonify({"technician": tech.to_client(include_user=True)})


@admin_equipment_bp.put("/technicians/<technician_id>/reject")
@_admin_required
def admin_reject_technician(technician_id):
    admin = db.session.get(User, _identity())
    tech = db.session.get(EquipmentTechnician, technician_id)
    if not tech:
        return jsonify({"error": "Technician not found."}), 404
    reason = clean_str((request.get_json(silent=True) or {}).get("reason"), 1000)
    if not reason:
        return jsonify({"error": "Please give a reason for rejection."}), 400
    tech.status = "REJECTED"
    tech.reviewed_by = admin.id
    tech.reviewed_at = utcnow()
    tech.admin_notes = reason
    user = db.session.get(User, tech.user_id)
    if user and user.role == "TECHNICIAN":
        user.role = "USER"
    notify(
        tech.user_id,
        "TECHNICIAN_REJECTED",
        "Technician Credentials Not Approved",
        f"Your technician verification was not approved: {reason}",
        "technician",
    )
    log_audit(admin.id, "TECHNICIAN_REJECT", "equipment_technician", tech.id, reason)
    db.session.commit()
    return jsonify({"technician": tech.to_client(include_user=True)})


@admin_equipment_bp.put("/technicians/<technician_id>/suspend")
@_admin_required
def admin_suspend_technician(technician_id):
    admin = db.session.get(User, _identity())
    tech = db.session.get(EquipmentTechnician, technician_id)
    if not tech:
        return jsonify({"error": "Technician not found."}), 404
    reason = clean_str((request.get_json(silent=True) or {}).get("reason"), 1000)
    tech.status = "SUSPENDED"
    tech.admin_notes = reason
    user = db.session.get(User, tech.user_id)
    if user:
        user.is_suspended = True
    notify(
        tech.user_id,
        "TECHNICIAN_SUSPENDED",
        "Technician Account Suspended",
        f"Your technician account is suspended. {reason}".strip(),
        "technician",
    )
    log_audit(admin.id, "TECHNICIAN_SUSPEND", "equipment_technician", tech.id, reason)
    db.session.commit()
    return jsonify({"technician": tech.to_client(include_user=True)})


@admin_equipment_bp.put("/technicians/<technician_id>/reinstate")
@_admin_required
def admin_reinstate_technician(technician_id):
    admin = db.session.get(User, _identity())
    tech = db.session.get(EquipmentTechnician, technician_id)
    if not tech:
        return jsonify({"error": "Technician not found."}), 404
    if tech.status not in ("SUSPENDED", "REJECTED"):
        return jsonify({"error": f"Cannot reinstate a technician in status {tech.status}."}), 409
    tech.status = "VERIFIED"
    tech.reviewed_by = admin.id
    tech.reviewed_at = utcnow()
    user = db.session.get(User, tech.user_id)
    if user:
        user.role = "TECHNICIAN"
        user.is_suspended = False
    log_audit(admin.id, "TECHNICIAN_REINSTATE", "equipment_technician", tech.id, "")
    db.session.commit()
    return jsonify({"technician": tech.to_client(include_user=True)})


# --------------------------------------------------------------------------
# Administrator: templates, recall alerts, instruments
# --------------------------------------------------------------------------
@admin_equipment_bp.get("/templates")
@_admin_required
def admin_templates():
    categories = db.session.execute(select(Category).order_by(Category.name)).scalars().all()
    templates = [ensure_template(c).to_client() for c in categories]
    db.session.commit()
    return jsonify({"items": templates})


@admin_equipment_bp.put("/templates/<category_id>")
@_admin_required
def admin_update_template(category_id):
    admin = db.session.get(User, _identity())
    category = db.session.get(Category, category_id)
    if not category:
        return jsonify({"error": "Category not found."}), 404
    template = ensure_template(category)
    data = request.get_json(silent=True) or {}
    if "weights" in data:
        weights = data.get("weights")
        if not isinstance(weights, dict):
            return jsonify({"error": "Weights must be an object."}), 400
        clean = template.weights()
        for key in clean:
            if key in weights:
                try:
                    value = float(weights[key])
                except (TypeError, ValueError):
                    return jsonify({"error": f"Weight for {key} must be a number."}), 400
                if value < 0 or value > 100:
                    return jsonify({"error": f"Weight for {key} must be between 0 and 100."}), 400
                clean[key] = value
        if sum(clean.values()) <= 0:
            return jsonify({"error": "At least one weight must be above zero."}), 400
        template.weights_json = json.dumps(clean)
    if "validityDays" in data:
        try:
            days = int(data.get("validityDays"))
        except (TypeError, ValueError):
            return jsonify({"error": "Validity days must be a number."}), 400
        if days < 1 or days > 3650:
            return jsonify({"error": "Validity days must be between 1 and 3650."}), 400
        template.validity_days = days
    if "inspectionMandatory" in data:
        template.inspection_mandatory = bool(data.get("inspectionMandatory"))
    if "name" in data:
        name = clean_str(data.get("name"), 160)
        if name:
            template.name = name
    if "expectedAccessories" in data:
        if not isinstance(data.get("expectedAccessories"), list):
            return jsonify({"error": "Expected accessories must be a list."}), 400
        template.expected_accessories_json = json.dumps([clean_str(x, 120) for x in data["expectedAccessories"] if clean_str(x, 120)])
    template.version += 1
    log_audit(admin.id, "INSPECTION_TEMPLATE_UPDATE", "equipment_template", template.id, category.name)
    db.session.commit()
    return jsonify({"template": template.to_client()})


@admin_equipment_bp.get("/alerts")
@_admin_required
def admin_alerts():
    rows = db.session.execute(select(EquipmentSafetyAlert).order_by(EquipmentSafetyAlert.created_at.desc())).scalars().all()
    return jsonify({"items": [a.to_client() for a in rows]})


def _alert_fields(data, alert):
    alert.title = clean_str(data.get("title"), 200)
    alert.manufacturer = clean_str(data.get("manufacturer"), 160)
    alert.model_pattern = clean_str(data.get("modelPattern"), 160)
    alert.serial_start = clean_str(data.get("serialStart"), 120)
    alert.serial_end = clean_str(data.get("serialEnd"), 120)
    alert.description = clean_str(data.get("description"), 4000)
    alert.source_name = clean_str(data.get("sourceName"), 200)
    alert.source_url = clean_str(data.get("sourceUrl"), 400)
    alert.publication_date = _parse_date(data.get("publicationDate"))
    severity = str(data.get("severity") or "WARNING").upper()
    alert.severity = severity if severity in ("INFO", "WARNING", "CRITICAL") else "WARNING"


@admin_equipment_bp.post("/alerts")
@_admin_required
def admin_create_alert():
    admin = db.session.get(User, _identity())
    data = request.get_json(silent=True) or {}
    if not clean_str(data.get("title"), 200) or not clean_str(data.get("description"), 4000):
        return jsonify({"error": "Alert title and description are required."}), 400
    if not clean_str(data.get("manufacturer"), 160) and not clean_str(data.get("modelPattern"), 160):
        return jsonify({"error": "Add a manufacturer or model pattern so the alert can match equipment."}), 400
    if not clean_str(data.get("sourceName"), 200) and not clean_str(data.get("sourceUrl"), 400):
        return jsonify({"error": "Add the verified source name or source URL for this alert."}), 400
    alert = EquipmentSafetyAlert(id=new_id("alt"), created_by=admin.id, status="DRAFT")
    _alert_fields(data, alert)
    db.session.add(alert)
    log_audit(admin.id, "SAFETY_ALERT_CREATE", "equipment_alert", alert.id, alert.title)
    db.session.commit()
    return jsonify({"alert": alert.to_client()}), 201


@admin_equipment_bp.put("/alerts/<alert_id>")
@_admin_required
def admin_update_alert(alert_id):
    admin = db.session.get(User, _identity())
    alert = db.session.get(EquipmentSafetyAlert, alert_id)
    if not alert:
        return jsonify({"error": "Alert not found."}), 404
    if alert.status != "DRAFT":
        return jsonify({"error": "Only a draft alert can be edited."}), 409
    data = request.get_json(silent=True) or {}
    _alert_fields({**alert.to_client(), **data, "title": data.get("title", alert.title), "description": data.get("description", alert.description)}, alert)
    db.session.commit()
    return jsonify({"alert": alert.to_client()})


@admin_equipment_bp.put("/alerts/<alert_id>/verify")
@_admin_required
def admin_verify_alert(alert_id):
    admin = db.session.get(User, _identity())
    alert = db.session.get(EquipmentSafetyAlert, alert_id)
    if not alert:
        return jsonify({"error": "Alert not found."}), 404
    if alert.status != "DRAFT":
        return jsonify({"error": "This alert is already verified or archived."}), 409
    if not (alert.manufacturer or alert.model_pattern):
        return jsonify({"error": "Add a manufacturer or model pattern."}), 400
    if not (alert.source_name or alert.source_url):
        return jsonify({"error": "Retain the verified source reference."}), 400
    alert.status = "VERIFIED"
    alert.verified_by = admin.id
    alert.verified_at = utcnow()
    profiles = db.session.execute(select(EquipmentProfile)).scalars().all()
    affected = [p for p in profiles if _alert_matches(alert, p)]
    for profile in affected:
        notify_once(
            profile.owner_id,
            "EQUIPMENT_RECALL",
            f"Safety alert: {alert.title}",
            f'Your equipment "{profile.name}" matches a verified safety alert ({alert.source_name or alert.source_url}). Contact the manufacturer or administrator. Requests may be blocked if the equipment is quarantined.',
            "equipment",
            dedupe_key=alert.id + ":" + profile.id,
        )
        profile.quarantine_reason = profile.quarantine_reason or ""
    notify_once(
        _admin_ids(),
        "EQUIPMENT_RECALL_ADMIN",
        "Safety Alert Verified",
        f'Alert "{alert.title}" affects {len(affected)} registered equipment item(s).',
        "equipment",
        dedupe_key=alert.id,
    )
    log_audit(admin.id, "SAFETY_ALERT_VERIFY", "equipment_alert", alert.id, f"affected={len(affected)}")
    db.session.commit()
    return jsonify({"alert": alert.to_client(), "affectedEquipment": [p.id for p in affected], "affectedCount": len(affected)})


@admin_equipment_bp.put("/alerts/<alert_id>/archive")
@_admin_required
def admin_archive_alert(alert_id):
    admin = db.session.get(User, _identity())
    alert = db.session.get(EquipmentSafetyAlert, alert_id)
    if not alert:
        return jsonify({"error": "Alert not found."}), 404
    alert.status = "ARCHIVED"
    log_audit(admin.id, "SAFETY_ALERT_ARCHIVE", "equipment_alert", alert.id, alert.title)
    db.session.commit()
    return jsonify({"alert": alert.to_client()})


@admin_equipment_bp.get("/instruments")
@_admin_required
def admin_instruments():
    rows = db.session.execute(select(EquipmentInstrument).order_by(EquipmentInstrument.name)).scalars().all()
    return jsonify({"items": [i.to_client() for i in rows]})


@admin_equipment_bp.post("/instruments")
@_admin_required
def admin_create_instrument():
    admin = db.session.get(User, _identity())
    data = request.get_json(silent=True) or {}
    name = clean_str(data.get("name"), 160)
    if not name:
        return jsonify({"error": "Instrument name is required."}), 400
    instrument = EquipmentInstrument(
        id=new_id("inst"),
        name=name,
        instrument_type=clean_str(data.get("instrumentType"), 120),
        serial_number=clean_str(data.get("serialNumber"), 120),
        created_by=admin.id,
    )
    db.session.add(instrument)
    log_audit(admin.id, "INSTRUMENT_CREATE", "equipment_instrument", instrument.id, name)
    db.session.commit()
    return jsonify({"instrument": instrument.to_client()}), 201


@admin_equipment_bp.post("/instruments/<instrument_id>/calibrations")
@_admin_required
def admin_add_calibration(instrument_id):
    admin = db.session.get(User, _identity())
    instrument = db.session.get(EquipmentInstrument, instrument_id)
    if not instrument:
        return jsonify({"error": "Instrument not found."}), 404
    data = request.get_json(silent=True) or {}
    due = _parse_datetime(data.get("calibrationDueAt"))
    if not due:
        return jsonify({"error": "calibrationDueAt is required (YYYY-MM-DD)."}), 400
    calibrated_at = _parse_datetime(data.get("calibratedAt")) or utcnow()
    if due <= calibrated_at:
        return jsonify({"error": "Calibration due date must be after the calibration date."}), 400
    calibration = EquipmentInstrumentCalibration(
        id=new_id("cal"),
        instrument_id=instrument.id,
        calibrated_at=calibrated_at,
        calibration_due_at=due,
        provider=clean_str(data.get("provider"), 200),
        notes=clean_str(data.get("notes"), 1000),
        recorded_by=admin.id,
    )
    db.session.add(calibration)
    if not instrument.calibration_due_at or due > instrument.calibration_due_at:
        instrument.calibration_due_at = due
    log_audit(admin.id, "INSTRUMENT_CALIBRATION", "equipment_instrument", instrument.id, f"due={due.isoformat()}")
    db.session.commit()
    return jsonify({"calibration": calibration.to_client(), "instrument": instrument.to_client()}), 201


def _admin_ids():
    return list(db.session.execute(select(User.id).where(User.role == "ADMIN")).scalars().all())
