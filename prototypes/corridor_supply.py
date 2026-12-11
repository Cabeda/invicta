"""Map dated GTFS supply that shares scheduled stops with a reference line."""
import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date
from hashlib import file_digest
import json
from pathlib import Path
from zipfile import ZipFile

import sumolib

from gtfs_line import active_services, BUS_TYPES, check_network, freeze, map_patterns, ordered, rows


def overlapping_lines(feed_path, day, agency, focus):
    with ZipFile(feed_path) as feed:
        routes = {row['route_id']: row['route_short_name'] for row in rows(feed, 'routes.txt')
                  if row.get('agency_id', '') == agency and int(row['route_type']) in BUS_TYPES}
        active = active_services(feed, day)
        trips = {row['trip_id']: routes[row['route_id']] for row in rows(feed, 'trips.txt')
                 if row['route_id'] in routes and row['service_id'] in active}
        stops = defaultdict(set)
        for call in rows(feed, 'stop_times.txt'):
            if call['trip_id'] in trips:
                stops[trips[call['trip_id']]].add(call['stop_id'])
    return {line: common for line, served in stops.items() if line != focus and (common := served & stops[focus])}


def clip(reference, tables, shared, adjacent, *, segmented=False):
    """Keep the shared calls and surrounding context, using GTFS shape distances."""
    by_shape, by_trip = defaultdict(list), defaultdict(list)
    for row in tables['shapes.txt']:
        by_shape[row['shape_id']].append(row)
    for row in tables['stop_times.txt']:
        by_trip[row['trip_id']].append(row)
    patterns, trips, shapes = {}, [], {}
    for trip in reference['trips']:
        calls = trip['calls']
        hits = [index for index, call in enumerate(calls) if call['stop_id'] in shared]
        if not hits:
            continue
        groups = [[hits[0]]]
        for hit in hits[1:]:
            if segmented and hit - groups[-1][-1] > 4:
                groups.append([])
            groups[-1].append(hit)
        original = reference['patterns'][trip['pattern_id']]
        distances = ordered(by_trip[trip['trip_id']], 'stop_sequence')
        for group in groups:
            first = max(0, group[0] - adjacent)
            last = min(len(calls) - 1, group[-1] + adjacent)
            if first == last:
                if last < len(calls) - 1:
                    last += 1
                else:
                    first -= 1
            ident = trip['pattern_id'] + f'-{first}-{last}'
            start, end = (float(distances[index]['shape_dist_traveled']) for index in (first, last))
            if ident not in shapes:
                points = ordered(by_shape[original['shape_id']], 'shape_pt_sequence')
                measures = [float(row['shape_dist_traveled']) for row in points]
                begin = max(0, bisect_left(measures, start) - 1)
                finish = min(len(points), bisect_right(measures, end) + 1)
                shapes[ident] = [[float(row['shape_pt_lon']), float(row['shape_pt_lat'])] for row in points[begin:finish]]
                patterns[ident] = dict(original, shape_id=ident, stop_ids=original['stop_ids'][first:last + 1])
            trips.append(dict(trip, calls=calls[first:last + 1], pattern_id=ident,
                              segment_id=f'{first}-{last}' if segmented else ''))
    stop_ids = {stop for pattern in patterns.values() for stop in pattern['stop_ids']}
    return dict(reference, patterns=patterns, trips=trips, shapes=shapes,
                stops={key: row for key, row in reference['stops'].items() if key in stop_ids})


def build(feed, day, network, focus, output, only=None):
    overlaps = overlapping_lines(feed, day, 'STCP', focus)
    if only:
        overlaps = {line: overlaps[line] for line in only}
    graph = sumolib.net.readNet(str(network), withInternal=True, maxcache=0)
    with network.open('rb') as stream:
        digest = file_digest(stream, 'sha256').hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    result = {}
    for line, shared in sorted(overlaps.items()):
        reference, tables = freeze(feed, line, day, 'STCP')
        original_calls = sum(call['stop_id'] in shared for trip in reference['trips'] for call in trip['calls'])
        for adjacent, segmented in ((None, False), (2, False), (1, False), (0, False), (1, True), (0, True)):
            study = reference if adjacent is None else clip(reference, tables, shared, adjacent, segmented=segmented)
            coverage = check_network(study, network, graph=graph, network_sha256=digest)
            if not coverage['passes_spatial_coverage']:
                continue
            try:
                draft = map_patterns(study, network, coverage, graph=graph)
            except (ValueError, RuntimeError) as error:
                print(line, 'draft rejected:', error, flush=True)
                continue
            draft['assessment_scope'] = ('whole_line' if adjacent is None else
                                         'separate_corridor_sections' if segmented else 'corridor_segment')
            draft['operator_trips'] = len(reference['trips'])
            result[line] = {'scope': draft['assessment_scope'], 'overlapping_stop_ids': len(shared),
                            'scheduled_trips': len(reference['trips']),
                            'mapped_trips': len({trip['trip_id'] for trip in study['trips']}),
                            'simulated_workings': len(study['trips']),
                            'shared_calls': original_calls, 'mapped_shared_calls': sum(
                                call['stop_id'] in shared for trip in study['trips'] for call in trip['calls'])}
            (output / f'{line}.json').write_text(json.dumps(draft, separators=(',', ':'), ensure_ascii=False))
            print(line, draft['assessment_scope'], len(study['trips']), flush=True)
            break
        else:
            result[line] = {'scope': 'unmapped', 'shared_calls': original_calls,
                            'mapped_shared_calls': 0, 'scheduled_trips': len(reference['trips'])}
            print(line, 'unmapped', flush=True)
    (output / 'coverage.json').write_text(json.dumps(result, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('feed', type=Path)
    parser.add_argument('date', type=date.fromisoformat)
    parser.add_argument('network', type=Path)
    parser.add_argument('focus')
    parser.add_argument('output', type=Path)
    parser.add_argument('--line', action='append', help='Map only this overlapping line; repeat for more lines')
    args = parser.parse_args()
    build(args.feed, args.date, args.network, args.focus, args.output, args.line)


if __name__ == '__main__':
    main()
