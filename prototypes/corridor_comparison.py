"""Audit each line's stop visits in matched native runs and bind results to the shared plan."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from gtfs_line import rows
from stcp_portfolio import read_json

sys.path.insert(0, str(Path(__file__).parent / 'line-701'))
from full.trial_evidence import load_trial
from stop_audit import stop_audit


def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f'Native file changed: {path}')
    return data


def comparison(args):
    master = read_json(args.master)
    bundle = master['shared_proposal']
    base = load_trial(args.base)
    cases = dict(start=args.start, wait=args.wait, package=args.package)
    runs = {k: read_json(p / 'screening.json') for k, p in cases.items()}
    final = runs['package']
    if (final['shared_proposal_signature'] != bundle['signature'] or
            final['applied_change_ids'] != sorted(bundle['changes']) or
            final['base_execution_sha256'] != base.identity['execution_sha256']):
        raise ValueError('Package was not executed under the selected plan')
    matching = ('base_execution_sha256', 'draft_sha256', 'service_date', 'seed', 'interval_seconds', 'line_scope')
    for role, run in runs.items():
        if (any(run[k] != final[k] for k in matching) or run['background']['execution_sha256'] != final['background']['execution_sha256']
                or run['input_sha256']['network.net.xml'] != final['input_sha256']['network.net.xml']
                or run.get('applied_change') or run['off_lane_holding_assumptions'] or run['origin_staging_assumptions']
                or run['unverified_terminal_splits'] != final['unverified_terminal_splits']
                or run['provisional_berths'] != final['provisional_berths']
                or (role != 'package' and run.get('shared_waiting_berth_assumptions'))
                or (role == 'start') != (run['holding_policy'] == 'timing_points_only')):
            raise ValueError(f'Incomparable native scenario: {role}')
    draft_map = {sha256(p.read_bytes()).hexdigest(): p for p in args.supply.glob('*.json')}
    drafted = [read_json(draft_map[h]) for h in final['draft_sha256']]
    if any(d['feed_sha256'] != bundle['feed_sha256'] for d in drafted):
        raise ValueError('Unmatched dated supply')
    records = {args.base_line: base.buses}
    for draft in drafted:
        trips = []
        for pattern in draft['patterns'].values():
            for trip in pattern['trips']:
                key = [draft['line_id'], trip['trip_id']]
                if trip.get('segment_id'):
                    key.append(trip['segment_id'])
                trip['id'] = 'stcp-trip-' + sha256(json.dumps(key).encode()).hexdigest()[:24]
                trips.append(trip)
        records[draft['line_id']] = trips
    ids = {t['trip_id'] for trips in records.values() for t in trips}
    checked(args.gtfs, bundle['feed_sha256'])
    with ZipFile(args.gtfs) as feed:
        schedule = {(r['trip_id'], r['stop_id'], int(r['stop_sequence'])): r
                    for r in rows(feed, 'stop_times.txt') if r['trip_id'] in ids}
    by_stop = defaultdict(list)
    for (trip, code, _), r in schedule.items():
        by_stop[trip, code].append(r)
    timetable = {}
    from fetch_outbound import seconds
    for trips in records.values():
        for trip in trips:
            for index, stop in enumerate(trip['stops']):
                key = trip['trip_id'], stop.get('gtfs_stop_id', stop['stop_id'])
                time = 'arrival_time' if index == len(trip['stops']) - 1 else 'departure_time'
                matches = [r for r in by_stop[key] if seconds(r[time]) == stop['scheduled']]
                if len(matches) != 1:
                    raise ValueError(f'Ambiguous GTFS time at {key}')
                # Some routes visit the same physical stop twice. Keep both scheduled visits.
                stop['stop_id'] = key[1] + ':' + matches[0]['stop_sequence']
                timetable[trip['trip_id'], stop['stop_id']] = matches[0]

    def score(role, calls, vehicles):
        grouped = defaultdict(list)
        for c in calls:
            grouped[c.get('id')].append(c.attrib)
        lines = {}
        for line, trips in records.items():
            events = []
            for trip in trips:
                native_calls = vehicles[trip['id']].findall('stop')
                native_ids = [s.get('busStop') for s in native_calls]
                if len(native_ids) != len(set(native_ids)):
                    raise ValueError(f'Repeated model berth within working {trip["id"]} needs a sequence-based native join')
                for stop, native in zip(trip['stops'], native_ids, strict=True):
                    stop['native_stop_id'] = native
                events.extend(grouped[trip['id']])
            summary, _ = stop_audit(role, trips, timetable, events)
            lines[line] = {k: summary[k] for k in ('calls', 'on_time', 'peak_calls', 'peak_on_time', 'unobserved')}
        return lines

    results = {}
    for role, run in runs.items():
        folder = cases[role]
        calls = ET.fromstring(checked(folder / 'stops.xml', run['output_sha256']['stops.xml']))
        vehicles = {v.get('id'): v for v in ET.fromstring(checked(folder / 'routes.rou.xml',
                    run['input_sha256']['routes.rou.xml'])).findall('vehicle')}
        lines = score(role, calls, vehicles)
        for line, metrics in lines.items():
            native_line = run['lines'][line]
            metrics.update(scope=run['line_scope'][line], workings=native_line['planned'], completed=native_line['completed'])
        results[role] = dict(lines=lines, collisions=len(run['collisions']), stop_sha256=run['output_sha256']['stops.xml'],
                             input_sha256=run['input_sha256'], native_sha256=sha256((folder / 'screening.json').read_bytes()).hexdigest())
    repeats = {}
    if args.repeats:
        roles = {'baseline': 'wait', 'timing_points': 'start', 'candidate': 'package'}
        for repeat in read_json(args.repeats / 'repeat-traffic.json')['runs']:
            role = roles[repeat['case']]
            if repeat['input_sha256'] != results[role]['input_sha256']:
                raise ValueError(f'Unmatched repeat inputs for {role}')
            rfile = cases[role] / 'routes.rou.xml'
            vehicles = {v.get('id'): v for v in ET.parse(rfile).getroot().findall('vehicle')}
            rdir = args.repeats / f"{repeat['case']}-{repeat['seed']}"
            calls = ET.fromstring(checked(rdir / 'stops.xml', repeat['stops_sha256']))
            lines = score(role, calls, vehicles)
            if lines[args.base_line]['on_time'] != repeat['on_time']:
                raise ValueError('Repeat diverges from original line audit')
            repeats.setdefault(repeat['seed'], {})[role] = dict(lines=lines, stops_sha256=repeat['stops_sha256'])
    return dict(schema='invicta.corridor-comparison.v1', signature=bundle['signature'], changes=final['applied_change_ids'],
                feed_sha256=bundle['feed_sha256'], service_date=final['service_date'], seed=final['seed'],
                background_sha256=final['background']['execution_sha256'], scenarios=results, repeats=repeats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('master', 'base', 'supply', 'gtfs', 'start', 'wait', 'package', 'output'):
        parser.add_argument('--' + key, type=Path, required=True)
    parser.add_argument('--base-line', required=True)
    parser.add_argument('--repeats', type=Path)
    args = parser.parse_args()
    args.output.write_text(json.dumps(comparison(args), ensure_ascii=False, indent=2) + '\n')
