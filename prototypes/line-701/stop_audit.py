"""Audit stop availability, schedule deviation and close arrivals in a native run."""
from collections import Counter, defaultdict
from csv import DictReader
from io import BytesIO, TextIOWrapper
from zipfile import ZipFile

from fetch_outbound import seconds

FIELDS = (
    'case', 'trip_id', 'direction', 'stop_id', 'stop_role', 'gtfs_timepoint', 'visit',
    'scheduled_arrival', 'scheduled_departure', 'simulated_arrival', 'simulated_departure_or_pass',
    'arrival_delta_seconds', 'departure_or_pass_delta_seconds', 'arrival_on_time',
    'departure_on_time', 'on_time',
)
SPACING_FIELDS = ('direction', 'from_stop', 'from_name', 'to_stop', 'to_name',
                  'minimum_metres', 'maximum_metres', 'scheduled_trips', 'under_300_metres')
LATE_LIMIT = 60
VERY_LATE = 900


def gtfs_schedule(feed, buses):
    trip_ids = {bus['trip_id'] for bus in buses}
    with ZipFile(BytesIO(feed)) as archive, archive.open('stop_times.txt') as stream:
        calls = [row for row in DictReader(TextIOWrapper(stream, encoding='utf-8-sig', newline=''))
                 if row['trip_id'] in trip_ids]
    schedule = {(row['trip_id'], row['stop_id']): row for row in calls}
    if len(schedule) != len(calls):
        raise ValueError('Repeated stop requires a sequence-based timetable join')
    total = sum(len(bus['stops']) for bus in buses)
    if len(schedule) != total:
        raise ValueError('The dated feed and native 701 differ in stop coverage')
    for bus in buses:
        for index, stop in enumerate(bus['stops']):
            row = schedule[bus['trip_id'], stop['stop_id']]
            measured = row['arrival_time'] if index == len(bus['stops']) - 1 else row['departure_time']
            if seconds(measured) != stop['scheduled'] or (row['timepoint'] == '1') != stop['designated_timing_point']:
                raise ValueError(f'Native timetable differs from the dated feed for {bus["trip_id"]}')
    return schedule


def spacing_screen(buses, schedule):
    """Report consecutive stops by direction using distance along each GTFS shape."""
    gaps = defaultdict(list)
    for bus in buses:
        for previous, following in zip(bus['stops'], bus['stops'][1:]):
            a, b = [schedule[bus['trip_id'], stop['stop_id']] for stop in (previous, following)]
            distance = float(b['shape_dist_traveled']) - float(a['shape_dist_traveled'])
            if distance < 0:
                raise ValueError(f'Non-monotonic GTFS shape distance for {bus["trip_id"]}')
            key = (bus['direction'], previous['stop_id'], previous['stop_name'],
                   following['stop_id'], following['stop_name'])
            gaps[key].append(distance)
    return [
        dict(zip(SPACING_FIELDS, (*key, round(min(ds), 1), round(max(ds), 1), len(ds), max(ds) < 300), strict=True))
        for key, ds in sorted(gaps.items(), key=lambda item: (max(item[1]), item[0]))
    ]


def visit_kind(call, departure):
    if call is None:
        return 'unobserved'
    if call.get('state') != 'skippedOnDemand':
        return 'stop'
    started, ended = float(call['started']), float(call['ended'])
    if departure is not None and 'delay' in call and min(ended, departure) > started:
        return 'timed_wait'
    return 'pass'


def stop_outcome(role, kind, arrival_delta, departure_delta):
    available = kind in ('stop', 'timed_wait')
    arrival_ok = None if role == 'origin' else available and arrival_delta is not None and abs(arrival_delta) <= LATE_LIMIT
    departure_ok = None if role == 'terminal' else available and departure_delta is not None and 0 <= departure_delta <= LATE_LIMIT
    return arrival_ok, departure_ok, arrival_ok is not False and departure_ok is not False


