"""AI Listing Assistant: OpenCV quality analysis, optional YOLO detection, optional Gemini VLM.

Never invents brands or damage. When Gemini/YOLO are unavailable the response says so explicitly
instead of simulating AI output. Drafts are returned to the seller - listings are never auto-published.
"""

import json
import os
import secrets
from pathlib import Path

from flask import current_app

from ...extensions import db
from ...models import AiAnalysis, Category, Listing, ListingImage
from ...routes.listings import validate_image_file
from ...utils.security import new_id
from ...utils.validation import detect_prohibited_medicine

GEMINI_IMAGE_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")


def gemini_client():
    """Return (client, model) or (None, error-string). Reads key from app config / env only."""
    import os

    from flask import current_app

    api_key = current_app.config.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY", "")
    if not api_key or api_key == "your_api_key_here":
        return None, "GEMINI_API_KEY is not configured. Copy .env.example to .env and set a real key."
    try:
        from google import genai

        return genai.Client(api_key=api_key), ""
    except Exception as exc:
        return None, f"google-genai unavailable: {exc}"


def analyze_image(file_storage, seller_id, context=None):
    """Save the upload, run OpenCV quality checks, optional YOLO + Gemini VLM. Honest draft output."""
    context = context or {}
    ctx_title = (context.get("title") or "").strip()[:120]
    ctx_brand = (context.get("brand") or "").strip()[:80]
    ctx_condition = (context.get("condition") or "").strip()[:40]
    ctx_notes = (context.get("notes") or "").strip()[:400]
    ctx_category_id = (context.get("categoryId") or "").strip()
    ctx_category = db.session.get(Category, ctx_category_id) if ctx_category_id else None
    ctx_category_name = ctx_category.name if ctx_category else ""
    mime, error = validate_image_file(file_storage)
    if error:
        return {"ok": False, "error": error, "status": 400}
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime]
    safe_name = f"{secrets.token_hex(12)}{ext}"
    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / "listings"
    target_dir.mkdir(parents=True, exist_ok=True)
    file_storage.save(target_dir / safe_name)
    saved = {"filename": f"listings/{safe_name}", "path": str(target_dir / safe_name)}

    metrics = {}
    warnings = []
    try:
        import cv2

        image = cv2.imread(saved["path"])
        if image is not None:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            metrics["width"] = int(gray.shape[1])
            metrics["height"] = int(gray.shape[0])
            metrics["sharpness"] = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1)
            metrics["brightness"] = round(float(gray.mean()), 1)
            metrics["isBlurry"] = metrics["sharpness"] < 60.0
            metrics["isTooDark"] = metrics["brightness"] < 60.0
            metrics["isOverexposed"] = metrics["brightness"] > 210.0
    except ImportError:
        warnings.append("OpenCV is not installed; photo sharpness/brightness checks were skipped.")

    if metrics.get("width") and (metrics["width"] < 400 or metrics["height"] < 300):
        warnings.append("Low image resolution (<400x300) - upload a clearer photo for better visibility.")
    if metrics.get("isBlurry"):
        warnings.append("The photo looks blurry - retake it in good light for faster approval.")
    if metrics.get("isTooDark"):
        warnings.append("The photo is dark - brighter images get more requests.")
    if metrics.get("isOverexposed"):
        warnings.append("The photo looks overexposed - avoid direct flash at close range.")

    duplicate_match = _check_duplicate_phash(saved["path"])
    if duplicate_match:
        warnings.append(
            f"This image is visually similar to an existing listing ({duplicate_match['listingId']}). "
            "Upload original photos of your item."
        )

    detection = {"available": False, "labels": [], "reason": "YOLO equipment model not installed on this server."}
    try:
        from ultralytics import YOLO

        model_path = _yolo_model_path()
        if model_path:
            model = YOLO(model_path)
            preds = model.predict(saved["path"], verbose=False)[0]
            labels = [
                {"label": model.names[int(c)], "confidence": round(float(p), 2)}
                for c, p in zip(preds.boxes.cls, preds.boxes.conf)
                if float(p) >= 0.35
            ]
            detection = {"available": True, "labels": labels, "reason": ""}
        else:
            detection["reason"] = "No trained equipment YOLO weights found (ai_models/equipment_yolo.pt). Detection skipped - not simulated."
    except Exception as exc:
        detection["reason"] = f"YOLO unavailable: {str(exc)[:200]}"

    vlm = {"available": False, "suggestedTitle": "", "suggestedDescription": "", "damage": "", "reason": ""}
    client, client_error = gemini_client()
    if client is None:
        vlm["reason"] = client_error
    else:
        vlm = _gemini_vision(client, saved["path"], {
            "title": ctx_title,
            "brand": ctx_brand,
            "condition": ctx_condition,
            "notes": ctx_notes,
            "categoryName": ctx_category_name,
        })

    suggested_category = vlm.get("suggestedCategoryId") or (
        detection["labels"][0]["label"] if detection["available"] and detection["labels"] else ""
    )
    damage = vlm.get("damage") or ("Assessment unavailable - VLM not configured." if not vlm["available"] else "")

    # Flag photos that do not show medical equipment or do not match the given details.
    validity = {
        "valid": True,
        "checked": bool(vlm.get("available")),
        "issue": "",
        "isMedicalEquipment": vlm.get("isMedicalEquipment"),
        "isRelated": vlm.get("isRelated"),
    }
    if vlm.get("available"):
        mismatch = (vlm.get("mismatchReason") or "").strip()
        if vlm.get("isMedicalEquipment") is False:
            validity["valid"] = False
            validity["issue"] = mismatch or "The photo does not show durable medical equipment."
        elif vlm.get("isRelated") is False:
            validity["valid"] = False
            validity["issue"] = mismatch or "The photo does not match the given title and category."
    elif (ctx_title or ctx_category_name) and detection["available"] and detection["labels"]:
        details_text = f"{ctx_title} {ctx_category_name} {ctx_notes}".lower()
        labels = [str(l["label"]).lower().replace("_", " ") for l in detection["labels"]]
        matched = any(lbl in details_text or any(tok in details_text for tok in lbl.split()) for lbl in labels)
        if labels and not matched:
            validity["valid"] = False
            validity["issue"] = f"The photo shows {', '.join(labels)}, which does not match the given title/category."
    if not validity["valid"]:
        warnings.insert(0, "Invalid photo: " + validity["issue"])

    draft = {
        "title": vlm.get("suggestedTitle", ""),
        "description": vlm.get("suggestedDescription", ""),
        "categoryId": vlm.get("suggestedCategoryId", ""),
        "quality": metrics,
        "warnings": warnings,
        "detection": detection,
        "vlm": {"available": vlm["available"], "reason": vlm.get("reason", "")},
        "validity": validity,
    }
    top_confidence = max((label["confidence"] for label in detection["labels"]), default=0.0)
    analysis = AiAnalysis(
        id=new_id("ana"),
        analysis_type="IMAGE",
        user_id=seller_id,
        detected_category=suggested_category,
        confidence_score=top_confidence,
        damage_observations=damage,
        generated_description=vlm.get("suggestedDescription", ""),
        draft_json=json.dumps(draft),
        model_name=GEMINI_IMAGE_MODEL if vlm["available"] else "opencv-only",
    )
    db.session.add(analysis)
    db.session.commit()

    return {
        "ok": True,
        "analysisId": analysis.id,
        "image": {"filename": saved["filename"], "url": f"/api/uploads/{saved['filename']}"},
        "quality": metrics,
        "warnings": warnings,
        "detection": detection,
        "vlm": vlm,
        "damage": damage,
        "validity": validity,
        "draft": draft,
        "note": "Draft only - nothing is published until the seller submits the listing form.",
    }


