"""Train the ArogyaX equipment detector and install it for the listing assistant.

Output: backend/ai_models/equipment_yolo.pt
The Flask app picks this file up automatically (listing_assistant._yolo_model_path).

Dataset: a YOLO-format dataset (data.yaml + images/ + labels/).
Recommended classes (match ArogyaX categories):
    wheelchair, walker, crutches, hospital_bed, nebulizer,
    oxygen_concentrator, commode_chair, other_medical_equipment

Run with the project root .venv (it has ultralytics + CUDA torch):

    # 1) Local YOLO dataset
    .venv\\Scripts\\python.exe backend\\train_yolo.py --data datasets\\equipment\\data.yaml

    # 2) Roboflow Universe dataset (needs a free Roboflow API key)
    set ROBOFLOW_API_KEY=...
    .venv\\Scripts\\python.exe backend\\train_yolo.py --roboflow workspace/project/version

The script never invents data. If the dataset is missing, it stops with a clear message.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_OUTPUT = BACKEND_DIR / "ai_models" / "equipment_yolo.pt"
RUNS_DIR = BACKEND_DIR / "ai_models" / "training_runs"

EXPECTED_CLASSES = [
    "wheelchair",
    "walker",
    "crutches",
    "hospital_bed",
    "nebulizer",
    "oxygen_concentrator",
    "commode_chair",
    "other_medical_equipment",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train the ArogyaX YOLO equipment detector.")
    parser.add_argument("--data", help="Path to a YOLO data.yaml file.")
    parser.add_argument(
        "--roboflow",
        help="Roboflow dataset as workspace/project/version. Needs ROBOFLOW_API_KEY in the environment.",
    )
    parser.add_argument("--model", default="yolo11n.pt", help="Base weights (default: yolo11n.pt).")
    parser.add_argument("--epochs", type=int, default=60, help="Training epochs (default: 60).")
    parser.add_argument("--imgsz", type=int, default=640, help="Image size (default: 640).")
    parser.add_argument("--batch", type=int, default=16, help="Batch size (default: 16; use -1 for auto).")
    parser.add_argument("--device", default="0", help="Device: 0 for first GPU, cpu for CPU (default: 0).")
    parser.add_argument("--workers", type=int, default=4, help="Dataloader workers (default: 4).")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Where to copy best.pt.")
    return parser.parse_args()


def download_from_roboflow(spec: str) -> str:
    """Download a Roboflow Universe dataset in YOLOv11 format and return its data.yaml path."""
    parts = [p for p in spec.split("/") if p]
    if len(parts) != 3:
        raise SystemExit("--roboflow must look like workspace/project/version (for example my-team/mobility-aids/3).")
    api_key = os.environ.get("ROBOFLOW_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ROBOFLOW_API_KEY is not set. Create a free key at https://app.roboflow.com/settings/api and set it.")
    try:
        from roboflow import Roboflow
    except ImportError:
        raise SystemExit("Install the Roboflow client in the .venv first: .venv\\Scripts\\pip.exe install roboflow")
    workspace, project, version = parts
    datasets_dir = BACKEND_DIR.parent / "datasets"
    datasets_dir.mkdir(parents=True, exist_ok=True)
    print(f"Downloading Roboflow dataset {spec} ...")
    dataset = Roboflow(api_key=api_key).workspace(workspace).project(project).version(int(version)).download(
        "yolov11", location=str(datasets_dir)
    )
    return str(Path(dataset.location) / "data.yaml")


def check_dataset(data_yaml: Path) -> None:
    if not data_yaml.is_file():
        raise SystemExit(f"Dataset file not found: {data_yaml}")
    text = data_yaml.read_text(encoding="utf-8", errors="ignore")
    root_line = next((line for line in text.splitlines() if line.strip().startswith("path:")), "")
    if root_line:
        root = Path(root_line.split(":", 1)[1].strip().strip("'\""))
        if not root.is_absolute():
            root = (data_yaml.parent / root).resolve()
        if not root.exists():
            # Roboflow sometimes writes an absolute path from another machine; fix it to the local folder.
            fixed = text.replace(root_line, f"path: {data_yaml.parent.as_posix()}")
            data_yaml.write_text(fixed, encoding="utf-8")
            print(f"Rewrote dataset path to {data_yaml.parent}")
    if not any((data_yaml.parent / split).exists() for split in ("train", "images", "valid")):
        print("Warning: no train/valid folders found next to data.yaml. Check the dataset layout.")


def main() -> int:
    args = parse_args()
    if not args.data and not args.roboflow:
        raise SystemExit("Give a dataset: --data path\\to\\data.yaml or --roboflow workspace/project/version")

    try:
        import torch
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit(f"Ultralytics is not installed in this Python: {exc}. Use the project .venv.")

    data_yaml = Path(args.data) if args.data else Path(download_from_roboflow(args.roboflow))
    if not data_yaml.is_absolute():
        data_yaml = (Path.cwd() / data_yaml).resolve()
    check_dataset(data_yaml)

    device = args.device
    if device == "0" and not torch.cuda.is_available():
        print("CUDA not available, using CPU. Training will be slow.")
        device = "cpu"
    else:
        print(f"Training on device: {device} ({torch.cuda.get_device_name(0) if device != 'cpu' else 'CPU'})")

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    model = YOLO(args.model)
    results = model.train(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=device,
        workers=args.workers,
        project=str(RUNS_DIR),
        name="equipment_yolo",
        exist_ok=True,
        pretrained=True,
        plots=True,
        patience=15,
    )

    best = RUNS_DIR / "equipment_yolo" / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit(f"Training finished but best weights were not found at {best}")

    metrics = getattr(results, "results_dict", {}) or {}
    for key in ("metrics/mAP50(B)", "metrics/mAP50-95(B)", "metrics/precision(B)", "metrics/recall(B)"):
        if key in metrics:
            print(f"{key}: {metrics[key]:.4f}")

    names = getattr(getattr(results, "model", None), "names", None)
    if not names:
        try:
            names = YOLO(str(best)).names
        except Exception:
            names = {}
    trained_names = [str(names[i]) for i in sorted(names)] if isinstance(names, dict) else list(names or [])
    print("Trained classes:", ", ".join(trained_names))
    missing = [c for c in EXPECTED_CLASSES if c not in trained_names]
    if missing:
        print("Note: these expected classes are not in the dataset:", ", ".join(missing))

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, output)
    print(f"Installed model: {output}")
    print("Restart the backend, then the photo check will use YOLO detection.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
