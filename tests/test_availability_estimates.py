import unittest

from app.services import estimate_rack_availability


class AvailabilityEstimateTests(unittest.TestCase):
    def test_small_and_large_capacity_ranges_remain_uncertain(self):
        for low, high in [(8,9),(18,20)]:
            with self.subTest(low=low):
                result = estimate_rack_availability({'capacity':high, 'capacity_min':low, 'capacity_max':high, 'capacity_status':'estimated'}, 2)
                self.assertEqual(result['estimated_available_spaces_min'],low-2)
                self.assertEqual(result['estimated_available_spaces_max'],high-2)
                self.assertEqual(result['estimated_full_percent_min'],round(2/high*100,1))
                self.assertEqual(result['estimated_full_percent_max'],round(2/low*100,1))
                self.assertEqual(result['estimated_available_spaces'],low-2)
                self.assertEqual(result['capacity_status'],'estimated')

    def test_count_between_capacity_bounds_has_zero_lower_estimate(self):
        result = estimate_rack_availability({'capacity':9,'capacity_min':8,'capacity_max':9},9)
        self.assertEqual(result['estimated_available_spaces_min'],0)
        self.assertEqual(result['estimated_available_spaces_max'],0)
        self.assertFalse(result['over_capacity'])

    def test_capacity_percentages_are_rounded_and_bounded(self):
        for capacity, detected, full in [(8,2,25), (16,2,12.5), (9,2,22.2), (8,0,0), (8,8,100), (8,10,100)]:
            with self.subTest(capacity=capacity, detected=detected):
                result = estimate_rack_availability({'capacity': capacity}, detected)
                self.assertEqual(result['estimated_full_percent'], full)
                self.assertEqual(result['estimated_free_percent'], round(100-full,1))

    def test_selected_rack_capacity_changes_the_estimate(self):
        for capacity, expected in [(8, 6), (16, 14), (9, 7)]:
            with self.subTest(capacity=capacity):
                result = estimate_rack_availability({'capacity': capacity, 'capacity_status': 'sample'}, 2)
                self.assertEqual(result['estimated_available_spaces'], expected)
                self.assertEqual(result['rack_capacity'], capacity)
                self.assertEqual(result['detected_occupied_spaces'], 2)
                self.assertEqual(result['capacity_status'], 'sample')

    def test_full_and_over_capacity_never_return_negative_spaces(self):
        for detected in (8, 10):
            result = estimate_rack_availability({'capacity': 8}, detected)
            self.assertEqual(result['estimated_available_spaces'], 0)
            self.assertEqual(result['detected_occupied_spaces'], detected)
            self.assertEqual(result['over_capacity'], detected > 8)

    def test_zero_detections_does_not_claim_confirmed_empty(self):
        result = estimate_rack_availability({'capacity': 8}, 0)
        self.assertEqual(result['estimated_available_spaces'], 8)
        self.assertIn('does not confirm the rack is empty', result['availability_warning'])

    def test_only_supported_scooter_counts_are_subtracted(self):
        unsupported = estimate_rack_availability({'capacity': 8}, 2, None)
        supported = estimate_rack_availability({'capacity': 8}, 2, 1)
        self.assertEqual(unsupported['estimated_available_spaces'], 6)
        self.assertIn('Scooters are not included', unsupported['availability_warning'])
        self.assertEqual(supported['estimated_available_spaces'], 5)
        self.assertEqual(supported['detected_occupied_spaces'], 3)
        self.assertNotIn('Scooters are not included', supported['availability_warning'])
