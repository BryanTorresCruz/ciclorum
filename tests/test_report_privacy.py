import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
from flask import Flask
from werkzeug.datastructures import FileStorage

from app.routes import api
from tests.fixtures import TEST_LOCATIONS
from app.services import blur_report_photo, get_report_history, initialize_report_store, submit_report


class ReportPrivacyTests(unittest.TestCase):
    def setUp(self):
        locations_patch = patch('app.services.get_locations', return_value=TEST_LOCATIONS)
        locations_patch.start()
        self.addCleanup(locations_patch.stop)
        test_work = Path(__file__).resolve().parents[1] / "work"
        test_work.mkdir(exist_ok=True)
        self.folder = tempfile.TemporaryDirectory(dir=test_work)
        self.addCleanup(self.folder.cleanup)
        self.database = str(Path(self.folder.name) / "reports.sqlite")
        initialize_report_store(self.database)
        # Synthetic texture passes photo validation without using personal images.
        frame = np.random.default_rng(42).integers(40, 210, (360, 640, 3), dtype=np.uint8)
        cv2.putText(frame, "PRIVATE NAME 12345", (20, 180), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
        self.frame = frame
        success, encoded = cv2.imencode(".jpg", frame)
        self.assertTrue(success)
        marker = b"private-location-metadata"
        original = encoded.tobytes()
        self.raw = original[:2] + b"\xff\xfe" + (len(marker) + 2).to_bytes(2, "big") + marker + original[2:]
        app = Flask(__name__)
        app.config["REPORT_DATABASE"] = self.database
        app.register_blueprint(api)
        self.client = app.test_client()

    def submit(self, location="test-rack-1"):
        return submit_report(FileStorage(stream=io.BytesIO(self.raw), filename="private-name.jpg"), location, 2, self.database)

    def test_only_blurred_metadata_free_copy_is_stored_and_served(self):
        self.submit()
        info = get_report_history(self.database, "test-rack-1")
        report_id = info["photo_report_id"]
        response = self.client.get(f"/api/reports/test-rack-1/photo?report_id={report_id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/jpeg")
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertNotEqual(response.data, self.raw)
        self.assertNotIn(b"private-location-metadata", response.data)
        blurred = cv2.imdecode(np.frombuffer(response.data, np.uint8), cv2.IMREAD_COLOR)
        self.assertLessEqual(max(blurred.shape[:2]), 960)
        detail = cv2.Laplacian(cv2.cvtColor(blurred, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        original_detail = cv2.Laplacian(cv2.cvtColor(self.frame, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        self.assertLess(detail, original_detail)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute("SELECT blurred_photo FROM reports").fetchone()[0], response.data)

    def test_subtle_blur_preserves_visible_scene_structure(self):
        frame = np.full((480, 640, 3), 20, dtype=np.uint8)
        for x in range(0, 640, 40):
            frame[:, x:x+20] = 230
        preview = cv2.imdecode(np.frombuffer(blur_report_photo(frame), np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(preview.shape, frame.shape)
        # Broad scene features should remain distinct instead of becoming a wash.
        self.assertGreater(float(preview[240,10].mean()) - float(preview[240,30].mean()), 150)

    def test_replacement_keeps_only_latest_photo_per_station(self):
        self.submit()
        old_id = get_report_history(self.database, "test-rack-1")["photo_report_id"]
        self.submit("test-rack-2")
        self.submit()
        self.assertEqual(self.client.get(f"/api/reports/test-rack-1/photo?report_id={old_id}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/reports/test-rack-2/photo?report_id={old_id}").status_code, 404)
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reports WHERE blurred_photo IS NOT NULL").fetchone()[0], 2)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM reports").fetchone()[0], 3)

    def test_missing_or_invalid_photo_reference_returns_no_image(self):
        for suffix in ("", "?report_id=abc", "?report_id=999"):
            response = self.client.get("/api/reports/test-rack-1/photo" + suffix)
            self.assertEqual(response.status_code, 404)
            self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertIsNone(get_report_history(self.database, "test-rack-1")["photo_report_id"])

    def test_blur_failure_does_not_save_original_or_replace_previous_preview(self):
        self.submit()
        before = get_report_history(self.database, "test-rack-1")
        with patch("app.services.cv2.imencode", return_value=(False, None)):
            with self.assertRaises(ValueError):
                self.submit()
        self.assertEqual(before, get_report_history(self.database, "test-rack-1"))

    def test_existing_database_migration_is_repeatable(self):
        legacy = str(Path(self.folder.name) / "legacy.sqlite")
        with closing(sqlite3.connect(legacy)) as db, db:
            db.execute("CREATE TABLE reports (id INTEGER PRIMARY KEY, location_id TEXT, available_spaces INTEGER, reported_at TEXT)")
            db.execute("INSERT INTO reports VALUES (1, 'test-rack-1', 3, '2026-01-01T12:00:00+00:00')")
        initialize_report_store(legacy)
        initialize_report_store(legacy)
        history = get_report_history(legacy, "test-rack-1")
        self.assertEqual(history["reports"][0]["available_spaces"], 3)
        self.assertIsNone(history["photo_report_id"])


if __name__ == "__main__":
    unittest.main()
