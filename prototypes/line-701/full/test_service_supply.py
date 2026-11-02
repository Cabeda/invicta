"""Extra capacity is explicit and never substitutes for a published working."""
import json
import copy
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_investigation import native_fixture, empty_config
from priority_search import run_trial
from trial_evidence import load_trial
from priority_search import make_inputs
from prepare import digest
from investigation_loop import workload_context
from service_supply import supply_resources


class ServiceSupplyTests(unittest.TestCase):
    def test_advance_detection_profile_records_explicit_bounds_and_keeps_the_timetable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model = native_fixture(root)
            control = {**empty_config('detector-empty'), 'diagnostic_all_green': False,
                       'diagnostic_control': 'existing_signals', 'operational_lateness_seconds': 60}
            run_trial(model, root, control)
            config = {**control, 'id': 'advance-detector', 'diagnostic_control': None,
                'signal_priority': True, 'early_green': True,
                'extension_limit': 30, 'priority_detection_distance': 300,
                'readiness': {'source': str(root / 'detector-empty')},
                'hypothesis': {'change': 'Earlier detector and bounded longer extension',
                               'prediction': 'Record exact controller limits without changing a published call',
                               'evidence': 'Feasible native test model'}}
            result = run_trial(model, root, config)
            self.assertEqual(result['signal_priority']['detection_distance_metres'], 300)
            self.assertEqual(result['signal_priority']['extension_limit_seconds'], 30)
            self.assertTrue(result['signal_priority']['clearance_phases_preserved'])
            self.assertEqual(result['metrics']['planned'], 2)
            self.assertTrue(result['operational_metrics']['passes'])

    def test_unfinished_departed_buses_still_consume_vehicle_time(self):
        services = [{'id': 'relief_example', 'service_role': 'supplementary',
                     'template_trip_id': 'published', 'direction': '1', 'depart': 70}]
        trips = ET.fromstring('<tripinfos><tripinfo id="relief_example" depart="70" arrival="-1" duration="200"/></tripinfos>')
        result = supply_resources(services, trips)
        self.assertEqual(result['completed'], 0)
        self.assertAlmostEqual(result['actual_vehicle_hours'], 200 / 3600)
        self.assertEqual(result['peak_simultaneously_active'], 1)

    def test_extra_capacity_preserves_each_passenger_request_and_all_ordinary_demand(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model = native_fixture(root)
            reference = json.loads((model / 'routes.json').read_text())
            later = copy.deepcopy(reference['directions']['1']['trips'][0])
            later.update(id='d1_bus_1', depart=later['depart'] + 200)
            for stop in later['stops']:
                stop['scheduled'] += 200
            reference['directions']['1']['trips'].append(later)
            reference.update(trip_count=3, served_calls=6)
            (model / 'routes.json').write_text(json.dumps(reference))
            metadata = json.loads((model / 'model.json').read_text())
            metadata['reference_sha256'] = digest(model / 'routes.json')
            (model / 'model.json').write_text(json.dumps(metadata))
            config = {'traffic': 'none', 'seed': 17, 'dwell': 0, 'passengers_per_minute': 2,
                      'request_stops': True, 'holding_bays': True}
            records = []
            for name, supplied in [('base', []), ('proposal', [
                    {'id': 'relief_midpoint', 'template_trip': 'd1_bus_1', 'lead_seconds': 100}])]:
                folder = root / name
                folder.mkdir()
                make_inputs(model, folder, {**config, 'supplemental_services': supplied})
                xml = ET.parse(folder / 'routes.rou.xml').getroot()
                records.append([(p.get('id'), p.get('depart'), p.get('departPos'),
                                 p.find('ride').get('from'), p.find('ride').get('busStop'))
                                for p in xml.findall('person')])
                if name == 'proposal':
                    self.assertTrue(all('relief_midpoint' in p.find('ride').get('lines')
                                        for p in xml.findall('person')))
            self.assertGreater(len(records[0]), 0)
            self.assertEqual(records[0], records[1])
            control = {**empty_config('paired-empty'), 'diagnostic_all_green': False,
                       'diagnostic_control': 'existing_signals', 'operational_lateness_seconds': 60}
            run_trial(model, root, control)
            contexts = []
            for name, supplied in [('base-native', []), ('extra-native', [
                    {'id': 'relief_midpoint', 'template_trip': 'd1_bus_1', 'lead_seconds': 100}])]:
                c = {**config, 'id': name, 'supplemental_services': supplied,
                     'operational_lateness_seconds': 60,
                     'readiness': {'source': str(root / 'paired-empty')},
                     'hypothesis': {'change': 'Declared extra capacity', 'prediction': 'Same physical passenger workload',
                                    'evidence': 'Exact compiled OD/departure match'}}
                run_trial(model, root, c)
                contexts.append(workload_context(load_trial(root / name)))
            self.assertEqual(contexts[0], contexts[1])

    def test_extra_service_completes_and_preserves_the_official_timetable_denominator(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            model = native_fixture(root)
            control = {**empty_config('supply-empty'), 'diagnostic_all_green': False,
                       'diagnostic_control': 'existing_signals', 'operational_lateness_seconds': 60}
            run_trial(model, root, control)
            proposal = {**control, 'id': 'extra-service', 'diagnostic_control': None,
                'supplemental_services': [{'id': 'relief_d1_fixture', 'template_trip': 'd1_bus_0', 'lead_seconds': 60}],
                'readiness': {'source': str(root / 'supply-empty')},
                'hypothesis': {'change': 'Add one earlier supplementary service',
                               'prediction': 'Retain both published trips and account for all three buses',
                               'evidence': 'Feasible empty model'}}
            result = run_trial(model, root, proposal)
            vehicles = ET.parse(root / 'extra-service/routes.rou.xml').getroot().findall('vehicle')
            self.assertEqual(len(vehicles), 3)
            self.assertEqual(result['metrics']['planned'], 2)
            self.assertEqual(result['metrics']['completed'], 2)
            self.assertTrue(result['operational_metrics']['passes'])
            self.assertEqual(result['supplementary_services']['planned'], 1)
            self.assertEqual(result['supplementary_services']['completed'], 1)
            self.assertEqual(result['vehicle_requests'], 0)
            self.assertEqual(result['unserved_vehicle_requests'], 0)
            self.assertEqual(result['collision_records'], 0)
            evidence = load_trial(root / 'extra-service')
            self.assertEqual(len(evidence.buses), 2)
            self.assertEqual(len(evidence.operating_buses), 3)
            evidence.result['config']['supplemental_services'][0]['lead_seconds'] = 120
            frozen = next(bus for bus in evidence.operating_buses if bus['id'] == 'relief_d1_fixture')
            self.assertEqual(frozen['depart'], 18040)
            self.assertIn('service-supply.json', result['input_hashes'])
            self.assertFalse(result['qualified'])
            from run_diagnostics import execution_acceptance
            acceptance = execution_acceptance(load_trial(root / 'extra-service'))
            self.assertTrue(acceptance['case_passes'])
            self.assertEqual(acceptance['counts']['requested_vehicles'], 3)
            self.assertEqual(acceptance['counts']['completed_vehicles'], 3)
            self.assertFalse(acceptance['field_validated'])
            from unittest.mock import patch
            calls = evidence.calls()
            removed = next(row for row in calls if row['id'] == 'relief_d1_fixture')
            with patch.object(evidence, 'calls', return_value=[row for row in calls if row is not removed]):
                incomplete = execution_acceptance(evidence)
                self.assertTrue(incomplete['gates']['operational_timetable'])
                self.assertFalse(incomplete['case_passes'])
            from urbanist_report import build_report
            report = build_report(root / 'supply-empty', [root / 'extra-service'], root / 'public', line_id='fixture')
            self.assertTrue(report['simulation_passes'])
            self.assertFalse(report['urbanist_review_ready'])
            self.assertFalse(report['combined_demand_tested'])
            self.assertEqual(report['candidate']['operational']['planned'], 2)
            self.assertEqual(report['candidate']['additional_service']['planned'], 1)
            self.assertFalse(report['field_validated'])
            from service_replay import capture_window
            from case_view import export_case_view
            clip = capture_window(root / 'extra-service', root / 'replay', start=18000, end=18300,
                                  bounds=[-30, -30, 330, 30], focus_actor='d1_bus_0')
            self.assertTrue(clip['prefix_stop_events_equal'])
            self.assertEqual(clip['parent_execution_sha256'], load_trial(root / 'extra-service').identity['execution_sha256'])
            self.assertIn('relief_d1_fixture', clip['recorded_actors'])
            view = export_case_view(root / 'replay')
            self.assertEqual(view['role'], 'verified_service_window')
            self.assertEqual(view['parent_execution_sha256'], clip['parent_execution_sha256'])
            import shutil
            public_clip = root / 'public/replays/candidate'
            shutil.copytree(root / 'replay', public_clip)
            manifest = json.loads((public_clip / 'view-manifest.json').read_text())
            manifest['parent_execution_sha256'] = '0' * 64
            (public_clip / 'view-manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'replay'):
                build_report(root / 'supply-empty', [root / 'extra-service'], root / 'public', line_id='fixture')
            shutil.copy2(root / 'replay/case.json', public_clip / 'case.json')
            manifest['parent_execution_sha256'] = clip['parent_execution_sha256']
            manifest['source_case_sha256'] = digest(public_clip / 'case.json')
            (public_clip / 'frames.json.gz').write_bytes(b'substituted frames')
            manifest['frames_sha256'] = digest(public_clip / 'frames.json.gz')
            (public_clip / 'view-manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'replay'):
                build_report(root / 'supply-empty', [root / 'extra-service'], root / 'public', line_id='fixture')
            shutil.copy2(root / 'replay/frames.json.gz', public_clip / 'frames.json.gz')
            manifest['frames_sha256'] = digest(public_clip / 'frames.json.gz')
            (public_clip / 'view-manifest.json').write_text(json.dumps(manifest))
            stale_case = json.loads((public_clip / 'case.json').read_text())
            stale_case['parent_execution_sha256'] = '0' * 64
            (public_clip / 'case.json').write_text(json.dumps(stale_case))
            manifest['source_case_sha256'] = digest(public_clip / 'case.json')
            (public_clip / 'view-manifest.json').write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'replay'):
                build_report(root / 'supply-empty', [root / 'extra-service'], root / 'public', line_id='fixture')
