"""Check shared assets and date-bound evidence through the portfolio interface."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stcp_portfolio import canonical_hash, compile_portfolio


class PortfolioTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.roster = {'schema': 'invicta.stcp-inventory.v1', 'agency': 'STCP', 'service_date': '2026-10-28',
                       'timezone': 'Europe/Lisbon', 'feed_sha256': 'fixture', 'source': 'https://stcp.pt',
                       'lines': [{'id': line, 'route_ids': [line], 'scheduled_trips': 1} for line in ('701', '702')]}
        self.plan = {'schema': 'invicta.stcp-plan.v1', 'feed_sha256': 'fixture', 'service_date': '2026-10-28',
                     'assets': {'porto:signal:177': {'label': 'Areosa'}}, 'candidates': {}, 'preparations': {},
                     'changes': {name: {'asset': 'porto:signal:177', 'start': start, 'end': end, 'action': name}
                                 for name, start, end in [('early', 0, 60), ('overlap', 50, 90), ('after', 60, 120)]}}

    def select(self, line, change, date='2026-10-28', tolerance=60):
        file = f'{line}.json'
        evidence = json.dumps({'schema': 'invicta.traffic-proposal.v1', 'line_id': line,
                               'lateness_tolerance_seconds': tolerance, 'cases': [
            {'id': 'case', 'coverage': {'full_service_day': True, 'scheduled_trips': 1}, 'gates': {'full': True},
             'full_day_pass': True, 'assessment_windows': {}, 'late': 0,
             'counts': {'collision_records': 0, 'requested_people': 0, 'completed_people': 0}}]}).encode()
        (self.root / file).write_bytes(evidence)
        self.plan['candidates'][line] = {'changes': [change], 'report': 'report/', 'evidence': {
            'file': file, 'sha256': sha256(evidence).hexdigest(), 'reference_date': date, 'cases': ['case'],
            'changes_sha256': canonical_hash({change: self.plan['changes'][change]})}}

    def test_overlap_conflicts_but_shared_change_is_applied_once(self):
        self.select('701', 'early')
        self.select('702', 'overlap')
        master = compile_portfolio(self.roster, self.plan, self.root)['master']
        self.assertEqual(master['conflicts'], [{'asset': 'porto:signal:177', 'changes': ['early', 'overlap'],
                                               'lines': ['701', '702'], 'start': 50, 'end': 60}])
        self.assertIsNone(master['joint_execution'])
        self.select('702', 'after')
        self.assertEqual(compile_portfolio(self.roster, self.plan, self.root)['master']['conflicts'], [])
        self.select('702', 'early')
        master = compile_portfolio(self.roster, self.plan, self.root)['master']
        self.assertEqual(len(master['changes']), 1)
        self.assertEqual(master['changes'][0]['lines'], ['701', '702'])
        self.assertEqual(master['timetable']['max_lateness_seconds'], 60)

    def test_line_evidence_cannot_cover_changed_actions_or_another_service_date(self):
        self.select('701', 'early', '2026-10-27')
        result = compile_portfolio(self.roster, self.plan, self.root)
        self.assertEqual(result['master']['missing_line_evidence'], ['701', '702'])
        self.plan['changes']['early']['end'] = 40
        with self.assertRaisesRegex(ValueError, 'changed its intervention'):
            compile_portfolio(self.roster, self.plan, self.root)

    def test_looser_tolerance_cannot_support_a_line_proposal(self):
        self.select('701', 'early', tolerance=61)
        with self.assertRaisesRegex(ValueError, '60-second timetable tolerance'):
            compile_portfolio(self.roster, self.plan, self.root)



class SharedCorridorTests(unittest.TestCase):
    def test_second_line_conflict_propagates_and_prevents_execution(self):
        from stcp_portfolio import ROOT, STUDY, read_json
        from shared_proposals import execution_settings
        roster, plan = [read_json(STUDY / n) for n in ('inventory.json', 'plan.json')]
        current = compile_portfolio(roster, plan, ROOT)
        self.assertTrue(current['corridor']['current'])
        for line in ('702', '703'):
            row = next(r for r in current['lines'] if r['id'] == line)
            self.assertIn('feira-shared-space', row['shared_changes'])
        plan['joint_proposals']['702'] = ['feira-shared-space']
        self.assertEqual(len(compile_portfolio(roster, plan)['master']['conflicts']), 0)
        plan['changes']['feira-alternative'] = dict(plan['changes']['feira-shared-space'], action={'type': 'in_lane'})
        plan['joint_proposals']['702'] = ['feira-alternative']
        updated = compile_portfolio(roster, plan, ROOT)
        master = updated['master']
        self.assertFalse(updated['corridor']['current'])
        self.assertIn('703', master['conflicts'][0]['lines'])
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            execution_settings(master['shared_proposal'], master, plan['corridor_lines'], 0, 99300)
