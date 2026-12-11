"""Apply scheduled departure floors and measure stop occupation from SUMO events."""
from collections import Counter, defaultdict

LONG_HOLD_SECONDS = 60
REPEATED_HOLDS = 3


def scheduled_departure(stop):
    return stop['official_departure'] if stop.get('official_departure') is not None else stop['scheduled']


def enforce_departure_floors(records, routes, waiting_berths=()):
    """Keep boarding rules while holding early buses at scheduled non-terminal calls."""
    vehicles = {row.get('id'): row for row in routes.findall('vehicle')}
    waiting_berths = set(waiting_berths)
    waiting_calls = Counter()
    for trips in records.values():
        for trip in trips:
            calls = vehicles[trip['id']].findall('stop')
            for index, (stop, call) in enumerate(zip(trip['stops'], calls, strict=True)):
                if call.get('busStop') != stop['native_stop_id']:
                    raise ValueError(f'Stop order differs from the schedule for {trip["id"]}')
                if index + 1 == len(calls):
                    continue
                departure = max(float(call.get('until', 0)), scheduled_departure(stop))
                call.set('until', f'{departure:g}')
                if index and waiting_berths:
                    code = stop.get('gtfs_stop_id') or stop['stop_id']
                    if code in waiting_berths:
                        call.set('parking', 'true')
                        waiting_calls[code] += 1
    if waiting_calls.keys() != waiting_berths:
        raise ValueError('A waiting berth has no scheduled intermediate calls')
    return dict(waiting_calls)


def measure_holds(records, calls):
    """Measure served calls and timed waits at intermediate request stops."""
    stops = {(trip['id'], stop['native_stop_id']): (line, stop) for line, trips in records.items()
             for trip in trips for stop in trip['stops'][1:-1]}
    totals, by_line, berths = Counter(), defaultdict(Counter), {}
    for call in calls:
        key = call.get('id'), call.get('busStop')
        if key not in stops:
            continue
        started, ended = (float(call.get(field, -1)) for field in ('started', 'ended'))
        if started < 0 or ended < started:
            continue
        line, stop = stops[key]
        departure = scheduled_departure(stop)
        occupied = max(0, min(ended, departure) - started)
        served = call.get('state') != 'skippedOnDemand'
        # SUMO can report skipped boarding while still waiting for an `until`
        # floor. A skipped stop without the floor has no departure delay field.
        if not served and ('delay' not in call.attrib or not occupied):
            continue
        arrival = stop.get('official_arrival')
        arrival = stop['scheduled'] if arrival is None else arrival
        early = max(0, arrival - started)
        in_lane = call.get('parking') not in ('1', 'true')
        row = berths.setdefault(key[1], {'stop_id': stop.get('gtfs_stop_id', stop['stop_id']),
                                         'name': stop['stop_name'], 'lines': set(), 'counts': Counter(),
                                         'in_lane_events': [], 'max_early_arrival_seconds': 0})
        row['lines'].add(line)
        row['max_early_arrival_seconds'] = max(row['max_early_arrival_seconds'], early)
        stats = {'served_calls': int(served), 'early_arrivals': int(early > 0), 'early_arrival_seconds': early,
                 'served_early_arrivals': int(served and early > 0), 'timed_request_stop_waits': int(not served),
                 'premature_departures': int(ended < departure), 'holds': int(occupied > 0),
                 'pre_departure_stop_seconds': occupied,
                 'in_lane_holds_60s': int(in_lane and occupied >= LONG_HOLD_SECONDS),
                 'in_lane_pre_departure_seconds': occupied if in_lane else 0}
        for counter in (totals, by_line[line], row['counts']):
            counter.update(stats)
        if in_lane and occupied:
            row['in_lane_events'].extend(((started, 1), (started + occupied, -1)))

    sites = {}
    for key, row in berths.items():
        concurrent = high = 0
        for _, change in sorted(row.pop('in_lane_events')):
            concurrent += change
            high = max(high, concurrent)
        counts = row.pop('counts')
        sites[key] = dict(row, **counts, lines=sorted(row['lines']), maximum_simultaneous_in_lane=high,
                          waiting_space_review=counts['in_lane_holds_60s'] >= REPEATED_HOLDS)
    return {'totals': dict(totals), 'lines': {line: dict(counts) for line, counts in by_line.items()},
            'review_rule': {'minimum_in_lane_seconds': LONG_HOLD_SECONDS, 'minimum_calls_per_run': REPEATED_HOLDS},
            'sites': sites}
