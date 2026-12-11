"""Reproduce the second Areosa permissive-turn conflict on the focused native network."""
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import sumo

from native_case import run_case
from peak_followup import protect_areosa, schedule_areosa_peak
from protected_turn import write_program
from signal_priority import simulation, stop_before_signal

FIXTURE = Path(__file__).parent / 'diagnostics/areosa-junction'


class PeakFollowupTests(unittest.TestCase):
    def test_time_of_day_areosa_switches_after_all_red(self):
        network = FIXTURE / 'compound-collision.net.xml'
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'switch.add.xml'
            write_program(network, path)
            additional = ET.parse(path)
            protect_areosa(additional.getroot())
            schedule_areosa_peak(additional.getroot(), additional.getroot().find('tlLogic'), 25)
            additional.write(path)
            destination = 'areosa_compound'
            switches, previous = [], None
            simulation.start([str(Path(sumo.SUMO_HOME) / 'bin/sumo'), '-n', str(network), '-a', str(path),
                              '--begin', '25000', '--end', '69000', '--no-step-log', 'true',
                              '--duration-log.disable', 'true', '--no-warnings', 'true'])
            try:
                while simulation.simulation.getTime() < 69000:
                    simulation.simulationStep()
                    program = simulation.trafficlight.getProgram(destination).rsplit('.', 1)[-1]
                    phase = simulation.trafficlight.getPhase(destination)
                    if previous is not None and previous[0] != program:
                        switches.append((simulation.simulation.getTime(), previous[1], phase, program))
                    previous = program, phase
            finally:
                simulation.close()
            self.assertEqual(len(switches), 4)
            for hour, (actual, before, after, program) in zip((7, 9, 16, 19), switches, strict=True):
                self.assertLessEqual(hour * 3600, actual)
                self.assertLess(actual, hour * 3600 + 220)
                self.assertEqual((before, after), (10, 0))
                self.assertEqual(program, 'peak' if hour in (7, 16) else 'off-peak')

    def test_green_extension_stop_uses_distance_along_the_bus_route(self):
        stop = SimpleNamespace(lane='approach_1', endPos=18)
        with patch('signal_priority.simulation.vehicle.getStops', return_value=(stop,)) as next_stop, \
                patch('signal_priority.simulation.lane.getEdgeID', return_value='approach'), \
                patch('signal_priority.simulation.vehicle.getDrivingDistance', return_value=25) as distance:
            self.assertTrue(stop_before_signal('bus0', 60))
            next_stop.assert_called_once_with('bus0', 1)
            distance.assert_called_once_with('bus0', 'approach', 18, 1)
            self.assertFalse(stop_before_signal('bus0', 20))
            distance.return_value = -1073741824
            self.assertFalse(stop_before_signal('bus0', 60))
            next_stop.return_value = ()
            self.assertFalse(stop_before_signal('bus0', 60))

    def test_second_protected_turn_retains_clearance_and_clears_the_pair(self):
        network = FIXTURE / 'compound-collision.net.xml'
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            before, after = output / 'before.add.xml', output / 'after.add.xml'
            write_program(network, before)
            additional = ET.parse(before)
            original = additional.getroot().find('tlLogic')
            original_phases = [dict(phase.attrib) for phase in original.findall('phase')]

            protect_areosa(additional.getroot())
            additional.write(after)
            for index, (previous, phase) in enumerate(zip(original_phases, original.findall('phase'), strict=True)):
                prior_state = previous.pop('state')
                current = dict(phase.attrib)
                new_state = current.pop('state')
                self.assertEqual(current, previous)
                self.assertEqual(new_state[:4] + new_state[5:], prior_state[:4] + prior_state[5:])
                self.assertEqual(new_state[4], {5: 'r', 6: 'r', 8: 'G', 9: 'y'}.get(index, prior_state[4]))

            source_collisions = 0
            for offset in range(-5, 36):
                routes = ET.parse(FIXTURE / 'collision-pair.rou.xml')
                root = routes.getroot()
                car, bus = root.findall('vehicle')
                car.find('route').set('edges', '743539878#5 743539878#7 37857253#1')
                bus.set('depart', str(40 + offset))
                root[:] = root.findall('vType') + sorted((car, bus), key=lambda row: float(row.get('depart')))
                request = output / 'offset.rou.xml'
                routes.write(request)
                control = run_case(network, request, output / f'before-{offset}', additional=before, end_seconds=600)
                candidate = run_case(network, request, output / f'after-{offset}', additional=after, end_seconds=600)
                with self.subTest(offset=offset):
                    self.assertTrue(control['all_requested_completed'])
                    self.assertTrue(candidate['all_requested_completed'])
                    self.assertEqual(candidate['collision_records'], 0)
                source_collisions += bool(control['collision_records'])
            self.assertGreater(source_collisions, 0)
