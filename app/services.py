from contextlib import closing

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
            "SELECT available_spaces, reported_at FROM reports WHERE location_id = ? ORDER BY id DESC LIMIT 10",
            (location_id,),
        ).fetchall()
    now = datetime.now(timezone.utc)
    return {
        "location_id": location_id,
        "freshness_minutes": int(location.get("freshness_minutes", 30)),
        "reports": [_report_details(dict(row), location, now) for row in rows],
    }


def submit_report(upload, location_id, available_spaces, database):
    location = next((item for item in get_locations() if item["id"] == location_id), None)
    if location is None:
        raise ValueError("Select one of the supported rack locations.")
    try:
        available = int(available_spaces)
    except (TypeError, ValueError):
        raise ValueError("Enter the number of free rack positions you saw.")
    capacity = int(location["capacity"])
    if available < 0 or available > capacity:
        raise ValueError(f"Enter a number from 0 to {capacity} for this sample rack.")

    frame, _raw = _read_and_check_image(upload)
    # The photo is only decoded in memory. The MVP stores the count and time, never the image.
    reported_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            "INSERT INTO reports(location_id, available_spaces, reported_at) VALUES (?, ?, ?)",
            (location_id, available, reported_at),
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


def analyze_upload(upload, location_id):
    location = next((item for item in get_locations() if item["id"] == location_id), None)
    if location is None:
        raise ValueError("Select one of the supported rack locations.")
    frame, _raw = _read_and_check_image(upload)
    height, width = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(gray.mean())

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
