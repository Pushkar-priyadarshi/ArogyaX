"""ArogyaX AI/ML environment verification.

Runs offline import + functional smoke tests for all 19 required libraries.
Does NOT download AI models and does NOT make any API calls.

Usage:
    .venv\\Scripts\\python.exe verify_environment.py
"""

import platform
import sys
import traceback

RESULTS = []


def check(name):
    def decorator(fn):
        def wrapper():
            try:
                detail = fn()
                RESULTS.append((name, True, detail or ""))
                print(f"[PASS] {name}" + (f" - {detail}" if detail else ""))
            except Exception as exc:  # noqa: BLE001
                RESULTS.append((name, False, str(exc)))
                print(f"[FAIL] {name} - {exc}")
                traceback.print_exc(limit=1)
        return wrapper
    return decorator


@check("torch (PyTorch)")
def check_torch():
    import torch
    return f"version {torch.__version__}"


@check("torch CUDA availability")
def check_cuda():
    import torch
    if torch.cuda.is_available():
        return (
            f"GPU: {torch.cuda.get_device_name(0)}, "
            f"CUDA build: {torch.version.cuda}, "
            f"capability: {torch.cuda.get_device_capability(0)}"
        )
    raise RuntimeError(
        "CUDA not available. Check NVIDIA driver (nvidia-smi) and that the "
        "cu12x wheel is installed: pip install torch --index-url "
        "https://download.pytorch.org/whl/cu128"
    )


@check("torch GPU tensor operation")
def check_cuda_tensor():
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; skipped tensor op")
    x = torch.randn(64, 64, device="cuda")
    y = (x @ x).sum().item()
    assert isinstance(y, float)
    return "64x64 CUDA matmul OK"


@check("torchvision (+ torch compatibility)")
def check_torchvision():
    import torch
    import torchvision
    from torchvision.ops import nms
    boxes = torch.tensor([[0.0, 0.0, 1.0, 1.0], [0.1, 0.1, 1.1, 1.1]])
    keep = nms(boxes, torch.tensor([0.9, 0.8]), 0.5)
    return f"version {torchvision.__version__}, nms kept {len(keep)} box(es)"


@check("ultralytics")
def check_ultralytics():
    import ultralytics
    return f"version {ultralytics.__version__} (model weights NOT downloaded)"


@check("pillow (image processing)")
def check_pillow():
    import PIL
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (32, 32), "teal")
    draw = ImageDraw.Draw(img)
    draw.rectangle([4, 4, 28, 28], outline="white")
    assert img.getpixel((16, 16)) == (0, 128, 128)
    return f"version {PIL.__version__}, draw+getpixel OK"


@check("opencv-python")
def check_opencv():
    import cv2
    import numpy as np
    arr = np.zeros((16, 16, 3), dtype=np.uint8)
    gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (8, 8))
    return f"version {cv2.__version__}, cvtColor+resize OK"


@check("google-genai (Gemini SDK)")
def check_genai():
    import google.genai as genai
    version = getattr(genai, "__version__", "unknown")
    # Client construction only - no network calls are made.
    client = genai.Client(api_key="dummy-key-not-used")
    assert client is not None
    return f"version {version}, Client constructed offline (no API call made)"


@check("sentence-transformers (import only)")
def check_sentence_transformers():
    import sentence_transformers
    return f"version {sentence_transformers.__version__} (no model downloaded)"


@check("faiss-cpu (index create + search)")
def check_faiss():
    import faiss
    import numpy as np
    dim = 16
    index = faiss.IndexFlatL2(dim)
    data = np.random.random((25, dim)).astype("float32")
    index.add(data)
    distances, ids = index.search(data[:1], 3)
    assert index.ntotal == 25 and ids[0][0] == 0
    return f"version {faiss.__version__}, IndexFlatL2 search OK (ntotal={index.ntotal})"


@check("numpy")
def check_numpy():
    import numpy as np
    a = np.arange(12).reshape(3, 4)
    return f"version {np.__version__}, shape {a.shape}, mean {a.mean():.1f}"


@check("pandas")
def check_pandas():
    import pandas as pd
    df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
    grouped = df.groupby("a").sum()
    return f"version {pd.__version__}, groupby OK ({len(grouped)} rows)"


@check("scikit-learn (train a model)")
def check_sklearn():
    import sklearn
    from sklearn.datasets import load_iris
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import train_test_split
    X, y = load_iris(return_X_y=True)
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, random_state=0)
    clf = RandomForestClassifier(n_estimators=20, random_state=0).fit(X_tr, y_tr)
    acc = clf.score(X_te, y_te)
    return f"version {sklearn.__version__}, RandomForest iris accuracy {acc:.2f}"


@check("lightgbm (train a model)")
def check_lightgbm():
    import lightgbm as lgb
    import numpy as np
    X = np.random.random((100, 5))
    y = (X[:, 0] + X[:, 1] > 1).astype(int)
    model = lgb.LGBMClassifier(n_estimators=10, verbose=-1).fit(X, y)
    preds = model.predict(X[:5])
    return f"version {lgb.__version__}, trained LGBMClassifier, preds {preds.tolist()}"


@check("xgboost (train a model)")
def check_xgboost():
    import numpy as np
    import xgboost as xgb
    X = np.random.random((100, 5))
    y = np.random.random(100)
    model = xgb.XGBRegressor(n_estimators=10).fit(X, y)
    pred = model.predict(X[:1])
    return f"version {xgb.__version__}, trained XGBRegressor, pred {float(pred[0]):.3f}"


@check("imagehash")
def check_imagehash():
    import imagehash
    from PIL import Image
    img = Image.new("RGB", (64, 64), "green")
    h = imagehash.phash(img)
    assert len(str(h)) == 16
    return f"phash {h}"


@check("rapidfuzz")
def check_rapidfuzz():
    import rapidfuzz
    from rapidfuzz import fuzz
    score = fuzz.ratio("wheelchair", "wheel chair")
    return f"version {rapidfuzz.__version__}, fuzz.ratio={score:.1f}"


@check("geopandas + shapely")
def check_geo():
    import geopandas as gpd
    import shapely
    from shapely.geometry import Point
    gdf = gpd.GeoDataFrame(
        {"name": ["a", "b"]},
        geometry=[Point(77.59, 12.97), Point(72.87, 19.07)],
        crs="EPSG:4326",
    )
    distance_km = gdf.geometry.iloc[0].distance(gdf.geometry.iloc[1])
    return (
        f"geopandas {gpd.__version__}, shapely {shapely.__version__}, "
        f"GeoDataFrame OK, degrees-distance {distance_km:.2f}"
    )


@check("apscheduler")
def check_apscheduler():
    import apscheduler
    from apscheduler.schedulers.background import BackgroundScheduler
    scheduler = BackgroundScheduler()
    scheduler.add_job(lambda: None, "interval", seconds=60, id="probe")
    scheduler.start()
    job_count = len(scheduler.get_jobs())
    scheduler.shutdown(wait=False)
    return f"version {apscheduler.__version__}, scheduler started with {job_count} job(s)"


def main():
    print(f"Python {sys.version} on {platform.platform()} ({platform.machine()})")
    print("=" * 72)
    for _, fn in sorted(
        [(name, fn) for name, fn in globals().items() if name.startswith("check_")],
        key=lambda item: item[0],
    ):
        fn()
    print("=" * 72)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    failed = [name for name, ok, _ in RESULTS if not ok]
    print(f"RESULT: {passed}/{len(RESULTS)} checks passed.")
    if failed:
        print("Failed: " + ", ".join(failed))
        return 1
    print("All ArogyaX AI/ML dependencies verified successfully.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
