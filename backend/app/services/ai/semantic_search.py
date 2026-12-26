"""Multilingual natural-language search: Sentence-Transformers + FAISS CPU.

The FAISS index is a rebuildable cache; MySQL stays the source of truth.
If the embedding model cannot load (offline / download blocked), search degrades
to an honest keyword fallback and reports `semantic=False`.
"""

import hashlib
import json
import re
from pathlib import Path

from ...extensions import db
from ...models import Category, Listing, ListingEmbedding, SearchHistory
from ...utils.security import new_id

MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
MODEL_VERSION = "v2"
INDEX_DIRNAME = "ai_models"

_model = None
_model_error = None
_model_attempted = False
_index = None          # faiss IndexFlatIP
_index_ids = []        # listing ids aligned to index rows
_index_loaded = False


def _index_dir():
    from flask import current_app

    root = Path(current_app.config.get("AI_MODELS_FOLDER") or Path(current_app.root_path).parent / INDEX_DIRNAME)
    root.mkdir(parents=True, exist_ok=True)
    return root


def model_status():
    if _model is not None:
        return {"available": True, "model": MODEL_NAME, "error": ""}
    return {"available": False, "model": MODEL_NAME, "error": _model_error or "not loaded"}


def get_model(force_reload=False, allow_download=False):
    global _model, _model_error, _model_attempted
    if _model is not None:
        return _model
    try:
        from flask import current_app

        if current_app and current_app.config.get("AI_DISABLE_EMBEDDINGS"):
            _model_error = "Embedding model disabled in test configuration."
            return None
    except RuntimeError:
        pass
    if _model_attempted and not force_reload:
        return None
    _model_attempted = True
    try:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(MODEL_NAME, local_files_only=not allow_download)
        _model_error = None
    except Exception as exc:  # download blocked, offline, missing package
        _model = None
        _model_error = str(exc)[:300]
    return _model


def content_hash(listing):
    payload = f"{listing.title}|{listing.brand}|{listing.description}|{listing.category_id}|{listing.city}|{listing.state}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def embedding_text(listing):
    category = db.session.get(Category, listing.category_id)
    cat_name = category.name if category else "equipment"
    price = "free" if listing.is_free else f"priced {listing.price}"
    return (
        f"{listing.title}. {cat_name}. {listing.brand}. {listing.description}. "
        f"Condition: {listing.condition}. {price}. Location: {listing.city}, {listing.state}."
    )


def _new_faiss(dim):
    import faiss
    import numpy as np  # noqa: F401

    return faiss.IndexFlatIP(dim)


def rebuild_index():
    """Rebuild the whole FAISS index from ACTIVE MySQL listings."""
    global _index, _index_ids, _index_loaded
    model = get_model(force_reload=True, allow_download=True)
    if model is None:
        return {"rebuilt": False, "error": _model_error}
    import numpy as np

    listings = db.session.execute(db.select(Listing).where(Listing.status == "ACTIVE")).scalars().all()
    texts = [embedding_text(l) for l in listings]
    if texts:
        vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    else:
        vectors = np.zeros((0, model.get_sentence_embedding_dimension()), dtype="float32")
    _index = _new_faiss(vectors.shape[1] if len(vectors) else model.get_sentence_embedding_dimension())
    if len(vectors):
        _index.add(np.asarray(vectors, dtype="float32"))
    _index_ids = [l.id for l in listings]
    _index_loaded = True

    for listing in listings:
        row = db.session.execute(
            db.select(ListingEmbedding).where(ListingEmbedding.listing_id == listing.id)
        ).scalar_one_or_none()
        if row is None:
            row = ListingEmbedding(id=new_id("emb"), listing_id=listing.id)
            db.session.add(row)
        row.embedding_model = MODEL_NAME
        row.embedding_version = MODEL_VERSION
        row.dimension = int(_index.d)
        row.content_hash = content_hash(listing)
    _persist_index()
    db.session.commit()
    return {"rebuilt": True, "count": len(_index_ids), "error": ""}


