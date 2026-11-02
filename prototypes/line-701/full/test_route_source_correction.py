"""Official route loading and native evaluation boundaries for the first proposal."""
import json
from pathlib import Path
import tempfile
import unittest

from route_source_correction import prepare_codiceira_model
from trial_evidence import read_archive

ROOT = Path(__file__).resolve().parents[3]


class SourceRouteTests(unittest.TestCase):
    def test_additional_bus_release_preserves_other_movements_and_every_clearance(self):
        from combatentes_bus_release import prepare_bus_release_model
        import xml.etree.ElementTree as ET
        archive = ROOT / 'docs/research/701-investigation-loop-2026-10-31/study.json'
        ledger = json.loads(archive.read_text())
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'source'
            source.mkdir()
            for name, descriptor in ledger['models']['v15']['evidence'].items():
                (source / name).write_bytes(read_archive(archive.parent, descriptor))
            corrected = prepare_codiceira_model(source, Path(temporary) / 'corrected')
            target = prepare_bus_release_model(corrected, Path(temporary) / 'proposal')
            controller = 'joinedS_12514310100_12514324965_12514324966_3897692280_#1more'
            before = ET.parse(corrected / 'signal-programs.add.xml').getroot().find("tlLogic[@id='" + controller + "']")
            after = ET.parse(target / 'signal-programs.add.xml').getroot().find("tlLogic[@id='" + controller + "']")
            self.assertEqual(after[11].get('state')[1], 'g')
            self.assertEqual(after[12].get('state')[1], 'y')
            self.assertEqual(len(before), len(after))
            for index, (a, b) in enumerate(zip(before, after)):
                self.assertEqual(a.get('duration'), b.get('duration'))
                self.assertEqual(a.get('minDur'), b.get('minDur'))
                self.assertEqual(a.get('maxDur'), b.get('maxDur'))
                for link, (old, new) in enumerate(zip(a.get('state'), b.get('state'))):
                    if not (link == 1 and index in [11, 12]):
                        self.assertEqual(old, new)
            self.assertEqual((corrected / 'baseline.net.xml').read_bytes(), (target / 'baseline.net.xml').read_bytes())

    def test_model_rejects_an_osm_source_different_from_its_frozen_network(self):
        archive = ROOT / 'docs/research/701-investigation-loop-2026-10-31/study.json'
        ledger = json.loads(archive.read_text())
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'source'
            source.mkdir()
            for name, descriptor in ledger['models']['v15']['evidence'].items():
                (source / name).write_bytes(read_archive(archive.parent, descriptor))
            metadata = json.loads((source / 'model.json').read_text())
            metadata['osm_sha256'] = '0' * 64
            (source / 'model.json').write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, 'OSM source'):
                prepare_codiceira_model(source, Path(temporary) / 'invalid')

    def test_prepared_line_uses_the_source_direct_road_and_preserves_every_call(self):
        archive = ROOT / 'docs/research/701-investigation-loop-2026-10-31/study.json'
        ledger = json.loads(archive.read_text())
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / 'source'
            source.mkdir()
            for name, descriptor in ledger['models']['v15']['evidence'].items():
                (source / name).write_bytes(read_archive(archive.parent, descriptor))
            target = prepare_codiceira_model(source, Path(temporary) / 'corrected')
            before = json.loads((source / 'routes.json').read_text())
            after = json.loads((target / 'routes.json').read_text())
            outbound = after['directions']['0']
            cod = next(stop for stop in outbound['stops'] if stop['stop_id'] == 'COD3')
            self.assertEqual(cod['lane'], '-1124001683#1_0')
            self.assertAlmostEqual(cod['pos'], 6.62)
            index = outbound['path'].index('102890697#5')
            self.assertEqual(outbound['path'][index:index + 5], [
                '102890697#5', '-1124001683#2', '-1124001683#1',
                '-1124001683#0', '-151268557#10'])
            self.assertEqual(after['trip_count'], 127)
            self.assertEqual(after['served_calls'], 6024)
            for key in ['0', '1']:
                for old, new in zip(before['directions'][key]['trips'], after['directions'][key]['trips']):
                    self.assertEqual(old['id'], new['id'])
                    self.assertEqual([(s['stop_id'], s['scheduled']) for s in old['stops']],
                                     [(s['stop_id'], s['scheduled']) for s in new['stops']])
            self.assertEqual((source / 'baseline.net.xml').read_bytes(),
                             (target / 'baseline.net.xml').read_bytes())
            from priority_search import make_inputs
            import xml.etree.ElementTree as ET
            compiled = Path(temporary) / 'compiled'
            compiled.mkdir()
            make_inputs(target, compiled, {'traffic': 'none', 'seed': 17, 'dwell': 0,
                                          'request_stops': True, 'holding_bays': True})
            actual = next(row for row in ET.parse(compiled / 'additional.add.xml').getroot()
                          if row.tag == 'busStop' and row.get('id') == 'd0_COD3')
            self.assertEqual(actual.get('friendlyPos'), 'false')
            self.assertEqual(float(actual.get('startPos')), 0)
            self.assertEqual(float(actual.get('endPos')), 6.62)
            from model_audit import audit_model
            review = audit_model(target, lateness_tolerance_seconds=60)
            self.assertNotIn('stop_footprint', review['blockers'])
            placement = review['geometry']['0']['continuous_stop_footprints']['d0_COD3']
            self.assertAlmostEqual(sum(row['length_metres'] for row in placement['segments']), 12)
            self.assertTrue(placement['internal_lane_occupation'])
            self.assertFalse(placement['field_validated'])
            (target / 'route-source-correction.json').unlink()
            missing = audit_model(target, lateness_tolerance_seconds=60)
            self.assertIn('stop_footprint', missing['blockers'])
