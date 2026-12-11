# STCP 701 punctuality follow-up

10 December 2026 · Native SUMO 1.28.0 · Frozen STCP timetable of 28 October 2026

## Decision

The corrected bus-only model meets the project timetable target in both directions in all four seeds. The scope is 127 scheduled trips, 6,024 recorded stop calls and 714 timetable checks per seed.

The protected Areosa turn and two last-bus holds are the smallest follow-up package that improved both collisions and passenger completion across the four complete matched runs. It met 1,047 of 1,048 peak timing checks. All four runs still failed at least one full-day gate. A qualifying minimum package for the complete service day remains open.

The project target allows up to 60 seconds late, requires every designated departure to occur at or after its timetable time, and checks arrivals at termini. On-demand stops can be passed if no one needs them, and ordinary interpolated stop times are separate from the 714 designated checks. A full pass also requires all vehicle and person requests to finish, all required calls to be recorded and zero collisions. The exact-second result is reported separately. [Project acceptance definition](../../product/first-working-proposal.md)

## Map and traffic-free baseline

- **Combatentes.** The ten previously audited OSM nodes are in the same positions. All seven signalised crossing tags remain. One node gained accessibility tags. The municipal export has 16 records for installation 121 within 75 m of the audit centre. The inventory gives locations. Approach stop lines, lamp direction, controller timing and downstream coordination still need field confirmation. The existing SUMO import correction keeps the 11 external entry movements under signal control and removes ten duplicated internal stop controls. The 14 native regression tests passed again. Before the correction a lone bus waited 41 seconds inbound and 110 seconds outbound after entry. The corrected fixture cleared without a second wait in either direction. [Combatentes regression](../701-combatentes-native-fix-2026-10-30.md) · [Porto signal inventory](https://dadosabertos.cm-porto.pt/pt_PT/dataset/sistema-de-gestao-de-trafego-semaforos)
- **Codiceira.** OSM platform COD3 is still node 6143667230 v6. The mapped road remains two-way and supports the direct route along Rua Nossa Senhora do Amparo. The front-door position remains an approximation. [Source and berth review](../701-codiceira-berth-sources-2026-10-31.md) · [OSM platform](https://www.openstreetmap.org/node/6143667230)
- **Rua Dom Afonso Henriques.** OSM still marks nodes 4422206026 and 4492974853 as zebras. V18 gives vehicles priority at both. The follow-up corrects the native yielding rule at those sites. The patch changes sixteen attributes across the two native junctions and their entry connections. A netconvert recompile with explicit crossing priority produced the same local right-of-way changes. The route scan flagged 36 zebra-marked locations where the model gives vehicles priority. This includes both OSM tagging forms. All 36 retained their relevant OSM tags when checked on 10 December. The other 34 remain in the audit for corridor review. [North zebra](https://www.openstreetmap.org/node/4422206026) · [South zebra](https://www.openstreetmap.org/node/4492974853) · [SUMO crossing priority](https://sumo.dlr.de/docs/Networks/PlainXML.html#pedestrian-crossings) · [Portuguese Highway Code, article 103](https://files.dre.pt/1s/2020/12/23802/0000200220.pdf#page=84)
- **Areosa.** The native reverse direction retains the bus contraflow restriction. The OSM way has one forward lane, a contraflow bus lane and no surveyed width. The native lane width of 1.60 m therefore remains an inference. Verify lane widths, stop lines, turning clearance and detector coverage before selecting a permanent treatment. [OSM approach](https://www.openstreetmap.org/way/743539878) · [Previous Areosa diagnosis](../701-investigation-loop-results-2026-10-31.md)

Four V18 bus-only replays, seeds 17, 29, 41 and 53, reproduced their archived native stop records exactly. Repeating all four seeds with the two zebra corrections kept every designated timing check within target and recorded no collisions. All signals remained enabled. The controls contain scheduled buses in both directions, with background vehicles, passengers and pedestrians set to zero. This establishes running time on the model before traffic and boarding are introduced. [Source audit](source-audit.json)

The corrected exact-second results were 7, 3, 3 and 3 late checks respectively, with a worst deviation of 37 seconds.

## Simulated rush-hour report

The busiest synthetic hours are **07:00–09:00 and 16:00–19:00**. Timing checks are grouped by scheduled event time in the Lisbon service day. Each combined day retains the 10% busy-catalogue workload, with 4,107 ordinary vehicle requests, the archived passenger and walking requests for that seed, and the same 127 published 701 workings. Vehicle demand is generated from synthetic origin–destination pools. The catalogue fraction has no measured equivalent in Porto traffic. [Demand assumptions and prior traffic ramp](../701-traffic-stress-results-2026-10-30.md)

The November proposal used 400 m advance detection, up to 30 s extra green, early-green logic preserving phase order, assumed 0.6 s boarding per passenger and an extra 05:35 inbound trip. The original seed-17 starting package used 120 m/10 s priority and the same assumed boarding, with no relief trip. These are operating concepts evaluated against the same published timetable. [November proposal](../701-first-working-proposal-2026-11-02.md)

<!-- SIMULATION RESULTS -->

### Timetable and completion results

There are 98 morning and 164 evening peak checks per seed. The table counts on-time checks against the full peak denominator. In bounded runs, only checks whose 60-second allowance expired before the cutoff are scored. A dash denotes a result that needs the full service day.

| Scenario | AM on time | PM on time | Day checks over 60 s late | Recorded collisions | Unfinished people |
| --- | ---: | ---: | ---: | ---: | ---: |
| Archived unprioritised reference, seed 17 | 98/98 | 164/164 | 21 | 1 | 0 |
| Archived basic priority, seed 17 | 96/98 | 164/164 | 6 | 0 | 0 |
| Archived November proposal, seed 17 | 98/98 | 164/164 | 0 | 0 | 0 |
| Archived November proposal, seed 29 | 98/98 | 164/164 | 0 | 2 | 2 |
| Archived November proposal, seed 41 | 98/98 | 164/164 | 4 | 1 | 0 |
| Archived November proposal, seed 53 | 98/98 | 164/164 | 2 | 0 | 1 |
| Fixed-route control, seed 17 | 97/98 | 164/164 | 4 | 1 | 0 |
| Fixed-route control, seed 29 | 98/98 | 164/164 | 5 | 4 | 2 |
| Fixed-route control, seed 41 | 98/98 | 164/164 | 2 | 4 | 2 |
| Fixed-route control, seed 53 | 97/98 | 164/164 | 6 | 1 | 1 |
| Fixed-route protected Areosa turn and last-bus holds, seed 17 | 98/98 | 164/164 | 4 | 2 | 0 |
| Fixed-route protected Areosa turn and last-bus holds, seed 29 | 98/98 | 164/164 | 1 | 0 | 0 |
| Fixed-route protected Areosa turn and last-bus holds, seed 41 | 98/98 | 164/164 | 2 | 3 | 0 |
| Fixed-route protected Areosa turn and last-bus holds, seed 53 | 97/98 | 164/164 | 4 | 0 | 0 |
| Fixed-route November proposal without priority, seed 17 | 96/98 | 164/164 | 9 | 2 | 0 |
| Fixed-route November proposal without the 05:35 trip, seed 17 | 98/98 | 164/164 | 6 | 3 | 0 |
| Fixed-route protected turn and holds with stop-aware priority, seed 29 | 98/98 | 164/164 | 3 | 1 | 0 |
| Dynamic routes, protected turn, holds and 30 km/h sites, seed 17 | 98/98 | 98/164 (98 due) | — | 2 | — |
| Dynamic routes, protected turn, holds and 30 km/h sites, seed 29 | 98/98 | 108/164 (108 due) | — | 0 | — |
| Dynamic routes, protected turn, holds and 30 km/h sites, seed 41 | 98/98 | 108/164 (108 due) | — | 0 | — |
| Dynamic routes, protected turn, holds and 30 km/h sites, seed 53 | 98/98 | 95/164 (95 due) | — | 0 | — |
| Dynamic routes, November proposal with corrected zebras, seed 29 | 98/98 | 108/164 (108 due) | — | 0 | — |

The fixed-route runs use each archived origin–destination path without en-route recalculation. They use the same actors, bus settings and corrected map within each seed pair. The dynamic runs retain the native rerouting device. Full-day pass counts also require both termini and all served calls, all ordinary journeys and all passenger and walking journeys to complete.

Across the four complete fixed-route pairs, the protected turn and holds reduced recorded collisions from **10 to 5** and unfinished people from **5 to 0**. All ordinary vehicles and all 127 published 701 workings finished in all eight runs.

The unprioritised archived seed-17 reference meets both synthetic peak windows. Its 21 late checks occur outside them, with a worst delay of 230 seconds. This is a reason to compare pre-peak and late-evening service explicitly when selecting the minimum treatment.

The latest dynamic-routing trials stopped between 17:49 and 18:02 simulated time at their 900-second wall-clock budgets. They qualify as morning and partial-evening observations. The seed-17 package recorded two pedestrian collisions at one of the speed-managed crossings even before the cutoff. The matching fixed-route studies cover the full service day. Removing priority in fixed-route seed 17 increased late checks from four to nine. Removing the relief trip increased them from four to six. These are one-seed comparisons and the relief trip's driver and vehicle allocation remain uncosted.

<!-- END SIMULATION RESULTS -->

## What the interventions addressed

**Areosa.** The remaining collision involved the forward turn from Dom Afonso Henriques into Rua Heróis da Pátria and an opposing 12 m outbound bus. The former permissive link 4 conflicts with the bus movement on link 15. The experiment moves link 4 into the existing protected stage for link 3. It keeps the stage order and all existing clearance durations. The frozen request matrix identifies links 3 and 4 as non-foes. Both actors completed at every offset in a 41-offset native reproduction. Collision offsets fell from 35 to zero. The relevant three internal lane shapes and lengths match the regional native network. The local result supports further testing of the protected turn.

**Last bus access.** In seeds 29 and 53, the final bus passed Crespo or Coriscos before three generated passengers arrived. The passengers arrived before the model's scheduled call times. The proposed holds require the final trips to serve Crespo inbound at 00:34:22 and Coriscos outbound at 01:15:57 the next morning if the bus arrives earlier. The two seed-29 passengers who were still unserved in the fixed-route control boarded and completed those same journeys in the package run. These are model stop times. STCP should confirm an enforceable last-bus timing rule and suitable dwell locations.

**Late inbound at Combatentes.** In the November seed-41 run, the bus left Areosa Mercado at 23:08 on time and departed Marquês at 23:18:15 against 23:16. This interval added 135 seconds, leaving 75 seconds to recover to meet the allowance on that trip. The controller issued two green extensions during the approach, when the bus still had an upstream stop to serve. A later trace sample records the bus at a red entry light with 71 seconds already spent waiting, no leader and the next signal one metre ahead. In the fixed-route seed-29 test, deferring such requests 74 times increased the package from one to three late checks and introduced one recorded collision. Retain the original priority settings for the next comparison.

**Zebra crossings.** A two-actor sensitivity compared 41 arrival offsets at each site. With the corrected pedestrian priority the reduced model recorded a collision at three offsets per site. Both actors completed in every case. A 30 km/h cap on the immediate approach and internal lanes and a 0.2 s simulation step, tested independently, each left three colliding offsets per site. Retaining only one of the model's two crossing paths left two to three colliding offsets, depending on the path. The collision reproduction needs the actual crossing position, approach visibility and stopping geometry. [SUMO pedestrian crossing model](https://eclipse.dev/sumo/docs/Simulation/Pedestrians.html)

## Minimum-change implementation plan

1. **Verify the network inputs at the bottlenecks.** Survey Combatentes entry stop lines, crossing positions and phase timings. At Areosa record the turn paths, opposing bus lane width and protection actually available. Survey the zebra and approach geometry at the collision sites, then check the remaining mapped zebra locations from the route inventory. Verify which open-data records correspond to the real installations. Recheck the STCP timetable and diversion for the service date before raising an operational claim.
2. **Keep the protected Areosa turn and last-bus holds as the first small operating options to measure.** Obtain signal duty cycle, queue spillback and pedestrian wait around Areosa. Confirm the last-bus stops, departure floors and layover constraints with STCP. Check that the added holding time can be absorbed before each downstream designated check.
3. **Isolate the smallest bus priority and supply needed.** Compare boarding alone, bounded priority with and without the 05:35 relief, and priority restricted to the junctions where new delay was measured. Use matched demand and separate the pre-peak, peak and late-night service. Retain the relief trip only where it improves the complete case. Use ordinary-vehicle travel time and queue lengths, pedestrian completion and delay, and last-bus access alongside timetable results.
4. **Qualify the package on measured peak demand.** Use STCP arrival, departure, dwell and load observations and AM/PM traffic and turning counts. Include other line movements, access demand and representative signal coordination. Run paired complete days in both directions and test a higher demand case. Require every designated check within the 60-second allowance and zero collisions or unfinished requests. The field work determines whether a lower resource option suffices and whether the tested settings transfer to the street.

## Reproduce

From the repository root with the pinned simulation dependencies installed:

```sh
.venv/bin/python -m unittest discover -s prototypes/line-701/full -p test_signal_mapping.py
.venv/bin/python -m unittest discover -s prototypes/line-701/full -p test_peak_followup.py

.venv/bin/python prototypes/line-701/full/peak_followup.py \
  v18-empty-s17 .cache/701-december/repeat/mapped-empty-s17 --zebra-priority

.venv/bin/python prototypes/line-701/full/peak_followup.py \
  v18-lookahead400-combined-s29 .cache/701-december/repeat/mapped-package-s29 \
  --variant package --zebra-priority --wall-seconds 900

.venv/bin/python prototypes/line-701/full/peak_followup.py \
  v18-lookahead400-combined-s29 .cache/701-december/repeat/fixed-targeted-s29 \
  --variant targeted --zebra-priority --fixed-routes
```

The runner restores and verifies the archived scenario. Existing trial directories are retained. The complete results include input and output hashes and the exact native commands. The compact [result ledger](results.json) reports late checks, collisions, unfinished requests and run identity. The rerun inputs preserve the October timetable and routes. Current map checks concern the selected sites, and the citywide timetable or current diversions need an updated operator reference for a deployment decision.
