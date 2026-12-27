"""Equipment reliability, inspection and safety verification tables.

These tables extend the existing listing catalogue. An EquipmentProfile is the
permanent identity of one physical equipment unit. It survives relisting, owns
inspection history, maintenance records, scores and quarantine events.
"""

from ..extensions import db
from .user import utcnow

SAFETY_STATUSES = (
    "UNVERIFIED",
    "INSPECTION_PENDING",
    "VERIFIED",
    "INSPECTION_DUE",
    "QUARANTINED",
    "REINSPECTION_REQUIRED",
    "RETIRED",
)
INSPECTION_STATUSES = (
    "REQUESTED",
    "ASSIGNED",
    "IN_PROGRESS",
    "SUBMITTED",
    "CORRECTION_REQUESTED",
    "APPROVED",
    "REJECTED",
    "CANCELLED",
)
TEST_STATUSES = ("PASS", "FAIL", "NOT_TESTED")
TEST_TYPES = ("OPERATIONAL", "PHYSICAL", "SAFETY", "ACCESSORIES")
TECHNICIAN_STATUSES = ("UNVERIFIED", "PENDING", "VERIFIED", "REJECTED", "SUSPENDED")
ATTACHMENT_KINDS = (
    "EVIDENCE",
    "TEST_REPORT",
    "MAINTENANCE_REPORT",
    "CORRECTIVE_ACTION",
    "TECHNICIAN_DOCUMENT",
    "OTHER",
)
ALERT_STATUSES = ("DRAFT", "VERIFIED", "ARCHIVED")

DEFAULT_WEIGHTS = {
    "operational": 30,
    "physical": 20,
    "safety": 20,
    "maintenance": 15,
    "age": 10,
    "accessories": 5,
}


def iso(dt):
    return dt.isoformat() if dt else None