def _persist_index():
    try:
        import faiss

        directory = _index_dir()
        faiss.write_index(_index, str(directory / "listings.faiss"))
        (directory / "listings_ids.json").write_text(json.dumps(_index_ids), encoding="utf-8")
    except Exception:
        pass  # index is a rebuildable cache; persistence failure is non-fatal


def _load_index():
    global _index, _index_ids, _index_loaded
    if _index_loaded:
        return True
    try:
        import faiss

        directory = _index_dir()
        index_file = directory / "listings.faiss"
        ids_file = directory / "listings_ids.json"
        if index_file.is_file() and ids_file.is_file():
            _index = faiss.read_index(str(index_file))
            _index_ids = json.loads(ids_file.read_text(encoding="utf-8"))
            _index_loaded = True
            return True
    except Exception:
        pass
    return False


def sync_listing(listing_id):
    """Create/update/activate hook: re-embed only when content changed; drop non-ACTIVE."""
    global _index, _index_ids
    model = get_model()
    if model is None:
        return {"synced": False, "error": _model_error}
    import numpy as np

    listing = db.session.get(Listing, listing_id)
    if listing is None or listing.status != "ACTIVE":
        remove_listing(listing_id)
        return {"synced": True, "removed": True}

    _load_index()
    row = db.session.execute(
        db.select(ListingEmbedding).where(ListingEmbedding.listing_id == listing_id)
    ).scalar_one_or_none()
    new_hash = content_hash(listing)
    if row and row.content_hash == new_hash and listing_id in _index_ids:
        return {"synced": True, "unchanged": True}

    vector = model.encode([embedding_text(listing)], normalize_embeddings=True, show_progress_bar=False)
    vector = np.asarray(vector, dtype="float32")
    if _index is None:
        _index = _new_faiss(vector.shape[1])
        _index_ids = []
    if listing_id in _index_ids:
        remove_listing(listing_id, persist=False)
    _index.add(vector)
    _index_ids.append(listing_id)

    if row is None:
        row = ListingEmbedding(id=new_id("emb"), listing_id=listing_id)
        db.session.add(row)
    row.embedding_model = MODEL_NAME
    row.embedding_version = MODEL_VERSION
    row.dimension = int(_index.d)
    row.content_hash = new_hash
    db.session.commit()
    _persist_index()
    return {"synced": True, "unchanged": False}


def remove_listing(listing_id, persist=True):
    global _index, _index_ids
    if listing_id in _index_ids and _index is not None:
        position = _index_ids.index(listing_id)
        _index_ids.pop(position)
        try:
            import numpy as np

            keep = [i for i in range(int(_index.ntotal)) if i != position]
            new_index = _new_faiss(_index.d)
            if keep:
                vectors = _index.reconstruct_n(0, int(_index.ntotal))
                new_index.add(np.asarray(vectors[keep], dtype="float32"))
            _index = new_index
        except Exception:
            _index = None
            _index_ids = []
    if persist and _index is not None:
        _persist_index()


def detect_language(query):
    return "hi" if re.search(r"[\u0900-\u097F]", query or "") else "en"


def extract_query_hints(query):
    """Extract lightweight natural-language filter hints (free, maxPrice) and residual keywords."""
    q = (query or "").lower()
    hints = {}
    cleaned = q
    if re.search(r"\b(free|मुफ्त|निःशुल्क)\b", q):
        hints["freeOnly"] = True
        cleaned = re.sub(r"\b(free|मुफ्त|निःशुल्क)\b", " ", cleaned)
    price_match = re.search(r"\b(?:under|below|max|upto|up to|less than)\s*(?:rs\.?|inr|₹)?\s*(\d{2,7})\b", q)
    if price_match:
        try:
            hints["maxPrice"] = float(price_match.group(1))
            cleaned = cleaned.replace(price_match.group(0), " ")
        except ValueError:
            pass
    cleaned = " ".join(cleaned.split())
    return hints, cleaned or query


