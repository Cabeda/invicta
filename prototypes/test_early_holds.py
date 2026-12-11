import unittest
import xml.etree.ElementTree as ET

from early_holds import enforce_departure_floors, measure_holds


def trip(bus):
    return {'id': bus, 'stops': [
        {'native_stop_id': 'origin', 'scheduled': 100},
        {'native_stop_id': 'shared', 'stop_id': 'STOP', 'stop_name': 'Shared stop', 'scheduled': 200,
         'official_arrival': 195, 'official_departure': 200},
        {'native_stop_id': 'terminal', 'scheduled': 300},
    ]}


class EarlyHoldTests(unittest.TestCase):
    def test_request_stop_is_held_if_served_and_terminal_is_not_extended(self):
        routes = ET.fromstring('''<routes><vehicle id="a"><stop busStop="origin" until="105"/>
            <stop busStop="shared" onDemand="true" duration="8"/><stop busStop="terminal"/>
            </vehicle></routes>''')
        enforce_departure_floors({'701': [trip('a')]}, routes)
        origin, shared, terminal = routes.findall('vehicle/stop')
        self.assertEqual(origin.get('until'), '105')
        self.assertEqual(shared.attrib, {'busStop': 'shared', 'until': '200', 'onDemand': 'true', 'duration': '8'})
        self.assertIsNone(terminal.get('until'))

    def test_shared_waiting_space_applies_to_every_lines_intermediate_call(self):
        routes = ET.fromstring('''<routes>
            <vehicle id="a"><stop busStop="origin"/><stop busStop="shared"/><stop busStop="terminal"/></vehicle>
            <vehicle id="b"><stop busStop="origin"/><stop busStop="shared"/><stop busStop="terminal"/></vehicle>
            </routes>''')
        counts = enforce_departure_floors({'701': [trip('a')], '702': [trip('b')]}, routes, ('STOP',))
        self.assertEqual(counts, {'STOP': 2})
        parked = [call.get('busStop') for call in routes.findall('vehicle/stop') if call.get('parking') == 'true']
        self.assertEqual(parked, ['shared', 'shared'])

    def test_pressure_excludes_skips_and_parked_buses(self):
        def call(bus, start, end, parking='0', state='', **extra):
            return ET.Element('stopinfo', id=bus, busStop='shared', started=str(start), ended=str(end),
                              parking=parking, state=state, **extra)

        results = measure_holds({'701': list(map(trip, 'abcdef'))}, [
            call('a', 100, 200), call('b', 110, 210), call('c', 140, 200),
            call('d', 100, 200, parking='1'), call('e', 100, 101, state='skippedOnDemand'),
            call('f', 180, 190),
        ])
        site = results['sites']['shared']
        self.assertEqual(site['served_calls'], 5)
        self.assertEqual(site['early_arrivals'], 5)
        self.assertEqual(site['premature_departures'], 1)
        self.assertEqual(site['in_lane_holds_60s'], 3)
        self.assertEqual(site['pre_departure_stop_seconds'], 360)
        self.assertEqual(site['maximum_simultaneous_in_lane'], 4)
        self.assertTrue(site['waiting_space_review'])

    def test_skip_with_timetable_delay_is_a_real_wait_without_boarding(self):
        stop = ET.Element('stopinfo', id='a', busStop='shared', started='130', ended='200',
                          parking='0', state='skippedOnDemand', delay='0')
        totals = measure_holds({'701': [trip('a')]}, [stop])['totals']
        self.assertEqual(totals['served_calls'], 0)
        self.assertEqual(totals['timed_request_stop_waits'], 1)
        self.assertEqual(totals['in_lane_holds_60s'], 1)
        self.assertEqual(totals['pre_departure_stop_seconds'], 70)
