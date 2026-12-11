"""Compile source-backed screenline demand into a prepared SUMO study."""
from collections import defaultdict
import csv
from decimal import Decimal, InvalidOperation
import hashlib
import math
from pathlib import Path
import random
import re
import xml.etree.ElementTree as ET

FIELDS = ('station', 'direction', 'start', 'end', 'count', 'unit', 'source')
UNITS = {'vehicles': {}, 'uvle': {'bus': 2, 'bicycle': .6, 'motorcycle': .6}}


def service_seconds(value):
    match = re.fullmatch(r'(\d{1,2}):([0-5]\d)(?::([0-5]\d))?', value)
    if not match or int(match[1]) >= 48:
        raise ValueError(f'Invalid service-day time {value!r}')
    return 3600 * int(match[1]) + 60 * int(match[2]) + int(match[3] or 0)


def read_counts(path):
    intervals = defaultdict(list)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError('Traffic count columns must be ' + ','.join(FIELDS))
        for index, row in enumerate(reader, 2):
            if None in row or not all(row.values()) or any(not item.strip() for item in row.values()):
                raise ValueError(f'Incomplete traffic count at row {index}')
            row = {key: value.strip() for key, value in row.items()}
            start, end = service_seconds(row['start']), service_seconds(row['end'])
            try:
                volume = Decimal(row['count'])
            except InvalidOperation as error:
                raise ValueError(f'Invalid count at row {index}') from error
            if (not volume.is_finite() or volume < 0 or volume > 10**6 or start >= end or start % 60 or end % 60
                    or row['unit'] not in UNITS or (row['unit'] == 'vehicles' and volume % 1)):
                raise ValueError(f'Invalid volume, unit or interval at row {index}')
            row.update(start_seconds=start, end_seconds=end, count=float(volume))
            intervals[row['station'], row['direction']].append(row)
    if not intervals:
        raise ValueError('Provide at least one traffic count')
    result = []
    for readings in intervals.values():
        readings.sort(key=lambda row: row['start_seconds'])
        if any(a['end_seconds'] > b['start_seconds'] for a, b in zip(readings, readings[1:])):
            raise ValueError('Traffic count intervals overlap at a station and direction')
        result.extend(readings)
    return result