def keyword_fallback(query, limit):
    try:
        from rapidfuzz import fuzz
    except ImportError:
        fuzz = None
    from difflib import SequenceMatcher

    q = (query or "").lower().strip()
    tokens = [tok for tok in re.findall(r"[a-z0-9\u0900-\u097f]+", q) if len(tok) >= 2]
    cats = {c.id: c.name for c in db.session.execute(db.select(Category)).scalars().all()}
    rows = db.session.execute(db.select(Listing).where(Listing.status == "ACTIVE")).scalars().all()
    scored = []
    for listing in rows:
        cat_name = cats.get(listing.category_id, "")
        free_word = "free donation" if listing.is_free else "paid"
        haystack = (
            f"{listing.title} {cat_name} {listing.brand} {listing.description} "
            f"{listing.city} {listing.state} {listing.condition} {free_word}"
        ).lower()
        if fuzz is not None:
            partial = fuzz.partial_ratio(q, haystack) / 100.0
            token_set = fuzz.token_set_ratio(q, haystack) / 100.0
            score = max(partial, token_set * 0.95)
        else:
            score = SequenceMatcher(None, q, haystack).ratio()
        if q and q in haystack:
            score = max(score, 0.9)
        if tokens:
            hits = sum(1 for tok in tokens if tok in haystack)
            if hits:
                score = max(score, 0.45 + 0.5 * (hits / len(tokens)))
        if score >= 0.42:
            scored.append((min(1.0, score), listing))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {"listing": listing.to_client(), "score": round(score, 3), "semantic": False}
        for score, listing in scored[:limit]
    ]


def search(query, limit=12, filters=None, user_id=None):
    """Semantic search with DB-authoritative filtering. Falls back to keywords honestly."""
    raw_filters = dict(filters or {})
    query = (query or "").strip()[:500]
    parsed_hints, text_query = extract_query_hints(query)
    effective_filters = {**parsed_hints, **raw_filters}
    language = detect_language(query)
    results = []
    semantic = False

    if query:
        model = get_model()
        if model is not None and (_index is not None or _load_index() or rebuild_index().get("rebuilt")):
            import numpy as np

            qv = np.asarray(
                model.encode([query], normalize_embeddings=True, show_progress_bar=False), dtype="float32"
            )
            k = min(max(limit * 4, limit), _index.ntotal) if _index.ntotal else 0
            if k > 0:
                scores, positions = _index.search(qv, k)
                ids = []
                score_map = {}
                for score, pos in zip(scores[0], positions[0]):
                    if pos < 0 or pos >= len(_index_ids):
                        continue
                    listing_id = _index_ids[pos]
                    ids.append(listing_id)
                    score_map[listing_id] = float(score)
                if ids:
                    rows = db.session.execute(
                        db.select(Listing).where(Listing.id.in_(ids)).where(Listing.status == "ACTIVE")
                    ).scalars().all()
                    by_id = {l.id: l for l in rows}
                    for listing_id in ids:
                        listing = by_id.get(listing_id)
                        if listing and _passes_filters(listing, effective_filters):
                            results.append(
                                {
                                    "listing": listing.to_client(),
                                    "score": round(score_map[listing_id], 4),
                                    "semantic": True,
                                }
                            )
                        if len(results) >= limit:
                            break
                    semantic = bool(results)
        if not results:
            results = [
                item for item in keyword_fallback(text_query, limit * 3)
                if _passes_filters(db.session.get(Listing, item["listing"]["id"]), effective_filters)
            ][:limit]

    if user_id and query:
        db.session.add(
            SearchHistory(
                id=new_id("sh"),
                user_id=user_id,
                search_query=query,
                language=language,
                result_count=len(results),
            )
        )
        db.session.commit()

    return {
        "items": results,
        "semantic": semantic,
        "language": language,
        "parsedHints": parsed_hints,
        "modelStatus": model_status(),
    }


def _passes_filters(listing, filters):
    if listing is None or listing.status != "ACTIVE":
        return False
    if filters.get("categoryId") and listing.category_id != filters["categoryId"]:
        return False
    if filters.get("state") and listing.state != filters["state"]:
        return False
    if filters.get("city") and listing.city != filters["city"]:
        return False
    if filters.get("freeOnly") and not listing.is_free:
        return False
    try:
        if filters.get("maxPrice") is not None and float(listing.price or 0) > float(filters["maxPrice"]):
            return False
    except (TypeError, ValueError):
        pass
    return True
