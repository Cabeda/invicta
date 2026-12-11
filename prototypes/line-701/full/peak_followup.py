"""Replay the route 701 proposal's frozen workload with explicit follow-up variants."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import sumo

from controller_options import priority_options
from native_input_cache import intern_network
from native_runner import atomic_json, require_native_version, run_native
from run_diagnostics import execution_acceptance
from trial_evidence import load_trial, sha256
from zebra_priority import V18_NETWORK, correct_zebras

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from traffic_counts import add_count_traffic, measured_counts, read_counts

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / 'docs/research/701-first-working-proposal-2026-11-02/study.json'
LAST_CALLS = {'d1_bus_62': 'd1_CRPO2', 'd0_bus_63': 'd0_CORI1'}
COMBATENTES = 'joinedS_12514310100_12514324965_12514324966_3897692280_#1more'
COUNT_PACKAGES = ('count-base', 'count-holds', 'count-local', 'count-board', 'count-advance', 'count-relief',
                  'count-capacity', 'count-capacity-only', 'count-capacity-holds', 'count-capacity-boarding',
                  'count-capacity-priority', 'count-capacity-targeted', 'count-capacity-corridor',
                  'count-capacity-relief')
CROSSING_LANES = {
    '4422206026': ('-1082972083#10_1', '1082972083#9_1', ':4422206026_0_0', ':4422206026_1_0'),
    '4492974853': ('-1536794511#1_1', '1536794511#0_1', ':4492974853_0_0', ':4492974853_1_0'),
}


def protect_areosa(additional):
    programme = additional.find("./tlLogic[@id='areosa_compound']")
    if programme is None:
        raise ValueError('The reviewed Areosa override is missing')
    phases = programme.findall('phase')
    states = [phase.get('state') for phase in phases]
    expected = ['r', 'r', 'r', 'r', 'r', 'g', 'y', 'r', 'r', 'r', 'r']
    if (programme.get('programID') != 'invicta.areosa.protected-turn.v1'
            or [state[4] for state in states] != expected
            or [state[3] for state in states[8:]] != ['G', 'y', 'r']):
        raise ValueError('The Areosa override differs from the reviewed V18 programme')
    # Link 4 shares link 3's approach and has no mutual foe in the frozen
    # junction matrix. Both conflict with outbound link 15 in phase 5.
    for index, state in ((5, 'r'), (6, 'r'), (8, 'G'), (9, 'y')):
        previous = states[index]
        phases[index].set('state', previous[:4] + state + previous[5:])
    programme.set('programID', 'invicta.areosa.protected-turns.followup')


def schedule_areosa_peak(additional, programme, peak_seconds):
    off_peak = deepcopy(programme)
    off_peak_id = programme.get('programID') + '.off-peak'
    peak_id = programme.get('programID') + '.peak'
    off_peak.set('programID', off_peak_id)
    programme.set('programID', peak_id)
    phase = programme.findall('phase')[8]
    phase.attrib.update(duration=str(peak_seconds), minDur=str(peak_seconds))
    # GSP 0 is the beginning of phase 0, after the final all-red interval.
    # No phase order, signal state or clearance duration changes at a switch.
    additional.insert(list(additional).index(programme), off_peak)
    schedule = ET.SubElement(additional, 'WAUT', id='areosa-protected-turn-hours',
                             refTime='0', startProg=off_peak_id)
    for hour, programme_id in ((7, peak_id), (9, off_peak_id), (16, peak_id), (19, off_peak_id)):
        ET.SubElement(schedule, 'wautSwitch', time=str(hour * 3600), to=programme_id)
    ET.SubElement(additional, 'wautJunction', wautID=schedule.get('id'), junctionID=programme.get('id'),
                  procedure='GSP', synchron='false')


def hold_last_calls(data):
    routes = ET.fromstring(data)
    for trip, stop in LAST_CALLS.items():
        call = routes.find(f"./vehicle[@id='{trip}']/stop[@busStop='{stop}']")
        if call is None or call.get('onDemand') != 'true' or call.get('until') is not None:
            raise ValueError('Last-bus holding requires the reviewed ordinary call')
        del call.attrib['onDemand']
        call.set('until', call.get('arrival'))
    return ET.tostring(routes, encoding='utf-8', xml_declaration=True)


def apply_variant(variant, inputs, buses, begin):
    if variant in ('control', 'passive', 'shorter', 'extension-only'):
        return buses, {}
    if sha256(inputs['network.net.xml']) != V18_NETWORK:
        raise ValueError('Model bytes differ from the reviewed V18 network')
    if variant == 'without-relief':
        routes = ET.fromstring(inputs['routes.rou.xml'])
        supply = json.loads(inputs['service-supply.json'])
        if [bus['id'] for bus in supply['supplementary']] != ['relief_d1_0535']:
            raise ValueError('Relief ablation requires the single 05:35 extra working')
        routes.remove(routes.find("./vehicle[@id='relief_d1_0535']"))
        for ride in routes.iterfind('person/ride'):
            lines = ride.get('lines').split()
            if 'relief_d1_0535' in lines:
                lines.remove('relief_d1_0535')
                ride.set('lines', ' '.join(lines))
        supply['supplementary'] = []
        inputs['service-supply.json'] = (json.dumps(supply, indent=2) + '\n').encode()
        inputs['routes.rou.xml'] = ET.tostring(routes, encoding='utf-8', xml_declaration=True)
        return [bus for bus in buses if bus['id'] != 'relief_d1_0535'], {'supplemental_services': []}

    additional = ET.fromstring(inputs['additional.add.xml'])
    protect_areosa(additional)
    if variant == 'package':
        for node, lanes in CROSSING_LANES.items():
            sign = ET.SubElement(additional, 'variableSpeedSign', id='calming_' + node, lanes=' '.join(lanes))
            ET.SubElement(sign, 'step', time=begin, speed=str(30 / 3.6))
    if variant in ('targeted', 'package', 'stop-aware'):
        inputs['routes.rou.xml'] = hold_last_calls(inputs['routes.rou.xml'])
    inputs['additional.add.xml'] = ET.tostring(additional, encoding='utf-8', xml_declaration=True)
    return buses, {}


def apply_count_package(variant, inputs, buses, begin, config, turn_seconds, peak_only=False):
    if variant not in ('count-relief', 'count-capacity-relief'):
        buses, updates = apply_variant('without-relief', inputs, buses, begin)
        config.update(updates)
    if variant not in ('count-base', 'count-capacity-only', 'count-capacity-boarding', 'count-capacity-priority'):
        inputs['routes.rou.xml'] = hold_last_calls(inputs['routes.rou.xml'])
    boarding = .6 if variant in ('count-board', 'count-advance', 'count-relief', 'count-capacity',
                                  'count-capacity-boarding', 'count-capacity-targeted',
                                  'count-capacity-corridor', 'count-capacity-relief') else 1.8
    routes = ET.fromstring(inputs['routes.rou.xml'])
    routes.find("./vType[@id='bus']").set('boardingDuration', str(boarding))
    inputs['routes.rou.xml'] = ET.tostring(routes, encoding='utf-8', xml_declaration=True)
    config['boarding'] = boarding
    if variant in ('count-base', 'count-holds', 'count-capacity-only', 'count-capacity-holds',
                   'count-capacity-boarding'):
        config.update(signal_priority=False, early_green=False)
    if variant not in ('count-base', 'count-holds'):
        additional = ET.fromstring(inputs['additional.add.xml'])
        protect_areosa(additional)
        if variant.startswith('count-capacity'):
            programme = additional.find("./tlLogic[@id='areosa_compound']")
            if peak_only:
                schedule_areosa_peak(additional, programme, turn_seconds)
                config['areosa_peak_only_green'] = True
            else:
                programme.findall('phase')[8].attrib.update(duration=str(turn_seconds), minDur=str(turn_seconds))
            config['areosa_protected_green_seconds'] = turn_seconds
        inputs['additional.add.xml'] = ET.tostring(additional, encoding='utf-8', xml_declaration=True)
        if variant in ('count-local', 'count-board', 'count-capacity'):
            config.update(priority_tls=[COMBATENTES, 'areosa_compound'], priority_detection_distance=120,
                          extension_limit=10, early_green=False)
        if variant in ('count-capacity-priority', 'count-capacity-targeted'):
            config.update(priority_tls=[COMBATENTES], priority_detection_distance=400,
                          extension_limit=30, early_green=True)
    return buses


def fixed_routes(routes):
    root = ET.fromstring(routes)
    for vehicle in root.findall('vehicle'):
        parameter = vehicle.find("./param[@key='has.rerouting.device']")
        if parameter is not None:
            vehicle.remove(parameter)
    return ET.tostring(root, encoding='utf-8', xml_declaration=True)


def run(trial, folder, variant, stop_at=None, *, zebra_priority=False, reroute=True, wall_seconds=None,
        counts=None, count_sites=None, turn_seconds=25, single_crossing=False, peak_only=False):
    evidence = load_trial(ARCHIVE, trial)
    require_native_version(evidence)
    command = list(evidence.result['command'])
    command[0] = str(Path(sumo.SUMO_HOME) / 'bin/sumo')
    begin = command[command.index('--begin') + 1]
    end = int(command[command.index('--end') + 1])
    if stop_at is not None and not int(begin) < stop_at < end:
        raise ValueError('Diagnostic cutoff must be within the frozen service day')

    config = {**evidence.result['config'], 'id': folder.name, 'followup_variant': variant,
              'corrected_zebra_priority': zebra_priority}
    if variant == 'shorter':
        config.update(priority_detection_distance=300, extension_limit=20)
    if variant == 'extension-only':
        config['early_green'] = False
    if variant != 'control' and not evidence.result['config'].get('signal_priority'):
        raise ValueError('Follow-up variants require a priority-enabled parent')
    if variant in ('shorter', 'extension-only') and 'priority_detection_distance' not in evidence.result['config']:
        raise ValueError('Priority ablations require the archived advance-detection controller')
    if variant == 'passive':
        config.update(signal_priority=False, early_green=False)
    if variant == 'stop-aware':
        config['priority_extension_after_stops_tls'] = [COMBATENTES]

    input_names = ['network.net.xml', 'routes.rou.xml', 'additional.add.xml', 'reference.json',
                   'implementation-signal_priority.py']
    if evidence.available('service-supply.json'):
        input_names.append('service-supply.json')
    inputs = {name: evidence.payload(name) for name in input_names}
    if variant == 'stop-aware':
        inputs['implementation-signal_priority.py'] = Path(__file__).with_name('signal_priority.py').read_bytes()
    if variant in COUNT_PACKAGES:
        buses = apply_count_package(variant, inputs, evidence.operating_buses, begin, config, turn_seconds, peak_only)
    else:
        buses, config_updates = apply_variant(variant, inputs, evidence.operating_buses, begin)
        config.update(config_updates)
    if zebra_priority:
        inputs['network.net.xml'] = correct_zebras(inputs['network.net.xml'], single_crossing=single_crossing)
        config['single_crossing_per_zebra'] = single_crossing
    samples = None
    if counts is not None:
        inputs['traffic-counts.csv'] = counts.read_bytes()
        inputs['traffic-sites.json'] = count_sites.read_bytes()
        inputs['routes.rou.xml'], inputs['additional.add.xml'], samples = add_count_traffic(
            inputs['network.net.xml'], inputs['routes.rou.xml'], inputs['additional.add.xml'],
            read_counts(counts), json.loads(inputs['traffic-sites.json']), config['seed'])
    if not reroute:
        inputs['routes.rou.xml'] = fixed_routes(inputs['routes.rou.xml'])
        config['rerouting'] = False
    options = priority_options(config)
    folder.mkdir(parents=True)
    for name, data in inputs.items():
        (folder / name).write_bytes(data)
    intern_network(folder / 'network.net.xml')
    for flag, name in {
        '--net-file': 'network.net.xml', '--route-files': 'routes.rou.xml',
        '--additional-files': 'additional.add.xml', '--tripinfo-output': 'trips.xml',
        '--stop-output': 'stops.xml', '--collision-output': 'collisions.xml',
        '--save-state.files': 'final-state.xml',
    }.items():
        command[command.index(flag) + 1] = str(folder / name)
    if stop_at:
        command[command.index('--end') + 1] = str(stop_at)
        command[command.index('--save-state.times') + 1] = str(stop_at - 1)
    execution = run_native(command, buses, folder, options, {'max_wall_seconds': wall_seconds})
    diagnostics = execution['diagnostics']
    outputs = ['trips.xml', 'stops.xml', 'collisions.xml', 'priority-events.json', 'monitor.json',
               'trace.jsonl', 'progress.json', *(snapshot['file'] for snapshot in diagnostics['snapshots'])]
    if (folder / 'final-state.xml').is_file():
        outputs.append('final-state.xml')
    if samples is not None:
        atomic_json(folder / 'traffic-fit.json', measured_counts(folder / 'traffic-detectors.xml', samples))
        outputs.extend(('traffic-fit.json', 'traffic-detectors.xml'))
    result = {
        'config': config, 'parent': evidence.verified_identity(), 'command': command,
        'network_model': sha256(inputs['network.net.xml']), 'reference_sha256': evidence.result['reference_sha256'],
        'input_hashes': {name: sha256(value) for name, value in inputs.items()},
        'output_hashes': {name: sha256((folder / name).read_bytes()) for name in outputs},
        'unroutable_requests': evidence.result['unroutable_requests'], 'run': execution,
    }
    if stop_at or diagnostics['stop_reason']:
        result['execution_scope'] = {
            'kind': 'bounded_diagnostic', 'begin': float(begin), 'end': diagnostics['simulation_time']}
    atomic_json(folder / 'result.json', result)
    current = load_trial(folder)
    report = execution_acceptance(current)
    report['matches_parent_stops'] = current.calls() == evidence.calls()
    atomic_json(folder / 'acceptance.json', report)
    print(folder.name, report['case_passes'], report['counts'],
          'matches parent stops:', report['matches_parent_stops'], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trial', help='Trial ID in the November proposal archive')
    parser.add_argument('folder', type=Path, help='New directory for native inputs and outputs')
    parser.add_argument('--variant', default='control',
                        choices=('control', 'passive', 'shorter', 'extension-only', 'without-relief',
                                 'areosa', 'targeted', 'package', 'stop-aware', *COUNT_PACKAGES))
    parser.add_argument('--zebra-priority', action='store_true', help='Apply the two V18 zebra right-of-way corrections')
    parser.add_argument('--single-crossing', action='store_true',
                        help='Use one imported crossing alignment per zebra observed in the aerial imagery')
    parser.add_argument('--fixed-routes', action='store_true', help='Keep each archived vehicle path throughout the run')
    parser.add_argument('--stop-at', type=int, help='Optional bounded diagnostic cutoff in service-day seconds')
    parser.add_argument('--wall-seconds', type=int, help='Optional native runtime limit')
    parser.add_argument('--traffic-counts', type=Path, help='Directional count CSV from the report')
    parser.add_argument('--traffic-sites', type=Path, help='Count station to native edge mapping')
    parser.add_argument('--areosa-turn-seconds', type=int, default=25, choices=range(13, 31),
                        help='Protected green minimum in the capacity variants')
    parser.add_argument('--peak-only-green', action='store_true',
                        help='Use the longer minimum at 07:00–09:00 and 16:00–19:00 only')
    args = parser.parse_args()
    if args.wall_seconds is not None and args.wall_seconds <= 0:
        parser.error('--wall-seconds must be positive')
    if bool(args.traffic_counts) != bool(args.traffic_sites):
        parser.error('Provide both the traffic count CSV and its station mapping')
    if args.single_crossing and not args.zebra_priority:
        parser.error('A single crossing requires corrected zebra priority')
    if args.peak_only_green and not args.variant.startswith('count-capacity'):
        parser.error('Time-of-day green requires a counted capacity variant')
    run(args.trial, args.folder, args.variant, args.stop_at, zebra_priority=args.zebra_priority,
        reroute=not args.fixed_routes, wall_seconds=args.wall_seconds,
        counts=args.traffic_counts, count_sites=args.traffic_sites, turn_seconds=args.areosa_turn_seconds,
        single_crossing=args.single_crossing, peak_only=args.peak_only_green)


if __name__ == '__main__':
    main()
