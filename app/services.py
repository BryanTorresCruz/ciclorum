import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LOCATIONS_FILE = ROOT / "data" / "locations.json"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_BYTES = 10 * 1024 * 1024


def get_locations():
    with LOCATIONS_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def _model_paths():
    config = os.getenv("CICLORUM_MODEL_CONFIG")
    weights = os.getenv("CICLORUM_MODEL_WEIGHTS")
    names = os.getenv("CICLORUM_MODEL_NAMES")
    if not config or not weights or not Path(config).is_file() or not Path(weights).is_file():
        raise RuntimeError(
            "The campus vision model is not configured yet. No availability estimate was created. "
            "Set CICLORUM_MODEL_CONFIG and CICLORUM_MODEL_WEIGHTS after training and validating the model."
        )
    return config, weights, names


def analyze_upload(upload, location_id):
    location = next((item for item in get_locations() if item["id"] == location_id), None)
    if location is None:
        raise ValueError("Select one of the supported rack locations.")
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Use a JPG, PNG, or WEBP image.")
    raw = upload.stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("The image is larger than the 10 MB limit.")
    if not raw:
        raise ValueError("The selected image is empty.")
    frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise ValueError("This image could not be opened. Try another JPG, PNG, or WEBP photo.")
    height, width = frame.shape[:2]
    if min(width, height) < 240:
        raise ValueError("The photo is too small to assess. Use an image at least 240 pixels wide and tall.")
    blur_score = float(cv2.Laplacian(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
    brightness = float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).mean())
    if blur_score < 22:
        raise ValueError("This photo looks too blurry for a dependable estimate. Try a sharper image.")
    if brightness < 28 or brightness > 238:
        raise ValueError("Lighting is too dark or washed out. Try again in more even light.")

    config, weights, names_path = _model_paths()
    started = time.perf_counter()
    net = cv2.dnn.readNetFromDarknet(config, weights)
    names = []
    if names_path and Path(names_path).is_file():
        names = Path(names_path).read_text(encoding="utf-8").splitlines()
    labels = {index: name.strip().lower() for index, name in enumerate(names)}
    output_layers = net.getUnconnectedOutLayersNames()
    blob = cv2.dnn.blobFromImage(frame, 1 / 255.0, (416, 416), swapRB=True, crop=False)
    net.setInput(blob)
    outputs = net.forward(output_layers)
    threshold = float(os.getenv("CICLORUM_CONFIDENCE_THRESHOLD", "0.55"))
    detections = []
    for output in outputs:
        for row in output:
            scores = row[5:]
            if scores.size == 0:
                continue
            class_id = int(np.argmax(scores))
            confidence = float(scores[class_id])
            label = labels.get(class_id, "")
            if confidence >= threshold and any(kind in label for kind in ("bicycle", "bike", "scooter")):
                detections.append(confidence)
    elapsed = round(time.perf_counter() - started, 2)
    occupied = min(len(detections), int(location["capacity"]))
    confidence = round(float(np.mean(detections)), 2) if detections else 0.0
    return {
        "location": location["name"],
        "location_id": location["id"],
        "available_estimate": max(0, int(location["capacity"]) - occupied),
        "capacity": int(location["capacity"]),
        "detected_vehicles": len(detections),
        "confidence": confidence,
        "analyzed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "processing_seconds": elapsed,
        "status": "estimate",
        "warning": "Photo-based estimate; availability can change before you arrive. Counts need rack-specific validation.",
        "image_quality": {"width": width, "height": height, "blur_score": round(blur_score, 1), "brightness": round(brightness, 1)},
    }
