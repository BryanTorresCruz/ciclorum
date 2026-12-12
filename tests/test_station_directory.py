import unittest

from app.services import get_locations, get_sections


class StationDirectoryTests(unittest.TestCase):
    def test_sections_report_real_counts_without_inventing_engineering_racks(self):
        sections = {section['name']: section['rack_count'] for section in get_sections()}
        self.assertEqual(sections['Centro de Estudiante'],8)
        self.assertNotIn('Edificio de Ingeniería',sections)

    def test_real_directory_replaces_test_racks(self):
        racks = get_locations()
        self.assertEqual(len(racks),44)
        self.assertEqual(len({rack['id'] for rack in racks}),44)
        self.assertEqual(sum(rack['section']=='Centro de Estudiante' for rack in racks),8)
        self.assertFalse(any(rack['id'].startswith('test-rack-') for rack in racks))
        for rack in racks:
            expected = (8,9) if rack['size']=='small' else (18,20)
            self.assertEqual((rack['capacity_min'],rack['capacity_max']),expected)
            self.assertEqual(rack['capacity_status'],'estimated')
        self.assertEqual(sum(rack['id'].startswith('biblioteca-derecha-small-') for rack in racks),3)

    def test_new_locations_match_supplied_large_and_small_counts(self):
        expected = {
            'Biología': (2,0), 'INCI/INQU': (1,0), 'ADEM': (3,0),
            'Natatorio': (0,1), 'Coliseo Manual': (0,3), 'Gimnasio Espada': (0,1),
            'Enfermería': (1,1), 'Química': (3,0), 'Transporte': (2,1),
            'Sánchez Hidalgo': (0,2), 'ININ': (3,2), 'Estefani': (0,3),
            'INME': (1,0), 'Calvario': (2,1), 'Pinero': (1,1),
            'Ingeniería Agrícola': (1,0),
        }
        racks = get_locations()
        sections = {section['name']:section['rack_count'] for section in get_sections()}
        for name,(large,small) in expected.items():
            with self.subTest(location=name):
                selected = [rack for rack in racks if rack['section']==name]
                self.assertEqual(sum(rack['size']=='large' for rack in selected),large)
                self.assertEqual(sum(rack['size']=='small' for rack in selected),small)
                self.assertEqual(sections[name],large+small)