def _check_duplicate_phash(image_path):
    try:
        import imagehash
        from PIL import Image

        with Image.open(image_path) as img:
            target_hash = imagehash.phash(img)
        upload_root = Path(current_app.config["UPLOAD_FOLDER"])
        recent = db.session.execute(
            db.select(ListingImage).order_by(ListingImage.uploaded_at.desc()).limit(100)
        ).scalars().all()
        for row in recent:
            candidate = upload_root / row.image_path
            if not candidate.is_file():
                continue
            with Image.open(candidate) as other_img:
                other_hash = imagehash.phash(other_img)
            dist = int(target_hash - other_hash)
            if dist <= 6:
                return {"listingId": row.listing_id, "distance": dist}
    except Exception:
        pass
    return None


def _yolo_model_path():
    from pathlib import Path

    from flask import current_app

    candidate = Path(current_app.config.get("AI_MODELS_FOLDER") or Path(current_app.root_path).parent / "ai_models") / "equipment_yolo.pt"
    return str(candidate) if candidate.is_file() else None


def _gemini_vision(client, image_path, context=None):
    from google.genai import types

    context = context or {}

    try:
        raw_bytes = Path(image_path).read_bytes()
        ext = Path(image_path).suffix.lower()
        mime_type = {".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
        categories = db.session.execute(db.select(Category)).scalars().all()
        cat_list = ", ".join(f"{c.id}={c.name}" for c in categories)
        prompt = (
            "You analyse photos of second-hand medical equipment for an Indian equipment-exchange platform.\n"
            f"Valid categories: {cat_list}.\n"
            f"Seller's given listing details: title='{context.get('title') or 'not given'}', "
            f"category='{context.get('categoryName') or 'not given'}', "
            f"condition='{context.get('condition') or 'not given'}', notes='{context.get('notes') or 'none'}'.\n"
            "Check if the photo shows durable medical equipment and if it matches the seller's title/category. "
            "If the photo is unrelated (for example a document, handwriting, food, a person, or a different item) "
            "or is not medical equipment, set isMedicalEquipment or isRelated to false and give a short mismatchReason.\n"
            "Respond ONLY with JSON: {\"isMedicalEquipment\": true/false, \"isRelated\": true/false, "
            "\"mismatchReason\": \"<short reason when not related, else empty>\", "
            "\"suggestedCategoryId\": \"<id or empty>\", \"suggestedTitle\": \"<=60 chars>, "
            "\"suggestedDescription\": \"<2-4 sentences, factual>\", \"damage\": \"<describe ONLY clearly visible damage "
            "like rust, tears, dents, missing parts; if uncertain write 'Possible visible damage detected: <what>'; "
            "if no damage is visible write 'No visible damage detected'; never claim the device works>\"}.\n"
            "Rules: never invent brand names not visible in the photo; never diagnose; describe only what you can see."
        )
        response = client.models.generate_content(
            model=GEMINI_IMAGE_MODEL,
            contents=[
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_bytes(data=raw_bytes, mime_type=mime_type),
                        types.Part.from_text(text=prompt),
                    ],
                )
            ],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        import json

        parsed = json.loads(response.text or "{}")
        parsed["available"] = True
        parsed["reason"] = ""
        return parsed
    except Exception as exc:
        return {
            "available": False,
            "suggestedTitle": "",
            "suggestedDescription": "",
            "damage": "",
            "reason": f"Gemini vision call failed: {str(exc)[:200]}",
        }


