import unittest

from stop_audit import close_arrivals, stop_outcome, visit_kind


class StopAuditTests(unittest.TestCase):
    def test_exact_one_minute_boundaries_and_arrival_departure_are_independent(self):
        self.assertEqual(stop_outcome('intermediate', 'stop', -60, 60), (True, True, True))
        self.assertEqual(stop_outcome('intermediate', 'stop', 60, 60), (True, True, True))
        self.assertEqual(stop_outcome('intermediate', 'stop', -61, 0), (False, True, False))
        self.assertEqual(stop_outcome('intermediate', 'stop', 61, 65), (False, False, False))
        self.assertEqual(stop_outcome('intermediate', 'stop', -5, -1), (True, False, False))
        self.assertEqual(stop_outcome('origin', 'stop', None, 0), (None, True, True))
        self.assertEqual(stop_outcome('terminal', 'stop', 60, None), (True, None, True))

    def test_request_stop_requires_a_timed_wait_or_a_stop_to_pass(self):
        pass_row = {'state': 'skippedOnDemand', 'started': '715', 'ended': '715'}
        wait_row = dict(pass_row, started='708', delay='0')
        self.assertEqual(visit_kind(pass_row, 715), 'pass')
        self.assertEqual(visit_kind(wait_row, 715), 'timed_wait')
        self.assertEqual(stop_outcome('intermediate', 'pass', 0, 0), (False, False, False))
        self.assertEqual(stop_outcome('intermediate', 'timed_wait', -7, 0), (True, True, True))
        self.assertEqual(stop_outcome('intermediate', 'unobserved', None, None), (False, False, False))

    def test_bunching_checks_only_adjacent_scheduled_pairs_with_two_arrivals(self):
        groups = {('in', 'A'): [(100, 'a', 683), (700, 'b', 703), (1300, 'c', None), (1900, 'd', 1900)],
                  ('out', 'A'): [(50, 'e', 70), (150, 'f', 120)]}
        result = close_arrivals(groups)
        self.assertEqual(result['checked_pairs'], 2)
        self.assertEqual(result['bunched_pairs'], 1)
        self.assertEqual(result['near_together_pairs'], 1)
        self.assertEqual(result['example']['planned_gap'], 600)
        self.assertEqual(result['example']['actual_gap'], 20)
