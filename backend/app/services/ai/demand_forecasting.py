"""Demand & shortage insights: real aggregation, honest forecasting (baseline + XGBoost), K-Means regions.

Never invents historical data. Forecasts are labelled with their method and data limitations.
"""

from collections import defaultdict
from datetime import datetime

from ...extensions import db
from ...models import Category, DemandForecast, EquipmentRequest, Listing
from ...utils.security import new_id

MIN_POINTS_FOR_XGB = 12
BASELINE_WINDOW = 3


def _month_key(dt):
    return dt.strftime("%Y-%m") if dt else ""


def aggregate():
    """Aggregate genuine application data: requests and availability per category/state/month."""
    requests = db.session.execute(db.select(EquipmentRequest)).scalars().all()
    listings = db.session.execute(db.select(Listing)).scalars().all()
    categories = db.session.execute(db.select(Category)).scalars().all()

    listing_by_id = {l.id: l for l in listings}
    monthly = defaultdict(lambda: defaultdict(int))          # month -> category_id -> requests
    by_category = defaultdict(lambda: {"requests": 0, "completed": 0, "unfulfilled": 0, "activeListings": 0})
    by_state = defaultdict(lambda: {"requests": 0, "unfulfilled": 0, "activeListings": 0, "freeListings": 0})
    series = defaultdict(lambda: defaultdict(int))           # (category,state) -> month -> count

    for req in requests:
        listing = listing_by_id.get(req.listing_id)
        category_id = listing.category_id if listing else None
        state = (listing.state if listing else "") or "Unknown"
        month = _month_key(req.created_at)
        by_category[category_id]["requests"] += 1
        by_state[state]["requests"] += 1
        if req.status == "COMPLETED":
            by_category[category_id]["completed"] += 1
        elif req.status in ("PENDING", "REJECTED", "CANCELLED"):
            by_category[category_id]["unfulfilled"] += 1
            by_state[state]["unfulfilled"] += 1
        if category_id and month:
            monthly[month][category_id] += 1
            series[(category_id, state)][month] += 1

    for listing in listings:
        if listing.status == "ACTIVE":
            by_category[listing.category_id]["activeListings"] += 1
            by_state[listing.state or "Unknown"]["activeListings"] += 1
            if listing.is_free:
                by_state[listing.state or "Unknown"]["freeListings"] += 1

    category_names = {c.id: c.name for c in categories}
    return {
        "monthly": {m: dict(v) for m, v in sorted(monthly.items())},
        "byCategory": {k: dict(v) for k, v in by_category.items()},
        "byState": {k: dict(v) for k, v in by_state.items()},
        "series": {f"{k[0]}|{k[1]}": dict(v) for k, v in series.items()},
        "categoryNames": category_names,
    }


def overview():
    data = aggregate()
    names = data["categoryNames"]
    top_categories = sorted(
        (
            {"categoryId": cid, "name": names.get(cid, cid), **stats}
            for cid, stats in data["byCategory"].items()
        ),
        key=lambda row: row["requests"],
        reverse=True,
    )
    unmet = sorted(
        (
            {"state": state, **stats, "gap": stats["unfulfilled"] - stats["activeListings"]}
            for state, stats in data["byState"].items()
        ),
        key=lambda row: row["unfulfilled"],
        reverse=True,
    )
    surplus = sorted(
        (
            {"state": state, **stats, "gap": stats["activeListings"] - stats["unfulfilled"]}
            for state, stats in data["byState"].items()
        ),
        key=lambda row: row["activeListings"] - row["unfulfilled"],
        reverse=True,
    )
    trend = [
        {"month": month, "requests": sum(counts.values()), "byCategory": counts}
        for month, counts in data["monthly"].items()
    ]
    total_requests = sum(stats["requests"] for stats in data["byCategory"].values())
    return {
        "topCategories": top_categories[:8],
        "unmetDemand": [row for row in unmet if row["unfulfilled"] > 0][:10],
        "surplusRegions": [row for row in surplus if row["gap"] > 0][:10],
        "monthlyTrend": trend,
        "totalRequests": total_requests,
        "dataSource": "live MySQL/SQLAlchemy aggregation of equipment_requests + listings",
    }


