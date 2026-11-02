"""Source-bound corrections to the prepared 701 reference, preserving its schedule."""
from pathlib import Path
import copy
import gzip
import json
import math
import shutil
import xml.etree.ElementTree as ET

import sumolib
from prepare import DATA, PILOT, digest, write_json

SOURCE_NETWORK = 'e53c32aeac787e051a105da37dd25a30f1379864fa11f80d44cf16f6b522ad59'
SOURCE_REFERENCE = 'ac67241b3bcf3bdd430495242d0f5284a8aa0d03b827e7612c4bb92b616e0d34'
SOURCE_OSM = 'b1fac2ec60f8183a5669326c33f8746a1bc93858e96bfd5258ec257f2fa7c726'
SOURCE_OFFICIAL = {
    'outbound_stops.json': '0948247456a354c170d75e7c64f4af4a032f368ce0311adc7643a1c30df5078e',
    'outbound_shape.json': '6df71488885a9ae66b4caf30e4f2fd3949f2e16b01a6ee49e7e0dc36aa6da014'}
DIRECT = ['-1124001683#2', '-1124001683#1', '-1124001683#0']
OLD_LOOP = ['1124001684', '1124001681', '1124001708']


def frozen_platform(ident):
    with gzip.open(DATA / 'network.osm.xml.gz') as stream:
        for _, node in ET.iterparse(stream, events=['end']):
            if node.tag == 'node':
                if node.get('id') == str(ident):
                    return {'id': str(ident), 'version': node.get('version'),
                            'lon': float(node.get('lon')), 'lat': float(node.get('lat')),
                            'tags': {tag.get('k'): tag.get('v') for tag in node.findall('tag')}}
                node.clear()
    raise ValueError('Source platform is absent from the frozen OSM extract')


def prepare_codiceira_model(source, destination):
    """Prepare the reviewed direct outbound road sequence on unchanged geometry."""
    source, destination = Path(source), Path(destination)
    if (digest(source / 'baseline.net.xml') != SOURCE_NETWORK
            or digest(source / 'routes.json') != SOURCE_REFERENCE):
        raise ValueError('Codiceira correction requires its exact reviewed source model')
    source_metadata = json.loads((source / 'model.json').read_text())
    if digest(DATA / 'network.osm.xml.gz') != source_metadata.get('osm_sha256') or source_metadata.get('osm_sha256') != SOURCE_OSM:
        raise ValueError('OSM source differs from the prepared network identity')
    if any(digest(PILOT / 'data/official-outbound' / name) != expected for name, expected in SOURCE_OFFICIAL.items()):
        raise ValueError('Official route sources differ from the reviewed frozen reference')
    reference = json.loads((source / 'routes.json').read_text())
    original = copy.deepcopy(reference)
    direction = reference['directions']['0']
    path = direction['path']
    index = path.index('102890697#5') + 1
    if path[index:index + 3] != OLD_LOOP or path[index + 3] != '-151268557#10':
        raise ValueError('Reviewed source route sequence changed')
    path[index:index + 3] = DIRECT
    net = sumolib.net.readNet(str(source / 'baseline.net.xml'), withInternal=True, maxcache=0)
    stop = next(row for row in direction['stops'] if row['stop_id'] == 'COD3')
    platform = frozen_platform('6143667230')
    if platform['tags'].get('ref') != 'COD3' or platform['version'] != '6':
        raise ValueError('Reviewed outbound COD3 platform identity changed')
    lane = net.getLane('-1124001683#1_0')
    point = net.convertLonLat2XY(platform['lon'], platform['lat'])
    offset, distance = sumolib.geomhelper.polygonOffsetAndDistanceToPoint(point, lane.getShape())
    shape_length = sum(math.dist(a, b) for a, b in zip(lane.getShape(), lane.getShape()[1:]))
    offset *= lane.getLength() / shape_length
    front_offset = lane.getLength() - offset
    if not 0 <= front_offset <= 2.5 or distance > 5:
        raise ValueError('COD3 platform no longer supports the explicit front-door approximation')
    stop.update(edge=lane.getEdge().getID(), lane=lane.getID(), pos=lane.getLength(),
                start_pos=0, path_index=path.index(lane.getEdge().getID()),
                snap_distance=math.dist(stop['point'], lane.getShape()[-1]),
                street=lane.getEdge().getName(),
                placement={'method': 'source_platform_front_door_approximation',
                    'osm_platform': platform['id'], 'osm_version': platform['version'],
                    'osm_sha256': digest(DATA / 'network.osm.xml.gz'),
                    'platform_front_offset_metres': front_offset,
                    'platform_lateral_distance_metres': distance,
                    'vehicle_length_metres': 12,
                    'scope': 'synthetic_model_assumption', 'field_validated': False})
    canonical = {row['stop_id']: row for row in direction['stops']}
    for trip in direction['trips']:
        trip['stops'] = [{**canonical[row['stop_id']], 'scheduled': row['scheduled']}
                         for row in trip['stops']]
        first, last = trip['stops'][0], trip['stops'][-1]
        trip['path'] = path[first['path_index']:last['path_index'] + 1]
    for key in reference['directions']:
        for before, after in zip(original['directions'][key]['trips'], reference['directions'][key]['trips']):
            if (before['id'] != after['id'] or [(s['stop_id'], s['scheduled']) for s in before['stops']]
                    != [(s['stop_id'], s['scheduled']) for s in after['stops']]):
                raise ValueError('Source correction changed the served official timetable')
    destination.mkdir(parents=True, exist_ok=False)
    for path in source.iterdir():
        if path.is_file():
            shutil.copyfile(path, destination / path.name)
    write_json(destination / 'route-source-correction.json', {
        'schema': 'invicta.route-source-correction.v1', 'role': 'model_input_correction',
        'source_network_sha256': SOURCE_NETWORK, 'source_reference_sha256': SOURCE_REFERENCE,
        'source_osm_sha256': digest(DATA / 'network.osm.xml.gz'),
        'source_official_shape_sha256': digest(PILOT / 'data/official-outbound/outbound_shape.json'),
        'source_official_stops_sha256': digest(PILOT / 'data/official-outbound/outbound_stops.json'),
        'osm_route_relation': '10107392', 'osm_relation_version': '64',
        'old_roads': OLD_LOOP, 'direct_roads': DIRECT, 'stop': stop,
        'network_unchanged': True, 'timetable_unchanged': True, 'field_validated': False,
        'limitations': ['Front is approximately 1.75 m beyond the OSM platform projection; no surveyed door position.',
                        'A continuous route footprint and full native demand/conflict tests remain required.']})
    reference['route_source_correction_sha256'] = digest(destination / 'route-source-correction.json')
    write_json(destination / 'routes.json', reference)
    metadata = source_metadata
    metadata.update(model_version=18, reference_sha256=digest(destination / 'routes.json'),
                    route_source_correction={'file': 'route-source-correction.json',
                        'sha256': reference['route_source_correction_sha256']})
    metadata['limitations'] += ['COD3 direct source route and front-door proxy require continuous footprint and demand tests.']
    write_json(destination / 'model.json', metadata)
    return destination
