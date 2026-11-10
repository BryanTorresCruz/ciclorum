"""Optional real-model checks; personal photos stay outside the repository.

Set CICLORUM_TEST_PHOTO_DIR to the directory containing the supplied rack photos.
These are development regression cases, not a held-out accuracy benchmark.
"""
import os
from pathlib import Path
import unittest

from werkzeug.datastructures import FileStorage

from app.services import analyze_upload, get_locations


@unittest.skipUnless(os.getenv('CICLORUM_TEST_PHOTO_DIR'), 'Local photo fixtures not configured')
class LocalScanRegressions(unittest.TestCase):
    def check_photo(self, timestamp, expected):
        path = Path(os.environ['CICLORUM_TEST_PHOTO_DIR']) / f'WhatsApp Image 2026-11-06 at {timestamp} PM.jpeg'
        for mode in ('standard', 'detailed'):
            with self.subTest(mode=mode), path.open('rb') as photo:
                result = analyze_upload(FileStorage(stream=photo, filename='rack.jpeg'), get_locations()[0]['id'], mode)
            self.assertEqual(result['detected_bicycles'], expected)
            self.assertEqual(len(result['detections']), expected)
            self.assertTrue(result['review_required'])

    def test_overlapping_conventional_and_electric_bike(self):
        self.check_photo('3.06.44', 2)

    def test_previous_three_bike_photo(self):
        self.check_photo('3.06.38', 3)