class EquipmentProfile(db.Model):
    """Permanent identity and current safety state of one equipment unit."""

    __tablename__ = "equipment_profiles"

    id = db.Column(db.String(64), primary_key=True)
    equipment_uid = db.Column(db.String(64), unique=True, nullable=False, index=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=True, unique=True, index=True)
    owner_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    category_id = db.Column(db.String(64), db.ForeignKey("categories.id"), nullable=False, index=True)
    name = db.Column(db.String(180), nullable=False)
    manufacturer = db.Column(db.String(160), nullable=False, default="")
    model_number = db.Column(db.String(120), nullable=False, default="")
    serial_number = db.Column(db.String(120), nullable=False, default="")
    purchase_date = db.Column(db.Date, nullable=True)
    usage_history = db.Column(db.Text, nullable=False, default="")
    accessories = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(24), nullable=False, default="UNVERIFIED", index=True)
    verification_level = db.Column(db.String(32), nullable=False, default="UNVERIFIED")
    reliability_score = db.Column(db.Float, nullable=True)
    score_breakdown_json = db.Column(db.Text, nullable=False, default="{}")
    last_verified_at = db.Column(db.DateTime, nullable=True)
    next_inspection_due_at = db.Column(db.DateTime, nullable=True)
    quarantine_reason = db.Column(db.Text, nullable=False, default="")
    quarantined_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    listing = db.relationship("Listing", lazy="select")
    category = db.relationship("Category", lazy="select")
    owner = db.relationship("User", foreign_keys=[owner_id], lazy="select")
    inspections = db.relationship(
        "EquipmentInspection", back_populates="equipment", lazy="select", order_by="EquipmentInspection.created_at.desc()"
    )
    maintenance = db.relationship(
        "EquipmentMaintenance", back_populates="equipment", lazy="select", order_by="EquipmentMaintenance.service_date.desc()"
    )
    qr_code = db.relationship("EquipmentQrCode", back_populates="equipment", uselist=False, lazy="select")

    def score_breakdown(self):
        import json

        try:
            data = json.loads(self.score_breakdown_json or "{}")
        except ValueError:
            data = {}
        return data if isinstance(data, dict) else {}

    def is_expired(self):
        """True when a verified inspection has passed its validity date."""
        from .user import utcnow as _now

        return bool(self.next_inspection_due_at and _now() > self.next_inspection_due_at)

    def blocks_exchange(self):
        """Return an error string when the safety state blocks new requests or handovers."""
        if self.status in ("QUARANTINED", "RETIRED"):
            return f"Equipment is {self.status.lower().replace('_', ' ')}. New requests and handovers are blocked."
        if self.status == "INSPECTION_DUE" or (self.status == "VERIFIED" and self.is_expired()):
            return "Equipment inspection is overdue. New requests and handovers are blocked until reinspection."
        if self.status == "REINSPECTION_REQUIRED":
            return "Equipment needs reinspection. New requests and handovers are blocked until a technician completes a new inspection."
        return ""

    def public_summary(self):
        """Safe public summary for listing cards and the QR verification page.

        Contains no personal data, documents, technician identity or serial number.
        """
        import json

        latest_approved = next((i for i in self.inspections if i.status == "APPROVED"), None)
        qr_token = self.qr_code.token if self.qr_code else self.equipment_uid
        age_years = None
        if self.purchase_date:
            from .user import utcnow as _now

            age_years = round(max(0.0, (_now().date() - self.purchase_date).days / 365.25), 1)
        breakdown = self.score_breakdown()
        return {
            "equipmentId": self.id,
            "verifyToken": qr_token,
            "verifyUrl": f"/verify.html?t={qr_token}",
            "qrImageUrl": f"/api/equipment/qr/{qr_token}.png",
            "name": self.name,
            "categoryId": self.category_id,
            "categoryName": self.category.name if self.category else "",
            "manufacturer": self.manufacturer,
            "modelNumber": self.model_number,
            "safetyStatus": self.status,
            "verificationLevel": self.verification_level,
            "reliabilityScore": round(self.reliability_score, 1) if self.reliability_score is not None else None,
            "scoreIsVerified": self.verification_level in ("TECHNICIAN_VERIFIED", "ADMIN_REVIEWED"),
            "lastVerifiedInspectionAt": iso(self.last_verified_at),
            "nextInspectionDueAt": iso(self.next_inspection_due_at),
            "operationalTestsComplete": bool(
                latest_approved and (breakdown.get("components", {}).get("operational", {}).get("missing", [])) == []
            )
            if latest_approved
            else False,
            "maintenanceSummary": {
                "records": len(self.maintenance),
                "lastServiceDate": iso(self.maintenance[0].service_date) if self.maintenance and self.maintenance[0].service_date else None,
            },
            "equipmentAgeYears": age_years,
            "accessories": self.accessories,
            "warnings": breakdown.get("warnings", []),
            "quarantineReason": self.quarantine_reason if self.status == "QUARANTINED" else "",
            "available": self.listing.status == "ACTIVE" if self.listing else False,
            "disclaimer": (
                "Reliability scores are evidence-based platform indicators, not a clinical suitability "
                "recommendation or a medical certification. AI photo checks are AI-assisted and need human review."
            ),
        }

    def to_client(self, include_owner=False):
        data = {
            "id": self.id,
            "equipmentUid": self.equipment_uid,
            "listingId": self.listing_id,
            "ownerId": self.owner_id,
            "categoryId": self.category_id,
            "categoryName": self.category.name if self.category else "",
            "name": self.name,
            "manufacturer": self.manufacturer,
            "modelNumber": self.model_number,
            "serialNumber": self.serial_number,
            "purchaseDate": iso(self.purchase_date),
            "usageHistory": self.usage_history,
            "accessories": self.accessories,
            "status": self.status,
            "verificationLevel": self.verification_level,
            "reliabilityScore": round(self.reliability_score, 1) if self.reliability_score is not None else None,
            "scoreBreakdown": self.score_breakdown(),
            "lastVerifiedAt": iso(self.last_verified_at),
            "nextInspectionDueAt": iso(self.next_inspection_due_at),
            "quarantineReason": self.quarantine_reason,
            "quarantinedAt": iso(self.quarantined_at),
            "blocksExchange": bool(self.blocks_exchange()),
            "blockReason": self.blocks_exchange(),
            "qrToken": self.qr_code.token if self.qr_code else self.equipment_uid,
            "verifyUrl": f"/verify.html?t={self.qr_code.token if self.qr_code else self.equipment_uid}",
            "qrImageUrl": f"/api/equipment/qr/{self.qr_code.token if self.qr_code else self.equipment_uid}.png",
            "createdAt": iso(self.created_at),
            "updatedAt": iso(self.updated_at),
        }
        if include_owner and self.owner:
            data["owner"] = self.owner.public_profile()
        return data


