import unittest

from app.services import get_locations, get_sections


class StationDirectoryTests(unittest.TestCase):
    def test_sections_report_real_counts_without_inventing_engineering_racks(self):
        sections = {section['name']: section['rack_count'] for section in get_sections()}
        self.assertEqual(sections['Centro de Estudiante'],8)
        self.assertEqual(sections['Edificio de Ingeniería'],0)

    def test_real_directory_replaces_test_racks(self):
        racks = get_locations()
        self.assertEqual(len(racks),8)
        self.assertEqual(len({rack['id'] for rack in racks}),8)
        self.assertTrue(all(rack['section']=='Centro de Estudiante' for rack in racks))
        self.assertFalse(any(rack['id'].startswith('test-rack-') for rack in racks))
        for rack in racks:
            expected = (8,9) if rack['size']=='small' else (18,20)
            self.assertEqual((rack['capacity_min'],rack['capacity_max']),expected)
            self.assertEqual(rack['capacity_status'],'estimated')
        self.assertEqual(sum(rack['id'].startswith('biblioteca-derecha-small-') for rack in racks),3)