def _series_points(month_counts):
    if not month_counts:
        return [], []
    months = sorted(month_counts)
    return months, [float(month_counts.get(m, 0)) for m in months]


def forecast(months_ahead=3, persist=True):
    """Per (category, state) forecast: XGBoost when >=12 real monthly points exist, otherwise
    a clearly-labelled moving-average baseline. Insufficient data is reported, never fabricated."""
    data = aggregate()
    names = data["categoryNames"]
    all_months = sorted({m for counts in data["monthly"].values() for m in counts})
    results = []
    limitations = []

    for key, month_counts in data["series"].items():
        category_id, state = key.split("|", 1)
        months, values = _series_points(month_counts)
        if not values or sum(values) == 0:
            continue
        method = "baseline"
        model_version = "moving-average-3"
        predictions = []
        if len(values) >= MIN_POINTS_FOR_XGB:
            try:
                predictions, method, model_version = _xgb_forecast(values, months_ahead)
            except Exception as exc:
                limitations.append(f"XGBoost unavailable for {names.get(category_id, category_id)}/{state}: {exc}")
        if method == "baseline":
            window = values[-BASELINE_WINDOW:] or values
            base = sum(window) / len(window)
            predictions = [round(base, 2)] * months_ahead
        if len(values) < BASELINE_WINDOW:
            limitations.append(
                f"{names.get(category_id, category_id)} in {state}: only {len(values)} month(s) of real history - baseline is weak."
            )
        future_months = _future_months(months[-1] if months else None, months_ahead)
        for period, predicted in zip(future_months, predictions):
            row = {
                "categoryId": category_id,
                "categoryName": names.get(category_id, category_id),
                "state": state,
                "forecastPeriod": period,
                "predictedDemand": predicted,
                "method": method,
                "modelVersion": model_version,
            }
            results.append(row)
            if persist:
                _upsert_forecast(row)

    if persist:
        db.session.commit()
    if not results:
        limitations.append("No equipment request history exists yet - forecasting starts once real requests accumulate.")
    return {
        "forecasts": results,
        "limitations": limitations,
        "observedHistory": data["monthly"],
        "note": "observedHistory contains actual recorded requests; forecasts are labelled with their method.",
    }


def _future_months(last_month, count):
    if last_month:
        try:
            year, month = (int(x) for x in last_month.split("-"))
        except ValueError:
            year, month = datetime.now().year, datetime.now().month
    else:
        year, month = datetime.now().year, datetime.now().month
    out = []
    for _ in range(count):
        month += 1
        if month > 12:
            month = 1
            year += 1
        out.append(f"{year:04d}-{month:02d}")
    return out


def _xgb_forecast(values, months_ahead):
    import numpy as np
    import xgboost as xgb

    lags = 3
    X, y = [], []
    for i in range(lags, len(values)):
        X.append(values[i - lags:i])
        y.append(values[i])
    if len(X) < 6:
        raise ValueError("not enough lag samples")
    model = xgb.XGBRegressor(n_estimators=120, max_depth=3, learning_rate=0.1, random_state=42)
    model.fit(np.array(X, dtype=float), np.array(y, dtype=float))
    history = list(values)
    predictions = []
    for _ in range(months_ahead):
        nxt = float(model.predict(np.array([history[-lags:]], dtype=float))[0])
        nxt = max(0.0, round(nxt, 2))
        predictions.append(nxt)
        history.append(nxt)
    return predictions, "xgboost", f"xgb-lag{lags}-v1"