class EquipmentInspectionTemplate(db.Model):
    """Category inspection checklist, scoring weights and validity policy."""

    __tablename__ = "equipment_inspection_templates"

    id = db.Column(db.String(64), primary_key=True)
    category_id = db.Column(db.String(64), db.ForeignKey("categories.id"), nullable=False, unique=True, index=True)
    name = db.Column(db.String(160), nullable=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    tests_json = db.Column(db.Text, nullable=False, default="[]")
    weights_json = db.Column(db.Text, nullable=False, default="{}")
    expected_accessories_json = db.Column(db.Text, nullable=False, default="[]")
    validity_days = db.Column(db.Integer, nullable=False, default=180)
    inspection_mandatory = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    category = db.relationship("Category", lazy="select")

    def tests(self):
        import json

        try:
            rows = json.loads(self.tests_json or "[]")
        except ValueError:
            rows = []
        return rows if isinstance(rows, list) else []

    def weights(self):
        import json

        try:
            weights = json.loads(self.weights_json or "{}")
        except ValueError:
            weights = {}
        merged = dict(DEFAULT_WEIGHTS)
        if isinstance(weights, dict):
            for key, value in weights.items():
                if key in merged:
                    try:
                        merged[key] = max(0.0, float(value))
                    except (TypeError, ValueError):
                        pass
        return merged

    def expected_accessories(self):
        import json

        try:
            rows = json.loads(self.expected_accessories_json or "[]")
        except ValueError:
            rows = []
        return rows if isinstance(rows, list) else []

    def to_client(self):
        return {
            "id": self.id,
            "categoryId": self.category_id,
            "name": self.name,
            "version": self.version,
            "tests": self.tests(),
            "weights": self.weights(),
            "expectedAccessories": self.expected_accessories(),
            "validityDays": self.validity_days,
            "inspectionMandatory": bool(self.inspection_mandatory),
            "updatedAt": iso(self.updated_at),
        }


class EquipmentInspection(db.Model):
    """One inspection workflow for an equipment unit. Results are append-only."""

    __tablename__ = "equipment_inspections"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    template_id = db.Column(db.String(64), db.ForeignKey("equipment_inspection_templates.id"), nullable=True)
    requested_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    technician_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True, index=True)
    status = db.Column(db.String(24), nullable=False, default="REQUESTED", index=True)
    round = db.Column(db.Integer, nullable=False, default=1)
    notes = db.Column(db.Text, nullable=False, default="")
    ai_report_json = db.Column(db.Text, nullable=False, default="{}")
    submitted_at = db.Column(db.DateTime, nullable=True)
    reviewed_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    admin_notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    equipment = db.relationship("EquipmentProfile", back_populates="inspections")
    template = db.relationship("EquipmentInspectionTemplate", lazy="select")
    technician = db.relationship("User", foreign_keys=[technician_id], lazy="select")
    requester = db.relationship("User", foreign_keys=[requested_by], lazy="select")
    results = db.relationship(
        "EquipmentTestResult",
        back_populates="inspection",
        lazy="select",
        order_by="EquipmentTestResult.created_at",
    )

    def to_client(self, include_results=False):
        data = {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "equipmentName": self.equipment.name if self.equipment else "",
            "templateId": self.template_id,
            "requestedBy": self.requested_by,
            "technicianId": self.technician_id,
            "technicianName": self.technician.full_name if self.technician else "",
            "status": self.status,
            "round": self.round,
            "notes": self.notes,
            "submittedAt": iso(self.submitted_at),
            "reviewedBy": self.reviewed_by,
            "reviewedAt": iso(self.reviewed_at),
            "adminNotes": self.admin_notes,
            "createdAt": iso(self.created_at),
            "updatedAt": iso(self.updated_at),
        }
        if include_results:
            data["results"] = [r.to_client() for r in self.results]
        return data


