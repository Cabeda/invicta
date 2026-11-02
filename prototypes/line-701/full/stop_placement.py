"""Validate a source-anchored bus over connected lanes, without shrinking the bus."""
import json
import math
from pathlib import Path

import sumolib
from prepare import DATA, PILOT, digest
from route_source_correction import frozen_platform, SOURCE_OSM, SOURCE_OFFICIAL


def _predecessors(network, direction, lane, index):
    if index <= 0:
        raise ValueError('Continuous stop footprint leaves the scheduled route origin')
    previous = network.getEdge(direction['path'][index - 1])
    connections = previous.getOutgoing().get(lane.getEdge(), [])
    choices = {}
    for connection in connections:
        if connection.getToLane() != lane or not connection.getFromLane().allows('bus'):
            continue
        lanes, via = [connection.getFromLane()], connection.getViaLaneID()
        seen = set()
        while via:
            if via in seen:
                raise ValueError('Cyclic internal stop predecessor')
            seen.add(via)
            part = network.getLane(via)
            if not part.allows('bus') or len(part.getOutgoing()) != 1:
                raise ValueError('Stop predecessor is forbidden or ambiguous')
            lanes.append(part)
            via = part.getOutgoing()[0].getViaLaneID()
        choices[tuple(part.getID() for part in lanes)] = lanes
    if len(choices) != 1:
        raise ValueError('Continuous stop footprint requires one explicit route-compatible lane approach')
    return next(iter(choices.values()))


def continuous_stop_footprint(network, direction, stop, bus_length):
    """Return the actual preceding route segments occupied by the complete bus."""
    lane = network.getLane(stop['lane'])
    position = stop['pos']
    if not math.isfinite(position) or not 0 < position <= lane.getLength():
        raise ValueError('Stop front position is outside its lane')
    index = stop['path_index']
    if direction['path'][index] != lane.getEdge().getID():
        raise ValueError('Stop front is not on its declared ordered route')
    pending, segments, remaining = [(lane, position)], [], bus_length
    while remaining > 1e-7:
        if not pending:
            pending = [(part, part.getLength()) for part in _predecessors(network, direction, lane, index)]
            index -= 1
        lane, end = pending.pop()
        if not lane.allows('bus') or lane.getWidth() < 2.4:
            raise ValueError('Complete bus footprint leaves a bus-capable lane of sufficient model width')
        take = min(remaining, end)
        segments.append({'lane': lane.getID(), 'start_pos': end - take, 'end_pos': end,
                         'length_metres': take, 'function': lane.getEdge().getFunction()})
        remaining -= take
    segments.reverse()
    return {'vehicle_length_metres': bus_length, 'segments': segments,
            'internal_lane_occupation': any(row['function'] == 'internal' for row in segments),
            'requires_native_conflict_checks': True, 'field_validated': False}


def reviewed_stop_footprint(folder, metadata, reference, network, direction, stop, bus_length):
    """Validate the explicit source interpretation before using a continuous footprint."""
    placement = stop.get('placement', {})
    descriptor = metadata.get('route_source_correction', {})
    name = descriptor.get('file', '')
    if not name or Path(name).name != name:
        raise ValueError('Stop placement requires a bound source correction')
    path = Path(folder) / name
    if (digest(path) != descriptor.get('sha256')
            or reference.get('route_source_correction_sha256') != descriptor.get('sha256')):
        raise ValueError('Stop source review changed')
    source = json.loads(path.read_text())
    if (source.get('schema') != 'invicta.route-source-correction.v1'
            or source.get('source_network_sha256') != metadata['network_sha256']
            or source.get('source_osm_sha256') != metadata.get('osm_sha256')
            or source.get('source_osm_sha256') != SOURCE_OSM
            or source.get('source_osm_sha256') != digest(DATA / 'network.osm.xml.gz')
            or source.get('source_official_stops_sha256') != digest(PILOT / 'data/official-outbound/outbound_stops.json')
            or source.get('source_official_shape_sha256') != digest(PILOT / 'data/official-outbound/outbound_shape.json')
            or source.get('source_official_stops_sha256') != SOURCE_OFFICIAL['outbound_stops.json']
            or source.get('source_official_shape_sha256') != SOURCE_OFFICIAL['outbound_shape.json']
            or source.get('stop') != stop
            or placement.get('method') != 'source_platform_front_door_approximation'
            or placement.get('scope') != 'synthetic_model_assumption'
            or placement.get('field_validated') is not False
            or placement.get('vehicle_length_metres') != bus_length
            or placement.get('osm_sha256') != source['source_osm_sha256']):
        raise ValueError('Stop placement does not bind its complete source/geometry/vehicle assumptions')
    platform = frozen_platform(placement.get('osm_platform'))
    if (platform['version'] != placement.get('osm_version')
            or platform['tags'].get('ref') != stop['stop_id']
            or platform['tags'].get('public_transport') != 'platform'):
        raise ValueError('Stop platform identity is not corroborated by frozen OSM')
    point = network.convertLonLat2XY(platform['lon'], platform['lat'])
    if math.dist(point, stop['point']) > 10:
        raise ValueError('Platform and official stop locations exceed the declared 10 m source discrepancy')
    lane = network.getLane(stop['lane'])
    shape = lane.getShape()
    offset, distance = sumolib.geomhelper.polygonOffsetAndDistanceToPoint(point, shape)
    length = sum(math.dist(a, b) for a, b in zip(shape, shape[1:]))
    native_offset = offset * lane.getLength() / length
    front_offset = stop['pos'] - native_offset
    projection = sumolib.geomhelper.positionAtShapeOffset(shape, offset)
    dx, dy = shape[-1][0] - shape[0][0], shape[-1][1] - shape[0][1]
    side = (dx * (point[1] - projection[1]) - dy * (point[0] - projection[0])) / math.hypot(dx, dy)
    if (distance > 5 or side > .5 or not 0 <= front_offset <= 2.5
            or abs(front_offset - placement['platform_front_offset_metres']) > 1e-6
            or abs(distance - placement['platform_lateral_distance_metres']) > 1e-6
            or not 0 <= stop.get('start_pos', -1) < stop['pos']):
        raise ValueError('Stop no longer matches its roadside platform/front-door interpretation')
    footprint = continuous_stop_footprint(network, direction, stop, bus_length)
    return {**footprint, 'platform_front_offset_metres': front_offset,
            'platform_lateral_distance_metres': distance, 'platform_side': 'right',
            'source_discrepancy_metres': math.dist(point, stop['point']),
            'assumption': 'Source platform approximates the first boarding door; no field geometry approval.'}