def _upsert_forecast(row):
    existing = db.session.execute(
        db.select(DemandForecast)
        .where(DemandForecast.category_id == row["categoryId"])
        .where(DemandForecast.state == row["state"])
        .where(DemandForecast.city == "")
        .where(DemandForecast.forecast_period == row["forecastPeriod"])
    ).scalar_one_or_none()
    if existing is None:
        existing = DemandForecast(
            id=new_id("fc"),
            category_id=row["categoryId"],
            state=row["state"],
            city="",
            forecast_period=row["forecastPeriod"],
        )
        db.session.add(existing)
    existing.predicted_demand = row["predictedDemand"]
    existing.method = row["method"]
    existing.model_version = row["modelVersion"]


def regions():
    """K-Means geographic clusters over real state-level demand/supply features."""
    data = aggregate()
    states = [
        {"state": state, **stats}
        for state, stats in data["byState"].items()
    ]
    if len(states) < 3:
        return {
            "available": False,
            "reason": f"K-Means needs >=3 states with activity; found {len(states)}.",
            "clusters": [],
            "states": states,
        }
    try:
        import numpy as np
        from sklearn.cluster import KMeans

        X = np.array(
            [[s["requests"], s["unfulfilled"], s["activeListings"], s["freeListings"]] for s in states],
            dtype=float,
        )
        k = min(3, len(states))
        labels = KMeans(n_clusters=k, random_state=42, n_init=10).fit_predict(X)
        clusters = defaultdict(list)
        for state_row, label in zip(states, labels):
            clusters[int(label)].append(state_row)
        described = []
        for label, members in sorted(clusters.items()):
            avg_unmet = sum(m["unfulfilled"] for m in members) / len(members)
            avg_supply = sum(m["activeListings"] for m in members) / len(members)
            kind = "high-demand / low-supply" if avg_unmet > avg_supply else "balanced or surplus"
            described.append({"cluster": label, "profile": kind, "avgUnfulfilled": round(avg_unmet, 2),
                              "avgActiveListings": round(avg_supply, 2), "states": members})
        return {"available": True, "reason": "", "clusters": described, "states": states}
    except Exception as exc:
        return {"available": False, "reason": f"Clustering unavailable: {exc}", "clusters": [], "states": states}


def shortages():
    """State x category shortage matrix from real unfulfilled demand vs availability."""
    data = aggregate()
    names = data["categoryNames"]
    rows = []
    listing_rows = db.session.execute(db.select(Listing).where(Listing.status == "ACTIVE")).scalars().all()
    supply = defaultdict(lambda: defaultdict(int))
    for listing in listing_rows:
        supply[listing.state or "Unknown"][listing.category_id] += 1
    request_rows = db.session.execute(db.select(EquipmentRequest)).scalars().all()
    listing_by_id = {l.id: l for l in db.session.execute(db.select(Listing)).scalars().all()}
    demand = defaultdict(lambda: defaultdict(int))
    unmet = defaultdict(lambda: defaultdict(int))
    for req in request_rows:
        listing = listing_by_id.get(req.listing_id)
        if not listing:
            continue
        state = listing.state or "Unknown"
        demand[state][listing.category_id] += 1
        if req.status != "COMPLETED":
            unmet[state][listing.category_id] += 1
    for state in sorted(set(list(demand) + list(supply))):
        for category_id in sorted(set(list(demand[state]) + list(supply[state]))):
            d = demand[state].get(category_id, 0)
            u = unmet[state].get(category_id, 0)
            s = supply[state].get(category_id, 0)
            rows.append({
                "state": state,
                "categoryId": category_id,
                "categoryName": names.get(category_id, category_id),
                "demand": d,
                "unfulfilled": u,
                "activeSupply": s,
                "shortageScore": round(u / (s + 1), 2),
            })
    rows.sort(key=lambda r: (r["shortageScore"], r["unfulfilled"]), reverse=True)
    return {"rows": rows[:60], "note": "shortageScore = unfulfilled requests / (active supply + 1), from live data only."}
