"""Gemini-powered platform chatbot (EN/HI). Backend-only LLM access; no arbitrary SQL.

The model may only call the whitelisted functions in TOOL_REGISTRY (safe SQLAlchemy queries).
If GEMINI_API_KEY is missing the endpoint reports unavailability honestly - never simulated replies.
Medical advice is refused.
"""

import os
import re

from ...extensions import db
from ...models import ChatMessage, Listing
from ...utils.security import new_id
from .listing_assistant import gemini_client

CHAT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
HISTORY_WINDOW = 10

MEDICAL_PATTERNS = [
    r"\b(diagnos\w*|prescri\w*|treatment|therapy|dose|dosage|medic(in)?e|tablet|syrup|injection)\b",
    r"(kya\s+ye\s+bimari|ilaj|dawa)",
]

SYSTEM_INSTRUCTION = (
    "You are ArogyaX Assist, a support chatbot for ArogyaX, an Indian platform where people donate, "
    "sell and request second-hand medical equipment (wheelchairs, hospital beds, oxygen concentrators, etc.). "
    "Answer in the user's language (English or Hindi). Be warm, concise and practical. "
    "You can call tools to search real listings and explain how the platform works "
    "(equipment requests, messaging after a request is accepted, admin moderation, wishlist, match alerts). "
    "STRICT RULES: Never give medical advice, diagnoses, treatment or dosage guidance - tell the user to consult "
    "a qualified doctor. Never invent listings, prices or availability - only report what the tools return, and say "
    "clearly when nothing was found. Never claim to perform actions you cannot (payments, delivery). "
    "Do not discuss topics unrelated to ArogyaX."
)

TOOL_REGISTRY = {}


def _tool(fn):
    TOOL_REGISTRY[fn.__name__] = fn
    return fn


@_tool
def search_listings(query: str = "", category: str = "", state: str = "", max_price: float = -1, limit: int = 5) -> dict:
    """Search real ACTIVE listings. category may be a category name fragment; state an Indian state name."""
    stmt = db.select(Listing).where(Listing.status == "ACTIVE")
    if category:
        from ...models import Category

        cats = db.session.execute(db.select(Category)).scalars().all()
        from rapidfuzz import fuzz

        best = max(cats, key=lambda c: fuzz.ratio(category.lower(), c.name.lower()), default=None)
        if best and fuzz.ratio(category.lower(), best.name.lower()) >= 55:
            stmt = stmt.where(Listing.category_id == best.id)
    if state:
        stmt = stmt.where(Listing.state.ilike(f"%{state.strip()}%"))
    if query:
        like = f"%{query.strip()}%"
        stmt = stmt.where(Listing.title.ilike(like) | Listing.description.ilike(like) | Listing.brand.ilike(like))
    if max_price and max_price >= 0:
        stmt = stmt.where(Listing.price <= float(max_price))
    stmt = stmt.order_by(Listing.created_at.desc()).limit(max(1, min(int(limit), 10)))
    rows = db.session.execute(stmt).scalars().all()
    if not rows:
        return {"found": 0, "listings": [], "note": "No matching active listings right now."}
    return {
        "found": len(rows),
        "listings": [
            {"id": l.id, "title": l.title, "brand": l.brand, "condition": l.condition,
             "price": float(l.price or 0), "isFree": bool(l.is_free),
             "location": f"{l.city}, {l.state}", "views": l.views}
            for l in rows
        ],
    }


@_tool
def get_listing(listing_id: str = "") -> dict:
    """Fetch details of one listing by its id."""
    listing = db.session.get(Listing, (listing_id or "").strip())
    if not listing or listing.status != "ACTIVE":
        return {"found": False, "note": "Listing not found or not active."}
    return {"found": True, "listing": {**listing.to_client(), "description": listing.description}}


@_tool
def platform_help(topic: str = "") -> dict:
    """Explain how ArogyaX works. topic examples: request, messaging, selling, moderation, alerts, wishlist."""
    guides = {
        "request": "To receive equipment: open a listing, choose Request, fill the requirement form and submit. The seller reviews it; if accepted you both get a conversation to arrange handover.",
        "messaging": "Messaging opens after your equipment request is accepted (or immediately for the listing's seller). Chat stays inside ArogyaX for safety.",
        "selling": "To donate or sell: click Donate / Post in the portal, add a listing with photos, price (or mark free) and handover preference. Admins review listings before they go live.",
        "moderation": "Every listing is reviewed by admins. Medicines and consumables are prohibited. Suspicious listings can be reported by any user.",
        "alerts": "Recipients can save preferences (categories, budget, location). ArogyaX sends a notification when a new listing is a strong match. Alerts can be turned off in preferences.",
        "wishlist": "Tap the heart on any listing to save it to your wishlist for later.",
    }
    if topic and topic.lower() in guides:
        return {"topic": topic.lower(), "answer": guides[topic.lower()]}
    return {"topic": "general", "answer": " ".join(guides.values())}


