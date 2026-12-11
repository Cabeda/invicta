"""Freeze any scheduled GTFS bus line and its distinct service patterns."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
from io import TextIOWrapper
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from traffic_counts import service_seconds

BUS_TYPES = {3, *range(700, 800)}


def rows(feed, name):
    if name in feed.namelist():
        with feed.open(name) as stream:
            yield from csv.DictReader(TextIOWrapper(stream, encoding='utf-8-sig', newline=''))


def active_services(feed, day):
    key = day.strftime('%Y%m%d')
    weekday = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')[day.weekday()]
    services = {row['service_id'] for row in rows(feed, 'calendar.txt')
                if row['start_date'] <= key <= row['end_date'] and row[weekday] == '1'}
    for row in rows(feed, 'calendar_dates.txt'):
        if row['date'] != key:
            continue
        if row['exception_type'] == '1':
            services.add(row['service_id'])
        elif row['exception_type'] == '2':
            services.discard(row['service_id'])
        else:
            raise ValueError(f'Service exception type {row["exception_type"]!r} is unsupported')
    return services


def inventory(path, service_date, agency, source):
    """List the operator's bus lines and exact selected-day supply in one feed scan."""
    with ZipFile(path) as feed:
        agencies = [row for row in rows(feed, 'agency.txt') if row.get('agency_id', '') == agency]
        if len(agencies) != 1:
            raise ValueError('Select a unique GTFS agency ID')
        info = next(rows(feed, 'feed_info.txt'), {})
        day = service_date.strftime('%Y%m%d')
        if not (info.get('feed_start_date', '00000000') <= day <= info.get('feed_end_date', '99999999')):
            raise ValueError('The selected date is outside the feed validity period')
        services = active_services(feed, service_date)
        routes = [row for row in rows(feed, 'routes.txt') if row.get('agency_id', '') == agency
                  and int(row['route_type']) in BUS_TYPES]
        route_names = {row['route_id']: row['route_short_name'] for row in routes}
        roster = {}
        for route in routes:
            ident = route['route_short_name']
            entry = roster.setdefault(ident, {'id': ident, 'names': [], 'route_ids': []})
            entry['route_ids'].append(route['route_id'])
            if route['route_long_name'] and route['route_long_name'] not in entry['names']:
                entry['names'].append(route['route_long_name'])
        sampled = {row['trip_id']: route_names[row['route_id']] for row in rows(feed, 'trips.txt')
                   if row['route_id'] in route_names and row['service_id'] in services}
        frequencies = {sampled[row['trip_id']] for row in rows(feed, 'frequencies.txt')
                       if row['trip_id'] in sampled}
    if not roster or not sampled:
        raise ValueError('The selected operator or date has no scheduled bus service')
    counts = Counter(sampled.values())
    for ident, entry in roster.items():
        entry['scheduled_trips'] = None if ident in frequencies else counts[ident]
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'schema': 'invicta.stcp-inventory.v1', 'agency': agency, 'service_date': service_date.isoformat(),
            'timezone': agencies[0]['agency_timezone'], 'source': source, 'feed_sha256': digest,
            'feed_start_date': info.get('feed_start_date'), 'feed_end_date': info.get('feed_end_date'),
            'lines': list(roster.values())}


def ordered(items, key):
    result = sorted(items, key=lambda row: int(row[key]))
    if len({row[key] for row in result}) != len(result):
        raise ValueError(f'Duplicate {key} in GTFS pattern')
    return result


