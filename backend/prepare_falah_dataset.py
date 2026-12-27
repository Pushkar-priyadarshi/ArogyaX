"""Convert the Hugging Face Falah wheelchair dataset (parquet) to YOLO format.

Input:  datasets/raw/falah_wheelchair.parquet  (columns: image, instances)
Output: datasets/equipment/{train,val}/{images,labels} + data.yaml

Only the "wheel_chair" class (label 1) is kept. Images without a wheelchair box
are skipped. Run with the project .venv.
"""

from __future__ import annotations

import io
import random
import shutil
from collections import Counter
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PARQUET = ROOT / "datasets" / "raw" / "falah_wheelchair.parquet"
OUT = ROOT / "datasets" / "equipment"
CLASS_NAME = "wheelchair"
OLD_WHEELCHAIR_LABEL = 1  # Falah classes: 0=person, 1=wheel_chair, 2=not wheel chair
VAL_RATIO = 0.15
SEED = 42


def main() -> None:
    import pandas as pd

    if not PARQUET.is_file():
        raise SystemExit(f"Missing input: {PARQUET}")
    if OUT.exists():
        shutil.rmtree(OUT)
    for split in ("train", "val"):
        (OUT / split / "images").mkdir(parents=True, exist_ok=True)
        (OUT / split / "labels").mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(PARQUET)
    rng = random.Random(SEED)
    records = []
    skipped = 0

    for idx, row in df.iterrows():
        inst = row["instances"]
        boxes = []
        for item in inst:
            if int(item["label"]) != OLD_WHEELCHAIR_LABEL:
                continue
            cx, cy, w, h = [float(v) for v in item["box"]]
            if w <= 0 or h <= 0:
                continue
            cx, cy = min(max(cx, 0.0), 1.0), min(max(cy, 0.0), 1.0)
            w, h = min(w, 1.0), min(h, 1.0)
            x1, y1 = max(0.0, cx - w / 2), max(0.0, cy - h / 2)
            x2, y2 = min(1.0, cx + w / 2), min(1.0, cy + h / 2)
            if x2 - x1 < 0.01 or y2 - y1 < 0.01:
                continue
            boxes.append((cx, cy, w, h))
        if not boxes:
            skipped += 1
            continue
        raw = row["image"]["bytes"]
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img.verify()
        except Exception:
            skipped += 1
            continue
        records.append((int(idx), boxes))

    rng.shuffle(records)
    n_val = max(1, int(len(records) * VAL_RATIO))
    val_ids = {idx for idx, _ in records[:n_val]}

    counts = Counter()
    for idx, boxes in records:
        split = "val" if idx in val_ids else "train"
        raw = df.iloc[idx]["image"]["bytes"]
        name = f"falah_{idx:04d}.jpg"
        with Image.open(io.BytesIO(raw)) as img:
            img = img.convert("RGB")
            img.thumbnail((640, 640))
            img.save(OUT / split / "images" / name, format="JPEG", quality=90)
        label_lines = [f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}" for cx, cy, w, h in boxes]
        (OUT / split / "labels" / name.replace(".jpg", ".txt")).write_text("\n".join(label_lines), encoding="utf-8")
        counts[split] += 1

    (OUT / "data.yaml").write_text(
        f"path: {OUT.as_posix()}\ntrain: train/images\nval: val/images\nnames:\n  0: {CLASS_NAME}\n",
        encoding="utf-8",
    )
    print(f"images written: train={counts['train']} val={counts['val']} skipped={skipped}")
    print(f"data.yaml: {OUT / 'data.yaml'}")


if __name__ == "__main__":
    main()
