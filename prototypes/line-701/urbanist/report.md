# Line 701: proposal for urbanist review

Official reference: 2026-10-28. Native public-data simulation, not observed traffic.

Published services complete: 127/127.
Origins within target: 127/127; terminal arrivals within target: 127/127.
Timing checks: 714; over 60 seconds late: 0; early departures: 0; missing: 0.
Strict zero-tolerance result: 18 late checks; strict compliance is not claimed.
Operating stop calls recorded/planned: 6080/6080, including the additional service.
Case gates pass: True; all 4 tested candidate cases pass: False.

## Declared package

Bus detection: 400 m; maximum green extension: 30 s.
Boarding assumption: 0.6 seconds per passenger.
Native bus capacity: 70 people. New static lane restrictions: 0.
Additional workings: 1; observed vehicle time: 35.5 minutes.
Vehicle blocks, turnaround, driver rostering, unit costs and field signal plans remain to be reviewed.

## All candidate repeats

| Seed | Origins within target | Terminals within target | Late checks >60 s | Collisions | People completed | All gates |
|---|---:|---:|---:|---:|---:|---|
| 17 | 127/127 | 127/127 | 0 | 0 | 9214/9214 | True |
| 29 | 127/127 | 127/127 | 0 | 2 | 9183/9185 | False |
| 41 | 127/127 | 125/127 | 4 | 1 | 9271/9271 | False |
| 53 | 127/127 | 127/127 | 2 | 0 | 9257/9258 | False |

The starting package already includes faster boarding and basic signal priority. It is not measured current Porto traffic.
A successful case does not establish robustness, a global minimum or field reliability.

## Evidence limits

- Frozen public timetable; synthetic traffic, passenger and walking requests.
- The demand catalogue fraction is not a percentage of observed Porto traffic.
- Signal plans and door/berth assumptions need operator and municipal review.
- Boarding throughput is a proposal assumption, not measured STCP performance.
- Independent workings do not establish physical bus blocks or driver rosters.
- Native replay windows illustrate the identified case; they are not live traffic.

Complete machine-readable counts, source hashes, direction metrics and scenario/seed results: report.json.
2D and 3D replay windows have independent parent-execution and prefix stop-event verification.
