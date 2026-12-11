"""Apply the two reviewed zebra right-of-way changes to the frozen V18 network."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

from trial_evidence import sha256

V18_NETWORK = 'e53c32aeac787e051a105da37dd25a30f1379864fa11f80d44cf16f6b522ad59'
ZEBRAS = ('4422206026', '4492974853')
# The 2025 DGT imagery shows a single stripe band at each road crossing. Keep
# the imported alignment nearer each observed band for this sensitivity.
KEPT_CROSSINGS = {'4422206026': 'c1', '4492974853': 'c0'}


def correct_zebras(data, *, single_crossing=False):
    if sha256(data) != V18_NETWORK:
        raise ValueError('Zebra correction requires the reviewed V18 compiled network')
    network = ET.fromstring(data)
    for node in ZEBRAS:
        prefix = ':' + node + '_'
        junction = network.find(f"./junction[@id='{node}']")
        requests = junction.findall('request')
        if ([row.get('index') for row in requests] != ['0', '1', '2', '3']
                or [row.get('response') for row in requests] != ['0000', '0000', '0011', '0011']
                or [row.get('foes') for row in requests] != ['1100', '1100', '0011', '0011']
                or junction.get('intLanes').split() != [
                    prefix + lane for lane in ('0_0', '1_0', 'c0_0', 'c1_0')]):
            raise ValueError('Zebra movements differ from the reviewed native indices')
        # These are the response and entry states produced by netconvert
        # crossing priority="true". Retain the original geometry and foes.
        for request, response in zip(requests, ('1100', '1100', '0000', '0000'), strict=True):
            request.set('response', response)
        for suffix in ('0_0', '1_0'):
            movement = network.find(f"./connection[@via='{prefix + suffix}'][@state='M']")
            movement.set('state', 'm')
        for area, crossing in (('w0', 'c1'), ('w1', 'c0')):
            pedestrian = network.find(f"./connection[@from='{prefix + area}'][@to='{prefix + crossing}'][@state='m']")
            pedestrian.set('state', 'M')
        if single_crossing:
            kept = prefix + KEPT_CROSSINGS[node]
            removed = prefix + ('c0' if kept.endswith('c1') else 'c1')
            network.remove(network.find(f"./edge[@id='{removed}']"))
            for connection in network.findall('connection'):
                if removed in (connection.get('from'), connection.get('to')):
                    network.remove(connection)
            junction.set('intLanes', ' '.join(lane for lane in junction.get('intLanes').split()
                                              if lane != removed + '_0'))
            junction.remove(requests[int(removed[-1]) + 2])
            for index, (request, response, foes) in enumerate(zip(
                    junction.findall('request'), ('100', '100', '000'), ('100', '100', '011'), strict=True)):
                request.attrib.update(index=str(index), response=response, foes=foes)
    return ET.tostring(network, encoding='utf-8', xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--single-crossing', action='store_true')
    args = parser.parse_args()
    corrected = correct_zebras(args.source.read_bytes(), single_crossing=args.single_crossing)
    with args.output.open('xb') as destination:
        destination.write(corrected)
    print(sha256(corrected))


if __name__ == '__main__':
    main()
