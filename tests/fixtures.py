"""Isolated legacy examples for tests, not displayed in the application directory."""
TEST_LOCATIONS = [
    {'id': rack_id, 'name': f'Fixture {index}', 'area': 'Test fixture',
     'capacity': capacity, 'capacity_status': 'sample', 'freshness_minutes': 30}
    for index, (rack_id, capacity) in enumerate([
        ('test-rack-1', 8), ('test-rack-2', 16), ('test-rack-3', 9)], 1)
]
