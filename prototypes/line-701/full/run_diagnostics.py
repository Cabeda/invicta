"""Explain recorded timetable failures without rerunning vehicle physics."""
from timetable import assess_trial, observation_window, acceptance_criteria
from trial_evidence import load_trial


def execution_coverage(evidence):
    command = evidence.result.get('command', [])
    begin = float(command[command.index('--begin') + 1]) if '--begin' in command else None
    end = float(command[command.index('--end') + 1]) if '--end' in command else None
    buses = evidence.buses
    explicit = evidence.result.get('execution_scope', {}).get('kind', 'full_service_day')
    if explicit != 'full_service_day':
        begin = evidence.result.get('execution_scope', {}).get('begin', begin)
        end = evidence.result.get('execution_scope', {}).get('end', end)
    full = (explicit == 'full_service_day' and begin is not None and end is not None
            and begin <= min(bus['depart'] for bus in buses) - 30
            and end >= max(stop['scheduled'] for bus in buses for stop in bus['stops']))
    return {'kind': explicit, 'begin': begin, 'end': end, 'full_service_day': full}


def explain(evidence, trip_id=None, *, lateness_tolerance_seconds=None):
    scheduled, calls = evidence.buses, evidence.calls()
    completed = evidence.completed()
    metrics = assess_trial(scheduled, calls, completed)
    tolerance = (evidence.result['config'].get('operational_lateness_seconds', 0)
                 if lateness_tolerance_seconds is None else lateness_tolerance_seconds)
    criteria = acceptance_criteria(tolerance)
    operational = assess_trial(scheduled, calls, completed, lateness_tolerance_seconds=tolerance)
    indexed = {(call['id'], call['busStop']): call for call in calls}
    trips = {trip['id']: trip for trip in scheduled}
    if trip_id is not None and trip_id not in trips:
        raise ValueError('Trip is absent from the frozen reference')
    coverage = execution_coverage(evidence)
    failures = sorted((failure for failure in metrics['failures']
                       if (trip_id is None or failure['trip'] == trip_id)
                       and (coverage['end'] is None or failure['scheduled'] < coverage['end']
                            or (failure['early'] and failure['departure'] < coverage['end']))),
                      key=lambda failure: (failure['scheduled'], failure['trip'], failure['stop']))
    first = None
    if failures:
        first = {**failures[0], 'cause': 'unclassified', 'interval': None, 'trace_observation': None}
        if evidence.available('monitor.json'):
            import json
            monitor = json.loads(evidence.payload('monitor.json'))
            observed = monitor.get('first_deadline_pending')
            if observed and (observed['trip'], observed['stop']) == (first['trip'], first['stop']):
                first['trace_observation'] = observed
        trip = trips[first['trip']]
        stop_index = next(i for i, stop in enumerate(trip['stops']) if stop['native_stop_id'] == first['stop'])
        previous = [stop for i, stop in enumerate(trip['stops'][:stop_index])
                    if i == 0 or stop['designated_timing_point']]
        if previous:
            start, end = previous[-1], trip['stops'][stop_index]
            call = indexed.get((trip['id'], start['native_stop_id']), {})
            departure = float(call.get('ended', -1))
            observed_end = first['arrival'] if stop_index == len(trip['stops']) - 1 else first['departure']
            budget = end['scheduled'] - start['scheduled']
            observed = observed_end - departure if observed_end is not None and departure >= 0 else None
            first['interval'] = {'from_stop': start['native_stop_id'], 'to_stop': end['native_stop_id'],
                'scheduled_seconds': budget, 'observed_seconds': observed,
                'inherited_delay_seconds': max(0, departure - start['scheduled']) if departure >= 0 else None,
                'added_delay_seconds': observed - budget if observed is not None else None}
    observation = observation_window(scheduled, metrics, completed, coverage['end']) if coverage['end'] is not None else None
    unfinished = (observation['unfinished_due_trip_ids'] if observation is not None else
                  [trip['id'] for trip in scheduled if trip['id'] not in completed])
    return {'schema': 'invicta.run-diagnosis.v1', 'source': evidence.verified_identity(),
        'coverage': {'scheduled_trips': len(scheduled), 'timing_checks': metrics['checkpoints'],
                     'directions': sorted(evidence.reference['directions']), **coverage},
        'metrics': {key: value for key, value in metrics.items() if key != 'failures'},
        'acceptance_criteria': criteria, 'operational_metrics': operational,
        'operational_compliance': operational['passes'] and coverage['full_service_day'],
        'metrics_scope': 'whole_reference_goal', 'observation': observation,
        'simulation_compliance': metrics['passes'] and coverage['full_service_day'], 'field_validated': False,
        'first_failure': first, 'first_failure_criterion': 'strict', 'unfinished_trips': unfinished,
        'next_step': ('Inspect the first failed interval and its native trace before changing a traffic package.'
                      if first else 'Verify the declared traffic/seed matrix and passenger/access constraints.'),
        'limitations': ['Recorded stop calls establish timing, not the physical cause of a delay.',
                       'Unclassified failures require a native trace or targeted reproduction.',
                       'Simulation compliance does not establish field validation.']}


