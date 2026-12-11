"""Repeat the article's three operating rules with identical requests and different SUMO seeds."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import sumo

from editorial_data import BASELINE, CANDIDATE, TIMING_POINTS, STUDY, ROOT, digest, read_checked
from full.trial_evidence import load_trial
from stop_audit import gtfs_schedule, stop_audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('runs', 'base', 'gtfs', 'output'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    base = load_trial(args.base)
    inventory = json.loads((ROOT / 'studies/stcp/inventory.json').read_bytes())
    schedule = gtfs_schedule(read_checked(args.gtfs, inventory['feed_sha256']), base.buses)
    ledger = json.loads((STUDY / 'early-holds.json').read_bytes())['cases']
    binary = Path(sumo.SUMO_HOME) / 'bin/sumo'
    version = subprocess.check_output([binary, '--version'], text=True).splitlines()[0]
    if version.split()[-1] != '1.28.0':
        raise ValueError(f'These trials require SUMO 1.28.0: {version}')
    roles = {'timing_points': TIMING_POINTS, 'baseline': BASELINE, 'candidate': CANDIDATE}

    def trial(task):
        role, seed = task
        name = roles[role]
        source = args.runs / name
        native = json.loads(read_checked(source / 'screening.json', ledger[name]['run_evidence_sha256']))
        dest = (args.output / f'{role}-{seed}').resolve()
        dest.mkdir(parents=True, exist_ok=True)
        for file in ('network.net.xml', 'routes.rou.xml', 'additional.add.xml'):
            if digest((source / file).read_bytes()) != native['input_sha256'][file]:
                raise ValueError(f'Unmatched input: {source / file}')
        # Detector output paths are relative to the additional file. Give every trial its own copy.
        shutil.copyfile(source / 'additional.add.xml', dest / 'additional.add.xml')
        cmd = [str(binary), *base.result['command'][1:]]
        start, end = native['interval_seconds']
        values = {'--net-file': (source / 'network.net.xml').resolve(), '--route-files': (source / 'routes.rou.xml').resolve(),
                  '--additional-files': dest / 'additional.add.xml', '--begin': start, '--end': end, '--seed': seed,
                  '--stop-output': 'stops.xml', '--tripinfo-output': 'trips.xml', '--collision-output': 'collisions.xml',
                  '--save-state.times': end - 1, '--save-state.files': 'final-state.xml'}
        for key, value in values.items():
            cmd[cmd.index(key) + 1] = str(value)
        with (dest / 'sumo.log').open('w') as log:
            subprocess.run(cmd, cwd=dest, stdout=log, stderr=subprocess.STDOUT, check=True)
        stop_bytes = (dest / 'stops.xml').read_bytes()
        calls = [r.attrib for r in ET.fromstring(stop_bytes) if r.get('type') == 'bus']
        summary, _ = stop_audit(role, base.buses, schedule, calls)
        trips = {t.get('id') for t in ET.parse(dest / 'trips.xml').getroot().findall('tripinfo')
                 if float(t.get('arrival', -1)) >= 0}
        return dict(case=role, seed=seed, native_source=name, input_sha256=native['input_sha256'],
                    stops_sha256=digest(stop_bytes), completed_701=sum(bus['id'] in trips for bus in base.buses),
                    collisions=len(ET.parse(dest / 'collisions.xml').getroot()),
                    **{k: summary[k] for k in ('calls', 'on_time', 'peak_calls', 'peak_on_time', 'unobserved',
                                                'early_departures', 'early_passes')})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(trial, [(role, seed) for seed in (29, 43) for role in roles]))
    (args.output / 'repeat-traffic.json').write_text(json.dumps(dict(sumo=version, runs=results), indent=2) + '\n')


if __name__ == '__main__':
    main()