TOOL_DECLARATIONS = [
    {
        "name": "search_listings",
        "description": "Search real active equipment listings by keyword, category name, state and max price.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "keyword to match title/description/brand"},
                "category": {"type": "string", "description": "category name e.g. wheelchair"},
                "state": {"type": "string", "description": "Indian state name"},
                "max_price": {"type": "number", "description": "maximum price in INR, -1 for any"},
                "limit": {"type": "integer", "description": "max results (1-10)"},
            },
        },
    },
    {
        "name": "get_listing",
        "description": "Get full details of one listing by id.",
        "parameters": {"type": "object", "properties": {"listing_id": {"type": "string"}}},
    },
    {
        "name": "platform_help",
        "description": "Explain how ArogyaX works: request, messaging, selling, moderation, alerts, wishlist.",
        "parameters": {"type": "object", "properties": {"topic": {"type": "string"}}},
    },
]


def _is_medical(text):
    lowered = (text or "").lower()
    return any(re.search(pattern, lowered, re.IGNORECASE) for pattern in MEDICAL_PATTERNS)


MEDICAL_REFUSAL = (
    "I can't help with medical advice, diagnoses, medicines or treatment - please consult a qualified doctor. "
    "मैं चिकित्सा सलाह नहीं दे सकता/सकती - कृपया किसी योग्य डॉक्टर से मिलें। "
    "I can still help you find equipment on ArogyaX."
)


def _history(session_id):
    rows = db.session.execute(
        db.select(ChatMessage)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(HISTORY_WINDOW)
    ).scalars().all()
    return list(reversed(rows))


def chat(message, user_id, session_id, language="en"):
    """Handle one chat turn. Honest unavailability; whitelist-only tools; history persisted."""
    message = (message or "").strip()[:1000]
    if not message:
        return {"ok": False, "error": "Message is required.", "status": 400}

    if _is_medical(message):
        reply = MEDICAL_REFUSAL
        _persist(session_id, user_id, language, message, reply, [])
        return {"ok": True, "reply": reply, "model": "safety-guard", "toolCalls": [], "language": language}

    client, client_error = gemini_client()
    if client is None:
        return {
            "ok": False,
            "error": client_error,
            "status": 503,
            "reply": None,
            "note": "Chatbot is not available until GEMINI_API_KEY is configured in the backend .env. No simulated responses are returned.",
        }

    try:
        from google.genai import types

        contents = []
        for row in _history(session_id):
            contents.append(types.Content(role=row.role, parts=[types.Part.from_text(text=row.content)]))
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=message)]))

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**decl) for decl in TOOL_DECLARATIONS])],
            temperature=0.4,
        )

        tool_calls = []
        reply_text = ""
        response = client.models.generate_content(model=CHAT_MODEL, contents=contents, config=config)
        for _round in range(4):
            calls = list(response.function_calls or [])
            if not calls:
                reply_text = response.text or ""
                break
            contents.append(response.candidates[0].content)
            tool_parts = []
            for call in calls:
                name = call.name
                args = dict(call.args or {})
                tool_calls.append({"name": name, "args": args})
                fn = TOOL_REGISTRY.get(name)
                if fn is None:
                    result = {"error": f"Unknown tool {name}"}
                else:
                    try:
                        result = fn(**args)
                    except TypeError:
                        known = {k: v for k, v in args.items() if k in fn.__code__.co_varnames}
                        result = fn(**known)
                    except Exception as exc:
                        result = {"error": str(exc)[:200]}
                import json

                tool_parts.append(types.Part.from_text(text=json.dumps({"tool": name, "result": result})))
            contents.append(types.Content(role="user", parts=tool_parts))
            response = client.models.generate_content(model=CHAT_MODEL, contents=contents, config=config)
        else:
            reply_text = response.text or reply_text

        reply_text = (reply_text or "I could not answer that - please rephrase.").strip()
        listing_ids = _extract_listing_ids(tool_calls)
        _persist(session_id, user_id, language, message, reply_text, listing_ids)
        return {"ok": True, "reply": reply_text, "model": CHAT_MODEL, "toolCalls": tool_calls, "language": language}
    except Exception as exc:
        return {
            "ok": False,
            "error": f"Gemini request failed: {str(exc)[:200]}",
            "status": 502,
            "reply": None,
        }


def _extract_listing_ids(tool_calls):
    ids = []
    for call in tool_calls:
        args = call.get("args") or {}
        for key in ("listing_id", "listingId"):
            value = args.get(key)
            if value:
                ids.append(str(value))
    return ids[:20]


def _persist(session_id, user_id, language, message, reply, listing_ids):
    db.session.add(
        ChatMessage(
            id=new_id("chat"), session_id=session_id or "anon", user_id=user_id or "",
            role="user", content=message, language=language,
        )
    )
    db.session.add(
        ChatMessage(
            id=new_id("chat"), session_id=session_id or "anon", user_id=user_id or "",
            role="assistant", content=reply, language=language,
            listing_ids=",".join(listing_ids or []),
        )
    )
    db.session.commit()


def history(session_id, limit=50):
    rows = db.session.execute(
        db.select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at)
    ).scalars().all()
    return [row.to_client() for row in rows[-limit:]]


def clear_history(session_id):
    rows = db.session.execute(
        db.select(ChatMessage).where(ChatMessage.session_id == session_id)
    ).scalars().all()
    for row in rows:
        db.session.delete(row)
    db.session.commit()
    return len(rows)
