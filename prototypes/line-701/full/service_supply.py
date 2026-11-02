"""Additional bus workings are proposal resources, never replacement timetable rows."""
import copy
import math
import re


def operating_services(reference, config):
    scheduled = [trip for direction in reference['directions'].values() for trip in direction['trips']]
    requested = config.get('supplemental_services', [])
    if not isinstance(requested, list) or len(requested) > 20:
        raise ValueError('Supplementary supply requires an explicit list of at most 20 workings')
    templates = {trip['id']: trip for trip in scheduled}
    services, ids, selections = list(scheduled), set(templates), set()
    for item in requested:
        ident, parent, lead = item.get('id'), item.get('template_trip'), item.get('lead_seconds')
        if (not isinstance(ident, str) or not re.fullmatch(r'relief_[A-Za-z0-9_]+', ident)
                or ident in ids or parent not in templates or isinstance(lead, bool)
                or not isinstance(lead, (int, float)) or not math.isfinite(lead) or not 60 <= lead <= 1800
                or (parent, lead) in selections):
            raise ValueError('Extra working requires a unique relief id, existing template and 60–1800 second lead')
        trip = copy.deepcopy(templates[parent])
        trip.update(id=ident, trip_id='supplementary:' + ident, service_role='supplementary',
                    template_trip_id=parent, depart=trip['depart'] - lead)
        for stop in trip['stops']:
            stop['scheduled'] -= lead
        if trip['depart'] < 0:
            raise ValueError('Supplementary working starts before the model day')
        services.append(trip)
        ids.add(ident)
        selections.add((parent, lead))
    return services


def supply_resources(services, native_trips):
    extra = {trip['id']: trip for trip in services if trip.get('service_role') == 'supplementary'}
    observed = {row.get('id'): row for row in native_trips if row.tag == 'tripinfo' and row.get('id') in extra}
    completed = {ident: row for ident, row in observed.items() if float(row.get('arrival', -1)) >= 0}
    times, unknown = [], []
    for ident, row in observed.items():
        start, end = float(row.get('depart', -1)), float(row.get('arrival', -1))
        if start < 0:
            continue
        if end < 0:
            duration = float(row.get('duration', -1))
            if duration < 0:
                unknown.append(ident)
                continue
            end = start + duration
        times.append((start, end))
    changes = sorted([(start, 1) for start, _ in times] + [(end, -1) for _, end in times])
    active = peak = 0
    for _, change in changes:
        active += change
        peak = max(peak, active)
    return {'planned': len(extra), 'completed': len(completed), 'ids': sorted(extra),
            'actual_vehicle_hours': sum(end - start for start, end in times) / 3600,
            'peak_simultaneously_active': peak,
            'resource_scope': 'observed_departed_workings_including_unfinished',
            'unknown_duration_ids': sorted(unknown),
            'workings': [{'id': trip['id'], 'template_trip': trip['template_trip_id'],
                         'direction': trip['direction'], 'departure_seconds': trip['depart']}
                        for trip in extra.values()],
            'scope': 'additional_workings_not_published_timetable_rows',
            'fleet_note': 'Independent workings; vehicle blocks, turnaround and driver allocation are not established.'}
