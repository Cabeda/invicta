# STCP 701 | Proposal with shared corridor transit

11 December 2026 · SUMO 1.28.0 · STCP service day of 28 October 2026

**Current proposal.** Early buses now hold at every scheduled continuing stop. The [follow-up on early arrivals and waiting space](holding.md) reports the reruns and identifies where to survey potential off-lane berths. No tested package meets the all-day target.

The original timing-point study below tested keeping schedule recovery out of the running lane at Ermesinde Estação, Coriscos and Pícua. The three-location package reduced 701 delays and improved the sum of timetable checks across the studied lines in both bus-only runs under that earlier rule. The tests kept the published timetable and working count.

## How much transit was included

The 16-line case retains the 701 and covers **all 7,797 scheduled visits from the other 15 STCP lines to stop IDs they share with the 701**. This includes the night line 5M. It represents **971 distinct published journeys as 1,026 simulated workings or sections** and uses 165 shared model berths. A line extending beyond the usable map enters at a scheduled corridor stop. The 703 is represented in sections around an unmapped detour near Sonhos. The joint run neither asserts continuous bus operation through that detour nor models trains, Metro, other operators, or STCP buses that cross the corridor without a shared stop ID. Added STCP lines are represented by vehicle movements and scheduled holds. The passenger and walking workload carried over from the earlier study contains 701 demand and corridor pedestrians. [Pinned GTFS](https://dadosabertos.cm-porto.pt/dataset/71490e40-9e19-11f1-84ed-6abdb6d5cf34/resource/94ad1662-e033-4ccf-b63c-8806f124c3dc/download/gtfs_feed.zip) · [Per-line coverage and results](results.json)

The shared berth mapping includes a provisional arrival/departure split at Travagem and a separate draft terminal approach for the 704 at Codiceira. At António Ferreira, Combatentes and Ermesinde, nearby fragments on the same route approach are bound to one model berth. These placements and the assumed bays already present in the 701 model require field review. [Explicit berth choices](berths.json)

## What causes the delay

- **Two-line test.** At Areosa Mercado, two 702 buses reached their timetable stop around 11 minutes early and held in the running lane. The 701 buses behind them became 252 and 317 seconds late. Moving the 702 timing hold at **Pícua (PCUA2)** off the carriageway, while preserving all departure times, cleared every 701 and 702 check in that bus-only pair. Areosa Mercado alone and Marquês alone each left misses. Pícua changes the time buses arrive at the downstream sequence of stops. It is not evidence that a bay already exists there.
- **16-line test.** At **Ermesinde Estação (ERM3)**, a 701 short working scheduled for 07:14 could only enter the running lane at 09:08:15 in the imported model. The same lane was used by long timing holds including the 704. Modelling an off-lane hold at ERM3 took out a large part of that delay. Moving the 701 insertion point upstream on the same lane gave worse overall results than the three-hold option and is dropped from the proposal. **Coriscos (CORI1)** is the next shared location to check for long regulation holds. The large insertion delay is a model observation, and requires comparison with actual dispatch positions and stop occupancy.

## Matched outcomes

The target allows **60 seconds inclusive**, with no early departures. For the 701 there are 714 whole-day checks and 262 in 07:00–09:00 and 16:00–19:00. In the table, failed checks include missed arrivals or departures. Completed workings includes corridor sections. Collisions are recorded SUMO events. The two-line data selects individual cases from the same ledger.

| 16-line scenario | Seed | 701 failed, all day / peaks | All lines, late / missing | Workings completed | Collisions |
| --- | ---: | ---: | ---: | ---: | ---: |
| Imported signals and holds, buses only | 17 | 105 / 53 | 353 / 0 | 1,026 | 1 |
| Pícua only, buses only | 17 | 81 / 43 | 339 / 0 | 1,026 | 0 |
| Ermesinde Estação only, buses only | 17 | 66 / 44 | 236 / 0 | 1,026 | 0 |
| Ermesinde Estação, Coriscos and Pícua, buses only | 17 | 52 / 35 | 213 / 0 | 1,026 | 0 |
| Imported signals and holds, buses only | 29 | 109 / 54 | 355 / 0 | 1,026 | 1 |
| Ermesinde Estação only, buses only | 29 | 71 / 45 | 235 / 0 | 1,026 | 0 |
| Ermesinde Estação, Coriscos and Pícua, buses only | 29 | 55 / 35 | 211 / 0 | 1,026 | 0 |
| Imported signals and holds, with traffic | 17 | 157 / 63 | 371 / 113 | 971 | 8 |
| Ermesinde Estação, Coriscos and Pícua, with traffic | 17 | 85 / 25 | 227 / 0 | 1,026 | 8 |
| Same three holds plus the registered Areosa change, with traffic | 17 | 85 / 28 | 241 / 0 | 1,026 | 6 |

Matched cases keep the same paths, timetables, seed and background requests. The selected stop or signal settings vary. Adding the 25-second Areosa protected turn left the 701 full-day total at 85 late checks and increased its peak misses from 25 to 28. An optimistic test with off-lane holding at **23** shared timing stops still left 25 failed 701 checks in the bus-only case.

The 16-line counted baseline discharged **111 and 133 UVLE inbound** in the two Areosa count hours, compared with **520 and 399** measured. The three-hold case discharged **99 and 124**, and adding the registered Areosa change produced **112 and 126**. Those runs use the same archived generated vehicle and person requests, including the inbound top-up, with the added bus schedules. They show a severe throughput mismatch under joint demand. They cannot establish a street timing, traffic benefit or pricing. [Observed counts and scope](../701-areosa-verification/sources.md#turning-counts) · [Per-run demand and detector results](results.json)

## Stage the proposal

1. **Start at Ermesinde Estação.** Check actual 701 short-start staging and 704 hold times against 15-minute berth occupancy and bus movement logs at the inbound stop. Verify whether an existing off-lane space can hold releasing 701s and early 704s at the same time and whether buses can rejoin without obstructing the next trip. If it can, cost dispatch and operating changes before any road works.
2. **Add Coriscos and Pícua only where observed queues warrant it.** Confirm stopping geometry, passenger access and independent capacity for the scheduled holds. Keep the 701 timetable in the candidate. A single parking flag is an optimistic model of an unobstructed bay and cannot prove that the footprint or merger works.
3. **Retest the combined 16 lines with surveyed inputs.** Check the disputed berths, obtain the current signal plan and 15-minute turns for Areosa 177, and reproduce observed approach queues and discharge in both directions. Use boarding and pedestrian measurements plus a separate day for verification. Check missing or early events, the inclusive 60-second threshold, service completion, crossings, traffic queues and effects on the other lines. Compare actual staff, equipment and works costs only across packages that pass. No extra bus or civil works are justified by the current results.

## Reproduce the corridor screen

The archive uses the 28 October GTFS ZIP and the corrected seed-17 701 bus-only network. Map all overlapping lines, then give SUMO the resulting draft JSON files. Use the same command with the three `--off-lane-hold` arguments removed for the control. Add a verified counted-traffic execution through `--background` for the traffic screen. Drop `--timing-point-holds-only` for the current departure rule. The exact candidate scopes, native input hashes and result hashes are in the ledger.

```sh
.venv/bin/python prototypes/corridor_supply.py \
  .cache/stcp-portfolio/stcp.zip 2026-10-28 \
  .cache/areosa-verification/bus-only/bus-only-single-s17/network.net.xml \
  701 .cache/new-701-supply

.venv/bin/python prototypes/joint_bus_control.py \
  .cache/areosa-verification/bus-only/bus-only-single-s17 701 .cache/new-701-screen \
  .cache/new-701-supply/[0-9]*.json \
  --full-calendar --split-terminal TVG4 \
  --berth-review docs/research/701-full-transit/berths.json \
  --timing-point-holds-only \
  --off-lane-hold ERM3 --off-lane-hold CORI1 --off-lane-hold PCUA2
```