class EquipmentTestResult(db.Model):
    """Append-only result row for one inspection test. Corrections add a new round."""

    __tablename__ = "equipment_test_results"

    id = db.Column(db.String(64), primary_key=True)
    inspection_id = db.Column(db.String(64), db.ForeignKey("equipment_inspections.id"), nullable=False, index=True)
    test_code = db.Column(db.String(80), nullable=False, index=True)
    test_name = db.Column(db.String(200), nullable=False, default="")
    test_type = db.Column(db.String(20), nullable=False, default="PHYSICAL")
    expected_value = db.Column(db.String(255), nullable=False, default="")
    actual_value = db.Column(db.String(255), nullable=False, default="")
    unit = db.Column(db.String(32), nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="NOT_TESTED", index=True)
    is_critical = db.Column(db.Boolean, nullable=False, default=False)
    is_mandatory = db.Column(db.Boolean, nullable=False, default=False)
    evidence_attachment_id = db.Column(db.String(64), db.ForeignKey("equipment_attachments.id"), nullable=True)
    remarks = db.Column(db.Text, nullable=False, default="")
    tested_at = db.Column(db.DateTime, nullable=True)
    instrument_id = db.Column(db.String(64), db.ForeignKey("equipment_instruments.id"), nullable=True)
    instrument_name = db.Column(db.String(160), nullable=False, default="")
    instrument_serial = db.Column(db.String(120), nullable=False, default="")
    calibration_due_at = db.Column(db.DateTime, nullable=True)
    round = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    inspection = db.relationship("EquipmentInspection", back_populates="results")

    def to_client(self):
        return {
            "id": self.id,
            "inspectionId": self.inspection_id,
            "testCode": self.test_code,
            "testName": self.test_name,
            "testType": self.test_type,
            "expectedValue": self.expected_value,
            "actualValue": self.actual_value,
            "unit": self.unit,
            "status": self.status,
            "isCritical": bool(self.is_critical),
            "isMandatory": bool(self.is_mandatory),
            "evidenceAttachmentId": self.evidence_attachment_id,
            "remarks": self.remarks,
            "testedAt": iso(self.tested_at),
            "instrumentId": self.instrument_id,
            "instrumentName": self.instrument_name,
            "instrumentSerial": self.instrument_serial,
            "calibrationDueAt": iso(self.calibration_due_at),
            "round": self.round,
            "createdBy": self.created_by,
            "createdAt": iso(self.created_at),
        }


