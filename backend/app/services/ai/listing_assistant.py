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

    origin = _check_photo_origin(saved["path"], getattr(file_storage, "filename", "") or "", vlm)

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
    if not origin["isOriginal"]:
        validity["valid"] = False
        validity["issue"] = origin["issue"]
    if not validity["valid"]:
        warnings.insert(0, "Invalid photo: " + validity["issue"])
    if origin["signals"] and origin["isOriginal"]:
        warnings.append("Photo source check: " + " ".join(origin["signals"]))

    draft = {
        "title": vlm.get("suggestedTitle", ""),
        "description": vlm.get("suggestedDescription", ""),
        "categoryId": vlm.get("suggestedCategoryId", ""),
        "quality": metrics,
        "warnings": warnings,
        "detection": detection,
        "vlm": {"available": vlm["available"], "reason": vlm.get("reason", "")},
        "origin": origin,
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
        "origin": origin,
        "validity": validity,
        "draft": draft,
        "note": "Draft only - nothing is published until the seller submits the listing form.",
    }


_AI_TOOL_HINTS = (
    "dall-e", "dalle", "midjourney", "stable diffusion", "stable-diffusion", "stablediffusion",
    "sdxl", "comfyui", "automatic1111", "invokeai", "firefly", "leonardo", "nightcafe",
    "playground ai", "imagen", "grok", "meta ai", "canva ai", "bing image creator",
)
_WEB_SOURCE_HINTS = (
    "download", "pexels", "unsplash", "pixabay", "shutterstock", "istock", "getty",
    "freepik", "alamy", "dreamstime", "123rf", "adobe stock", "indiamart", "amazon",
    "flipkart", "olx", "stockphoto", "stock-photo", "stock_photo",
)


def _check_photo_origin(image_path, original_filename="", vlm=None):
    """Check if a photo is AI-generated or downloaded from the internet.

    Uses file metadata (EXIF software tag, XMP, PNG text chunks), the uploaded file name and,
    when Gemini vision is available, the visual check. Missing camera data alone is not proof,
    because chat apps remove EXIF from real phone photos.
    """
    vlm = vlm or {}
    signals = []
    ai_hit = False
    web_hit = False

    name = (original_filename or "").lower()
    if any(h in name for h in _AI_TOOL_HINTS):
        ai_hit = True
        signals.append("The file name points to an AI image tool.")
    if any(h in name for h in _WEB_SOURCE_HINTS):
        web_hit = True
        signals.append("The file name looks like a saved web or stock image.")

    software = ""
    try:
        from PIL import Image

        with Image.open(image_path) as img:
            exif = img.getexif()
            software = str(exif.get(305) or "").strip()
            info = img.info or {}
            png_ai_chunks = ("parameters", "workflow", "prompt", "dreambooth")
            for key in png_ai_chunks:
                if str(info.get(key) or "").strip():
                    ai_hit = True
                    signals.append("The image file carries AI generator data.")
                    break
            xmp = ""
            for key in info.keys():
                if "xmp" in str(key).lower():
                    xmp = str(info.get(key) or "")
                    break
            blob = (software + " " + xmp).lower()
            if software and any(h in software.lower() for h in _AI_TOOL_HINTS):
                ai_hit = True
                signals.append(f"The image metadata names an AI tool ({software[:60]}).")
            if any(h in blob for h in ("trainedalgorithmicmedia", "dall-e", "dalle", "midjourney", "stable diffusion", "firefly", "imagen")):
                ai_hit = True
                signals.append("The image metadata has an AI-generation certificate.")
            if any(h in blob for h in ("shutterstock", "getty images", "istock", "stock photo", "stockphoto")):
                web_hit = True
                signals.append("The image metadata names a stock photo site.")
    except Exception:
        pass

    if vlm.get("available"):
        reason_text = (vlm.get("originReason") or "").strip()
        if vlm.get("looksAIGenerated") is True:
            ai_hit = True
            signals.append("Visual check: the photo looks AI-generated." + (" " + reason_text if reason_text else ""))
        if vlm.get("looksWebDownloaded") is True:
            web_hit = True
            signals.append("Visual check: the photo looks like a stock or web image." + (" " + reason_text if reason_text else ""))

    issue = ""
    if ai_hit:
        issue = "This photo looks AI-generated. Upload a real photo of the actual equipment."
    if web_hit and not ai_hit:
        issue = "This photo looks downloaded from the internet. Upload your own photo of the actual equipment."
    elif web_hit and ai_hit:
        issue = "This photo looks AI-generated or downloaded from the internet. Upload your own photo of the actual equipment."

    return {
        "checked": True,
        "method": "metadata + visual" if vlm.get("available") else "metadata only",
        "isOriginal": not (ai_hit or web_hit),
        "looksAIGenerated": ai_hit,
        "looksWebDownloaded": web_hit,
        "signals": list(dict.fromkeys(signals)),
        "issue": issue,
    }


