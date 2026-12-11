"""Compile the shared STCP intervention register and line-review catalogue."""
import argparse
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

from gtfs_line import inventory
from shared_proposals import resolve_shared, stop_users

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / 'studies/stcp'
PUBLIC = ROOT / 'prototypes/costa-cabral/proposal/network'
SERVICE_DAY_END = 48 * 3600
TIMETABLE_TOLERANCE_SECONDS = 60


def canonical_hash(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def bound_document(binding, root):
    path = (root / binding['file']).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Evidence must stay within the repository')
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != binding['sha256']:
        raise ValueError(f'Changed line evidence: {binding["file"]}')
    return json.loads(raw)


def reviewed_cases(binding, root):
    ledger = bound_document(binding, root)
    if ledger['lateness_tolerance_seconds'] != TIMETABLE_TOLERANCE_SECONDS:
        raise ValueError('Line evidence must use the shared 60-second timetable tolerance')
    ids = binding['cases']
    cases = {row['id']: row for row in ledger['cases']}
    if (ledger['schema'] != 'invicta.traffic-proposal.v1'
            or not ids or len(ids) != len(set(ids))
            or len(cases) != len(ledger['cases']) or set(ids) - cases.keys()):
        raise ValueError('Supply distinct reviewed native executions from a supported ledger')
    return ledger, [cases[ident] for ident in ids]


def review_candidate(candidate, line, selected, root):
    evidence = candidate['evidence']
    if canonical_hash(selected) != evidence['changes_sha256']:
        raise ValueError(f'Line {line["id"]} changed its intervention definition. Rebind the evidence after review.')
    ledger, cases = reviewed_cases(evidence, root)
    if ledger['line_id'] != line['id']:
        raise ValueError(f'Line {line["id"]} is linked to another line’s evidence')
    if any(not row['coverage']['full_service_day'] for row in cases):
        raise ValueError('Bounded diagnostics cannot be used for a full-day proposal')
    passes = sum(row['full_day_pass'] is True and bool(row['gates'])
                 and all(value is True for value in row['gates'].values()) for row in cases)
    return {'runs': len(cases), 'passed': passes, 'reference_date': evidence['reference_date'],
            'reference_trips': sorted({row['coverage']['scheduled_trips'] for row in cases}),
            'wider_peak_on_time': sum(window['on_time'] for row in cases for window in row['assessment_windows'].values()),
            'wider_peak_checks': sum(window['checks'] for row in cases for window in row['assessment_windows'].values()),
            'late': sum(row['late'] for row in cases), 'collisions': sum(row['counts']['collision_records'] for row in cases),
            'unserved': sum(row['counts']['requested_people'] - row['counts']['completed_people'] for row in cases),
            'evidence_sha256': evidence['sha256']}


def compile_portfolio(roster, plan, root=ROOT):
    """Use one dated service roster and one shared change register for all line proposals."""
    if roster['schema'] != 'invicta.stcp-inventory.v1' or plan['schema'] != 'invicta.stcp-plan.v1':
        raise ValueError('Unsupported STCP inventory or plan')
    if plan['feed_sha256'] != roster['feed_sha256'] or plan['service_date'] != roster['service_date']:
        raise ValueError('Review the plan against the exact inventory date and feed')
    lines = {row['id']: row for row in roster['lines']}
    candidates, prepared = plan['candidates'], plan['preparations']
    if len(lines) != len(roster['lines']) or (candidates.keys() | prepared.keys()) - lines.keys():
        raise ValueError('Duplicate or unknown bus line in the plan')
    assets, changes = plan['assets'], plan['changes']
    users = defaultdict(list)
    for ident, change in changes.items():
        begin, end = change['start'], change['end']
        if (change['asset'] not in assets or type(begin) is not int or type(end) is not int
                or not 0 <= begin < end <= SERVICE_DAY_END or not change['action']):
            raise ValueError(f'Invalid asset, service-day interval or action for {ident}')
    rows = []
    for ident, line in lines.items():
        row = dict(line, status='needs_study')
        if preparation := prepared.get(ident):
            if preparation['feed_sha256'] != roster['feed_sha256'] or preparation['mapped_trips'] != line['scheduled_trips']:
                raise ValueError(f'Line {ident} preparation belongs to different service')
            row.update(status='geometry_draft', preparation=preparation)
        if candidate := candidates.get(ident):
            selected = candidate['changes']
            if len(selected) != len(set(selected)) or set(selected) - changes.keys():
                raise ValueError(f'Line {ident} has duplicate or unknown changes')
            for change in selected:
                users[change].append(ident)
            review = review_candidate(candidate, line, {name: changes[name] for name in selected}, root)
            row.update(status='locally_passing' if review['passed'] == review['runs'] else 'needs_revision',
                       review=review, changes=selected, report=candidate['report'])
        rows.append(row)

    shared = None
    if 'joint_proposals' in plan:
        shared = resolve_shared(plan, roster, bound_document(plan['stop_usage'], root))
        for ident, change in shared['changes'].items():
            users[ident] = sorted(set(users[ident]) | set(change['proposed_by']) | set(change['direct_lines']))
        for row in rows:
            row['shared_changes'] = [ident for ident, c in shared['changes'].items() if row['id'] in c['direct_lines']]
    by_asset = defaultdict(list)
    combined = []
    for ident in sorted(users):
        change = changes[ident]
        historical = shared is not None and ident not in shared['changes']
        if not historical:
            by_asset[change['asset']].append(ident)
        entry = dict(change, id=ident, lines=sorted(users[ident]), asset_reference=assets[change['asset']])
        if historical:
            entry['historical'] = True
        combined.append(entry)
    conflicts = []
    for asset, change_ids in sorted(by_asset.items()):
        for a, b in combinations(change_ids, 2):
            begin = max(changes[a]['start'], changes[b]['start'])
            end = min(changes[a]['end'], changes[b]['end'])
            if begin < end:
                conflicts.append({'asset': asset, 'changes': [a, b], 'lines': sorted(set(users[a] + users[b])),
                                  'start': begin, 'end': end})

    source = {key: roster[key] for key in ('agency', 'service_date', 'timezone', 'feed_sha256', 'source')}
    master = {'schema': 'invicta.master-study.v1', 'source': source,
              'timetable': {'max_lateness_seconds': TIMETABLE_TOLERANCE_SECONDS, 'early_departures_allowed': False,
                            'holding_scope': 'all_scheduled_non_terminal_calls'}, 'lines': [
        {key: row[key] for key in ('id', 'route_ids', 'scheduled_trips')} for row in rows if row['scheduled_trips'] != 0],
        'changes': combined, 'conflicts': conflicts,
        'missing_line_evidence': [row['id'] for row in rows if row['scheduled_trips'] != 0 and (
            row['status'] != 'locally_passing' or row['review']['reference_date'] != roster['service_date']
            or row['review']['reference_trips'] != [row['scheduled_trips']])],
        'network_sha256': None, 'joint_execution': None}
    if shared:
        master['shared_proposal'] = shared
    master['combination_sha256'] = canonical_hash(master)
    screenings = []
    for binding in plan.get('joint_screenings', []):
        screening = bound_document(binding, root)
        if (screening['schema'] != 'invicta.joint-bus-control.v1' or screening['scope'] != 'bus_only_mapping_screen'
                or screening['service_date'] != roster['service_date']
                or screening['lateness_tolerance_seconds'] != TIMETABLE_TOLERANCE_SECONDS
                or len(screening['lines']) < 2 or screening['lines'].keys() - lines.keys()
                or any(metrics['planned'] != lines[line]['scheduled_trips']
                       for line, metrics in screening['lines'].items())):
            raise ValueError('Joint screening data does not match the same-date supply')
        applied = screening.get('applied_change')
        screenings.append({'lines': {line: {'trips': data['planned'], 'completed': data['completed'],
                                            'late_checks': data['late_checkpoints']} for line, data in screening['lines'].items()},
                           'collisions': len(screening['collisions']), 'shared_berths': len(screening['shared_berths']),
                           'unverified_terminal_splits': screening['unverified_terminal_splits'],
                           'change': applied['id'] if applied else None,
                           'matches_current_plan': not applied or applied['combination_sha256'] == master['combination_sha256']})
    comparison = None
    if evidence := plan.get('corridor_evidence'):
        comparison = bound_document(evidence, root)
        if comparison['schema'] != 'invicta.corridor-comparison.v1' or shared is None:
            raise ValueError('Unrecognized corridor comparison')
        current = comparison['signature'] == shared['signature'] and not any(
            set(c['changes']).intersection(shared['changes']) for c in conflicts)
        comparison = dict(comparison, current=current)
        for row in rows:
            if row['id'] in comparison['scenarios']['package']['lines']:
                row['corridor_current'] = current
    return {'schema': 'invicta.stcp-portfolio.v1', 'corridor': comparison, 'source': source, 'lines': rows, 'master': master,
            'joint_screenings': screenings}


def render_portfolio(site=PUBLIC, *, check=False):
    roster, plan = (read_json(STUDY / name) for name in ('inventory.json', 'plan.json'))
    result = compile_portfolio(roster, plan)
    documents = {name: (ROOT / 'web/network' / name).read_bytes() for name in ('index.html', 'page.mjs', 'page.css', 'corridor.mjs')}
    documents.update({name: (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode() for name, data in
                      [('portfolio.json', result), ('master-study.json', result['master'])]})
    if not check:
        site.mkdir(parents=True, exist_ok=True)
    for name, raw in documents.items():
        path = site / name
        if check:
            if path.read_bytes() != raw:
                raise ValueError(f'Portfolio output is stale: {path}')
        else:
            path.write_bytes(raw)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify generated public artifacts')
    parser.add_argument('--site', type=Path, default=PUBLIC)
    parser.add_argument('--line', help='Print one compact line summary from the generated portfolio')
    parser.add_argument('--inventory-feed', type=Path, help='Refresh inventory from a pinned GTFS download')
    parser.add_argument('--source', help='Direct official source URL for an inventory refresh')
    args = parser.parse_args()
    if args.line:
        if args.check or args.inventory_feed:
            parser.error('A line summary reads the last generated portfolio')
        portfolio = read_json(args.site / 'portfolio.json')
        line = next((row for row in portfolio['lines'] if row['id'] == args.line), None)
        if line is None:
            parser.error(f'Unknown STCP line {args.line}')
        preparation = line.get('preparation', {})
        review = line.get('review', {})
        summary = {key: line[key] for key in ('id', 'status', 'scheduled_trips')}
        summary.update({key: review[key] for key in ('runs', 'passed', 'late', 'collisions', 'unserved') if key in review})
        summary.update({key: preparation[key] for key in ('mapped_trips', 'mapped_calls', 'shared_with', 'shared_road_edges')
                        if key in preparation})
        if 'shared_changes' in line:
            summary['shared_changes'] = line['shared_changes']
        if 'corridor_current' in line:
            summary['corridor_current'] = line['corridor_current']
            summary['joint_results'] = {k: v['lines'][args.line] for k, v in portfolio['corridor']['scenarios'].items()}
        print(json.dumps(summary, ensure_ascii=False))
        return
    if args.inventory_feed:
        if args.check or not args.source:
            parser.error('An inventory refresh needs its official source URL')
        from datetime import date

        plan = read_json(STUDY / 'plan.json')
        result = inventory(args.inventory_feed, date.fromisoformat(plan['service_date']), 'STCP', args.source)
        (STUDY / 'inventory.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        usage = stop_users(args.inventory_feed, result)
        (STUDY / 'stop-users.json').write_text(json.dumps(usage, ensure_ascii=False, separators=(',', ':')) + '\n')
        print(f"Inventory refreshed: {len(result['lines'])} lines, SHA-256 {result['feed_sha256']}")
        return
    result = render_portfolio(args.site, check=args.check)
    print(f"{len(result['lines'])} STCP bus lines, {len(result['master']['changes'])} shared changes, "
          f"{len(result['master']['conflicts'])} conflicting pairs, joint execution pending")


if __name__ == '__main__':
    main()