class EquipmentTechnician(db.Model):
    """Professional profile of a TECHNICIAN user. Separate from seller verification."""

    __tablename__ = "equipment_technicians"

    id = db.Column(db.String(64), primary_key=True)
    user_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, unique=True, index=True)
    qualification = db.Column(db.String(255), nullable=False, default="")
    certification_body = db.Column(db.String(200), nullable=False, default="")
    license_number = db.Column(db.String(120), nullable=False, default="")
    years_experience = db.Column(db.Integer, nullable=False, default=0)
    specializations = db.Column(db.String(255), nullable=False, default="")
    service_area = db.Column(db.String(160), nullable=False, default="")
    bio = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="UNVERIFIED", index=True)
    reviewed_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    admin_notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = db.relationship("User", foreign_keys=[user_id], lazy="select")
    documents = db.relationship(
        "EquipmentTechnicianDocument", back_populates="technician", lazy="select", order_by="EquipmentTechnicianDocument.uploaded_at.desc()"
    )

    def docs_client(self):
        return [
            {
                "id": d.id,
                "docType": d.doc_type,
                "originalName": d.original_name,
                "note": d.note,
                "url": f"/api/equipment/technician/documents/{d.id}",
                "uploadedAt": iso(d.uploaded_at),
            }
            for d in self.documents
        ]

    def to_client(self, include_user=False):
        data = {
            "id": self.id,
            "userId": self.user_id,
            "qualification": self.qualification,
            "certificationBody": self.certification_body,
            "licenseNumber": self.license_number,
            "yearsExperience": self.years_experience,
            "specializations": self.specializations,
            "serviceArea": self.service_area,
            "bio": self.bio,
            "status": self.status,
            "adminNotes": self.admin_notes,
            "reviewedAt": iso(self.reviewed_at),
            "isVerified": self.status == "VERIFIED",
            "documents": self.docs_client(),
            "createdAt": iso(self.created_at),
        }
        if include_user and self.user:
            data["user"] = self.user.public_profile()
            data["userEmail"] = self.user.email
        return data


class EquipmentTechnicianDocument(db.Model):
    __tablename__ = "equipment_technician_documents"

    id = db.Column(db.String(64), primary_key=True)
    technician_id = db.Column(db.String(64), db.ForeignKey("equipment_technicians.id"), nullable=False, index=True)
    doc_type = db.Column(db.String(40), nullable=False, default="OTHER")
    doc_path = db.Column(db.String(400), nullable=False)
    original_name = db.Column(db.String(200), nullable=False, default="")
    mime = db.Column(db.String(80), nullable=False, default="")
    size = db.Column(db.Integer, nullable=False, default=0)
    note = db.Column(db.Text, nullable=False, default="")
    uploaded_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    technician = db.relationship("EquipmentTechnician", back_populates="documents")


class EquipmentAttachment(db.Model):
    """Private file stored under uploads/equipment. Served only to authorised users."""

    __tablename__ = "equipment_attachments"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    inspection_id = db.Column(db.String(64), db.ForeignKey("equipment_inspections.id"), nullable=True, index=True)
    uploaded_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    kind = db.Column(db.String(32), nullable=False, default="EVIDENCE")
    path = db.Column(db.String(400), nullable=False)
    original_name = db.Column(db.String(200), nullable=False, default="")
    mime = db.Column(db.String(80), nullable=False, default="")
    size = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_client(self):
        return {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "inspectionId": self.inspection_id,
            "uploadedBy": self.uploaded_by,
            "kind": self.kind,
            "originalName": self.original_name,
            "mime": self.mime,
            "size": self.size,
            "url": f"/api/equipment/attachments/{self.id}",
            "createdAt": iso(self.created_at),
        }