def add_count_traffic(network, routes, additional, rows, mapping, seed):
    if hashlib.sha256(network).hexdigest() != mapping['network_sha256']:
        raise ValueError('Count locations must be reviewed against this network version')
    net = ET.fromstring(network)
    edges = {row.get('id'): row for row in net.findall('edge')}
    links = defaultdict(list)
    if any(entry.get('paths_by_turn') for station in mapping['stations'].values() for entry in station.values()):
        for connection in net.findall('connection'):
            links[connection.get('from'), connection.get('to')].append(connection)
    timing = {key: (float(row.find('lane').get('length')), float(row.find('lane').get('speed')))
              for key, row in edges.items() if not row.get('function')}
    traffic = ET.fromstring(routes)
    settings = ET.fromstring(additional)
    types = {row.get('id'): row for row in traffic.findall('vType')}
    base = [(row, row.find('route').get('edges').split()) for row in traffic.findall('vehicle')]
    if (any(row.tag in {'flow', 'trip', 'personFlow'} for row in traffic)
            or any(row.get('id', '').startswith('counted_') for row, _ in base)
            or 'counted_car' in types):
        raise ValueError('Count demand requires explicit, unapplied vehicle requests')
    count_type = next((row for row in types.values() if row.get('vClass') == 'passenger'), None)
    if count_type is None:
        raise ValueError('The prepared scenario needs a passenger vehicle type')
    traffic.insert(0, ET.Element('vType', {**count_type.attrib, 'id': 'counted_car'}))
    samples = []
    for number, row in enumerate(rows):
        station = mapping['stations'].get(row['station'], {}).get(row['direction'])
        if not station:
            raise ValueError(f"Unmapped count location {row['station']} {row['direction']}")
        edge = station['edge']
        lane = next(l for l in edges[edge].findall('lane') if l.get('id') == station['lane'])
        position = station['position_metres']
        if not 0 < position < float(lane.get('length')):
            raise ValueError('Count detector must be within the mapped lane')
        start, end = row['start_seconds'], row['end_seconds']
        weights = UNITS[row['unit']]
        arrivals, paths, catalogue = [], defaultdict(list), []
        for actor, path in base:
            if edge not in path:
                continue
            index = path.index(edge)
            kind = types[actor.get('type')].get('vClass')
            if index < len(path) - 1 and kind == 'passenger':
                suffix = path[index:]
                catalogue.append(suffix)
                paths[suffix[1]].append(suffix)
            travel = sum(timing[segment][0] / timing[segment][1] for segment in path[:index])
            offset = float(actor.get('departPos', '0'))
            travel += position / timing[edge][1] - offset / timing[path[0]][1]
            if start <= float(actor.get('depart')) + max(0, travel) < end:
                arrivals.append(weights.get(kind, 1))
        expected = sum(arrivals)
        added = max(0, round(row['count'] - expected)) if station['top_up'] else 0
        explicit_weights = station.get('turn_weights')
        turn_weights = explicit_weights if explicit_weights is not None else {
            key: len(rows) for key, rows in paths.items()}
        for turn, supplied_paths in station.get('paths_by_turn', {}).items():
            if not supplied_paths or any(len(path) < 2 or path[:2] != [edge, turn] for path in supplied_paths):
                raise ValueError(f'Paths through {edge} must start with the reviewed turn')
            for path in supplied_paths:
                _validate_car_path(links, edges, path)
            paths[turn] = supplied_paths
        if added and (not turn_weights or set(turn_weights) - set(paths)
                      or any(isinstance(value, bool) or not isinstance(value, (int, float))
                             or not math.isfinite(value) or value < 0 for value in turn_weights.values())
                      or not sum(turn_weights.values())):
            raise ValueError(f'Invalid turning weights for {edge}')
        generator = random.Random(f'{seed}:{row["station"]}:{row["direction"]}:{start}')
        turns = sorted(turn_weights)
        releases = generator.choices(turns, [turn_weights[turn] for turn in turns], k=added) if explicit_weights and added else []
        additions_by_turn = defaultdict(int)
        for index in range(added):
            path = generator.choice(paths[releases[index]] if releases else catalogue)
            additions_by_turn[path[1]] += 1
            arrival = start + (index + generator.random()) * (end - start) / added
            depart = arrival - (position - 1) / float(lane.get('speed'))
            vehicle = ET.SubElement(traffic, 'vehicle', id=f'counted_{number}_{index}', type='counted_car',
                                    depart=f'{depart:.3f}', departLane=lane.get('index'), departPos='1',
                                    departSpeed='max')
            ET.SubElement(vehicle, 'route', edges=' '.join(path))
        detectors = {}
        for group, weight in sorted(set((name, weights.get(node.get('vClass'), 1))
                                        for name, node in [*types.items(), ('counted_car', count_type)])):
            ident = f'counts_{number}_{group}'
            detectors[ident] = weight
            # One-minute bins align with imported civil-time intervals.
            ET.SubElement(settings, 'inductionLoop', id=ident, lane=lane.get('id'), pos=str(position),
                          period='60', file='traffic-detectors.xml', vTypes=group)
        samples.append({**row, 'lane': lane.get('id'), 'position_metres': position, 'detectors': detectors,
                        'top_up': station['top_up'], 'estimated_existing': round(expected, 2),
                        'turn_weights': turn_weights, 'added_by_turn': dict(additions_by_turn),
                        'added_passenger_equivalents': added})
    moving = {'vehicle', 'person'}
    traffic[:] = [row for row in traffic if row.tag not in moving] + sorted(
        (row for row in traffic if row.tag in moving), key=lambda row: float(row.get('depart')))
    return ET.tostring(traffic, encoding='utf-8', xml_declaration=True), ET.tostring(
        settings, encoding='utf-8', xml_declaration=True), samples


def _validate_car_path(links, edges, path):
    def permits(row):
        return (not row.get('allow') or {'all', 'passenger'}.intersection(row.get('allow').split())) and (
            not {'all', 'passenger'}.intersection(row.get('disallow', '').split()))

    for left, right in zip(path, path[1:]):
        if not any(permits(connection)
                   and permits(edges[left].find(f"./lane[@index='{connection.get('fromLane')}']"))
                   and permits(edges[right].find(f"./lane[@index='{connection.get('toLane')}']"))
                   for connection in links[left, right]):
            raise ValueError(f'Passenger path cannot take {left} → {right}')


def measured_counts(path, samples):
    totals = defaultdict(list)
    for _, row in ET.iterparse(Path(path), events=['end']):
        if row.tag == 'interval':
            totals[row.get('id')].append((float(row.get('begin')), float(row.get('end')),
                                         int(row.get('nVehEntered'))))
        row.clear()
    result = []
    for sample in samples:
        start, end = sample['start_seconds'], sample['end_seconds']
        values = {ident: [value for begin, finish, value in totals[ident] if start <= begin and finish <= end]
                  for ident in sample['detectors']}
        complete = all(len(bins) * 60 == end - start for bins in values.values())
        observed = sum(sum(values[ident]) * weight for ident, weight in sample['detectors'].items())
        result.append({**sample, 'complete_window': complete, 'simulated_count': round(observed, 2)})
    return result
