"""Bounded green extension; retain generated phase order and all clearance phases.

This controller is an experiment, not a deployable roadside safety controller.
It never sets a signal colour or skips a phase. The default 120 m detection
profile permits 10 s extension; explicit advance detection permits at most 30 s.
"""
import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import libsumo as simulation


def stop_before_signal(bus, signal_distance):
    stops = simulation.vehicle.getStops(bus, 1)
    if not stops:
        return False
    stop = stops[0]
    road = simulation.lane.getEdgeID(stop.lane)
    lane_index = int(stop.lane.rsplit('_', 1)[1])
    stop_distance = simulation.vehicle.getDrivingDistance(bus, road, stop.endPos, lane_index)
    return 0 <= stop_distance < signal_distance


def simulate_with_priority(command, bus_ids, folder, extension_limit=10, early_green=False,
                           shorten_served_pedestrian_green=False, enabled=True, observer=None, tls_filter=None,
                           minimum_conflicting_green=15, detection_distance=120, extension_after_stops_tls=None):
    if (isinstance(detection_distance, bool) or not isinstance(detection_distance, (int, float))
            or not math.isfinite(detection_distance) or not 20 <= detection_distance <= 500):
        raise ValueError('Bus detection distance must be between 20 and 500 metres')
    extension_ceiling = 30 if detection_distance > 120 else 10
    if isinstance(extension_limit, bool) or not math.isfinite(extension_limit) or not 0 <= extension_limit <= extension_ceiling:
        raise ValueError('Green extension exceeds the declared local/advance detection profile bound')
    if isinstance(minimum_conflicting_green, bool) or not math.isfinite(minimum_conflicting_green) or not 10 <= minimum_conflicting_green <= 15:
        raise ValueError('Conflicting-green floor must be between 10 and 15 seconds; phase minima still apply')
    events = []
    deferred_extensions = 0
    phase_state = {}
    active = set()
    simulation.start(command)
    try:
        on_start = getattr(observer, 'on_native_start', None)
        if on_start is not None:
            on_start()
        if tls_filter is not None and (not isinstance(tls_filter, list)
                or any(not isinstance(tls, str) for tls in tls_filter)):
            raise ValueError('Priority selection must be a list of controller identifiers')
        selected_tls = None if tls_filter is None else set(tls_filter)
        if selected_tls is not None and not selected_tls.issubset(simulation.trafficlight.getIDList()):
            raise ValueError('Priority selection contains an unknown traffic-light controller')
        stop_aware_tls = set(extension_after_stops_tls or ())
        if not stop_aware_tls.issubset(simulation.trafficlight.getIDList()):
            raise ValueError('Stop-aware selection contains an unknown traffic-light controller')
        pedestrian_links, pedestrian_lanes = {}, {}
        network = ET.parse(command[command.index('--net-file') + 1]).getroot()
        crossing_lanes = {l.get('id') for e in network.findall('edge')
                          if e.get('function') == 'crossing' for l in e.findall('lane')}
        for tls in simulation.trafficlight.getIDList() if enabled else []:
            links = simulation.trafficlight.getControlledLinks(tls)
            pedestrian_links[tls] = {i for i, alternatives in enumerate(links)
                if any(simulation.lane.getAllowed(link[0]) == ('pedestrian',)
                       for link in alternatives)}
            pedestrian_lanes[tls] = {lane for alternatives in links for link in alternatives
                                     for lane in link if lane in crossing_lanes}
        end = float(command[command.index('--end') + 1])
        while simulation.simulation.getTime() < end:
            simulation.simulationStep()
            now = simulation.simulation.getTime()
            active.update(set(simulation.simulation.getDepartedIDList()) & bus_ids)
            active.difference_update(simulation.simulation.getArrivedIDList())
            if observer is not None:
                observer.step(simulation, now)
                if observer.stop_requested:
                    break
            if not enabled:
                continue
            if int(now) % 2:
                continue
            requests, red_requests = {}, set()
            for bus in sorted(active):
                if simulation.vehicle.isStopped(bus):
                    continue
                next_tls = simulation.vehicle.getNextTLS(bus)
                if not next_tls:
                    continue
                tls, link, distance, colour = next_tls[0]
                if selected_tls is not None and tls not in selected_tls:
                    continue
                speed = simulation.vehicle.getSpeed(bus)
                if distance > detection_distance:
                    continue
                if colour in 'rR' and early_green:
                    red_requests.add(tls)
                    continue
                if colour not in 'Gg' or speed < 2:
                    continue
                # Only extend when the bus can plausibly clear in the extension.
                needed = now + math.ceil(distance / speed) + 2
                if needed > now + extension_limit:
                    continue
                if tls in stop_aware_tls and stop_before_signal(bus, distance):
                    deferred_extensions += 1
                    continue
                requests[tls] = max(requests.get(tls, 0), needed)
            for tls, needed in requests.items():
                phase = simulation.trafficlight.getPhase(tls)
                spent = simulation.trafficlight.getSpentDuration(tls)
                phase_started = round(now - spent, 4)
                key = (tls, phase, phase_started)
                next_switch = simulation.trafficlight.getNextSwitch(tls)
                if key not in phase_state:
                    logic = next(p for p in simulation.trafficlight.getAllProgramLogics(tls)
                                 if p.programID == simulation.trafficlight.getProgram(tls))
                    green = logic.phases[phase]
                    # Max duration is an upper bound even for actuated programs.
                    maximum = green.maxDur if green.maxDur > 0 else green.duration
                    phase_state[key] = min(next_switch + extension_limit,
                                           phase_started + maximum + extension_limit)
                bounded_end = min(needed, phase_state[key])
                if bounded_end > next_switch:
                    simulation.trafficlight.setPhaseDuration(tls, bounded_end - now)
                    events.append({'time': now, 'tls': tls, 'phase': phase,
                        'kind': 'extend_green',
                        'phase_started': phase_started, 'before_switch': next_switch,
                        'after_switch': bounded_end, 'bound': phase_state[key]})
            for tls in sorted(red_requests - requests.keys()):
                state = simulation.trafficlight.getRedYellowGreenState(tls)
                if 'y' in state.lower() or not any(c in 'Gg' for c in state):
                    continue
                # Retain every yellow/all-red phase and the original phase
                # order. Pedestrian-green shortening is a separate sensitivity.
                has_pedestrian_green = any(state[i] in 'Gg' for i in pedestrian_links[tls])
                if has_pedestrian_green and not shorten_served_pedestrian_green:
                    continue
                phase = simulation.trafficlight.getPhase(tls)
                logic = next(p for p in simulation.trafficlight.getAllProgramLogics(tls)
                             if p.programID == simulation.trafficlight.getProgram(tls))
                minimum = max(minimum_conflicting_green, logic.phases[phase].minDur)
                if has_pedestrian_green:
                    # An explicit sensitivity test: 0.8 m/s crossing speed plus
                    # five seconds startup, and no occupied controlled crossing.
                    # Surveyed clearance/conflict plans are still required.
                    if any(simulation.edge.getLastStepPersonIDs(simulation.lane.getEdgeID(lane))
                           for lane in pedestrian_lanes[tls]):
                        continue
                    minimum = max([minimum] + [simulation.lane.getLength(lane)/.8 + 5
                                               for lane in pedestrian_lanes[tls]])
                spent = simulation.trafficlight.getSpentDuration(tls)
                switch = simulation.trafficlight.getNextSwitch(tls)
                if spent >= minimum and switch > now + 1:
                    simulation.trafficlight.setPhaseDuration(tls, 1)
                    events.append({'kind': 'end_conflicting_green', 'time': now,
                        'tls': tls, 'phase': phase, 'spent': spent,
                        'minimum': minimum, 'before_switch': switch, 'after_switch': now + 1})
        simulation.close()
    except BaseException:
        simulation.close()
        raise
    (Path(folder) / 'priority-events.json').write_text(json.dumps(events, indent=2) + '\n')
    return {'extensions': sum(e['kind'] == 'extend_green' for e in events),
        'early_green_requests': sum(e['kind'] == 'end_conflicting_green' for e in events),
        'changed_signals': sorted({e['tls'] for e in events}),
        'extension_limit_seconds': extension_limit, 'phase_order_preserved': True,
        'detection_distance_metres': detection_distance,
        'controller_profile': 'advance_detection' if detection_distance > 120 else 'local_detection',
        'minimum_conflicting_green_seconds': minimum_conflicting_green,
        **({'extensions_deferred_for_stop': deferred_extensions} if stop_aware_tls else {}),
        'clearance_phases_preserved': True}