def generate_description(payload, seller_id):
    """Draft a listing description from seller-provided facts. Gemini when configured, template otherwise."""
    title = (payload.get("title") or "").strip()[:120]
    category_id = (payload.get("categoryId") or "").strip()
    brand = (payload.get("brand") or "").strip()[:80]
    condition = (payload.get("condition") or "").strip().upper()
    notes = (payload.get("notes") or "").strip()[:1000]
    language = (payload.get("language") or "en").strip().lower()
    tone = (payload.get("tone") or "professional").strip().lower()

    if not title and not notes:
        return {"ok": False, "error": "Provide a title or notes to draft a description.", "status": 400}
    prohibited = detect_prohibited_medicine(f"{title} {brand} {notes}")
    if prohibited:
        return {
            "ok": False,
            "error": (
                f'Blocked term "{prohibited}": medicines and consumables cannot be listed '
                "under the Drugs and Cosmetics Act, 1940 & Medical Devices Rules, 2017."
            ),
            "status": 400,
        }
    category = db.session.get(Category, category_id) if category_id else None
    cat_name = category.name if category else "medical equipment"

    client, client_error = gemini_client()
    if client is not None:
        try:
            from google.genai import types

            prompt = (
                f"Write a {tone} listing description (2-4 sentences, {('in Hindi' if language == 'hi' else 'in English')}) "
                f"for: {title or 'medical equipment'}, category {cat_name}, brand '{brand or 'unspecified'}', condition {condition or 'unspecified'}. "
                f"Seller notes: {notes or 'none'}. "
                "Rules: only use the facts given; never invent brand, warranty, working status or medical claims. "
                "If condition is unknown, say the seller should confirm it."
            )
            response = client.models.generate_content(
                model=GEMINI_IMAGE_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.6),
            )
            text = (response.text or "").strip()
            if text:
                analysis = AiAnalysis(
                    id=new_id("ana"),
                    analysis_type="DESCRIPTION",
                    user_id=seller_id,
                    detected_category=category_id or "",
                    generated_description=text,
                    draft_json=json.dumps({"title": title, "tone": tone, "language": language, "source": "gemini"}),
                    model_name=GEMINI_IMAGE_MODEL,
                )
                db.session.add(analysis)
                db.session.commit()
                return {"ok": True, "description": text, "generatedBy": "gemini", "analysisId": analysis.id}
        except Exception as exc:
            client_error = f"Gemini call failed: {str(exc)[:200]}"

    parts = []
    subject = title or cat_name
    brand_part = f" by {brand}" if brand else ""
    parts.append(f"{subject}{brand_part} is available as {cat_name.lower()}.")
    if condition:
        parts.append(f"Reported condition: {condition.title()}.")
    if notes:
        parts.append(notes)
    parts.append("Contact the seller through ArogyaX messaging to confirm working status, accessories and handover.")
    text = " ".join(parts)
    analysis = AiAnalysis(
        id=new_id("ana"),
        analysis_type="DESCRIPTION",
        user_id=seller_id,
        detected_category=category_id or "",
        generated_description=text,
        draft_json=json.dumps({"title": title, "tone": tone, "language": language, "source": "template",
                               "reason": client_error or "GEMINI_API_KEY not configured"}),
        model_name="template-fallback",
    )
    db.session.add(analysis)
    db.session.commit()
    return {
        "ok": True,
        "description": text,
        "generatedBy": "template",
        "analysisId": analysis.id,
        "reason": client_error or "GEMINI_API_KEY not configured - factual template used instead of LLM output.",
    }