def verify_listing_photos(photos, context=None):
    """Server-side gate before a listing is saved.

    photos: list of {"path": saved file path, "filename": original upload name}.
    Every photo must be an original photo (not AI, not downloaded) and must show medical
    equipment that matches the listing title, category and description. Fail-closed: when
    the visual check cannot run, the listing is not accepted.
    Returns {"ok": True} or {"ok": False, "error": str, "status": int}.
    """
    context = context or {}
    for idx, photo in enumerate(photos, 1):
        origin = _check_photo_origin(photo.get("path"), photo.get("filename", ""), {})
        if not origin["isOriginal"]:
            return {"ok": False, "status": 400, "error": f"Invalid image {idx}: {origin['issue']}"}

    client, client_error = gemini_client()
    if client is None:
        return {
            "ok": False,
            "status": 503,
            "error": f"Photo check is unavailable right now, so the listing was not accepted. ({client_error})",
        }
    vision = _gemini_listing_photos(client, photos, context)
    if not vision.get("available"):
        return {
            "ok": False,
            "status": 503,
            "error": f"Photo check is unavailable right now, so the listing was not accepted. ({vision.get('reason', '')})",
        }
    verdicts = vision.get("photos") or []
    if len(verdicts) < len(photos):
        return {
            "ok": False,
            "status": 503,
            "error": "Photo check did not finish for every photo. Please try again.",
        }
    for idx, verdict in enumerate(verdicts[: len(photos)], 1):
        reason = (verdict.get("reason") or "").strip()
        detail = f" {reason}" if reason else ""
        if verdict.get("looksAIGenerated") is True:
            return {"ok": False, "status": 400,
                    "error": f"Invalid image {idx}: photo {idx} looks AI-generated. Upload your own real photo of the equipment.{detail}"}
        if verdict.get("looksWebDownloaded") is True:
            return {"ok": False, "status": 400,
                    "error": f"Invalid image {idx}: photo {idx} looks downloaded from the internet. Upload your own photo of the equipment.{detail}"}
        if verdict.get("isMedicalEquipment") is False:
            return {"ok": False, "status": 400,
                    "error": f"Invalid image {idx}: photo {idx} does not show medical equipment, so it does not match the listing.{detail}"}
        if verdict.get("isRelated") is False:
            return {"ok": False, "status": 400,
                    "error": f"Invalid image {idx}: photo {idx} does not match the listing title, category or description.{detail}"}
    return {"ok": True}


def _gemini_listing_photos(client, photos, context=None):
    """One Gemini vision call that checks all listing photos together."""
    from google.genai import types

    context = context or {}
    try:
        categories = db.session.execute(db.select(Category)).scalars().all()
        cat = next((c for c in categories if c.id == context.get("categoryId")), None)
        prompt = (
            "You check photos for a second-hand medical equipment listing on an Indian platform.\n"
            f"Listing title: '{context.get('title') or 'not given'}'.\n"
            f"Listing category: '{cat.name if cat else (context.get('categoryId') or 'not given')}'.\n"
            f"Listing condition: '{context.get('condition') or 'not given'}'.\n"
            f"Listing description: '{context.get('description') or 'not given'}'.\n"
            f"There are {len(photos)} photos. For EACH photo, in order, decide:\n"
            "- isMedicalEquipment: true only when the photo shows durable medical equipment (for example a wheelchair, "
            "hospital bed, oxygen concentrator, walker, nebuliser, crutch, BP monitor). A notebook, paper, handwritten note, "
            "person, food, room, vehicle or other non-medical object is false.\n"
            "- isRelated: true only when the item in the photo matches the listing title, category and description.\n"
            "- looksAIGenerated: true when the photo has clear signs of AI generation: plastic or over-smooth textures, "
            "impossible or warped details, gibberish text, wrong part shapes, or a perfect studio look that does not match a real used item.\n"
            "- looksWebDownloaded: true when the photo clearly looks like a stock or catalogue image from the internet: "
            "a watermark, a brand banner or text overlay, a shop-catalogue style, or the same item on a pure white e-commerce background.\n"
            "- reason: a short reason when any answer is a problem, else empty.\n"
            "Do not guess. When unsure about AI or web origin, set both to false.\n"
            "Respond ONLY with JSON: {\"photos\": [{\"index\": 1, \"isMedicalEquipment\": true/false, "
            "\"isRelated\": true/false, \"looksAIGenerated\": true/false, \"looksWebDownloaded\": true/false, "
            "\"reason\": \"<short reason or empty>\"}]} with one entry per photo."
        )
        parts = []
        for photo in photos:
            raw_bytes = Path(photo["path"]).read_bytes()
            ext = Path(photo["path"]).suffix.lower()
            mime_type = {".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
            parts.append(types.Part.from_bytes(data=raw_bytes, mime_type=mime_type))
        parts.append(types.Part.from_text(text=prompt))
        response = client.models.generate_content(
            model=GEMINI_IMAGE_MODEL,
            contents=[types.Content(role="user", parts=parts)],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        parsed = json.loads(response.text or "{}")
        verdicts = parsed.get("photos")
        if not isinstance(verdicts, list):
            return {"available": False, "reason": "Gemini returned an unexpected response."}
        return {"available": True, "photos": verdicts, "reason": ""}
    except Exception as exc:
        return {"available": False, "photos": [], "reason": f"Gemini vision call failed: {str(exc)[:200]}"}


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
            "Also judge where the photo came from. Set looksAIGenerated to true when the image has clear signs "
            "of AI generation: plastic or over-smooth textures, impossible or warped details, gibberish text, "
            "incorrect part shapes, or a perfect studio look that does not match a real used item. "
            "Set looksWebDownloaded to true when the image clearly looks like a stock or catalogue photo "
            "taken from the internet: a watermark, a brand banner or text overlay, a shop-catalogue style, "
            "or the same item shown against a pure white e-commerce background. Do not guess: when unsure, set both to false.\n"
            "Respond ONLY with JSON: {\"isMedicalEquipment\": true/false, \"isRelated\": true/false, "
            "\"mismatchReason\": \"<short reason when not related, else empty>\", "
            "\"looksAIGenerated\": true/false, \"looksWebDownloaded\": true/false, "
            "\"originReason\": \"<short reason when AI or web image, else empty>\", "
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