class EquipmentMaintenance(db.Model):
    """Chronological, append-only service history."""

    __tablename__ = "equipment_maintenance"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    event_type = db.Column(db.String(24), nullable=False, default="SERVICE")
    service_date = db.Column(db.Date, nullable=True)
    provider = db.Column(db.String(200), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    components_replaced = db.Column(db.Text, nullable=False, default="")
    report_attachment_id = db.Column(db.String(64), db.ForeignKey("equipment_attachments.id"), nullable=True)
    recorded_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    recorded_role = db.Column(db.String(24), nullable=False, default="OWNER")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    equipment = db.relationship("EquipmentProfile", back_populates="maintenance")

    def to_client(self):
        return {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "eventType": self.event_type,
            "serviceDate": iso(self.service_date),
            "provider": self.provider,
            "description": self.description,
            "componentsReplaced": self.components_replaced,
            "reportAttachmentId": self.report_attachment_id,
            "recordedBy": self.recorded_by,
            "recordedRole": self.recorded_role,
            "createdAt": iso(self.created_at),
        }


class EquipmentCertificate(db.Model):
    __tablename__ = "equipment_certificates"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    inspection_id = db.Column(db.String(64), db.ForeignKey("equipment_inspections.id"), nullable=True)
    cert_type = db.Column(db.String(40), nullable=False, default="INSPECTION_REPORT")
    title = db.Column(db.String(200), nullable=False, default="")
    file_attachment_id = db.Column(db.String(64), db.ForeignKey("equipment_attachments.id"), nullable=True)
    issued_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    issued_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def to_client(self):
        return {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "inspectionId": self.inspection_id,
            "certType": self.cert_type,
            "title": self.title,
            "fileAttachmentId": self.file_attachment_id,
            "issuedBy": self.issued_by,
            "issuedAt": iso(self.issued_at),
        }


class EquipmentQrCode(db.Model):
    """Secure random token that resolves to the public equipment verification page."""

    __tablename__ = "equipment_qr_codes"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, unique=True, index=True)
    token = db.Column(db.String(80), nullable=False, unique=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    equipment = db.relationship("EquipmentProfile", back_populates="qr_code")


class EquipmentSafetyAlert(db.Model):
    """Administrator-verified manufacturer recall or model safety alert."""

    __tablename__ = "equipment_safety_alerts"

    id = db.Column(db.String(64), primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    manufacturer = db.Column(db.String(160), nullable=False, default="")
    model_pattern = db.Column(db.String(160), nullable=False, default="")
    serial_start = db.Column(db.String(120), nullable=False, default="")
    serial_end = db.Column(db.String(120), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    source_name = db.Column(db.String(200), nullable=False, default="")
    source_url = db.Column(db.String(400), nullable=False, default="")
    publication_date = db.Column(db.Date, nullable=True)
    severity = db.Column(db.String(16), nullable=False, default="WARNING")
    status = db.Column(db.String(16), nullable=False, default="DRAFT", index=True)
    created_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    verified_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        return {
            "id": self.id,
            "title": self.title,
            "manufacturer": self.manufacturer,
            "modelPattern": self.model_pattern,
            "serialStart": self.serial_start,
            "serialEnd": self.serial_end,
            "description": self.description,
            "sourceName": self.source_name,
            "sourceUrl": self.source_url,
            "publicationDate": iso(self.publication_date),
            "severity": self.severity,
            "status": self.status,
            "verifiedBy": self.verified_by,
            "verifiedAt": iso(self.verified_at),
            "createdAt": iso(self.created_at),
        }


class EquipmentReliabilityScore(db.Model):
    """Score history. Each calculation is kept for audit."""

    __tablename__ = "equipment_reliability_scores"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    inspection_id = db.Column(db.String(64), db.ForeignKey("equipment_inspections.id"), nullable=True, index=True)
    score = db.Column(db.Float, nullable=False)
    breakdown_json = db.Column(db.Text, nullable=False, default="{}")
    verification_level = db.Column(db.String(32), nullable=False, default="UNVERIFIED")
    calculated_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        import json

        try:
            breakdown = json.loads(self.breakdown_json or "{}")
        except ValueError:
            breakdown = {}
        return {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "inspectionId": self.inspection_id,
            "score": round(self.score, 1),
            "breakdown": breakdown,
            "verificationLevel": self.verification_level,
            "calculatedAt": iso(self.calculated_at),
        }


class EquipmentQuarantineEvent(db.Model):
    """Auditable quarantine record. Released only by an administrator workflow."""

    __tablename__ = "equipment_quarantine_events"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    inspection_id = db.Column(db.String(64), db.ForeignKey("equipment_inspections.id"), nullable=True)
    failed_test_code = db.Column(db.String(80), nullable=False, default="")
    reason = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="ACTIVE", index=True)
    triggered_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    corrective_action = db.Column(db.Text, nullable=False, default="")
    released_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    release_note = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    released_at = db.Column(db.DateTime, nullable=True)

    def to_client(self):
        return {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "inspectionId": self.inspection_id,
            "failedTestCode": self.failed_test_code,
            "reason": self.reason,
            "status": self.status,
            "triggeredBy": self.triggered_by,
            "correctiveAction": self.corrective_action,
            "releasedBy": self.released_by,
            "releaseNote": self.release_note,
            "createdAt": iso(self.created_at),
            "releasedAt": iso(self.released_at),
        }


class EquipmentInstrument(db.Model):
    """Test instrument used for operational measurements."""

    __tablename__ = "equipment_instruments"

    id = db.Column(db.String(64), primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    instrument_type = db.Column(db.String(120), nullable=False, default="")
    serial_number = db.Column(db.String(120), nullable=False, default="")
    calibration_due_at = db.Column(db.DateTime, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    calibrations = db.relationship(
        "EquipmentInstrumentCalibration", back_populates="instrument", lazy="select", order_by="EquipmentInstrumentCalibration.calibrated_at.desc()"
    )

    def calibration_valid(self):
        from .user import utcnow as _now

        return bool(self.calibration_due_at and self.calibration_due_at >= _now())

    def to_client(self):
        return {
            "id": self.id,
            "name": self.name,
            "instrumentType": self.instrument_type,
            "serialNumber": self.serial_number,
            "calibrationDueAt": iso(self.calibration_due_at),
            "calibrationValid": self.calibration_valid(),
            "isActive": bool(self.is_active),
            "calibrations": [c.to_client() for c in self.calibrations],
        }


class EquipmentInstrumentCalibration(db.Model):
    __tablename__ = "equipment_instrument_calibrations"

    id = db.Column(db.String(64), primary_key=True)
    instrument_id = db.Column(db.String(64), db.ForeignKey("equipment_instruments.id"), nullable=False, index=True)
    calibrated_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    calibration_due_at = db.Column(db.DateTime, nullable=False)
    provider = db.Column(db.String(200), nullable=False, default="")
    certificate_attachment_id = db.Column(db.String(64), nullable=True)
    notes = db.Column(db.Text, nullable=False, default="")
    recorded_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    instrument = db.relationship("EquipmentInstrument", back_populates="calibrations")

    def to_client(self):
        return {
            "id": self.id,
            "instrumentId": self.instrument_id,
            "calibratedAt": iso(self.calibrated_at),
            "calibrationDueAt": iso(self.calibration_due_at),
            "provider": self.provider,
            "notes": self.notes,
            "recordedBy": self.recorded_by,
            "createdAt": iso(self.created_at),
        }


class EquipmentAiScan(db.Model):
    """AI-assisted visual inspection report. Always marked as needing human review."""

    __tablename__ = "equipment_ai_scans"

    id = db.Column(db.String(64), primary_key=True)
    equipment_id = db.Column(db.String(64), db.ForeignKey("equipment_profiles.id"), nullable=False, index=True)
    inspection_id = db.Column(db.String(64), db.ForeignKey("equipment_inspections.id"), nullable=True)
    requested_by = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(16), nullable=False, default="COMPLETED")
    report_json = db.Column(db.Text, nullable=False, default="{}")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    def to_client(self):
        import json

        try:
            report = json.loads(self.report_json or "{}")
        except ValueError:
            report = {}
        return {
            "id": self.id,
            "equipmentId": self.equipment_id,
            "inspectionId": self.inspection_id,
            "requestedBy": self.requested_by,
            "status": self.status,
            "report": report,
            "createdAt": iso(self.created_at),
        }
