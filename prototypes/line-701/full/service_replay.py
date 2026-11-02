"""Capture a bounded view using a full trial's frozen physical inputs/controller."""
import argparse
import gzip
import importlib.util
import json
import math
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import sumo
from controller_options import priority_options
from native_runner import require_native_version
from prefix_reproduction import set_option
from trial_evidence import load_trial, sha256
from run_diagnostics import execution_coverage


class WindowRecorder:
    def __init__(self, start, end, bounds, services, budget):
        self.start, self.end, self.bounds = start, end, bounds
        self.services = {trip['id']: trip for trip in services}
        self.frames, self.types = [], {}
        self.stop_requested = False
        self.started, self.budget = time.monotonic(), budget

    def _inside(self, point):
        a, b, c, d = self.bounds
        return a <= point[0] <= c and b <= point[1] <= d

    def step(self, sim, now):
        if time.monotonic() - self.started > self.budget:
            self.stop_requested = True
            return
        if not self.start <= now <= self.end:
            return
        actors, next_tls, stops, onboard = [], {}, {}, {}
        for ident in sim.vehicle.getIDList():
            point = sim.vehicle.getPosition(ident)
            if not self._inside(point):
                continue
            actors.append([ident, *point, sim.vehicle.getAngle(ident), sim.vehicle.getSpeed(ident),
                           sim.vehicle.getWaitingTime(ident), sim.vehicle.getLaneID(ident)])
            next_tls[ident] = [list(row) for row in sim.vehicle.getNextTLS(ident)[:1]]
            stops[ident] = sim.vehicle.getStopState(ident)
            if ident not in self.types:
                kind = sim.vehicle.getVehicleClass(ident)
                label = {'pt': 'Veículo simulado', 'en': 'Simulated vehicle'}
                if ident in self.services:
                    trip = self.services[ident]
                    clock = f"{int(trip['depart']) // 3600:02}:{int(trip['depart']) % 3600 // 60:02}"
                    extra = trip.get('service_role') == 'supplementary'
                    label = {'pt': ('701 reforço · ' if extra else '701 · ') + clock,
                             'en': ('701 extra service · ' if extra else '701 · ') + clock}
                self.types[ident] = {'class': kind, 'length': sim.vehicle.getLength(ident),
                    'width': sim.vehicle.getWidth(ident), 'height': sim.vehicle.getHeight(ident), 'label': label}
            if self.types[ident]['class'] == 'bus':
                onboard[ident] = sim.vehicle.getPersonNumber(ident)
        for ident in sim.person.getIDList():
            if sim.person.getVehicle(ident):
                continue
            point = sim.person.getPosition(ident)
            if not self._inside(point):
                continue
            actor = 'person:' + ident
            actors.append([actor, *point, sim.person.getAngle(ident), sim.person.getSpeed(ident),
                           sim.person.getWaitingTime(ident), sim.person.getRoadID(ident)])
            if actor not in self.types:
                kind = sim.person.getTypeID(ident)
                self.types[actor] = {'class': 'pedestrian', 'length': sim.vehicletype.getLength(kind),
                    'width': sim.vehicletype.getWidth(kind), 'height': sim.vehicletype.getHeight(kind),
                    'label': {'pt': 'Pessoa simulada', 'en': 'Simulated person'}, 'native_person_id': ident}
        controls = {row[0] for rows in next_tls.values() for row in rows}
        self.frames.append({'time': now, 'vehicles': actors, 'next_tls': next_tls,
            'stop_states': stops, 'onboard': onboard,
            'signals': {tls: sim.trafficlight.getRedYellowGreenState(tls) for tls in controls}})


