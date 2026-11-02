"""Export an auditable concept proposal from verified native cases, never goals."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

from investigation_loop import workload_context
from run_diagnostics import execution_acceptance
from service_supply import supply_resources
from timetable import assess_trial
from trial_evidence import load_trial


def _distribution(values):
    ordered = sorted(values)
    return {'count': len(ordered), 'mean_seconds': sum(ordered) / len(ordered) if ordered else None,
            'p95_seconds': ordered[max(0, math.ceil(.95 * len(ordered)) - 1)] if ordered else None}


def _timetable(reference):
    return [(key, trip['id'], [(stop['native_stop_id'], stop['scheduled'], stop['designated_timing_point'])
            for stop in trip['stops']]) for key, direction in reference['directions'].items()
            for trip in direction['trips']]


def _summarise(evidence):
    acceptance = execution_acceptance(evidence)
    diagnosis = acceptance['diagnosis']
    trips = ET.fromstring(evidence.payload('trips.xml'))
    routes = ET.fromstring(evidence.payload('routes.rou.xml'))
    operating = evidence.operating_buses
    bus_ids = {trip['id'] for trip in operating}
    ordinary = {row.get('id'): row.get('type') for row in routes.findall('vehicle') if row.get('id') not in bus_ids}
    people = {row.get('id'): row for row in routes.findall('person')}
    durations, groups = [], {}
    passengers, walkers = [], []
    for row in trips:
        if row.tag == 'tripinfo' and row.get('id') in ordinary and float(row.get('arrival', -1)) >= 0:
            value = float(row.get('duration'))
            durations.append(value)
            groups.setdefault(ordinary[row.get('id')], []).append(value)
        if row.tag == 'personinfo' and row.get('id') in people and len(row):
            arrivals = [float(stage.get('arrival', -1)) for stage in row]
            if all(value >= 0 for value in arrivals):
                request = people[row.get('id')]
                value = arrivals[-1] - float(request.get('depart'))
                (passengers if request.find('ride') is not None else walkers).append(value)
    calls, completed = evidence.calls(), evidence.completed()
    directions = {}
    for key, direction in evidence.reference['directions'].items():
        ids = {trip['id'] for trip in direction['trips']}
        directions[key] = assess_trial(direction['trips'], calls, completed & ids, lateness_tolerance_seconds=60)
    indexed = {(row['id'], row['busStop']): row for row in calls}
    deviations = []
    for trip in evidence.buses:
        for index, stop in enumerate(trip['stops']):
            if index not in [0, len(trip['stops']) - 1] and not stop['designated_timing_point']:
                continue
            row = indexed.get((trip['id'], stop['native_stop_id']))
            if row:
                value = float(row['started' if index == len(trip['stops']) - 1 else 'ended'])
                if value >= 0:
                    deviations.append(value - stop['scheduled'])
    source = evidence.verified_identity()
    config = evidence.result['config']
    resources = supply_resources(operating, trips)
    by_id = {trip['id']: trip for trip in operating}
    for working in resources['workings']:
        trip = by_id[working['id']]
        template = by_id[working['template_trip']]
        working.update(origin=trip['stops'][0]['stop_name'], destination=trip['stops'][-1]['stop_name'],
                       template_departure_seconds=template['depart'], lead_seconds=template['depart'] - trip['depart'])
    return {'id': config['id'], 'seed': config['seed'], 'case_passes': acceptance['case_passes'],
        'gates': acceptance['gates'], 'counts': acceptance['counts'],
        'operational': diagnosis['operational_metrics'], 'strict': diagnosis['metrics'],
        'by_direction': directions, 'maximum_lateness_seconds': max([0, *deviations]),
        'reference_date': evidence.reference.get('reference_date'),
        'traffic': {'requested': len(ordinary), **_distribution(durations),
                    'groups': {key: _distribution(values) for key, values in groups.items()}},
        'passengers': {'requested': sum(p.find('ride') is not None for p in people.values()), **_distribution(passengers)},
        'walkers': {'requested': sum(p.find('ride') is None for p in people.values()), **_distribution(walkers)},
        'additional_service': resources,
        'policy': {'boarding_seconds_per_passenger': float(routes.find("vType[@id='bus']").get('boardingDuration', 1.8)),
            'priority_detection_metres': evidence.result.get('signal_priority', {}).get('detection_distance_metres', 120),
            'maximum_green_extension_seconds': evidence.result.get('signal_priority', {}).get('extension_limit_seconds', 10),
            'bus_signal_priority': bool(config.get('signal_priority')),
            'changed_signal_controllers': evidence.result.get('signal_priority', {}).get('changed_signals', []),
            'changed_lanes': evidence.result.get('lane_changes', [])},
        'demand_assumptions': {**{key: config.get(key) for key in ['traffic', 'demand_fraction',
            'passengers_per_minute', 'crossing_persons_per_minute']},
            'capacity': int(routes.find("vType[@id='bus']").get('personCapacity', 0))},
        'source': {key: source[key] for key in ['execution_sha256', 'network_sha256', 'reference_sha256']},
        'field_validated': False}


def build_report(baseline, candidates, output, *, line_id='701'):
    """The first candidate is the paired example; others test candidate sensitivity."""
    baseline = load_trial(Path(baseline))
    original = _summarise(baseline)
    timeline = _timetable(baseline.reference)
    context = workload_context(baseline)
    physical = json.loads(baseline.payload('compiled-audit.json'))['physical_requests_sha256']
    cases, seen = [], set()
    for index, path in enumerate(candidates):
        evidence = load_trial(Path(path))
        if _timetable(evidence.reference) != timeline:
            raise ValueError('Proposal report changes the official timetable or served calls')
        if index == 0 and (workload_context(evidence) != context or
                json.loads(evidence.payload('compiled-audit.json'))['physical_requests_sha256'] != physical):
            raise ValueError('The representative comparison does not retain the same physical demand')
        summary = _summarise(evidence)
        identity = summary['source']['execution_sha256']
        if identity in seen:
            raise ValueError('Duplicate native execution is not an independent sensitivity case')
        seen.add(identity)
        cases.append(summary)
    if not cases:
        raise ValueError('A proposal report requires at least one recorded candidate')
    passes = all(case['case_passes'] for case in cases)
    has_traffic = all(case['traffic']['requested'] > 0 and case['passengers']['requested'] > 0 for case in cases)
    report = {'schema': 'invicta.urbanist-proposal.v1', 'line_id': str(line_id),
        'reference_date': baseline.reference.get('reference_date'),
        'criteria': {'late_tolerance_seconds': 60, 'early_departures_allowed': False,
                     'scope': 'designated_departures_and_terminal_arrivals_not_operator_contract'},
        'simulation_passes': passes, 'combined_demand_tested': has_traffic,
        'urbanist_review_ready': passes and has_traffic,
        'field_validated': False, 'global_minimum_proven': False,
        'baseline': original, 'candidate': cases[0], 'tested_cases': cases,
        'comparison': {'matched_physical_requests': True, 'seed': original['seed'],
            'scope': 'Same official timetable and physical passenger/ordinary requests; declared operating changes.'},
        'limits': ['Frozen public timetable; synthetic traffic, passenger and walking requests.',
            'The demand catalogue fraction is not a percentage of observed Porto traffic.',
            'Signal plans and door/berth assumptions need operator and municipal review.',
            'Boarding throughput is a proposal assumption, not measured STCP performance.',
            'Independent workings do not establish physical bus blocks or driver rosters.',
            'Native replay windows illustrate the identified case; they are not live traffic.'],
        'report_implementation_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    report['replays'] = {}
    for role, summary in [('starting', original), ('candidate', cases[0])]:
        manifest_file = output / 'replays' / role / 'view-manifest.json'
        if manifest_file.exists():
            manifest = json.loads(manifest_file.read_text())
            for name, key in [('case.json', 'source_case_sha256'), ('scene.json', 'scene_sha256'),
                              ('frames.json.gz', 'frames_sha256'), ('viewer.mjs', 'view_implementation_sha256')]:
                if hashlib.sha256((manifest_file.parent / name).read_bytes()).hexdigest() != manifest.get(key):
                    raise ValueError('Published replay asset identity mismatch: ' + name)
            replay_case = json.loads((manifest_file.parent / 'case.json').read_text())
            if (manifest.get('role') != 'verified_service_window'
                    or manifest.get('parent_execution_sha256') != summary['source']['execution_sha256']
                    or replay_case.get('parent_execution_sha256') != summary['source']['execution_sha256']
                    or manifest.get('frames_sha256') != replay_case.get('output_hashes', {}).get('frames.json.gz')
                    or replay_case.get('prefix_stop_events_equal') is not True):
                raise ValueError('Published replay does not match its numeric full-day case')
            report['replays'][role] = {'path': f'replays/{role}/',
                'parent_execution_sha256': manifest['parent_execution_sha256'],
                'view_manifest_sha256': hashlib.sha256(manifest_file.read_bytes()).hexdigest(),
                'case_sha256': manifest['source_case_sha256']}
    payload = json.dumps(report, ensure_ascii=False, separators=(',', ':')).encode()
    (output / 'report.json').write_bytes(payload)
    (output / 'report-index.json').write_text(json.dumps({'schema': 'invicta.urbanist-report-index.v1',
        'report_sha256': hashlib.sha256(payload).hexdigest(), 'line_id': str(line_id)}, indent=2) + '\n')
    candidate = cases[0]
    m = candidate['operational']
    lines = [f'# Line {line_id}: proposal for urbanist review', '',
        f"Official reference: {report['reference_date']}. Native public-data simulation, not observed traffic.", '',
        f"Published services complete: {m['completed']}/{m['planned']}.",
        f"Origins within target: {m['on_time_starts']}/{m['planned']}; terminal arrivals within target: {m['on_time_finishes']}/{m['planned']}.",
        f"Timing checks: {m['checkpoints']}; over 60 seconds late: {m['late_checkpoints']}; early departures: {m['early_departures']}; missing: {m['missing_checkpoints']}.",
        f"Strict zero-tolerance result: {candidate['strict']['late_checkpoints']} late checks; strict compliance is not claimed.",
        f"Operating stop calls recorded/planned: {candidate['counts']['recorded_served_calls']}/{candidate['counts']['planned_served_calls']}, including the additional service.",
        f"Case gates pass: {candidate['case_passes']}; all {len(cases)} tested candidate cases pass: {passes}.", '',
        '## Declared package', '',
        f"Bus detection: {candidate['policy']['priority_detection_metres']} m; maximum green extension: {candidate['policy']['maximum_green_extension_seconds']} s.",
        f"Boarding assumption: {candidate['policy']['boarding_seconds_per_passenger']} seconds per passenger.",
        f"Native bus capacity: {candidate['demand_assumptions']['capacity']} people. New static lane restrictions: {len(candidate['policy']['changed_lanes'])}.",
        f"Additional workings: {candidate['additional_service']['planned']}; observed vehicle time: {candidate['additional_service']['actual_vehicle_hours'] * 60:.1f} minutes.",
        'Vehicle blocks, turnaround, driver rostering, unit costs and field signal plans remain to be reviewed.', '',
        '## All candidate repeats', '',
        '| Seed | Origins within target | Terminals within target | Late checks >60 s | Collisions | People completed | All gates |',
        '|---|---:|---:|---:|---:|---:|---|',
        *[f"| {case['seed']} | {case['operational']['on_time_starts']}/{case['operational']['planned']} | {case['operational']['on_time_finishes']}/{case['operational']['planned']} | {case['operational']['late_checkpoints']} | {case['counts']['collision_records']} | {case['counts']['completed_people']}/{case['counts']['requested_people']} | {case['case_passes']} |" for case in cases], '',
        'The starting package already includes faster boarding and basic signal priority. It is not measured current Porto traffic.',
        'A successful case does not establish robustness, a global minimum or field reliability.', '',
        '## Evidence limits', '', *['- ' + value for value in report['limits']], '',
        'Complete machine-readable counts, source hashes, direction metrics and scenario/seed results: report.json.',
        '2D and 3D replay windows have independent parent-execution and prefix stop-event verification.', '']
    (output / 'report.md').write_text('\n'.join(lines))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--line', default='701')
    args = parser.parse_args()
    result = build_report(args.baseline, args.candidate, args.output, line_id=args.line)
    print(json.dumps({'review_ready': result['urbanist_review_ready'],
                      'cases': len(result['tested_cases']), 'field_validated': False}))
