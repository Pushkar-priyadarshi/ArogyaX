"""Server-side domain validation, mirroring the frontend rules engine."""

import re

PROHIBITED_TERMS = [
    "tablet", "capsule", "syrup", "medicine", "antibiotic", "insulin",
    "injection", "syringe", "needle", "bandage", "gauze", "gloves",
    "saline", "iv fluid", "consumable", "ointment", "drops", "paracetamol",
]

VALID_CONDITIONS = ("New", "Like New", "Good", "Fair")
VALID_HANDOVER = ("PICKUP", "DELIVERY", "EITHER")
ACCOUNT_TYPES = ("INDIVIDUAL", "ORGANISATION", "NGO")


def detect_prohibited_medicine(text):
    lower = (text or "").lower()
    for term in PROHIBITED_TERMS:
        if re.search(rf"\b{re.escape(term)}s?\b", lower):
            return term
    return None


def clean_str(value, limit=200):
    return (value or "").strip()[:limit]


def validate_listing_payload(data):
    """Return (cleaned_payload, error_message)."""
    if not isinstance(data, dict):
        return None, "Invalid listing payload."

    title = clean_str(data.get("title"), 180)
    description = clean_str(data.get("description"), 4000)
    if not title or not description:
        return None, "Title and description are required."

    prohibited = detect_prohibited_medicine(f"{title} {description} {clean_str(data.get('brand'), 120)}")
    if prohibited:
        return None, (
            f'Blocked term "{prohibited}": medicines and consumables cannot be listed '
            "under the Drugs and Cosmetics Act, 1940 & Medical Devices Rules, 2017."
        )

    category_id = clean_str(data.get("categoryId"), 64)
    if not category_id:
        return None, "An equipment category is required."

    raw_condition = str(data.get("condition") or "").strip()
    condition_lookup = {c.upper(): c for c in VALID_CONDITIONS}
    condition_lookup["LIKE_NEW"] = "Like New"
    condition = condition_lookup.get(raw_condition.upper(), raw_condition)
    if condition not in VALID_CONDITIONS:
        return None, "Invalid equipment condition."

    is_free = bool(data.get("isFree"))
    try:
        price = 0 if is_free else max(0.0, float(data.get("price") or 0))
    except (TypeError, ValueError):
        return None, "Invalid price."
    if not is_free and price <= 0:
        return None, "Provide a price above zero or mark the listing as a free donation."

    try:
        quantity = int(data.get("quantity") or 1)
    except (TypeError, ValueError):
        return None, "Invalid quantity."
    if quantity < 1:
        return None, "Quantity must be at least 1."

    city = clean_str(data.get("city"), 80)
    state = clean_str(data.get("state"), 80)
    if not city or not state:
        return None, "City and state are required."

    handover = str(data.get("pickupOrDelivery") or data.get("handoverPreference") or "EITHER").upper()
    if handover not in VALID_HANDOVER:
        return None, "Invalid handover preference."

    return {
        "title": title,
        "description": description,
        "brand": clean_str(data.get("brand"), 120) or "Unbranded",
        "categoryId": category_id,
        "condition": condition,
        "isFree": is_free,
        "price": price,
        "quantity": quantity,
        "city": city,
        "state": state,
        "pincode": clean_str(data.get("pincode"), 10),
        "handover": handover,
    }, None


def validate_registration(data):
    """Return (cleaned_payload, error_message)."""
    if not isinstance(data, dict):
        return None, "Invalid registration payload."

    name = clean_str(data.get("name"), 120)
    email = clean_str(data.get("email"), 190).lower()
    mobile = clean_str(data.get("mobile"), 24)
    city = clean_str(data.get("city"), 80)
    state = clean_str(data.get("state"), 80)
    password = data.get("password") or ""
    user_type = str(data.get("userType") or "INDIVIDUAL").upper()

    if not name or not email or not mobile or not city or not state:
        return None, "All profile fields (name, email, mobile, city, state) are required."
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return None, "Please provide a valid email address."
    if len(password) < 6:
        return None, "Password must be at least 6 characters."
    if not data.get("acceptedTerms"):
        return None, "You must accept the platform terms and equipment safety policy."
    if user_type not in ACCOUNT_TYPES:
        return None, "Invalid account type."

    return {
        "name": name,
        "email": email,
        "mobile": mobile,
        "city": city,
        "state": state,
        "password": password,
        "userType": user_type,
        "organisationName": clean_str(data.get("organisationName"), 160),
        "address": clean_str(data.get("address"), 255),
        "pincode": clean_str(data.get("pincode"), 10),
    }, None
