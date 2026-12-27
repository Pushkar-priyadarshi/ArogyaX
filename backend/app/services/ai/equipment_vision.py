"""AI-assisted visual defect assessment for medical equipment photos.

This module never certifies equipment and never estimates operational values
(for example oxygen concentration or flow). It returns AI-ASSISTED findings
that need human review. Each engine reports its own availability honestly:
- YOLO: only when trained weights exist.
- OpenCV: local image comparison and basic quality metrics.
- Gemini Vision: structured visual flags when a key is configured.
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from flask import current_app

from ..equipment.templates import template_defaults_for

VISION_CHECKS = (
    "rust",
    "cracksOrStructuralDamage",
    "damagedWheelsOrTyres",
    "missingAccessories",
    "damagedElectricalCables",
    "corrosion",
    "brokenComponents",
    "photoToEquipmentConsistency",
)

DISCLAIMER = (
    "AI-ASSISTED visual assessment only. Findings need review by a qualified person. "
    "Photos cannot prove operational safety, oxygen concentration or flow rate."
)


def _iso_now():
    return datetime.now(timezone.utc).replace(tzinfo=None).isoformat()


def _yolo_check(image_paths):
    """Run the optional trained equipment YOLO model. Never fakes detections."""
    folder = Path(current_app.config.get("AI_MODELS_FOLDER") or Path(current_app.root_path).parent / "ai_models")
    model_path = folder / "equipment_yolo.pt"
    if not model_path.is_file():
        return {
            "available": False,
            "status": "MODEL_UNAVAILABLE",
            "reason": "No trained equipment YOLO weights found at ai_models/equipment_yolo.pt. Defect detection skipped.",
            "components": [],
        }
    try:
        from ultralytics import YOLO
    except Exception as exc:  # noqa: BLE001
        return {
            "available": False,
            "status": "MODEL_UNAVAILABLE",
            "reason": f"ultralytics is not installed: {str(exc)[:160]}",
            "components": [],
        }
    try:
        model = YOLO(str(model_path))
        components = []
        for path in image_paths:
            prediction = model.predict(path, verbose=False)[0]
            labels = []
            for box, cls, conf in zip(prediction.boxes.xyxy.tolist(), prediction.boxes.cls.tolist(), prediction.boxes.conf.tolist()):
                labels.append(
                    {
                        "label": str(model.names[int(cls)]),
                        "confidence": round(float(conf), 2),
                        "box": [round(float(v), 1) for v in box],
                    }
                )
            components.append({"photo": Path(path).name, "detections": labels})
        return {
            "available": True,
            "status": "COMPLETED",
            "model": "equipment_yolo.pt",
            "reason": "",
            "components": components,
            "note": "YOLO detects trained equipment/component classes only. It does not detect every defect.",
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "available": False,
            "status": "MODEL_UNAVAILABLE",
            "reason": f"YOLO model could not run: {str(exc)[:160]}",
            "components": [],
        }


def _opencv_compare(current_paths, previous_paths):
    """Compare photos locally with OpenCV (histogram + difference heuristics)."""
    try:
        import cv2
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "reason": f"OpenCV is not available: {str(exc)[:120]}", "comparisons": []}

    def signature(path):
        image = cv2.imread(str(path))
        if image is None:
            return None
        small = cv2.resize(image, (160, 120))
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        hist = cv2.calcHist([cv2.cvtColor(small, cv2.COLOR_BGR2HSV)], [0, 1], None, [32, 32], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        return gray, hist

    comparisons = []
    if len(current_paths) >= 2:
        a = signature(current_paths[0])
        b = signature(current_paths[1])
        if a and b:
            hist_score = float(cv2.compareHist(a[1], b[1], cv2.HISTCMP_CORREL))
            diff = float(cv2.absdiff(a[0], b[0]).mean()) / 255.0
            comparisons.append(
                {
                    "type": "CURRENT_PHOTO_DUPLICATE_CHECK",
                    "photoA": Path(current_paths[0]).name,
                    "photoB": Path(current_paths[1]).name,
                    "similarity": round(max(0.0, min(1.0, hist_score)), 3),
                    "pixelDifference": round(diff, 3),
                    "note": "High similarity suggests duplicate photos. Check that all photos show the real item.",
                }
            )
    for prev in previous_paths[:2]:
        prev_sig = signature(prev)
        if not prev_sig:
            continue
        for cur in current_paths[:2]:
            cur_sig = signature(cur)
            if not cur_sig:
                continue
            hist_score = float(cv2.compareHist(prev_sig[1], cur_sig[1], cv2.HISTCMP_CORREL))
            diff = float(cv2.absdiff(prev_sig[0], cur_sig[0]).mean()) / 255.0
            comparisons.append(
                {
                    "type": "PREVIOUS_INSPECTION_COMPARISON",
                    "previousPhoto": Path(prev).name,
                    "currentPhoto": Path(cur).name,
                    "similarity": round(max(0.0, min(1.0, hist_score)), 3),
                    "pixelDifference": round(diff, 3),
                    "changed": bool(hist_score < 0.85 or diff > 0.12),
                    "note": "Heuristic comparison. A human must confirm any physical change.",
                }
            )
    return {
        "available": True,
        "reason": "",
        "comparisons": comparisons,
        "note": "OpenCV comparison is a similarity heuristic, not a defect detector.",
    }


def _gemini_visual(image_paths, equipment, template_notes):
    """Ask Gemini Vision for structured visual flags. Never operational values."""
    from . import listing_assistant

    client, error = listing_assistant.gemini_client()
    if client is None:
        return {"available": False, "status": "MODEL_UNAVAILABLE", "reason": error, "photos": []}
    try:
        from google.genai import types
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "status": "MODEL_UNAVAILABLE", "reason": f"google-genai unavailable: {exc}", "photos": []}

    prompt = (
        "You help review photos of second-hand medical equipment. Report only what is clearly visible.\n"
        f"Equipment: '{equipment.name}'. Category: '{equipment.category.name if equipment.category else ''}'. "
        f"Manufacturer: '{equipment.manufacturer or 'not given'}'. Model: '{equipment.model_number or 'not given'}'.\n"
        f"Declared accessories: '{equipment.accessories or 'not given'}'.\n"
        f"Expected inspection areas: {template_notes}\n"
        "For EACH photo, decide true/false for:\n"
        "- rust: visible rust on the item\n"
        "- cracksOrStructuralDamage: visible cracks, bends or structural damage\n"
        "- damagedWheelsOrTyres: damaged or flat wheels/tyres (if the item has wheels)\n"
        "- missingAccessories: an expected accessory is visibly missing\n"
        "- damagedElectricalCables: damaged or exposed cables/plugs (if electrical)\n"
        "- corrosion: visible corrosion on metal or contacts\n"
        "- brokenComponents: visibly broken parts\n"
        "- photoToEquipmentConsistency: the photo matches the stated equipment\n"
        "- notes: short visible facts, or empty.\n"
        "Never estimate oxygen concentration, flow rate, electrical readings or any measured performance.\n"
        "Never say the equipment is safe to use. When unsure, set a flag to false and say so in notes.\n"
        'Respond ONLY with JSON: {"photos": [{"index": 1, "rust": false, "cracksOrStructuralDamage": false, '
        '"damagedWheelsOrTyres": false, "missingAccessories": false, "damagedElectricalCables": false, '
        '"corrosion": false, "brokenComponents": false, "photoToEquipmentConsistency": true, "notes": ""}]} '
        "with one entry per photo."
    )
    try:
        parts = []
        for path in image_paths:
            raw = Path(path).read_bytes()
            suffix = Path(path).suffix.lower()
            mime = {".png": "image/png", ".webp": "image/webp"}.get(suffix, "image/jpeg")
            parts.append(types.Part.from_bytes(data=raw, mime_type=mime))
        parts.append(types.Part.from_text(text=prompt))
        model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        response = client.models.generate_content(model=model, contents=parts)
        text = (getattr(response, "text", "") or "").strip()
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Gemini did not return JSON.")
        parsed = json.loads(text[start : end + 1])
        photos = parsed.get("photos") if isinstance(parsed, dict) else None
        if not isinstance(photos, list):
            raise ValueError("Gemini JSON has no photo list.")
        return {
            "available": True,
            "status": "COMPLETED",
            "model": model,
            "reason": "",
            "photos": photos,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "available": False,
            "status": "MODEL_UNAVAILABLE",
            "reason": f"Gemini vision failed: {str(exc)[:200]}",
            "photos": [],
        }


def run_visual_scan(equipment, current_paths, previous_paths=None, include_yolo=True):
    """Build the structured AI-assisted report. Does not change score or status."""
    previous_paths = previous_paths or []
    defaults = template_defaults_for(equipment.category)
    template_notes = "; ".join(t["name"] for t in defaults["tests"])
    report = {
        "label": "AI-ASSISTED",
        "requiresHumanReview": True,
        "disclaimer": DISCLAIMER,
        "generatedAt": _iso_now(),
        "checksRequested": list(VISION_CHECKS),
        "equipment": {
            "id": equipment.id,
            "name": equipment.name,
            "category": equipment.category.name if equipment.category else "",
        },
        "photosReviewed": len(current_paths),
        "yolo": _yolo_check(current_paths) if include_yolo else {
            "available": False, "status": "SKIPPED", "reason": "YOLO check not requested.", "components": []
        },
        "opencv": _opencv_compare(current_paths, previous_paths),
        "gemini": _gemini_visual(current_paths, equipment, template_notes),
        "notAssessed": [
            "Operational performance values (flow, oxygen concentration, electrical readings)",
            "Internal component condition",
            "Clinical suitability or medical certification",
        ],
        "safetyStatusUnchanged": True,
    }
    return report
