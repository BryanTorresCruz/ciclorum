import unittest
from unittest.mock import Mock

import numpy as np

from app.vision import bicycle_class_ids, merge_views, scan_views


def candidate(box, score=.8, kind='bicycle'):
    return {'box': box, 'score': score, 'kind': kind}


def prediction(rows):
    result = Mock()
    result.boxes.cls.cpu.return_value.numpy.return_value = np.array([row[0] for row in rows])
    result.boxes.conf.cpu.return_value.numpy.return_value = np.array([row[1] for row in rows])
    result.boxes.xyxy.cpu.return_value.numpy.return_value = np.array([row[2] for row in rows]).reshape(-1, 4)
    return [result]


class MultiViewTests(unittest.TestCase):
    def test_explicit_electric_bike_labels_are_bicycles(self):
        names = {0:'bicycle', 1:'electric_bike', 2:'E-Bike', 3:'electric bicycle', 4:'motorcycle', 5:'electric_scooter'}
        self.assertEqual(bicycle_class_ids(names), [0,1,2,3])

    def test_standard_mode_recovers_a_distinct_bike_in_mirrored_view(self):
        detector = Mock()
        detector.names = {1:'bicycle'}
        detector.predict.side_effect = [prediction([(1,.8,[20,40,100,180])]), prediction([(1,.8,[300,40,380,180]),(1,.7,[240,100,290,230])])]
        items, info = scan_views(detector,[1],np.zeros((300,400,3),np.uint8),.25,'standard')
        self.assertEqual(len(items), 2)
        self.assertEqual(items[1]['box'], [110,100,160,230])
        self.assertEqual(info['passes'], 2)
        self.assertTrue(info['view_disagreement'])

    def test_duplicate_views_do_not_inflate_count(self):
        views = [[candidate([10, 10, 100, 100])], [candidate([12, 12, 102, 102])]]
        merged, ambiguous = merge_views(views)
        self.assertEqual(len(merged), 1)
        self.assertFalse(ambiguous)

    def test_baseline_overlapping_bicycles_remain_separate(self):
        original = [candidate([0, 0, 100, 100]), candidate([20, 20, 120, 120])]
        merged, _ = merge_views([original, [candidate([1, 1, 101, 101])]])
        self.assertEqual(len(merged), 2)

    def test_contained_candidate_is_flagged_instead_of_confident_extra(self):
        merged, ambiguous = merge_views([[candidate([0, 0, 100, 100])], [candidate([20, 20, 50, 50])]])
        self.assertEqual(len(merged), 1)
        self.assertTrue(ambiguous)

    def test_mirror_coordinates_map_to_original(self):
        detector = Mock()
        detector.names = {1: 'bicycle'}
        detector.predict.side_effect = [prediction([(1,.8,[370,20,390,40])]), prediction([(1,.8,[10,20,30,40])])] + [prediction([])]*5
        detections, info = scan_views(detector, [1], np.zeros((300,400,3),np.uint8), .25, 'detailed')
        self.assertEqual(len(detections), 1)
        self.assertEqual(detections[0]['box'], [370,20,390,40])
        self.assertEqual(info['passes'], 7)
        for call in detector.predict.call_args_list:
            self.assertFalse(call.kwargs['save'])
            self.assertFalse(call.kwargs['save_crop'])

    def test_tile_coordinates_and_internal_edge_rejection(self):
        detector = Mock()
        detector.names = {1: 'bicycle'}
        # Pass 4 is top-left; pass 5 is top-right, offset x=100 for a 400px frame.
        detector.predict.side_effect = [prediction([])]*3 + [prediction([(1,.9,[10,10,50,50]), (1,.9,[270,20,300,80])]), prediction([(1,.8,[60,20,100,60])])] + [prediction([])]*2
        detections, _ = scan_views(detector,[1],np.zeros((300,400,3),np.uint8),.25,'detailed')
        self.assertEqual([d['box'] for d in detections], [[10,10,50,50],[160,20,200,60]])

    def test_scooters_supported_only_with_dedicated_class(self):
        detector = Mock()
        detector.names = {1:'bicycle', 3:'motorcycle', 80:'electric_scooter'}
        detector.predict.side_effect = [prediction([(1,.8,[0,0,20,20]),(3,.9,[25,0,45,20]),(80,.8,[50,0,70,20])]), prediction([])]
        items, info = scan_views(detector,[1],np.zeros((300,400,3),np.uint8),.25,'standard')
        self.assertEqual([item['kind'] for item in items], ['bicycle','scooter'])
        self.assertTrue(info['scooter_supported'])


if __name__ == '__main__':
    unittest.main()