def freeze(path, route_name, service_date, agency):
    with ZipFile(path) as feed:
        agendas = [row for row in rows(feed, 'agency.txt') if row.get('agency_id', '') == agency]
        if len(agendas) != 1:
            raise ValueError('Select a unique GTFS agency ID')
        routes = [row for row in rows(feed, 'routes.txt') if row.get('agency_id', '') == agency
                  and row['route_short_name'] == route_name]
        if not routes or any(int(row['route_type']) not in BUS_TYPES for row in routes):
            raise ValueError('Select a bus route short name from the selected agency')
        route_ids = {row['route_id'] for row in routes}
        services = active_services(feed, service_date)
        trips = {row['trip_id']: row for row in rows(feed, 'trips.txt')
                 if row['route_id'] in route_ids and row['service_id'] in services}
        if not trips:
            raise ValueError('No scheduled service for this line on the requested date')
        if any(row['trip_id'] in trips for row in rows(feed, 'frequencies.txt')):
            raise ValueError('Expand frequency-based service before compiling an exact timetable')
        calls, shapes = defaultdict(list), defaultdict(list)
        for row in rows(feed, 'stop_times.txt'):
            if row['trip_id'] in trips:
                calls[row['trip_id']].append(row)
        shape_ids = {row.get('shape_id', '') for row in trips.values()} - {''}
        for row in rows(feed, 'shapes.txt'):
            if row['shape_id'] in shape_ids:
                shapes[row['shape_id']].append(row)
        stop_ids = {row['stop_id'] for trip_rows in calls.values() for row in trip_rows}
        stops = {row['stop_id']: row for row in rows(feed, 'stops.txt') if row['stop_id'] in stop_ids}
    if not stop_ids or stop_ids != set(stops) or shape_ids != set(shapes):
        raise ValueError('Incomplete GTFS stop or shape reference')
    patterns, departures = {}, []
    for ident, trip in trips.items():
        trip_calls = ordered(calls[ident], 'stop_sequence')
        if len(trip_calls) < 2:
            raise ValueError(f'GTFS trip {ident} has fewer than two calls')
        pattern_data = [trip['route_id'], trip.get('direction_id', ''), trip.get('shape_id', ''),
                        [row['stop_id'] for row in trip_calls]]
        pattern_id = hashlib.sha256(json.dumps(pattern_data).encode()).hexdigest()[:20]
        patterns.setdefault(pattern_id, dict(zip(
            ('route_id', 'direction_id', 'shape_id', 'stop_ids'), pattern_data, strict=True)))
        events, previous = [], -1
        for row in trip_calls:
            arrival = service_seconds(row['arrival_time']) if row['arrival_time'] else None
            departure = service_seconds(row['departure_time']) if row['departure_time'] else None
            if (arrival is None) != (departure is None) or (
                    arrival is not None and not previous <= arrival <= departure):
                raise ValueError(f'Invalid chronological GTFS calls in {ident}')
            if departure is not None:
                previous = departure
            events.append({'stop_id': row['stop_id'], 'sequence': int(row['stop_sequence']),
                           'arrival': arrival, 'departure': departure, 'timepoint': row.get('timepoint') != '0'})
        if events[0]['arrival'] is None or events[-1]['arrival'] is None:
            raise ValueError(f'GTFS trip {ident} is missing a terminal time')
        departures.append({'trip_id': ident, 'pattern_id': pattern_id, 'block_id': trip.get('block_id', ''),
                           'headsign': trip.get('trip_headsign', ''), 'calls': events})
    paths = {key: [[float(row['shape_pt_lon']), float(row['shape_pt_lat'])]
                   for row in ordered(points, 'shape_pt_sequence')] for key, points in shapes.items()}
    stops_out = {key: {'name': row['stop_name'], 'point': [float(row['stop_lon']), float(row['stop_lat'])]}
                 for key, row in stops.items()}
    lon, lat = zip(*([row['point'] for row in stops_out.values()] + [p for shape in paths.values() for p in shape]))
    with path.open('rb') as stream:
        feed_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    reference = {
        'schema': 'invicta.gtfs-line.v1', 'line_id': route_name, 'agency': agency,
        'service_date': service_date.isoformat(), 'timezone': agendas[0]['agency_timezone'],
        'feed_sha256': feed_sha, 'bounds_lon_lat': [min(lon), min(lat), max(lon), max(lat)],
        'patterns': patterns, 'shapes': paths, 'stops': stops_out,
        'trips': sorted(departures, key=lambda row: (row['calls'][0]['departure'], row['trip_id'])),
    }
    day_key = service_date.strftime('%Y%m%d')
    service_ids = sorted({t['service_id'] for t in trips.values()})
    calendar = [{'service_id': service, 'start_date': day_key, 'end_date': day_key,
                 **dict.fromkeys(('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'), '1')}
                for service in service_ids]
    tables = {'agency.txt': agendas, 'routes.txt': routes, 'trips.txt': list(trips.values()),
              'stops.txt': list(stops.values()), 'shapes.txt': [row for points in shapes.values() for row in points],
              'stop_times.txt': [row for stop_times in calls.values() for row in stop_times],
              'calendar.txt': calendar,
              'calendar_dates.txt': [{'service_id': key, 'date': day_key, 'exception_type': '1'} for key in service_ids]}
    return reference, tables


def check_network(reference, network, radius=55, *, graph=None, network_sha256=None):
    """Find coverage gaps before attempting connected route and berth matching."""
    import sumolib

    if graph is None:
        graph = sumolib.net.readNet(str(network), maxcache=0)

    def missing(points):
        return [point for point in points if not any(
            not edge.getFunction() and edge.allows('bus')
            for edge, _ in graph.getNeighboringEdges(
                *graph.convertLonLat2XY(*point), radius, includeJunctions=False, allowFallback=False))]

    stop_points = {key: row['point'] for key, row in reference['stops'].items()}
    uncovered_stops = [key for key, point in stop_points.items() if missing([point])]
    uncovered_shapes = {key: len(missing(points)) for key, points in reference['shapes'].items()}
    if network_sha256 is None:
        with network.open('rb') as stream:
            network_sha256 = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'network_sha256': network_sha256, 'radius_metres': radius, 'uncovered_stops': uncovered_stops,
            'uncovered_shape_points': uncovered_shapes,
            'passes_spatial_coverage': not uncovered_stops and not any(uncovered_shapes.values())}


