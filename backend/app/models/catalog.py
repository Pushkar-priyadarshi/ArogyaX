"""Equipment catalogue: categories, listings and listing images."""

from ..extensions import db
from .user import utcnow

CONDITIONS = ("New", "Like New", "Good", "Fair")
LISTING_STATUSES = ("PENDING", "ACTIVE", "REJECTED", "COMPLETED", "UNAVAILABLE")


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.String(64), primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    icon = db.Column(db.String(40), nullable=False, default="other")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    listings = db.relationship("Listing", back_populates="category", lazy="select")

    def to_client(self):
        return {
            "id": self.id,
            "name": self.name,
            "slug": self.slug,
            "description": self.description,
            "icon": self.icon,
            "isActive": bool(self.is_active),
        }


class Listing(db.Model):
    __tablename__ = "listings"

    id = db.Column(db.String(64), primary_key=True)
    listing_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    seller_id = db.Column(db.String(64), db.ForeignKey("users.id"), nullable=False, index=True)
    category_id = db.Column(db.String(64), db.ForeignKey("categories.id"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    brand = db.Column(db.String(120), nullable=False, default="Unbranded")
    description = db.Column(db.Text, nullable=False, default="")
    condition = db.Column(db.Enum(*CONDITIONS, name="equipment_condition"), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    is_free = db.Column(db.Boolean, nullable=False, default=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    city = db.Column(db.String(80), nullable=False, index=True)
    state = db.Column(db.String(80), nullable=False, index=True)
    pincode = db.Column(db.String(10), nullable=False, default="")
    handover_preference = db.Column(
        db.Enum("PICKUP", "DELIVERY", "EITHER", name="handover_preference"),
        nullable=False,
        default="EITHER",
    )
    status = db.Column(db.Enum(*LISTING_STATUSES, name="listing_status"), nullable=False, default="PENDING", index=True)
    rejection_reason = db.Column(db.Text, nullable=False, default="")
    views = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    seller = db.relationship("User", back_populates="listings")
    category = db.relationship("Category", back_populates="listings")
    images = db.relationship(
        "ListingImage",
        back_populates="listing",
        cascade="all, delete-orphan",
        order_by="ListingImage.position",
        lazy="select",
    )

    def to_client(self, include_seller=True):
        data = {
            "id": self.id,
            "listingCode": self.listing_code,
            "sellerId": self.seller_id,
            "categoryId": self.category_id,
            "categoryName": self.category.name if self.category else "",
            "title": self.title,
            "brand": self.brand,
            "description": self.description,
            "condition": self.condition,
            "price": float(self.price or 0),
            "isFree": bool(self.is_free),
            "quantity": self.quantity,
            "city": self.city,
            "state": self.state,
            "pincode": self.pincode,
            "pickupOrDelivery": self.handover_preference,
            "status": self.status,
            "rejectionReason": self.rejection_reason,
            "views": self.views,
            "createdAt": self.created_at.isoformat() if self.created_at else None,
            "images": [img.to_client() for img in self.images],
        }
        if include_seller and self.seller:
            data["seller"] = self.seller.public_profile()
        # Public equipment reliability summary (never private documents or personal data).
        try:
            from .reliability import EquipmentProfile

            profile = db.session.execute(
                db.select(EquipmentProfile).where(EquipmentProfile.listing_id == self.id)
            ).scalar_one_or_none()
            data["equipment"] = profile.public_summary() if profile else None
        except Exception:  # noqa: BLE001 - listing must still render if reliability lookup fails
            data["equipment"] = None
        return data


class ListingImage(db.Model):
    __tablename__ = "listing_images"

    id = db.Column(db.String(64), primary_key=True)
    listing_id = db.Column(db.String(64), db.ForeignKey("listings.id"), nullable=False, index=True)
    image_path = db.Column(db.String(400), nullable=False)
    is_cover = db.Column(db.Boolean, nullable=False, default=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    listing = db.relationship("Listing", back_populates="images")

    def to_client(self):
        return {
            "id": self.id,
            "imageUrl": f"/api/uploads/{self.image_path}",
            "isCover": bool(self.is_cover),
        }
