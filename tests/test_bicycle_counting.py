import io
import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np
from flask import Flask

from app.routes import api
from tests.fixtures import TEST_LOCATIONS


class BicycleCountingTests(unittest.TestCase):
    def setUp(self):
        locations_patch = patch('app.services.get_locations', return_value=TEST_LOCATIONS)
        locations_patch.start()
        self.addCleanup(locations_patch.stop)
        app = Flask(__name__)
        app.register_blueprint(api)
        self.client = app.test_client()
        frame = np.random.default_rng(7).integers(40, 210, (300, 400, 3), dtype=np.uint8)
        self.image = cv2.imencode('.jpg', frame)[1].tobytes()

    def analyze(self):
        return self.client.post('/api/analyze', data={
            'location_id': 'test-rack-1', 'scan_mode': 'standard',
            'photo': (io.BytesIO(self.image), 'photo.jpg'),
        })

    @patch('app.services._load_bicycle_detector')
    @patch('app.services._model_paths', return_value=('model.pt',))
    def test_counts_only_bicycles_and_requests_duplicate_suppression(self, paths, load):
        detector = Mock()
        detector.names = {0:"person",1:"bicycle",2:"car"}
        prediction = Mock()
        prediction.boxes.cls.cpu.return_value.numpy.return_value = np.array([0,1,2,1])
        prediction.boxes.conf.cpu.return_value.numpy.return_value = np.array([.9,.8,.7,.6])
        prediction.boxes.xyxy.cpu.return_value.numpy.return_value = np.array([[0,0,20,20]]*4)
        empty = Mock()
        empty.boxes.cls.cpu.return_value.numpy.return_value = np.array([])
        empty.boxes.conf.cpu.return_value.numpy.return_value = np.array([])
        empty.boxes.xyxy.cpu.return_value.numpy.return_value = np.empty((0,4))
        detector.predict.side_effect = [[prediction], [empty]]
        load.return_value = detector, {1}
        response = self.analyze()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['detected_bicycles'], 2)
        self.assertEqual(response.json['rack_capacity'], 8)
        self.assertEqual(response.json['estimated_available_spaces'], 6)
        self.assertAlmostEqual(response.json['confidence'], .7)
        self.assertEqual(detector.predict.call_args.kwargs['classes'], [1])
        self.assertFalse(detector.predict.call_args.kwargs['save'])
        self.assertFalse(detector.predict.call_args.kwargs['save_crop'])
        self.assertEqual(len(response.json['detections']), 2)

    @patch('app.services._load_bicycle_detector')
    @patch('app.services._model_paths', return_value=('model.pt',))
    def test_zero_detections_are_not_a_confident_empty_rack(self, paths, load):
        detector = Mock()
        detector.names = {0:"person",1:"bicycle",2:"car"}
        prediction = Mock()
        prediction.boxes.cls.cpu.return_value.numpy.return_value = np.array([])
        prediction.boxes.conf.cpu.return_value.numpy.return_value = np.array([])
        prediction.boxes.xyxy.cpu.return_value.numpy.return_value = np.empty((0,4))
        empty = Mock()
        empty.boxes.cls.cpu.return_value.numpy.return_value = np.array([])
        empty.boxes.conf.cpu.return_value.numpy.return_value = np.array([])
        empty.boxes.xyxy.cpu.return_value.numpy.return_value = np.empty((0,4))
        detector.predict.side_effect = [[prediction], [empty]]
        load.return_value = detector, {1}
        response = self.analyze()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json['detected_bicycles'], 0)
        self.assertIsNone(response.json['confidence'])
        self.assertIn('does not confirm the rack is empty', response.json['availability_warning'])
        self.assertTrue(response.json['review_required'])

    @patch('app.services._model_paths', side_effect=RuntimeError('Model unavailable'))
    def test_unavailable_model_does_not_invent_a_count(self, paths):
        response = self.analyze()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('detected_bicycles', response.json)
        self.assertNotIn('estimated_available_spaces', response.json)

    def test_unsupported_station_is_rejected(self):
        response = self.client.post('/api/analyze', data={
            'location_id': 'missing', 'photo': (io.BytesIO(self.image), 'photo.jpg'),
        })
        self.assertEqual(response.status_code, 400)


if __name__ == '__main__':
    unittest.main()