def close_arrivals(expected):
    """Compare successive scheduled trips at the same stop and direction."""
    result = Counter(checked_pairs=0, bunched_pairs=0, near_together_pairs=0)
    example = None
    for (direction, stop_id), rows in expected.items():
        scheduled = sorted(rows)
        for previous, following in zip(scheduled, scheduled[1:]):
            planned_gap = following[0] - previous[0]
            if previous[2] is None or following[2] is None or planned_gap <= 0:
                continue
            actual_gap = abs(following[2] - previous[2])
            result['checked_pairs'] += 1
            if actual_gap * 2 >= planned_gap:
                continue
            result['bunched_pairs'] += 1
            if actual_gap > 60:
                continue
            result['near_together_pairs'] += 1
            long_delay = max(previous[2] - previous[0], following[2] - following[0])
            if example is None or (long_delay, -actual_gap) > (example['long_delay'], -example['actual_gap']):
                example = dict(direction=direction, stop_id=stop_id, first_trip=previous[1], following_trip=following[1],
                               first_scheduled=previous[0], following_scheduled=following[0],
                               first_arrival=previous[2], following_arrival=following[2],
                               planned_gap=planned_gap, actual_gap=actual_gap, long_delay=long_delay)
    return dict(result, example=example)


def stop_audit(case, buses, schedule, calls):
    records = {}
    for call in calls:
        key = call['id'], call['busStop']
        if key in records:
            raise ValueError(f'Duplicate native call: {key}')
        records[key] = call
    rows, expected = [], defaultdict(list)
    totals = Counter(dict.fromkeys(('calls', 'on_time', 'early_departures', 'early_passes', 'pass_only',
                                   'late_arrival_1to3', 'late_arrival_3to15', 'late_arrival_15plus',
                                   'arrivals_measured', 'late_departures', 'early_arrivals',
                                   'peak_calls', 'peak_on_time', 'unobserved'), 0))
    max_late = None
    for bus in buses:
        for index, stop in enumerate(bus['stops']):
            code = stop['stop_id']
            row = schedule[bus['trip_id'], code]
            role = 'origin' if index == 0 else 'terminal' if index == len(bus['stops']) - 1 else 'intermediate'
            arrival = seconds(row['arrival_time']) if role != 'origin' else None
            departure = seconds(row['departure_time']) if role != 'terminal' else None
            call = records.get((bus['id'], stop['native_stop_id']))
            kind = visit_kind(call, departure)
            start = float(call['started']) if call and arrival is not None else None
            end = float(call['ended']) if call and departure is not None else None
            start = start if start is not None and start >= 0 else None
            end = end if end is not None and end >= 0 else None
            da = start - arrival if start is not None else None
            dd = end - departure if end is not None else None
            a_ok, d_ok, okay = stop_outcome(role, kind, da, dd)
            available = kind in ('stop', 'timed_wait')
            totals['calls'] += 1
            totals['on_time'] += okay
            at = departure if departure is not None else arrival
            if 25200 <= at < 32400 or 57600 <= at < 68400:
                totals['peak_calls'] += 1
                totals['peak_on_time'] += okay
            totals['pass_only'] += kind == 'pass'
            totals['unobserved'] += kind == 'unobserved'
            if role == 'intermediate' and dd is not None and dd < 0:
                totals['early_passes' if kind == 'pass' else 'early_departures'] += 1
            if available and dd is not None:
                totals['late_departures'] += dd > LATE_LIMIT
            if arrival is not None:
                expected[bus['direction'], code].append((arrival, bus['trip_id'], start if available else None))
            if available and da is not None:
                totals['arrivals_measured'] += 1
                totals['early_arrivals'] += da < -LATE_LIMIT
                if da > LATE_LIMIT:
                    band = 'late_arrival_15plus' if da >= VERY_LATE else 'late_arrival_3to15' if da > 180 else 'late_arrival_1to3'
                    totals[band] += 1
                    if max_late is None or da > max_late['seconds']:
                        max_late = dict(seconds=da, stop_id=code, trip_id=bus['trip_id'],
                                        scheduled_second=arrival, arrival_second=start)
            rows.append(dict(zip(FIELDS, (case, bus['trip_id'], bus['direction'], code, role, row['timepoint'],
                                          kind, arrival, departure, start if available else None, end, da if available else None,
                                          dd, a_ok, d_ok, okay), strict=True)))
    return dict(totals, max_late=max_late, headways=close_arrivals(expected)), rows
