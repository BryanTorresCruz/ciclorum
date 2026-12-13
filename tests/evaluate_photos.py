#!/usr/bin/env python3
"""
Simple evaluation script for CicloRUM bicycle detection testing.
Run after YOLO model is set up.
Outputs a CSV with detected counts so you can add manual actual counts.
"""
import os
import csv
from pathlib import Path
from ultralytics import YOLO

# Capacity map based on RACK_INDEX.csv (estimated capacities)
RACK_CAPACITIES = {
    "Rack Centro Banco Popular Large 1#": ("centro-banco-popular-large-1", 20),
    "Rack Centro Banco Popular Large 2#": ("centro-banco-popular-large-2", 20),
    "Rack Centro Centro Small": ("centro-centro-small", 9),
    "Rack Biblioteca Derecha Large": ("biblioteca-derecha-large", 20),
    "⁠Rack Biblioteca Izquierda Small": ("biblioteca-izquierda-small", 9),
    # Add more as needed
}

PHOTO_ROOT = Path("/Users/angelburgos/Downloads/campus_photos")
MODEL_PATH = "data/model-artifacts/yolo26x.pt"
OUTPUT_CSV = "tests/my_detection_results.csv"

def main():
    print("Loading YOLO26x model...")
    model = YOLO(MODEL_PATH)
    print("Model ready. Scanning photos...")

    results = []
    image_paths = list(PHOTO_ROOT.rglob("*.jpg")) + list(PHOTO_ROOT.rglob("*.jpeg"))
    image_paths = [p for p in image_paths if "__MACOSX" not in str(p)]

    for i, img_path in enumerate(sorted(image_paths), 1):
        rel = img_path.relative_to(PHOTO_ROOT)
        folder = rel.parts[0] if len(rel.parts) > 1 else "loose"
        rack_id, capacity = RACK_CAPACITIES.get(folder, ("unknown", None))

        try:
            preds = model.predict(str(img_path), conf=0.25, iou=0.5, classes=[1], verbose=False)
            detected = len(preds[0].boxes) if preds and preds[0].boxes is not None else 0
            confs = [round(float(c), 3) for c in preds[0].boxes.conf] if detected else []
        except Exception as e:
            detected = -1
            confs = [str(e)]

        results.append({
            "image": str(rel),
            "folder": folder,
            "rack_id": rack_id,
            "configured_capacity": capacity or "",
            "detected_bicycles": detected,
            "avg_confidence": round(sum(confs)/len(confs), 3) if confs and detected > 0 else "",
            "actual_bicycles": "",          # FILL THIS MANUALLY
            "absolute_error": "",           # FILL LATER: abs(detected - actual)
            "notes": "",                    # e.g. "occluded", "poor light", "scooters present"
            "privacy_ok": "yes",            # change to no if faces/plates visible
        })
        if i % 10 == 0:
            print(f"  Processed {i}/{len(image_paths)}")

    with open(OUTPUT_CSV, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)

    print(f"\nDone. Results written to {OUTPUT_CSV}")
    print(f"Total images processed: {len(results)}")
    print("Next: Open the CSV, fill 'actual_bicycles' by counting bikes in each photo, then compute errors.")

if __name__ == "__main__":
    main()