def execution_acceptance(evidence, *, lateness_tolerance_seconds=60):
    """One verified case gate for the study loop and public proposal reports."""
    import xml.etree.ElementTree as ET
    for name in {**evidence.result['input_hashes'], **evidence.result['output_hashes']}:
        evidence.payload(name)
    diagnosis = explain(evidence, lateness_tolerance_seconds=lateness_tolerance_seconds)
    routes = ET.fromstring(evidence.payload('routes.rou.xml'))
    requested_vehicles = {row.get('id') for row in routes.findall('vehicle')}
    requested_people = {row.get('id') for row in routes.findall('person')}
    raw_trips = ET.fromstring(evidence.payload('trips.xml'))
    completed_vehicles = {row.get('id') for row in raw_trips
                          if row.tag == 'tripinfo' and float(row.get('arrival', -1)) >= 0}
    completed_people = {row.get('id') for row in raw_trips if row.tag == 'personinfo' and len(row)
                        and all(float(stage.get('arrival', -1)) >= 0 for stage in row)}
    collisions = len(ET.fromstring(evidence.payload('collisions.xml')))
    from collections import Counter
    services = evidence.operating_buses
    service_ids = {trip['id'] for trip in services}
    planned_calls = Counter((trip['id'], stop['native_stop_id'])
                            for trip in services for stop in trip['stops'])
    # SUMO emits stopinfo for skipped on-demand stops too; no absence is inferred
    # from the timetable alone. Duplicate visits retain their multiplicity.
    recorded_calls = Counter((row['id'], row['busStop']) for row in evidence.calls()
                             if row['id'] in service_ids and float(row.get('ended', -1)) >= 0)
    command = evidence.result.get('command', [])
    signals_off = ('--tls.all-off' in command and command[command.index('--tls.all-off') + 1] == 'true')
    gates = {'full_reference_day': diagnosis['coverage']['full_service_day'],
        'operational_timetable': diagnosis['operational_metrics']['passes'],
        'all_served_calls': planned_calls == recorded_calls,
        'all_vehicle_requests': requested_vehicles == completed_vehicles,
        'all_people_requests': requested_people == completed_people,
        'no_collisions': collisions == 0,
        'normal_signal_control': not evidence.result['config'].get('diagnostic_all_green', False) and not signals_off,
        'no_unroutable_requests': evidence.result.get('unroutable_requests') == 0}
    return {'schema': 'invicta.execution-acceptance.v1', 'diagnosis': diagnosis, 'gates': gates,
        'case_passes': all(gates.values()),
        'counts': {'requested_vehicles': len(requested_vehicles), 'completed_vehicles': len(completed_vehicles),
                   'requested_people': len(requested_people), 'completed_people': len(completed_people),
                   'planned_served_calls': sum(planned_calls.values()), 'recorded_served_calls': sum(recorded_calls.values()),
                   'collision_records': collisions},
        'qualified': False, 'field_validated': False,
        'role': 'simulation_case_acceptance_not_field_qualification'}


def diagnose_trial(source, trial_id=None, model=None, trip_id=None, *, lateness_tolerance_seconds=None):
    return explain(load_trial(source, trial_id, model), trip_id,
                   lateness_tolerance_seconds=lateness_tolerance_seconds)