def capture_window(source, output, *, start, end, bounds, focus_actor, wall_seconds=120):
    evidence = load_trial(Path(source))
    if not execution_coverage(evidence)['full_service_day']:
        raise ValueError('A service window requires a recorded complete-reference execution')
    require_native_version(evidence)
    command = list(evidence.result['command'])
    begin = float(command[command.index('--begin') + 1])
    if (not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool)
            or not begin <= start < end <= float(command[command.index('--end') + 1])
            or end - start > 1800 or end - begin > 14400 or not 0 < wall_seconds <= 180
            or not math.isfinite(wall_seconds) or len(bounds) != 4
            or not all(math.isfinite(value) for value in bounds)
            or bounds[0] >= bounds[2] or bounds[1] >= bounds[3]):
        raise ValueError('Replay requires a bounded 30-minute window within a four-hour prefix')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    inputs = {}
    for flag, name in [('--net-file', 'network.net.xml'), ('--route-files', 'routes.rou.xml'),
                       ('--additional-files', 'additional.add.xml')]:
        (output / name).write_bytes(evidence.payload(name))
        inputs[name] = sha256((output / name).read_bytes())
        set_option(command, flag, output / name)
    controller = 'implementation-signal_priority.py'
    (output / controller).write_bytes(evidence.payload(controller))
    inputs[controller] = sha256((output / controller).read_bytes())
    for name in ['reference.json', 'service-supply.json']:
        if name == 'reference.json' or evidence.available(name):
            (output / name).write_bytes(evidence.reference_bytes if name == 'reference.json' else evidence.payload(name))
            inputs[name] = sha256((output / name).read_bytes())
    implementation = 'implementation-service_replay.py'
    (output / implementation).write_bytes(Path(__file__).read_bytes())
    inputs[implementation] = sha256((output / implementation).read_bytes())
    for flag, name in [('--tripinfo-output', 'trips.xml'), ('--stop-output', 'stops.xml'),
                       ('--collision-output', 'collisions.xml'), ('--save-state.files', 'final-state.xml')]:
        set_option(command, flag, output / name)
    command[0] = str(Path(sumo.SUMO_HOME) / 'bin/sumo')
    set_option(command, '--end', end)
    set_option(command, '--save-state.times', end - 1)
    spec = importlib.util.spec_from_file_location('invicta_service_capture_controller', output / controller)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    recorder = WindowRecorder(start, end, bounds, evidence.operating_buses, wall_seconds)
    options = priority_options(evidence.result['config'])
    adapter = 'implementation-controller_options.py'
    if evidence.available(adapter):
        (output / adapter).write_bytes(evidence.payload(adapter))
        inputs[adapter] = sha256((output / adapter).read_bytes())
        adapter_spec = importlib.util.spec_from_file_location('invicta_capture_options', output / adapter)
        adapter_module = importlib.util.module_from_spec(adapter_spec)
        adapter_spec.loader.exec_module(adapter_module)
        options = adapter_module.priority_options(evidence.result['config'])
    module.simulate_with_priority(command, {trip['id'] for trip in evidence.operating_buses}, output,
        enabled=options is not None, observer=recorder, **(options or {}))
    if recorder.stop_requested or not recorder.frames or recorder.frames[-1]['time'] < end:
        raise TimeoutError('Capture budget ended before the declared window; do not publish')
    expected = {(row['id'], row['busStop']): row for row in evidence.calls() if 0 <= float(row['ended']) < end}
    actual = {(row.get('id'), row.get('busStop')): dict(row.attrib)
              for row in ET.parse(output / 'stops.xml').getroot() if 0 <= float(row.get('ended')) < end}
    if expected != actual:
        raise ValueError('Capture differs from recorded native stop events; do not publish')
    if focus_actor not in recorder.types:
        raise ValueError('Focus actor is absent from the recorded window')
    if any(sha256((output / name).read_bytes()) != value for name, value in inputs.items()):
        raise ValueError('Capture inputs changed')
    recording = {'role': 'verified_service_window', 'sampling_seconds': 1,
                 'types': recorder.types, 'frames': recorder.frames}
    (output / 'frames.json.gz').write_bytes(gzip.compress(json.dumps(recording, separators=(',', ':')).encode(), mtime=0))
    names = ['frames.json.gz', 'stops.xml', 'trips.xml', 'collisions.xml', 'priority-events.json']
    report = {'schema': 'invicta.service-window.v1', 'role': 'verified_service_prefix',
        'qualified': False, 'field_validated': False,
        'parent_execution_sha256': evidence.verified_identity()['execution_sha256'],
        'recorded_actors': sorted(recorder.types), 'focus_actor': focus_actor,
        'capture': {'start': start, 'end': end, 'bounds': list(bounds), 'initialised_at': begin},
        'prefix_stop_events_equal': True, 'matched_complete_stop_events': len(actual),
        'collision_records': len(ET.parse(output / 'collisions.xml').getroot()),
        'input_hashes': inputs, 'output_hashes': {name: sha256((output / name).read_bytes()) for name in names},
        'limitations': ['Focused replay from a verified full-service execution, not live traffic.',
                       'Frame scope is bounded; full-day acceptance is reported separately.',
                       'Native road geometry and inferred signals; markers are not surveyed lamp heads.']}
    (output / 'case.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--start', type=int, required=True)
    parser.add_argument('--end', type=int, required=True)
    parser.add_argument('--bounds', type=float, nargs=4, required=True)
    parser.add_argument('--focus', required=True)
    args = parser.parse_args()
    report = capture_window(args.source, args.output, start=args.start, end=args.end,
                            bounds=args.bounds, focus_actor=args.focus)
    print(json.dumps({'recorded_actors': len(report['recorded_actors']),
                      'matched_complete_stop_events': report['matched_complete_stop_events']}))
