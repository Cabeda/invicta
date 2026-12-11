"""Build the public 701 article evidence from the archived all-stop corridor runs."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from pyproj import Proj

from full.timetable import assess_trial
from full.trial_evidence import load_trial
from stop_audit import FIELDS, SPACING_FIELDS, gtfs_schedule, spacing_screen, stop_audit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'prototypes/line-701/editorial'
PUBLIC = ROOT / 'prototypes/costa-cabral/proposal'
STUDY = ROOT / 'docs/research/701-full-transit'
BASELINE = 'all-floor-traffic-s17'
CANDIDATE = 'all-floor-shared-feira-traffic-s17'
TIMING_POINTS = 'old-floor-traffic-s17'
TARGET = 60


def digest(data):
    return sha256(data).hexdigest()


def read_checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f'Native evidence does not match {path}')
    return data


def is_peak(seconds):
    return 7 * 3600 <= seconds < 9 * 3600 or 16 * 3600 <= seconds < 19 * 3600


def timetable_checks(run, ledger, base, role):
    native = json.loads(read_checked(run / 'screening.json', ledger['run_evidence_sha256']))
    if native['base_execution_sha256'] != base.identity['execution_sha256']:
        raise ValueError(f'Run uses a different 701 base execution: {run}')
    buses = base.buses
    stop_bytes = read_checked(run / 'stops.xml', ledger['stops_sha256'])
    trips = ET.fromstring(read_checked(run / 'trips.xml', native['output_sha256']['trips.xml']))
    ids = {bus['id'] for bus in buses}
    arrivals = {trip.get('id') for trip in trips if trip.tag == 'tripinfo' and
                trip.get('id') in ids and float(trip.get('arrival', -1)) >= 0}
    calls = [call.attrib for call in ET.fromstring(stop_bytes) if call.get('id') in ids]
    indexed = {(call['id'], call['busStop']): call for call in calls}
    assessment = assess_trial(buses, calls, arrivals, lateness_tolerance_seconds=TARGET)
    if assessment['late_checkpoints'] != ledger['late_701'] or (
            assessment['missing_checkpoints'] or assessment['early_departures']):
        raise ValueError(f'Archive does not reproduce the article comparison at {run}')
    periods, sites, rows = Counter(), {}, []
    for bus in buses:
        for i, stop in enumerate(bus['stops']):
            terminal = i == len(bus['stops']) - 1
            if i and not terminal and not stop['designated_timing_point']:
                continue
            scheduled = stop['scheduled']
            actual = float(indexed[bus['id'], stop['native_stop_id']]['started' if terminal else 'ended'])
            late = actual - scheduled > TARGET
            peak = is_peak(scheduled)
            code = stop['stop_id']
            row = sites.setdefault(code, {'checks': 0, 'late': 0, 'peak_late': 0})
            row['checks'] += 1
            row['late'] += late
            row['peak_late'] += peak and late
            periods['checks'] += 1
            periods['peak_checks'] += peak
            periods['late'] += late
            periods['peak_late'] += peak and late
            rows.append((role, bus['id'], bus.get('trip_id', bus['id']), code,
                         'arrival' if terminal else 'departure',
                         scheduled, int(actual), int(actual - scheduled), int(peak), int(late)))
    if periods['peak_late'] != ledger['peak_failed_701'] or periods['checks'] != native['lines']['701']['checkpoints']:
        raise ValueError('Checkpoint rollup disagrees with the original assessment')
    return dict(periods), sites, rows, native['input_sha256']['network.net.xml']


def site_waits(ledger):
    sites = Counter()
    for stop in ledger['all_sites'].values():
        sites[stop['stop_id']] += stop['in_lane_holds_60s']
    return dict(sites)


def road_context(path, expected_hash, bounds):
    """Use frozen OSM-imported, classified roads as the map's geographic context."""
    root = ET.fromstring(read_checked(path, expected_hash))
    location = root.find('location')
    project = Proj(location.get('projParameter'))
    east, north = map(float, location.get('netOffset').split(','))
    west, south, east_bound, north_bound = bounds
    roads = []
    for edge in root.findall('edge'):
        kind = edge.get('type', '')
        if not kind.startswith(('highway.primary', 'highway.secondary', 'highway.tertiary',
                                'highway.motorway', 'highway.trunk')) or edge.get('id').startswith('-'):
            continue
        lane = edge.find('lane')
        if lane is None:
            continue
        shape = edge.get('shape') or lane.get('shape', '')
        points = []
        for point in shape.split():
            x, y = map(float, point.split(',')[:2])
            lon, lat = project(x - east, y - north, inverse=True)
            points.append([round(lon, 5), round(lat, 5)])
        if len(points) > 1 and any(west <= lon <= east_bound and south <= lat <= north_bound for lon, lat in points):
            roads.append(points)
    return roads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', type=Path, help='Directory containing the archived joint traffic runs')
    parser.add_argument('base', type=Path, help='The exact seed-17 701 bus-only trial used by all runs')
    parser.add_argument('gtfs', type=Path, help='Pinned STCP GTFS ZIP for the service date')
    args = parser.parse_args()
    base = load_trial(args.base)
    ledger_bytes = (STUDY / 'early-holds.json').read_bytes()
    ledger = json.loads(ledger_bytes)
    cases = ledger['cases']
    geography = (PUBLIC / '701-line-explorer.json').read_bytes()
    route = json.loads(geography)
    if route['reference_date'] != base.reference['reference_date']:
        raise ValueError('Route geometry and run describe different service dates')

    shapes, geo_stops = [], {}
    for direction in route['directions'].values():
        shapes.append([[round(lon, 5), round(lat, 5)] for lon, lat in direction['shape']])
        for stop in direction['stops']:
            geo_stops[stop['stop_id']] = [stop['stop_name'], stop['stop_lon'], stop['stop_lat']]
    result = {
        'schema': 'invicta.701-public-report.v1', 'date': route['reference_date'], 'tolerance': TARGET,
        'sources': {'early_holds_sha256': digest(ledger_bytes), 'route_sha256': digest(geography),
                    'base_execution_sha256': base.identity['execution_sha256']},
        'route': shapes, 'stops': geo_stops, 'cases': {},
    }
    audits = []
    for role, name in [('baseline', BASELINE), ('candidate', CANDIDATE)]:
        summary, check_sites, rows, network = timetable_checks(args.runs / name, cases[name], base, role)
        if role == 'baseline':
            result['sources']['road_network_sha256'] = network
        elif network != result['sources']['road_network_sha256']:
            raise ValueError('The comparison uses different road networks')
        audits.extend(rows)
        case = cases[name]
        result['cases'][role] = dict(summary, id=name, checks_by_stop=check_sites,
                                     network_late=case['network_late'], collisions=case['collisions'],
                                     observations=case['traffic']['observations'],
                                     run_evidence_sha256=case['run_evidence_sha256'],
                                     stops_sha256=case['stops_sha256'])
    inventory = json.loads((ROOT / 'studies/stcp/inventory.json').read_bytes())
    if inventory['service_date'] != route['reference_date']:
        raise ValueError('The pinned GTFS inventory must match the service date')
    feed = read_checked(args.gtfs, inventory['feed_sha256'])
    schedule = gtfs_schedule(feed, base.buses)
    result['sources']['gtfs_sha256'] = digest(feed)
    result['stop_audit'] = {}
    audit_rows = []
    audited_runs = {'timing_points': TIMING_POINTS, 'baseline': BASELINE, 'candidate': CANDIDATE}
    for name in sorted(cases):
        if name.endswith('-traffic-s17') and name not in audited_runs.values():
            audited_runs[name.removeprefix('all-floor-').removesuffix('-traffic-s17')] = name
    comparison = None
    for role, name in audited_runs.items():
        source_case = cases[name]
        native = json.loads(read_checked(args.runs / name / 'screening.json', source_case['run_evidence_sha256']))
        inputs = (native['background']['execution_sha256'], native['draft_sha256'], native['seed'],
                  native['input_sha256']['network.net.xml'], native['interval_seconds'])
        if (native['base_execution_sha256'] != base.identity['execution_sha256'] or
                native['output_sha256']['stops.xml'] != source_case['stops_sha256'] or
                (comparison is not None and inputs != comparison)):
            raise ValueError(f'Inconsistent inputs for the stop comparison: {name}')
        comparison = inputs
        stops = ET.fromstring(read_checked(args.runs / name / 'stops.xml', source_case['stops_sha256']))
        summary, rows = stop_audit(role, base.buses, schedule, [call.attrib for call in stops if call.get('type') == 'bus'])
        if summary['early_departures'] != source_case['holding_701']['premature_departures']:
            raise ValueError('Recorded early departures disagree with the original holding ledger')
        failures = Counter()
        for row in rows:
            if row['on_time']:
                continue
            if row['visit'] in ('pass', 'unobserved'):
                reason = 'no_stop'
            elif row['arrival_delta_seconds'] is not None and row['arrival_delta_seconds'] < -TARGET:
                reason = 'early_arrival'
            elif row['arrival_delta_seconds'] is not None and row['arrival_delta_seconds'] > TARGET:
                reason = 'late_arrival'
            else:
                reason = 'departure'
            failures[reason] += 1
        result['stop_audit'][role] = dict(summary, id=name, failures=failures, stops_sha256=source_case['stops_sha256'])
        audit_rows.extend(rows)
    spacing = spacing_screen(base.buses, schedule)
    result['spacing'] = {direction: {'total': sum(row['direction'] == direction for row in spacing),
                                     'under_300': sum(row['direction'] == direction and row['under_300_metres']
                                                      for row in spacing),
                                     'examples': [row for row in spacing if row['direction'] == direction
                                                  and row['under_300_metres']][:3]}
                         for direction in ('0', '1')}
    for name, fields, rows in [('stop-audit', FIELDS, audit_rows), ('stop-spacing', SPACING_FIELDS, spacing)]:
        path = OUT / (name + '.csv')
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
        result['sources'][name + '_sha256'] = digest(path.read_bytes())
    observed_bytes = (ROOT / 'prototypes/line-701/data/observations-summary.json').read_bytes()
    field = json.loads(observed_bytes)
    passages = [dict(passage, trip_id=trip['trip_id']) for trip in field['trips'] for passage in trip['passages']]
    result['observed'] = {'from': field['captured_from'], 'to': field['captured_to'], 'passages': len(passages),
                          'trips': len({row['trip_id'] for row in passages}),
                          'example': max(passages, key=lambda row: row['lateness_low'])}
    initial = {(row['trip_id'], row['stop_id']): row for row in audit_rows if row['case'] == 'timing_points'}
    pairs = []
    for passage in passages:
        row = initial[passage['trip_id'], passage['stop_id']]
        if row['scheduled_arrival'] != passage['scheduled_seconds'] or row['simulated_departure_or_pass'] is None:
            raise ValueError(f'No comparable simulated visit for field passage {passage}')
        # Compare the full time the bus occupied the model stop with the GPS crossing bracket.
        start = row['simulated_arrival'] if row['simulated_arrival'] is not None else row['simulated_departure_or_pass']
        pairs.append(dict(trip_id=row['trip_id'], stop_id=row['stop_id'], scheduled=row['scheduled_arrival'],
                          street_from=passage['lateness_low'], street_to=passage['lateness_high'],
                          model_from=start - row['scheduled_arrival'],
                          model_to=row['simulated_departure_or_pass'] - row['scheduled_arrival']))
    result['observed']['comparison'] = pairs
    candidate_rows = [row for row in audit_rows if row['case'] == 'candidate']
    result['timepoint_sensitivity'] = {
        group: {'calls': len(rows), 'failed': sum(not row['on_time'] for row in rows)}
        for group, rows in ((key, [row for row in candidate_rows if row['gtfs_timepoint'] == key])
                            for key in ('0', '1'))
    }
    result['sources']['observations_sha256'] = digest(observed_bytes)
    repeats = (STUDY / 'repeat-traffic.json').read_bytes()
    result['repeat_runs'] = json.loads(repeats)['runs']
    result['sources']['repeats_sha256'] = digest(repeats)
    result['holding'] = {'sites': site_waits(cases[BASELINE]),
                         'review_sites': len(cases[BASELINE]['waiting_space_review']),
                         'early_arrivals_701': cases[BASELINE]['holding_701']['early_arrivals'],
                         'long_waits_701': cases[BASELINE]['holding_701']['in_lane_holds_60s'],
                         'early_departures': cases[BASELINE]['total_holding']['premature_departures']}
    result['options'] = {
        name.removeprefix('all-floor-').removesuffix('-traffic-s17'): {
            'late': cases[name]['late_701'], 'peak_late': cases[name]['peak_failed_701'],
            'network_late': cases[name]['network_late'], 'collisions': cases[name]['collisions'],
        } for name in ['all-floor-shared-feira-traffic-s17', 'all-floor-shared-mercado-traffic-s17',
                       'all-floor-shared-marques-traffic-s17', 'all-floor-shared-feira-marques-traffic-s17']
    }
    result['bus_only_late'] = [cases[f'all-floor-s{seed}']['late_701'] for seed in (17, 29)]
    result['roads'] = road_context(args.runs / BASELINE / 'network.net.xml', network,
                                   (-8.638, 41.132, -8.483, 41.261))
    with (OUT / 'timetable-checks.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(['case', 'native_trip_id', 'official_trip_id', 'stop_id', 'event', 'scheduled_second',
                         'simulated_second', 'lateness_seconds', 'peak', 'more_than_60_seconds_late'])
        writer.writerows(audits)
    result['sources']['checks_csv_sha256'] = digest((OUT / 'timetable-checks.csv').read_bytes())
    (OUT / 'article-data.json').write_text(json.dumps(result, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{len(audits)} timetable checks, {len(result["roads"])} road segments')


if __name__ == '__main__':
    main()
