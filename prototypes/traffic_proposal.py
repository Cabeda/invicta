"""Summarise matched native traffic studies for a line's report."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import statistics
import sys
import xml.etree.ElementTree as ET

# The native evaluation contract is shared with the existing study archive.
sys.path.insert(0, str(Path(__file__).parent / 'line-701/full'))
from run_diagnostics import execution_acceptance
from traffic_counts import service_seconds
from trial_evidence import load_trial, sha256


def percentile(values, proportion):
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * proportion) - 1] if ordered else None


def score_windows(evidence, stops, periods, tolerance):
    result = {}
    for lo, hi in sorted(periods):
        scored = Counter()
        for trip in evidence.buses:
            for index, stop in enumerate(trip['stops']):
                terminal = index == len(trip['stops']) - 1
                if (not lo <= stop['scheduled'] < hi or
                        (index != 0 and not terminal and not stop['designated_timing_point'])):
                    continue
                call = stops.get((trip['id'], stop['native_stop_id']), {})
                actual = float(call.get('started' if terminal else 'ended', -1))
                scored['checks'] += 1
                scored['on_time'] += actual >= 0 and (terminal or actual >= stop['scheduled']) and (
                    actual <= stop['scheduled'] + tolerance)
        result[f'{lo}-{hi}'] = {'checks': scored['checks'], 'on_time': scored['on_time']}
    return result


def assessment_window(value):
    try:
        begin, end = map(service_seconds, value.split('-'))
        if begin < end:
            return begin, end
    except ValueError:
        pass
    raise argparse.ArgumentTypeError('Use an increasing service-day window such as 07:00-09:00')


def summarise(folder, tolerance, assessment_periods=()):
    evidence = load_trial(folder)
    accepted = execution_acceptance(evidence, lateness_tolerance_seconds=tolerance)
    metrics = accepted['diagnosis']['operational_metrics']
    routes = ET.fromstring(evidence.payload('routes.rou.xml'))
    trips = ET.fromstring(evidence.payload('trips.xml'))
    counts = json.loads(evidence.payload('traffic-fit.json'))
    operating = {bus['id'] for bus in evidence.operating_buses}
    ordinary = [row for row in routes.findall('vehicle') if row.get('id') not in operating]
    journeys = {row.get('id'): row for row in trips.findall('tripinfo')}
    passengers = {row.get('id'): row for row in routes.findall('person')}
    comparable_people = []
    person_times = {'walk': [], 'ride': []}
    for ident, request in passengers.items():
        stages = [{key: value for key, value in stage.attrib.items() if key != 'lines'} for stage in request]
        comparable_people.append((ident, request.attrib, stages))
    for person in trips.findall('personinfo'):
        request = passengers.get(person.get('id'))
        if request is not None and len(person) and all(float(part.get('arrival', -1)) >= 0 for part in person):
            mode = 'ride' if request.find('ride') is not None else 'walk'
            person_times[mode].append(float(person[-1].get('arrival')) - float(request.get('depart')))
    ordinary_times = [float(row.get('duration')) + float(row.get('departDelay'))
                      for actor in ordinary if (row := journeys.get(actor.get('id'))) is not None
                      and float(row.get('arrival', -1)) >= 0]
    paired_inputs = sha256(json.dumps([[(row.attrib, row.find('route').attrib) for row in ordinary],
                                       comparable_people], sort_keys=True).encode())
    stops = {(row['id'], row['busStop']): row for row in evidence.calls()}
    count_periods = {(row['start_seconds'], row['end_seconds']) for row in counts}
    config = evidence.result['config']
    return {
        'id': config['id'], 'variant': config['followup_variant'], 'seed': config['seed'],
        'turn_seconds': config.get('areosa_protected_green_seconds'), 'coverage': accepted['diagnosis']['coverage'],
        'policy': {
            'single_crossing_per_zebra': config.get('single_crossing_per_zebra', False),
            'areosa_peak_only_green': config.get('areosa_peak_only_green', False),
            'boarding_seconds': config.get('boarding'),
            'added_bus_workings': len(evidence.operating_buses) - len(evidence.buses),
            'active_priority_signals': evidence.result['run']['priority'].get('changed_signals', []),
        },
        'full_day_pass': accepted['case_passes'], 'gates': accepted['gates'],
        'counts': accepted['counts'], 'late': metrics['late_checkpoints'],
        'peak_windows': score_windows(evidence, stops, count_periods, tolerance),
        'assessment_windows': score_windows(evidence, stops, assessment_periods, tolerance),
        'traffic_counts': [{key: value for key, value in row.items() if key != 'detectors'} for row in counts],
        'impact_seconds': {mode: {'mean': round(statistics.mean(values), 2) if values else None,
                                 'p95': percentile(values, .95)}
                           for mode, values in {'ordinary': ordinary_times, **person_times}.items()},
        'paired_demand_sha256': paired_inputs, 'count_input_sha256': sha256(evidence.payload('traffic-counts.csv')),
        'count_sites_sha256': sha256(evidence.payload('traffic-sites.json')),
        'input_sha256': {name: evidence.result['input_hashes'][name] for name in
                         ('network.net.xml', 'routes.rou.xml', 'additional.add.xml')},
        'result_sha256': evidence.identity['execution_sha256'],
        'outputs_sha256': {name: evidence.result['output_hashes'][name] for name in
                           ('trips.xml', 'stops.xml', 'collisions.xml', 'traffic-fit.json')},
        'collisions': [row.attrib for row in ET.fromstring(evidence.payload('collisions.xml'))],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trials', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--line', required=True)
    parser.add_argument('--tolerance', type=int, default=60)
    parser.add_argument('--assessment-window', action='append', type=assessment_window, default=[],
                        help='Also score a service-day window outside the count intervals, for example 07:00-09:00')
    parser.add_argument('--pilot', type=Path, help='Reviewed proposal headline and bill of quantities')
    parser.add_argument('--case', action='append', help='Verify only this completed case directory. May be repeated.')
    args = parser.parse_args()
    folders = {folder.name: folder for folder in args.trials.iterdir() if (folder / 'result.json').is_file()}
    if args.case and (missing := set(args.case) - folders.keys()):
        parser.error('Unknown completed cases: ' + ', '.join(sorted(missing)))
    cases = [summarise(folders[name], args.tolerance, args.assessment_window)
             for name in sorted(set(args.case or folders))]
    if not cases:
        raise ValueError('Provide at least one completed native execution')
    data = {'schema': 'invicta.traffic-proposal.v1', 'line_id': args.line, 'field_validated': False,
            'lateness_tolerance_seconds': args.tolerance, 'cases': cases}
    if args.pilot:
        data['pilot'] = json.loads(args.pilot.read_text())
    args.output.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    print(f"{len(cases)} executions verified. {sum(row['full_day_pass'] for row in cases)} pass all full-day gates.")


if __name__ == '__main__':
    main()
