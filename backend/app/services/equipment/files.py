"""Private equipment file storage with signature validation.

Files live under uploads/equipment/ and are never served by the public
/api/uploads route. Access goes through authorised equipment endpoints only.
"""

import secrets
from pathlib import Path

from flask import current_app

from ...extensions import db
from ...models import EquipmentAttachment, EquipmentTechnicianDocument
from ...utils.security import new_id

EQUIPMENT_SIGNATURES = (
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
)

TECHNICIAN_DOC_TYPES = (
    "QUALIFICATION_CERTIFICATE",
    "LICENSE",
    "TRAINING_CERTIFICATE",
    "ID_PROOF",
    "OTHER",
)


def sniff_equipment_file(header):
    """Return (mime, extension) from real file bytes, or (None, None)."""
    for signature, mime, ext in EQUIPMENT_SIGNATURES:
        if header.startswith(signature):
            return mime, ext
    if header.startswith(b"RIFF") and header[8:12] == b"WEBP":
        return "image/webp", ".webp"
    if header.startswith(b"%PDF"):
        return "application/pdf", ".pdf"
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "video/mp4", ".mp4"
    return None, None


def _validate(storage, allowed_mimes):
    if not storage or not storage.filename:
        return None, "Please attach a file."
    cfg = current_app.config
    storage.stream.seek(0)
    header = storage.stream.read(16)
    storage.stream.seek(0)
    mime, ext = sniff_equipment_file(header)
    if not mime or mime not in allowed_mimes:
        return None, "Only " + ", ".join(sorted(allowed_mimes)) + " files are allowed."
    declared = (storage.mimetype or "").lower()
    if declared and declared not in (mime, "application/octet-stream") and not (mime == "image/jpeg" and declared == "image/jpg"):
        return None, "File type does not match the file contents."
    storage.stream.seek(0, 2)
    size = storage.stream.tell()
    storage.stream.seek(0)
    limit = cfg.get("MAX_EQUIPMENT_FILE_BYTES", 15 * 1024 * 1024)
    if size <= 0 or size > limit:
        return None, f"File must be {limit // (1024 * 1024)} MB or smaller."
    return (mime, ext, size), None


def save_equipment_attachment(storage, equipment_id, uploaded_by, kind="EVIDENCE", inspection_id=None):
    """Validate and save a private equipment file. Returns (attachment, error)."""
    allowed = {"image/jpeg", "image/png", "image/webp", "application/pdf", "video/mp4"}
    checked, error = _validate(storage, allowed)
    if error:
        return None, error
    mime, ext, size = checked
    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "equipment"
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(12)}{ext}"
    storage.save(target_dir / safe_name)
    attachment = EquipmentAttachment(
        id=new_id("att"),
        equipment_id=equipment_id,
        inspection_id=inspection_id,
        uploaded_by=uploaded_by,
        kind=kind,
        path=f"equipment/{safe_name}",
        original_name=(storage.filename or "")[:200],
        mime=mime,
        size=size,
    )
    db.session.add(attachment)
    return attachment, None


def save_technician_document(storage, technician, doc_type, note=""):
    """Validate and save a technician credential document (image or PDF)."""
    allowed = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
    checked, error = _validate(storage, allowed)
    if error:
        return None, error
    mime, ext, size = checked
    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "equipment" / "technician_documents"
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{secrets.token_hex(12)}{ext}"
    storage.save(target_dir / safe_name)
    document = EquipmentTechnicianDocument(
        id=new_id("tdoc"),
        technician_id=technician.id,
        doc_type=doc_type if doc_type in TECHNICIAN_DOC_TYPES else "OTHER",
        doc_path=f"equipment/technician_documents/{safe_name}",
        original_name=(storage.filename or "")[:200],
        mime=mime,
        size=size,
        note=(note or "")[:500],
    )
    db.session.add(document)
    return document, None


def attachment_path(attachment):
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    return (root / attachment.path).resolve()