def map_patterns(reference, network, coverage, *, graph=None):
    """Create connected geometry drafts while preserving each official working."""
    import sumolib

    sys.path.insert(0, str(Path(__file__).parent / 'line-701/full'))
    from prepare import map_direction

    if not coverage['passes_spatial_coverage']:
        raise ValueError('Use a network that covers every stop and shape before mapping patterns')
    if graph is None:
        graph = sumolib.net.readNet(str(network), withInternal=True, maxcache=0)
    trips_by_pattern = defaultdict(list)
    for trip in reference['trips']:
        trips_by_pattern[trip['pattern_id']].append(trip)
    mapped = {}
    for index, (ident, pattern) in enumerate(reference['patterns'].items()):
        shape = reference['shapes'].get(pattern['shape_id'])
        if not shape:
            raise ValueError(f'Provide a route shape for pattern {ident}')
        stops = []
        keys = []
        duplicate_stops = len(set(pattern['stop_ids'])) != len(pattern['stop_ids'])
        for ordinal, stop_id in enumerate(pattern['stop_ids']):
            stop = reference['stops'][stop_id]
            key = f'{stop_id}:{ordinal}' if duplicate_stops else stop_id
            keys.append(key)
            lon, lat = stop['point']
            stops.append({'stop_id': key, 'gtfs_stop_id': stop_id, 'stop_name': stop['name'],
                          'stop_lon': lon, 'stop_lat': lat})
        trips = trips_by_pattern[ident]
        timetable = []
        for trip in trips:
            seconds = [call['departure'] for call in trip['calls'][:-1]] + [trip['calls'][-1]['arrival']]
            if any(value is None for value in seconds):
                raise ValueError(f'Provide times for every simulated call of {trip["trip_id"]}')
            timetable.append({'trip_id': trip['trip_id'], 'stops': dict(zip(keys, seconds, strict=True))})
        direction_key = f'{pattern["direction_id"]}p{index}'
        draft = map_direction(graph, {'direction_id': direction_key, 'stoplist': stops, 'trips': timetable},
                              [{'sequence': j, 'lng': lon, 'lat': lat} for j, (lon, lat) in enumerate(shape)])
        draft['gtfs_direction_id'] = pattern['direction_id']
        for native_trip, official_trip in zip(draft['trips'], trips, strict=True):
            if official_trip.get('segment_id'):
                native_trip['segment_id'] = official_trip['segment_id']
            for native_call, official_call in zip(native_trip['stops'], official_trip['calls'], strict=True):
                native_call.update(designated_timing_point=official_call['timepoint'],
                                   official_arrival=official_call['arrival'], official_departure=official_call['departure'])
        mapped[ident] = draft
    return {'schema': 'invicta.gtfs-native-draft.v1', 'line_id': reference['line_id'],
            'reference_date': reference['service_date'], 'timezone': reference['timezone'],
            'feed_sha256': reference['feed_sha256'], 'network_sha256': coverage['network_sha256'],
            'geometry_status': 'requires_road_and_berth_review', 'patterns': mapped,
            'trip_count': sum(len(pattern['trips']) for pattern in mapped.values()),
            'served_calls': sum(len(trip['stops']) for pattern in mapped.values() for trip in pattern['trips'])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('feed', type=Path)
    parser.add_argument('line', help='GTFS route_short_name')
    parser.add_argument('date', type=date.fromisoformat, help='Service date in YYYY-MM-DD format')
    parser.add_argument('output', type=Path)
    parser.add_argument('--agency', default='STCP')
    parser.add_argument('--check-network', type=Path, help='Check coverage against an existing native SUMO map')
    parser.add_argument('--map-network', type=Path, help='Check coverage and map each GTFS pattern for native review')
    args = parser.parse_args()
    reference, tables = freeze(args.feed, args.line, args.date, args.agency)
    args.output.mkdir(parents=True)
    (args.output / 'reference.json').write_text(json.dumps(reference, ensure_ascii=False, indent=2) + '\n')
    with ZipFile(args.output / 'line.gtfs.zip', 'x', compression=ZIP_DEFLATED) as output:
        for name, items in tables.items():
            if not items:
                continue
            with output.open(name, 'w') as stream, TextIOWrapper(stream, encoding='utf-8', newline='') as text:
                writer = csv.DictWriter(text, fieldnames=list(items[0]))
                writer.writeheader()
                writer.writerows(items)
    if args.check_network and args.map_network:
        parser.error('Choose either a coverage check or a full pattern map')
    if network := args.map_network or args.check_network:
        review = check_network(reference, network)
        (args.output / 'network-review.json').write_text(json.dumps(review, indent=2) + '\n')
        if args.map_network:
            native = map_patterns(reference, network, review)
            (args.output / 'native-draft.json').write_text(json.dumps(native, ensure_ascii=False, indent=2) + '\n')
    print(f"{args.line}: {len(reference['trips'])} trips, {len(reference['stops'])} stops, "
          f"{len(reference['patterns'])} patterns")


if __name__ == '__main__':
    main()
