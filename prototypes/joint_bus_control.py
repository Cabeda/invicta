"""Screen dated STCP operations on one network with a matched optional background."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import sumo

from stcp_portfolio import TIMETABLE_TOLERANCE_SECONDS, canonical_hash
from shared_proposals import execution_settings
from traffic_counts import measured_counts
from early_holds import enforce_departure_floors, measure_holds

sys.path.insert(0, str(Path(__file__).parent / 'line-701/full'))
from native_runner import atomic_json, require_native_version
from peak_followup import protect_areosa
from timetable import assess_trial
from trial_evidence import load_trial, sha256


def stage(base, base_line, drafts, start_time, end_time, split_terminals, hold_stops=(), berth_review=None):
    routes = ET.fromstring(base.payload('routes.rou.xml'))
    settings = ET.fromstring(base.payload('additional.add.xml'))
    records = {base_line: base.buses}
    ordinary = {row.get('id'): row for row in routes.findall('vehicle')}
    if (not ordinary or set(ordinary) != {trip['id'] for trip in base.buses}
            or any(row.tag not in {'vType', 'vehicle'} for row in routes)):
        raise ValueError('Start from a verified bus-only control with all published workings')
    stop_elements = {row.get('id'): row for row in settings.findall('busStop')}
    stops = {}
    for stop in (row for trip in base.buses for row in trip['stops']):
        stops.setdefault(stop['stop_id'], stop_elements[stop['native_stop_id']])
    berth_lines = {key: {base_line} for key in stops}
    split_uses = {}
    changed_holds = {}
    berth_review = berth_review or {}

    for draft in drafts:
        line = draft['line_id']
        if (line in records or draft['schema'] != 'invicta.gtfs-native-draft.v1'
                or draft['network_sha256'] != base.identity['network_sha256']
                or draft['reference_date'] != base.reference['reference_date']):
            raise ValueError(f'Line {line} needs a distinct draft on the exact network and service date')
        trips = [trip for pattern in draft['patterns'].values() for trip in pattern['trips']]
        working_ids = {(trip['trip_id'], trip.get('segment_id', '')) for trip in trips}
        if len(trips) != draft['trip_count'] or not trips or len(working_ids) != len(trips):
            raise ValueError(f'Line {line} has incomplete or duplicate scheduled trips')
        records[line] = trips
        for trip in trips:
            working = [line, trip['trip_id']]
            if trip.get('segment_id'):
                working.append(trip['segment_id'])
            trip['id'] = 'stcp-trip-' + sha256(json.dumps(working).encode())[:24]
            first = trip['stops'][0]
            departure = trip['depart'] - 30
            if departure < start_time or trip['stops'][-1]['scheduled'] >= end_time:
                raise ValueError(f"Trial window excludes stops for {trip['id']}")
            vehicle = ET.SubElement(routes, 'vehicle', id=trip['id'], type='bus', line=line,
                                    depart=str(departure), departLane=first['lane'].rsplit('_', 1)[1],
                                    departPos=str(max(0, first['pos'] - .1)), departSpeed='0')
            ET.SubElement(vehicle, 'route', edges=' '.join(trip['path']))
            for index, stop in enumerate(trip['stops']):
                key = stop['gtfs_stop_id']
                if key in berth_review:
                    reviewed = berth_review[key]
                    separate = reviewed.get('separate_terminal_lanes', {}).get(line)
                    if separate:
                        if index not in (0, len(trip['stops']) - 1) or stop['lane'] != separate:
                            raise ValueError(f'{key} separate terminal approach disagrees with {trip["trip_id"]}')
                        key += ':' + line
                    elif 'lane' in reviewed:
                        lane = reviewed['lane']
                        if stop['lane'] != lane:
                            target = lane.rsplit('_', 1)[0]
                            original_index = stop['path_index'] - first['path_index']
                            neighbors = trip['path'][max(0, original_index - 2):original_index + 3]
                            if (stop['lane'] not in reviewed['alternates'] or target not in neighbors
                                    or index in (0, len(trip['stops']) - 1)):
                                raise ValueError(f'{key} cannot be rebound on the immediate approach of {trip["trip_id"]}')
                        stop['lane'], stop['pos'] = lane, reviewed['pos']
                if key in split_terminals:
                    terminal = index in (0, len(trip['stops']) - 1)
                    if not terminal or key in berth_lines or split_uses.setdefault(key, line) != line:
                        raise ValueError(f'{key} cannot be split for a shared or intermediate stop')
                    key += ':departure' if index == 0 else ':arrival'
                berth = stops.get(key)
                if berth is not None:
                    if berth.get('lane') != stop['lane'] or abs(float(berth.get('endPos')) - stop['pos']) > 3:
                        raise ValueError(f'Conflicting berth for {key}. Review the lane and position before merging.')
                else:
                    berth = ET.SubElement(settings, 'busStop', id='stcp-berth-' + sha256(key.encode())[:24], lane=stop['lane'],
                                          startPos=str(max(0, stop['pos'] - 15)), endPos=str(stop['pos']),
                                          friendlyPos='true', name=stop['stop_name'])
                    stops[key] = berth
                    berth_lines[key] = set()
                berth_lines[key].add(line)
                stop['native_stop_id'] = berth.get('id')
                call = ET.SubElement(vehicle, 'stop', busStop=stop['native_stop_id'], duration='0',
                                     arrival=str(stop['scheduled']), extension='120')
                if index == 0:
                    call.set('parking', 'true')
                if index == 0 or stop['designated_timing_point']:
                    if index != len(trip['stops']) - 1:
                        call.set('until', str(stop['scheduled']))
                        if index and key in hold_stops:
                            call.set('parking', 'true')
                            changed_holds[key] = changed_holds.get(key, 0) + 1
                elif index != len(trip['stops']) - 1:
                    call.set('onDemand', 'true')
    routes[:] = routes.findall('vType') + sorted(routes.findall('vehicle'), key=lambda row: float(row.get('depart')))
    if set(split_uses) != set(split_terminals):
        raise ValueError('A declared terminal split does not match the drafted trips')
    if set(changed_holds) != set(hold_stops):
        raise ValueError('A selected off-lane hold has no matching interior timing stop')
    shared = sorted(key for key, lines in berth_lines.items() if len(lines) > 1)
    return records, routes, settings, shared, changed_holds


def add_background(base, background, routes, settings):
    if (background.identity['network_sha256'] != base.identity['network_sha256']
            or background.identity['reference_sha256'] != base.identity['reference_sha256']
            or background.result['config']['seed'] != base.result['config']['seed']
            or background.result.get('execution_scope')):
        raise ValueError('Background requires a full execution matched to the base network, reference and seed')
    source = ET.fromstring(background.payload('routes.rou.xml'))
    vehicle_types = {row.get('id'): row.attrib for row in routes.findall('vType')}
    for row in source.findall('vType'):
        old = vehicle_types.get(row.get('id'))
        if old is None:
            routes.insert(0, row)
        elif old != row.attrib:
            raise ValueError(f'Background changes the vehicle type {row.get("id")}')
    bus_ids = {bus['id'] for bus in background.operating_buses}
    vehicles = [row for row in source.findall('vehicle') if row.get('id') not in bus_ids]
    people = source.findall('person')
    events = routes.findall('vehicle') + vehicles + people
    if len(events) != len({row.get('id') for row in events}):
        raise ValueError('Background and joint transit contain duplicate actor IDs')
    routes[:] = routes.findall('vType') + sorted(events, key=lambda row: float(row.get('depart')))
    detectors = ET.fromstring(background.payload('additional.add.xml')).findall('inductionLoop')
    settings.extend(row for row in detectors if row.get('file') == 'traffic-detectors.xml')
    return {row.get('id') for row in vehicles}, {row.get('id') for row in people}


def apply_registered_change(settings, portfolio, change_id, service_date, start, end):
    if portfolio['schema'] != 'invicta.master-study.v1' or portfolio['source']['service_date'] != service_date:
        raise ValueError('Use the central plan for this service date')
    digest = portfolio['combination_sha256']
    if digest != canonical_hash({key: value for key, value in portfolio.items() if key != 'combination_sha256'}):
        raise ValueError('The master plan changed. Regenerate it before running a shared change.')
    if any(change_id in conflict['changes'] for conflict in portfolio['conflicts']):
        raise ValueError(f'Resolve conflicting claims on {change_id} before applying it')
    change = next((row for row in portfolio['changes'] if row['id'] == change_id), None)
    if change is None:
        raise ValueError(f'Unregistered change {change_id}')
    action = change['action']
    seconds = action.get('minimum_green_seconds')
    begin_change, end_change = change['start'], change['end']
    if (change['asset'] != 'porto:signal:177' or action['type'] != 'protected_turn'
            or not start <= begin_change < end_change <= end or type(seconds) is not int or not 13 <= seconds <= 30):
        raise ValueError('The Areosa protected-green interval must fit within the observation window')
    source_program = settings.find("./tlLogic[@id='areosa_compound']")
    imported = deepcopy(source_program)
    protect_areosa(settings)
    turn = source_program.findall('phase')[8]
    turn.attrib.update(duration=str(seconds), minDur=str(seconds))
    if (begin_change, end_change) != (start, end):
        settings.insert(0, imported)
        original_id, changed_id = imported.get('programID'), source_program.get('programID')
        schedule = ET.SubElement(settings, 'WAUT', id='joint-areosa-window', refTime='0',
                                 startProg=original_id if start < begin_change else changed_id)
        if start < begin_change:
            ET.SubElement(schedule, 'wautSwitch', time=str(begin_change), to=changed_id)
        if end_change < end:
            ET.SubElement(schedule, 'wautSwitch', time=str(end_change), to=original_id)
        ET.SubElement(settings, 'wautJunction', wautID='joint-areosa-window', junctionID='areosa_compound',
                      procedure='GSP', synchron='false')
    return {'id': change_id, 'combination_sha256': digest}


def run(base_path, base_line, draft_paths, output, split_terminals=(), selection=None,
        hold_stops=(), background_path=None, full_calendar=False, berth_review=None, staging_stops=(),
        timing_point_holds_only=False, waiting_berths=(), shared_master=None):
    if timing_point_holds_only and waiting_berths:
        raise ValueError('Shared waiting berths require the all-stop departure policy')
    base = load_trial(base_path)
    require_native_version(base)
    command = list(base.result['command'])
    command[0] = str(Path(sumo.SUMO_HOME) / 'bin/sumo')
    if (base.result.get('execution_scope') or base.result['config'].get('diagnostic_all_green')
            or ('--tls.all-off' in command and command[command.index('--tls.all-off') + 1] == 'true')):
        raise ValueError('The base must be a complete service day with signals enabled')
    start, end = (int(command[command.index(flag) + 1]) for flag in ('--begin', '--end'))
    drafts = [path.read_bytes() for path in draft_paths]
    draft_data = [json.loads(data) for data in drafts]
    if full_calendar:
        start = 0
        end = max(end, 900 + max(trip['stops'][-1]['scheduled'] for draft in draft_data
                                 for pattern in draft['patterns'].values() for trip in pattern['trips']))
        for flag, value in (('--begin', start), ('--end', end), ('--save-state.times', end - 1)):
            command[command.index(flag) + 1] = str(value)
    if shared_master is not None:
        bundle = shared_master['shared_proposal']
        if (shared_master['combination_sha256'] != canonical_hash({k: v for k, v in shared_master.items() if k != 'combination_sha256'})
                or bundle['service_date'] != base.reference['reference_date']
                or any(d['feed_sha256'] != bundle['feed_sha256'] for d in draft_data)
                or selection or hold_stops or staging_stops or timing_point_holds_only or waiting_berths):
            raise ValueError('Use one intact, dated master and only its registered interventions')
        timing_point_holds_only, waiting_berths = execution_settings(
            bundle, shared_master, [base_line, *(d['line_id'] for d in draft_data)], start, end)
    records, routes, settings, shared, changed_holds = stage(base, base_line, draft_data, start, end,
                                                             split_terminals, hold_stops, berth_review)
    waiting_calls = {} if timing_point_holds_only else enforce_departure_floors(records, routes, waiting_berths)
    staging = {}
    stages = {trip['id']: trip['stops'][0]['stop_id'] for trip in records[base_line]}
    for row in routes.findall('vehicle'):
        stop = stages.get(row.get('id'))
        if stop in staging_stops:
            if float(row.get('departPos')) <= 12:
                raise ValueError(f'{stop} has no room to move the entry upstream on the existing edge')
            row.set('departPos', '12')
            staging[stop] = staging.get(stop, 0) + 1
    if set(staging) != set(staging_stops):
        raise ValueError('A staging stop has no corresponding base-line origins')
    change = apply_registered_change(settings, *selection, base.reference['reference_date'], start, end) if selection else None
    background = load_trial(background_path) if background_path else None
    ordinary, people = add_background(base, background, routes, settings) if background else (set(), set())
    output.mkdir(parents=True)
    network = base.payload('network.net.xml')
    (output / 'network.net.xml').write_bytes(network)
    ET.ElementTree(routes).write(output / 'routes.rou.xml', encoding='utf-8', xml_declaration=True)
    ET.ElementTree(settings).write(output / 'additional.add.xml', encoding='utf-8', xml_declaration=True)
    inputs = {'--net-file': 'network.net.xml', '--route-files': 'routes.rou.xml', '--additional-files': 'additional.add.xml'}
    outputs = {'--stop-output': 'stops.xml', '--tripinfo-output': 'trips.xml', '--collision-output': 'collisions.xml'}
    for flag, name in {**inputs, **outputs, '--save-state.files': 'final-state.xml'}.items():
        command[command.index(flag) + 1] = str(output / name)
    with (output / 'sumo.log').open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    calls = ET.parse(output / 'stops.xml').getroot()
    trip_results = ET.parse(output / 'trips.xml').getroot()
    arrivals = {row.get('id') for row in trip_results.findall('tripinfo')
                if float(row.get('arrival', -1)) >= 0}
    reports = {}
    for line, trips in records.items():
        ids = {trip['id']: trip.get('trip_id', trip['id']) for trip in trips}
        assessed = assess_trial(trips, [row.attrib for row in calls if row.get('id') in ids], arrivals & ids.keys(),
                               lateness_tolerance_seconds=TIMETABLE_TOLERANCE_SECONDS)
        checkpoints = [stop['scheduled'] for trip in trips for i, stop in enumerate(trip['stops'])
                       if i in (0, len(trip['stops']) - 1) or stop['designated_timing_point']]
        failures = assessed.pop('failures')
        def peak(value):
            return 7 * 3600 <= value < 9 * 3600 or 16 * 3600 <= value < 19 * 3600

        assessed['peak_checks'] = sum(map(peak, checkpoints))
        assessed['peak_failed'] = sum(peak(row['scheduled']) for row in failures)
        assessed['first_failures'] = [dict(row, official_trip=ids[row['trip']]) for row in
                                      sorted(failures, key=lambda row: row['scheduled'])[:5]]
        reports[line] = assessed
    collisions = [row.attrib for row in ET.parse(output / 'collisions.xml').getroot()]
    result = {'schema': 'invicta.joint-bus-control.v1',
              'scope': 'joint_counted_traffic_screen' if background else 'bus_only_mapping_screen',
              'service_date': base.reference['reference_date'], 'seed': base.result['config']['seed'],
              'base_execution_sha256': base.identity['execution_sha256'], 'draft_sha256': [sha256(data) for data in drafts],
              'input_sha256': {name: sha256((output / name).read_bytes()) for name in inputs.values()},
              'output_sha256': {name: sha256((output / name).read_bytes()) for name in outputs.values()},
              'shared_berths': shared, 'lines': reports, 'collisions': collisions,
              'lateness_tolerance_seconds': TIMETABLE_TOLERANCE_SECONDS,
              'unverified_terminal_splits': sorted(set(split_terminals)), 'applied_change': change,
              'off_lane_holding_assumptions': changed_holds, 'interval_seconds': [start, end],
              'shared_waiting_berth_assumptions': waiting_calls,
              'origin_staging_assumptions': staging,
              'holding_policy': 'timing_points_only' if timing_point_holds_only else 'all_scheduled_non_terminal_calls',
              'holding': measure_holds(records, calls),
              'provisional_berths': berth_review or {},
              'line_scope': {base_line: 'whole_line', **{draft['line_id']: draft.get('assessment_scope', 'whole_line')
                                                          for draft in draft_data}}}
    if shared_master is not None:
        result['shared_proposal_signature'] = bundle['signature']
        result['applied_change_ids'] = sorted(bundle['changes'])
    if background:
        completed_people = {row.get('id') for row in trip_results.findall('personinfo') if len(row) and
                            all(float(step.get('arrival', -1)) >= 0 for step in row)}
        counts = measured_counts(output / 'traffic-detectors.xml', json.loads(background.payload('traffic-fit.json')))
        result['background'] = {'execution_sha256': background.identity['execution_sha256'],
                                'requested_vehicles': len(ordinary), 'completed_vehicles': len(ordinary & arrivals),
                                'requested_people': len(people), 'completed_people': len(people & completed_people),
                                'observations': [{key: row[key] for key in ('direction', 'start', 'end', 'count',
                                                                           'simulated_count', 'complete_window')}
                                                 for row in counts]}
    atomic_json(output / 'screening.json', result)
    print(f'{len(reports)} lines, {sum(row["planned"] for row in reports.values())} trips, '
          f'{len(shared)} shared berths, {len(collisions)} collisions')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('base_line')
    parser.add_argument('output', type=Path)
    parser.add_argument('drafts', nargs='+', type=Path)
    parser.add_argument('--split-terminal', action='append', default=[],
                        help='Screen one line with separate draft arrival and departure berths for this stop')
    parser.add_argument('--change', help='ID of the central timing change to test')
    parser.add_argument('--master', type=Path, help='Generated master-study.json containing that change')
    parser.add_argument('--off-lane-hold', action='append', default=[],
                        help='Assume an off-lane holding berth at this GTFS stop for added lines')
    parser.add_argument('--shared-waiting-berth', action='append', default=[],
                        help='Assume off-lane intermediate stopping at this GTFS stop for every modelled line')
    parser.add_argument('--background', type=Path, help='Verified counted-traffic execution on the same base')
    parser.add_argument('--full-calendar', action='store_true', help='Include runs from midnight such as night service')
    parser.add_argument('--berth-review', type=Path, help='Explicit same-approach berth choices for a diagnostic run')
    parser.add_argument('--staging-stop', action='append', default=[],
                        help='Screen entry upstream on the same road edge for a base-line origin')
    parser.add_argument('--timing-point-holds-only', action='store_true',
                        help='Reproduce older timing-point-only runs as a comparison')
    parser.add_argument('--shared-plan', type=Path, help='Run all current shared proposals together')
    args = parser.parse_args()
    if bool(args.master) != bool(args.change):
        parser.error('Supply both the central master plan and the registered change ID')
    if args.shared_plan:
        from stcp_portfolio import compile_portfolio, read_json, STUDY
        current = compile_portfolio(read_json(STUDY / 'inventory.json'), read_json(STUDY / 'plan.json'))['master']
        if current != read_json(args.shared_plan):
            parser.error('Shared master has changed. Regenerate the network plan before running.')
    selection = (json.loads(args.master.read_bytes()), args.change) if args.master else None
    run(args.base, args.base_line, args.drafts, args.output, args.split_terminal, selection,
        args.off_lane_hold, args.background, args.full_calendar,
        json.loads(args.berth_review.read_bytes()) if args.berth_review else None, args.staging_stop,
        args.timing_point_holds_only, args.shared_waiting_berth,
        json.loads(args.shared_plan.read_bytes()) if args.shared_plan else None)


if __name__ == '__main__':
    main()
