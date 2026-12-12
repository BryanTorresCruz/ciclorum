from contextlib import closing
from functools import lru_cache
from threading import Lock

import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from werkzeug.security import check_password_hash, generate_password_hash

ROOT = Path(__file__).resolve().parents[1]
LOCATIONS_FILE = ROOT / "data" / "locations.json"
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_BYTES = 10 * 1024 * 1024


def get_locations():
    with LOCATIONS_FILE.open(encoding="utf-8") as file:
        return json.load(file)


def get_sections():
    with (ROOT / "data" / "sections.json").open(encoding="utf-8") as file:
        configured = json.load(file)
    names = list(dict.fromkeys([item["name"] for item in configured] + [rack.get("section", rack["area"]) for rack in get_locations()]))
    racks = get_locations()
    return [{"name": name, "rack_count": sum(rack.get("section", rack["area"]) == name for rack in racks)} for name in names]


def initialize_report_store(database):
    Path(database).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location_id TEXT NOT NULL,
                available_spaces INTEGER NOT NULL,
                reported_at TEXT NOT NULL
            )"""
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS reports_location_time ON reports(location_id, reported_at DESC)"
        )
        columns = {row[1] for row in connection.execute("PRAGMA table_info(reports)")}
        if "blurred_photo" not in columns:
            connection.execute("ALTER TABLE reports ADD COLUMN blurred_photo BLOB")


def initialize_user_store(database):
    Path(database).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                display_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def create_user(database, email, display_name, password):
    password_hash = generate_password_hash(password)
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(sqlite3.connect(database)) as connection, connection:
        cursor = connection.execute(
            "INSERT INTO users(email, display_name, password_hash, created_at) VALUES (?, ?, ?, ?)",
            (email, display_name, password_hash, created_at),
        )
        return cursor.lastrowid


def get_user_by_email(database, email):
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT id, email, display_name, password_hash FROM users WHERE email = ? COLLATE NOCASE",
            (email,),
        ).fetchone()
    return dict(row) if row else None


def verify_password(password_hash, password):
    return check_password_hash(password_hash, password)


def get_latest_reports(database):
    locations = get_locations()
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.row_factory = sqlite3.Row
        latest = {
            row["location_id"]: dict(row)
            for row in connection.execute(
                """SELECT r.location_id, r.available_spaces, r.reported_at
                   FROM reports r
                   INNER JOIN (SELECT location_id, MAX(id) AS newest_id
                               FROM reports GROUP BY location_id) latest
                   ON r.id = latest.newest_id"""
            )
        }
    now = datetime.now(timezone.utc)
    return [_report_details(latest.get(location["id"]), location, now) for location in locations]


def _report_details(row, location, now):
    threshold = int(location.get("freshness_minutes", 30))
    seconds = max(0, (now - datetime.fromisoformat(row["reported_at"])).total_seconds()) if row else None
    fresh = seconds is not None and seconds <= threshold * 60
    return {
        "location_id": location["id"],
        "available_spaces": row["available_spaces"] if row else None,
        "reported_at": row["reported_at"] if row else None,
        "age_minutes": int(seconds // 60) if seconds is not None else None,
        "fresh": fresh,
        "freshness_minutes": threshold,
        "status": "no_reports" if row is None else ("fresh" if fresh else "outdated"),
    }


def get_report_history(database, location_id):
    location = next((item for item in get_locations() if item["id"] == location_id), None)
    if location is None:
        raise ValueError("Select one of the supported rack locations.")
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT id, available_spaces, reported_at, blurred_photo IS NOT NULL AS has_photo FROM reports WHERE location_id = ? ORDER BY id DESC LIMIT 10",
            (location_id,),
        ).fetchall()
    now = datetime.now(timezone.utc)
    return {
        "location_id": location_id,
        "freshness_minutes": int(location.get("freshness_minutes", 30)),
        "reports": [_report_details(dict(row), location, now) for row in rows],
        "photo_report_id": rows[0]["id"] if rows and rows[0]["has_photo"] else None,
    }


def blur_report_photo(frame):
    """Create a subtly blurred, metadata-free preview, not an anonymized image."""
    height, width = frame.shape[:2]
    scale = min(1, 960 / max(height, width))
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    preview = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    obscured = cv2.GaussianBlur(preview, (0, 0), sigmaX=3.402, sigmaY=3.402)
    success, encoded = cv2.imencode(".jpg", obscured, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not success:
        raise ValueError("The private preview could not be created. Please try another photo.")
    return encoded.tobytes()


def get_latest_report_photo(database, location_id, report_id):
    with closing(sqlite3.connect(database)) as connection, connection:
        row = connection.execute(
            "SELECT id, blurred_photo FROM reports WHERE location_id = ? ORDER BY id DESC LIMIT 1",
            (location_id,),
        ).fetchone()
    if row is None or row[0] != report_id or row[1] is None:
        return None
    return row[1]


def submit_report(upload, location_id, available_spaces, database):
    location = next((item for item in get_locations() if item["id"] == location_id), None)
    if location is None:
        raise ValueError("Select one of the supported rack locations.")
    try:
        available = int(available_spaces)
    except (TypeError, ValueError):
        raise ValueError("Enter the number of free rack positions you saw.")
    capacity = int(location.get("capacity_max", location["capacity"]))
    if available < 0 or available > capacity:
        raise ValueError(f"Enter a number from 0 to {capacity} for this rack.")

    frame, _raw = _read_and_check_image(upload)
    # Process the original only in memory. Persist only the obscured derivative.
    blurred_photo = blur_report_photo(frame)
    reported_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("UPDATE reports SET blurred_photo = NULL WHERE location_id = ? AND blurred_photo IS NOT NULL", (location_id,))
        connection.execute(
            "INSERT INTO reports(location_id, available_spaces, reported_at, blurred_photo) VALUES (?, ?, ?, ?)",
            (location_id, available, reported_at, blurred_photo),
        )
    return {
        "location_id": location_id,
        "location": location["name"],
        "available_spaces": available,
        "capacity": capacity,
        "reported_at": reported_at,
        "status": "community_report",
        "message": "Thanks for sharing. This is a rider-reported snapshot, not a live or AI-verified count.",
        "image_quality": {"width": int(frame.shape[1]), "height": int(frame.shape[0])},
    }


_INFERENCE_LOCK = Lock()


def _model_paths():
    model = Path(os.getenv("CICLORUM_YOLO_MODEL", str(ROOT / "data" / "model-artifacts" / "yolo26x.pt")))
    if not model.is_file():
        raise RuntimeError("Bicycle counting is unavailable. The local YOLO model is not installed. You can still submit a rider report.")
    return (str(model),)


@lru_cache(maxsize=1)
def _load_bicycle_detector(model_path):
    # Disable network access/telemetry and automatic dependency downloads before import.
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / "instance" / "ultralytics"))
    try:
        from ultralytics import YOLO, settings
    except ImportError as exc:
        raise RuntimeError("The bicycle detector needs its dependencies installed. You can still submit a rider report.") from exc
    settings.update({"sync": False})
    model = YOLO(model_path, task="detect")
    from app.vision import bicycle_class_ids
    bicycle_ids = bicycle_class_ids(model.names)
    if not bicycle_ids:
        raise RuntimeError("The configured model has no bicycle class.")
    return model, bicycle_ids


def _read_and_check_image(upload):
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
    return frame, raw


def estimate_rack_availability(location, bicycles, scooters=None):
    """Preserve capacity uncertainty; offer the lower free-space estimate for review."""
    capacity_min = int(location.get("capacity_min", location["capacity"]))
    capacity_max = int(location.get("capacity_max", location["capacity"]))
    if capacity_min <= 0 or capacity_max < capacity_min:
        raise ValueError("This rack needs a valid positive capacity before estimating availability.")
    occupied = bicycles + (scooters if scooters is not None else 0)
    available_min = max(0, capacity_min - occupied)
    available_max = max(0, capacity_max - occupied)
    full_min = round(min(capacity_max, occupied) / capacity_max * 100, 1)
    full_max = round(min(capacity_min, occupied) / capacity_min * 100, 1)
    notes = ["Assumes one detected vehicle uses one space. Review the photo before sharing."]
    if capacity_min != capacity_max:
        notes.append(f"Rack capacity is estimated at {capacity_min}–{capacity_max} spaces; free spaces and percentages are shown as ranges. The report button uses the lower free-space estimate.")
    if occupied == 0:
        notes.append("No vehicles were detected; this does not confirm the rack is empty.")
    if occupied > capacity_max:
        notes.append("Detections exceed capacity. Check the rack selection and numbered boxes.")
    elif occupied > capacity_min:
        notes.append("Detections exceed the lower capacity estimate; confirm the rack's actual capacity.")
    if scooters is None:
        notes.append("Scooters are not included because this model cannot count them.")
    return {
        "rack_capacity": capacity_max,
        "rack_capacity_min": capacity_min,
        "rack_capacity_max": capacity_max,
        "capacity_status": location.get("capacity_status", "sample"),
        "detected_occupied_spaces": occupied,
        "estimated_available_spaces": available_min,
        "estimated_available_spaces_min": available_min,
        "estimated_available_spaces_max": available_max,
        "estimated_full_percent": full_max,
        "estimated_full_percent_min": full_min,
        "estimated_full_percent_max": full_max,
        "estimated_free_percent": round(100 - full_max, 1),
        "estimated_free_percent_min": round(100 - full_max, 1),
        "estimated_free_percent_max": round(100 - full_min, 1),
        "over_capacity": occupied > capacity_max,
        "availability_warning": " ".join(notes),
    }


def analyze_upload(upload, location_id, scan_mode="standard"):
    if scan_mode not in {"standard", "detailed"}:
        raise ValueError("Choose Standard or Detailed scanning.")
    location = next((item for item in get_locations() if item["id"] == location_id), None)
    if location is None:
        raise ValueError("Select one of the supported rack locations.")
    frame, _raw = _read_and_check_image(upload)
    started = time.perf_counter()
    try:
        threshold = float(os.getenv("CICLORUM_CONFIDENCE_THRESHOLD", "0.25"))
        if not 0 < threshold < 1:
            raise ValueError("Invalid model threshold")
        with _INFERENCE_LOCK:
            detector, bicycle_ids = _load_bicycle_detector(*_model_paths())
            from app.vision import scan_views
            candidates, scan_info = scan_views(detector, bicycle_ids, frame, threshold, scan_mode)
        confidences = [item["score"] for item in candidates if item["kind"] == "bicycle"]
        coordinates = [item["box"] for item in candidates]
        height, width = frame.shape[:2]
        detections = [{"kind": item["kind"], "x": round(max(0, float(x1)) / width, 5),
                       "y": round(max(0, float(y1)) / height, 5),
                       "width": round(max(0, min(width, float(x2)) - max(0, float(x1))) / width, 5),
                       "height": round(max(0, min(height, float(y2)) - max(0, float(y1))) / height, 5)}
                      for item, (x1, y1, x2, y2) in zip(candidates, coordinates)]
    except (cv2.error, OSError, ValueError, ImportError) as exc:
        raise RuntimeError("Bicycle counting could not run with the current model. You can still submit a rider report.") from exc
    scooter_count = sum(item["kind"] == "scooter" for item in candidates) if scan_info["scooter_supported"] else None
    return {
        **estimate_rack_availability(location, len(confidences), scooter_count),
        "location": location["name"],
        "location_id": location_id,
        "detected_bicycles": len(confidences),
        "detections": detections,
        "detected_scooters": scooter_count,
        "scan_mode": scan_mode,
        "scan_info": scan_info,
        "model": Path(_model_paths()[0]).stem,
        "review_required": True,
        "confidence": round(float(np.mean(confidences)), 3) if confidences else None,
        "analyzed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "processing_seconds": round(time.perf_counter() - started, 2),
        "status": "bicycle_detection",
        "warning": "AI estimate: verify every highlighted bicycle. Overlapping bikes and small electric bikes can be missed; a high detection score does not guarantee a correct total. Photograph only the selected rack and review the result.",
    }
