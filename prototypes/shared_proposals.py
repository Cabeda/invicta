"""Resolve a dated corridor's stacked proposals, physical stop users and evidence identity."""
from collections import defaultdict
from datetime import date
from hashlib import sha256
import json
from zipfile import ZipFile

from gtfs_line import active_services, rows


def signature(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def stop_users(feed_path, roster):
    route_names = {r: line['id'] for line in roster['lines'] for r in line['route_ids']}
    if sha256(feed_path.read_bytes()).hexdigest() != roster['feed_sha256']:
        raise ValueError('Stop coverage and inventory require the identical GTFS feed')
    with ZipFile(feed_path) as feed:
        service = active_services(feed, date.fromisoformat(roster['service_date']))
        trips = {t['trip_id']: route_names[t['route_id']] for t in rows(feed, 'trips.txt')
                 if t['route_id'] in route_names and t['service_id'] in service}
        used = defaultdict(set)
        for row in rows(feed, 'stop_times.txt'):
            if row['trip_id'] in trips:
                used[row['stop_id']].add(trips[row['trip_id']])
    return {'feed_sha256': roster['feed_sha256'], 'service_date': roster['service_date'],
            'stops': {stop: sorted(lines) for stop, lines in sorted(used.items())}}


def resolve_shared(plan, roster, usage):
    if any(usage[k] != roster[k] for k in ('feed_sha256', 'service_date')):
        raise ValueError('Stop use belongs to a different service day')
    members = sorted(plan['corridor_lines'])
    known = {line['id'] for line in roster['lines']}
    proposals = plan['joint_proposals']
    if (len(members) != len(set(members)) or set(members) - known or set(proposals) - known):
        raise ValueError('Unknown or duplicate corridor line')
    owners = defaultdict(set)
    for line, candidate in plan['candidates'].items():
        if not candidate.get('historical'):
            for ident in candidate['changes']:
                owners[ident].add(line)
    for line, ids in proposals.items():
        for ident in ids:
            owners[ident].add(line)
    actions = {}
    for ident, sponsors in sorted(owners.items()):
        change = plan['changes'][ident]
        asset = plan['assets'][change['asset']]
        if asset['kind'] == 'stop':
            code = asset.get('stop_id', change['asset'].removeprefix('stcp:stop:'))
            if change['asset'] != f'stcp:stop:{code}':
                raise ValueError(f'Use the canonical physical stop ID for {ident}')
            affected = usage['stops'][code]
        elif asset['kind'] == 'corridor_operation':
            affected = members
        else:
            raise ValueError(f'Provide an affected-line mapping for {ident}')
        actions[ident] = dict(change, proposed_by=sorted(sponsors), direct_lines=affected)
    bundle = dict(service_date=roster['service_date'], feed_sha256=roster['feed_sha256'], lines=members, changes=actions)
    return dict(bundle, signature=signature(bundle))


def execution_settings(bundle, portfolio, members, start, end):
    if set(members) != set(bundle['lines']):
        raise ValueError('The joint proposal must run with its full registered corridor')
    ids = set(bundle['changes'])
    if any(ids.intersection(c['changes']) for c in portfolio['conflicts']):
        raise ValueError('Resolve overlapping asset claims before simulating the proposal')
    stops = []
    floor = False
    for ident, change in bundle['changes'].items():
        if outside := set(change['direct_lines']) - set(members):
            raise ValueError(f'Add affected lines {sorted(outside)} before testing {ident} together')
        if change['start'] > start or change['end'] < end:
            raise ValueError(f'Time-limited operation is unsupported for {ident}')
        action = change['action']
        if action == {'type': 'wait_until_scheduled_departure'}:
            floor = True
        elif action == {'type': 'shared_waiting_berth'}:
            asset = next(c['asset_reference'] for c in portfolio['changes'] if c['id'] == ident)
            stops.append(asset['stop_id'])
        else:
            raise ValueError(f'Unsupported joint action {ident}')
    if stops and not floor:
        raise ValueError('Shared waiting spaces require a scheduled wait')
    return not floor, sorted(stops)
