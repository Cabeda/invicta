"""A declared signal-operation proposal on the unchanged source-corrected model."""
from pathlib import Path
import json
import shutil
import xml.etree.ElementTree as ET

from prepare import digest, write_json
from route_source_correction import SOURCE_NETWORK

CONTROLLER = 'joinedS_12514310100_12514324965_12514324966_3897692280_#1more'
CENTRAL_NODE = 'cluster_10894511568_12514310097_12514324903_12514324964_#2more'


def _central_compatibility(network, state):
    connections, node = [], None
    for _, element in ET.iterparse(network, events=['end']):
        if element.tag == 'connection' and element.get('tl') == CONTROLLER:
            connections.append(dict(element.attrib))
        elif element.tag == 'junction' and element.get('id') == CENTRAL_NODE:
            node = {'lanes': element.get('intLanes').split(),
                    'requests': {int(row.get('index')): dict(row.attrib) for row in element.findall('request')}}
        if element.tag in ['edge', 'junction', 'connection', 'tlLogic']:
            element.clear()
    bus = next((row for row in connections if row.get('linkIndex') == '1'), None)
    if (node is None or bus is None or bus.get('from') != '-1172588827#2'
            or bus.get('to') != '-1172588827#0'):
        raise ValueError('The reviewed inbound bus approach changed')
    movement = ':' + CENTRAL_NODE + '_5_0'
    bus_index = node['lanes'].index(movement)
    active = [row for row in connections if state[int(row['linkIndex'])] in 'Gg']
    if {int(row['linkIndex']) for row in active} != {12, 13}:
        raise ValueError('The reviewed compatible stage no longer contains only movements 12 and 13')
    for row in active:
        index = node['lanes'].index(row['via'])
        if (node['requests'][bus_index]['foes'][-1 - index] == '1'
                or node['requests'][index]['foes'][-1 - bus_index] == '1'):
            raise ValueError('An added bus release conflicts with an existing central green')
    return {'central_junction': CENTRAL_NODE, 'bus_internal_lane': movement,
            'simultaneous_controlled_links': [12, 13], 'central_foe_conflicts': 0,
            'downstream_minor_priority_retained': True}


def prepare_bus_release_model(source, destination):
    source = Path(source)
    metadata = json.loads((source / 'model.json').read_text())
    reference = json.loads((source / 'routes.json').read_text())
    descriptor = metadata.get('signal_program_override', {})
    if (digest(source / 'baseline.net.xml') != SOURCE_NETWORK
            or digest(source / 'routes.json') != metadata['reference_sha256']
            or not metadata.get('route_source_correction')
            or descriptor.get('file') != 'signal-programs.add.xml'
            or digest(source / descriptor['file']) != descriptor.get('sha256')
            or reference.get('signal_programs_sha256') != descriptor['sha256']):
        raise ValueError('Bus release requires the reviewed source-corrected model and programme')
    programmes = ET.parse(source / descriptor['file'])
    controller = programmes.getroot().find("tlLogic[@id='" + CONTROLLER + "']")
    if (controller is None or len(controller) != 20 or controller[11].get('state')[1] != 'r'
            or controller[12].get('state')[1] != 'r'
            or set(controller[10].get('state')) != {'r'}
            or set(controller[13].get('state')) != {'r'}):
        raise ValueError('The inspected sequential stage and its clearances changed')
    proof = _central_compatibility(source / 'baseline.net.xml', controller[11].get('state'))
    controller.set('programID', 'invicta.combatentes.permissive-bus-window.v1')
    for phase, colour in [(11, 'g'), (12, 'y')]:
        state = controller[phase].get('state')
        controller[phase].set('state', state[:1] + colour + state[2:])
    destination = Path(destination)
    shutil.copytree(source, destination)
    programmes.write(destination / descriptor['file'], encoding='utf-8', xml_declaration=True)
    new_hash = digest(destination / descriptor['file'])
    reference['signal_programs_sha256'] = new_hash
    write_json(destination / 'routes.json', reference)
    component = {'role': 'inferred_signal_operation_proposal', 'controller': CONTROLLER,
        'additional_permissive_link': 1, 'green_stage': 11, 'yellow_stage': 12,
        'original_phase_order_and_durations_retained': True,
        'all_other_movement_states_retained': True, 'original_clearances_retained': True,
        'source_programme_sha256': descriptor['sha256'], **proof, 'field_validated': False,
        'limitations': ['Local central foe compatibility is a model check, not a municipal conflict plan.',
                        'The bus movement remains permissive and retains downstream yielding.',
                        'Full demand, collision and seed checks are required.']}
    metadata.update(model_version=19, reference_sha256=digest(destination / 'routes.json'),
        signal_program_override={**descriptor, 'sha256': new_hash,
            'source_model_sha256': digest(source / 'model.json'),
            'components': [*descriptor.get('components', []), component]})
    metadata['limitations'] += ['Proposed extra permissive bus window at Combatentes; no observed municipal timing plan.']
    write_json(destination / 'model.json', metadata)
    return destination
