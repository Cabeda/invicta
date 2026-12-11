"""Check that an uncovered detour need not discard its shared-stop sections."""
import unittest

from corridor_supply import clip


class CorridorSupplyTests(unittest.TestCase):
    def test_separate_sections_preserve_official_trip_and_shared_calls(self):
        calls = [{'stop_id': f'S{i}', 'departure': i * 60, 'arrival': i * 60} for i in range(10)]
        trip = {'trip_id': 'operator-trip', 'pattern_id': 'pattern', 'calls': calls}
        reference = {'trips': [trip], 'patterns': {'pattern': {'shape_id': 'shape',
                     'stop_ids': [call['stop_id'] for call in calls]}},
                     'stops': {call['stop_id']: {} for call in calls}}
        routes = {'shapes.txt': [{'shape_id': 'shape', 'shape_pt_sequence': str(i),
                                   'shape_dist_traveled': str(100 * i), 'shape_pt_lat': '41.1',
                                   'shape_pt_lon': str(-8.6 + i / 1000)} for i in range(10)],
                  'stop_times.txt': [{'trip_id': 'operator-trip', 'stop_sequence': str(i),
                                      'shape_dist_traveled': str(100 * i)} for i in range(10)]}
        clipped = clip(reference, routes, {'S1', 'S2', 'S8', 'S9'}, 1, segmented=True)
        self.assertEqual([row['trip_id'] for row in clipped['trips']], ['operator-trip', 'operator-trip'])
        self.assertEqual([row['segment_id'] for row in clipped['trips']], ['0-3', '7-9'])
        self.assertEqual([row['calls'] for row in clipped['trips']], [calls[:4], calls[7:]])
