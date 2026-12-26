"""Community services: saved-search alerts and shared filter matching."""

from sqlalchemy import func, or_, select

from ..extensions import db
from ..models import EquipmentRequest, Listing, Notification, SavedSearch, User
from .alerts import notify


def _truthy(value):
    return value in (True, "true", "True", "1", 1)


def _to_float(value):
    try:
        if value in (None, ""):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def listing_matches_filters(listing, filters, seller=None):
    """Check whether an ACTIVE listing fits a saved set of browse filters."""
    filters = filters or {}
    q = str(filters.get("q") or "").strip().lower()
    if q:
        haystack = f"{listing.title} {listing.brand} {listing.description}".lower()
        if q not in haystack:
            return False
    if filters.get("categoryId") and listing.category_id != filters["categoryId"]:
        return False
    if filters.get("state") and listing.state != filters["state"]:
        return False
    if filters.get("city") and listing.city != filters["city"]:
        return False
    pricing = filters.get("pricing") or "all"
    if pricing == "free" and not listing.is_free:
        return False
    if pricing == "paid" and listing.is_free:
        return False
    min_price = _to_float(filters.get("minPrice"))
    if min_price is not None and float(listing.price or 0) < min_price:
        return False
    max_price = _to_float(filters.get("maxPrice"))
    if max_price is not None and float(listing.price or 0) > max_price:
        return False
    if filters.get("condition") and listing.condition != filters["condition"]:
        return False
    if _truthy(filters.get("verifiedOnly")):
        if seller is None:
            seller = db.session.get(User, listing.seller_id)
        if not seller or not seller.is_verified:
            return False
    return True


def notify_saved_search_matches(listing_id):
    """Notify owners of saved searches when a new ACTIVE listing matches their filters."""
    listing = db.session.get(Listing, listing_id)
    if not listing or listing.status != "ACTIVE":
        return {"notified": 0}
    seller = db.session.get(User, listing.seller_id)
    searches = db.session.execute(
        select(SavedSearch).where(SavedSearch.alerts_enabled.is_(True))
    ).scalars().all()
    notified = 0
    for search in searches:
        if search.user_id == listing.seller_id:
            continue
        client = search.to_client()
        if not listing_matches_filters(listing, client["filters"], seller=seller):
            continue
        # Skip users who already have a live request on this listing.
        has_request = db.session.execute(
            select(EquipmentRequest.id)
            .where(EquipmentRequest.listing_id == listing.id)
            .where(EquipmentRequest.recipient_id == search.user_id)
            .where(EquipmentRequest.status.in_(("PENDING", "ACCEPTED")))
        ).scalar_one_or_none()
        if has_request:
            continue
        title = f"Saved search match: {search.name}"
        # Deduplicate repeated alerts for the same listing and search.
        duplicate = db.session.execute(
            select(Notification.id)
            .where(Notification.user_id == search.user_id)
            .where(Notification.type == "SAVED_SEARCH_MATCH")
            .where(Notification.title == title)
            .where(func.lower(Notification.message).like(f"%{listing.title.lower()}%"))
        ).scalar_one_or_none()
        if duplicate:
            continue
        notify(
            search.user_id,
            "SAVED_SEARCH_MATCH",
            title,
            f'New listing matches your saved search: "{listing.title}" in {listing.city}, {listing.state}.',
            "browse",
        )
        notified += 1
    if notified:
        db.session.commit()
    return {"notified": notified}
