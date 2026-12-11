# STCP 701 | Early arrivals and waiting space

11 December 2026 · SUMO 1.28.0 · STCP weekday timetable for 28 October 2026

**Hold early buses at their current stop until the scheduled departure.** In the 16-line run with traffic, the 701 arrived early 4,361 times. This includes 3,303 calls logged as served and 1,058 timed request-stop visits with no boarding. Across all 16 lines there were zero premature departures in the recorded intermediate calls under the new rule. The 701 still exceeded the 60-second allowance at **103 of 714 checks**, including **43 of 262 peak checks**, before adding any waiting spaces.

## Where a waiting space could help

Any location with at least three running-lane waits of at least one minute during the day was flagged for review. The traffic run flagged 58 model berths. These three locations had persistent demand in the traffic run and both bus-only seeds.

| Stop | Running-lane waits of at least 60 seconds with traffic | Cumulative pre-departure occupation with traffic | Max simultaneous in-lane waits | One-minute waits without traffic, seeds 17 / 29 |
| --- | ---: | ---: | ---: | ---: |
| Areosa (Feira), AFEI2 | 117 | 199 bus-min | 2 | 123 / 120 |
| Areosa (Mercado), ARSM2 | 89 | 159 bus-min | 2 | 104 / 104 |
| Marquês, MPL7 | 39 | 203 bus-min | 2 | 44 / 42 |

Survey Areosa (Feira) first for an existing accessible off-lane berth or bus-only waiting position. The one-site test there provided the best combination of 701 and corridor punctuality among the waiting-space cases with traffic. Include Areosa (Mercado) and Marquês in the survey. Preserve boarding at the scheduled stop and enough space for other buses to pass. Check two-bus overlap, safe re-entry, crossings and both directions before changing kerbs or designating new space. If no existing space meets those requirements, use measured bus positions and dwell to decide whether to test an additional berth. Brás Oleiro, Crespo and Corim are also flagged in all three controls, with at least 51 one-minute holds each in the traffic run. The [stop-level data](early-holds.json) contains the full review list.

## Timetable and corridor effects

Cases change only the holding rule and identified waiting assumptions. Peaks are 07:00–09:00 and 16:00–19:00. Collision counts are SUMO events. The results include late and missing checks across the participating STCP lines.

| Case | Seed | 701 failed, day / peaks | All lines, late / missing | Collisions |
| --- | ---: | ---: | ---: | ---: |
| Earlier timing-point rule, buses only | 17 / 29 | 105 / 53 · 109 / 54 | 353 / 0 · 355 / 0 | 1 · 1 |
| All-stop rule, buses only | 17 / 29 | 32 / 9 · 34 / 11 | 86 / 0 · 87 / 0 | 0 · 0 |
| All-stop rule with earlier three-site package, buses only | 17 / 29 | 33 / 10 · 31 / 8 | 78 / 0 · 79 / 0 | 0 · 0 |
| Earlier timing-point rule, traffic | 17 | 157 / 63 | 371 / 113 | 8 |
| All-stop rule, traffic | 17 | 103 / 43 | 175 / 0 | 6 |
| All-stop rule and earlier three-site package, traffic | 17 | 94 / 34 | 170 / 0 | 10 |
| Marquês, added lines' designated holds, traffic | 17 | 88 / 36 | 163 / 0 | 9 |
| Marquês and Areosa (Mercado), added lines' designated holds, traffic | 17 | 92 / 38 | 202 / 134 | 7 |
| Areosa (Feira), shared waiting space, traffic | 17 | 88 / 34 | 152 / 0 | 7 |
| Areosa (Mercado), shared waiting space, traffic | 17 | 90 / 36 | 211 / 0 | 6 |
| Marquês, shared waiting space, traffic | 17 | 101 / 40 | 177 / 0 | 9 |
| Areosa (Feira) and Marquês, shared waiting spaces, traffic | 17 | 97 / 40 | 166 / 0 | 8 |

The earlier package covers Ermesinde Estação, Coriscos and Pícua. Under the all-stop rule its effect on the 701 changed direction between the two bus-only seeds. In traffic it reduced late checks and increased recorded collisions. A shared berth at Areosa (Feira) removed 15 late 701 checks and 23 across the corridor, with one more collision. Adding Marquês reversed part of that gain. Areosa (Mercado) helped the 701 and increased late checks across the corridor by 36. No candidate clears the 701's timetable all day.

## How waiting was measured

- The joint runner applies the scheduled departure at every continuing stop, including origins, while preserving any later departure constraint and normal boarding time. The ledger measures completed intermediate calls. A terminal ends the working, and dispatch and staging at origins are screened separately.
- Early arrival is the gap between the model reaching the stop and the scheduled arrival. Pre-departure stop occupation is the time stopped before the scheduled departure, clipped to the actual stop visit. This includes any boarding within that time. The ledger counts timed request-stop waits with no boarding and omits untimed skips.
- The 701 logged 188 in-lane waits of a minute or more under the new traffic control. Across all lines there were 1,200. Overlapping waits are tracked at each model berth. An off-lane flag approximates an available waiting place. Its footprint, capacity, access and effect on re-entry require separate checks.
- Timetables and shared berths use the [16-line study's coverage and geometry](report.md). Passenger and pedestrian demand follows the inherited scenario. The all-stop traffic run discharged 275 and 284 incoming UVLE at Areosa in the two count hours, compared with observed 520 and 399. Validate queues, turns, signal timings and crossings against field data before using these tests for design or cost estimates.

The [machine-readable comparison](early-holds.json) includes the 701 and corridor totals, per-berth waits and per-run hashes. To repeat the current baseline, use the [corridor command](report.md#reproduce-the-corridor-screen) without the legacy timing-point flag and off-lane arguments. Add `--shared-waiting-berth` once per stop code to model off-lane intermediate visits for all participating lines.

## Public report figures

The main map compares the `all-floor-traffic-s17` all-stop case and the `all-floor-shared-feira-traffic-s17` waiting-space test. Its map plots the 701 timetable misses at their recorded stops and one-minute waits summed by GTFS stop code. The street context comes from major roads in the frozen OSM-based SUMO network. The downloadable CSV contains one row per timetable check and case, with seconds measured from the start of the Lisbon service day. Intermediate stops that lack a designated timetable check can still appear in the waiting layer.

To regenerate the article data, use the archived native run folders, their matching seed-17 base and a Python environment with `pyproj`. The generator checks the downloaded run and stop hashes against the published ledger and reconciles the checkpoint totals before writing chart data and CSV.

```sh
.venv/bin/python prototypes/line-701/editorial_data.py \
  .cache/701-full-transit \
  .cache/areosa-verification/bus-only/bus-only-single-s17 \
  .cache/stcp-portfolio/stcp.zip
```


## Every scheduled stop, severity and bunching

The public article keeps the 714 designated checkpoints for comparison with the earlier study and adds a separate audit of all 6,024 scheduled 701 visits in each of the nine seed-17 traffic runs listed above. The dated GTFS supplies arrival and departure seconds, with non-timepoints marked approximate. A call passes when the bus makes the stop available, arrives within 60 seconds of the schedule in either direction and departs between zero and 60 seconds after schedule. Departure alone applies at origins and arrival alone at terminals. An early pass-through is kept separate from a premature departure after a stop. A timed request-stop wait with recorded occupation counts as a stop opportunity. The binary outcome does not establish that the bus opened its doors or that the real operation provided a boarding opportunity.

| Simulated rule | On-time visits | Early departures | Early passes | Late arrivals over 1–3 min | Over 3 and under 15 min | At least 15 min late |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Holding at designated points | 554 | 2,941 | 1,055 | 208 | 465 | 88 |
| Holding at every scheduled stop | 4,968 | 0 | 0 | 311 | 297 | 4 |
| Holding at every scheduled stop with Feira waiting space | 5,011 | 0 | 0 | 273 | 277 | 4 |

The public scorecard uses the same denominator for all nine runs. Each count below is the number of visits passing both the availability and applicable timing tests. Gains for sites are relative to the all-stop rule with no added space. Rush hours are a subset of the day.

| Rule or waiting space | Day (of 6,024) | Rush (of 2,121) | Gain, day / rush | Day misses |
| --- | ---: | ---: | ---: | ---: |
| Selected timing points | 554 | 135 | — | 5,470 |
| Wait at every stop | 4,968 | 1,631 | +4,414 / +1,496 | 1,056 |
| Shared Feira | 5,011 | 1,669 | +43 / +38 | 1,013 |
| Shared Mercado | 4,960 | 1,637 | −8 / +6 | 1,064 |
| Shared Marquês | 4,950 | 1,620 | −18 / −11 | 1,074 |
| Shared Feira and Marquês | 5,012 | 1,634 | +44 / +3 | 1,012 |
| Marquês, selected waits | 4,977 | 1,632 | +9 / +1 | 1,047 |
| Mercado and Marquês, selected waits | 5,001 | 1,653 | +33 / +22 | 1,023 |
| Ermesinde Estação, Coriscos and Pícua, selected waits | 5,017 | 1,665 | +49 / +34 | 1,007 |

The 1,013 failed visits in the shared Feira case include 198 pass-throughs, 219 arrivals over a minute early, 554 arrivals over a minute late and 42 failures confined to departure. For mutually exclusive counts the audit assigns availability first, then arrival, then departure. A physical or timed stop remains a proxy for the opportunity to board. No tested combination meets the target. Installed costs and operating costs have not been estimated.

The delay bands cover observed native arrivals at intermediate and final stops and exclude pass-throughs. Counts are visits. A trip can appear in the distribution more than once. Same-direction headways use scheduled-adjacent trips at each stop with two recorded arrivals. A headway is bunched when it is less than half the scheduled gap and near-simultaneous when it is also at most 60 seconds. In the timing-point-only run, a Marquês pair due at 13:31 and 13:51 arrived at 13:52:17 and 13:52:37. The older case also contains an extreme simulated dispatch delay at Ermesinde. These simulated extremes are unsuitable as estimates of field frequency.

The GPS field sample contains 11 passage windows from two inbound trips on 28 October. At Areosa (ARS3), one passage was bracketed 11 min 49 s to 12 min 48 s late. These are estimated passage windows. No door events are available. On 11 December the operator's active-vehicle endpoint provided 71 position records for eight 701 trips across 20 direction-specific requests, with no individual position timestamps. The Porto Digital broker returned no inbound 701 records across 12 polls. These checks do not establish current all-day compliance or the incidence of 15-minute delays. Obtain date-bound AVL arrivals and departures, door and skipped-stop events, and coverage by hour and direction before drawing those conclusions. Compare bunching using adjacent records from the same route, stop and direction. [Earlier field sample](https://invicta-dusky.vercel.app/701-observations.json) · [STCP data quality dashboard](https://stcp.02wow.net/qualidade)

## Stop spacing and operating options

The spacing screen counts consecutive stop IDs separately by direction and uses the dated GTFS distance along the route, not a straight-line or walking distance. A pair is flagged below 300 m when every scheduled pattern using the pair stays below the threshold. Toward Codiceira, 31 of 53 pairs qualify. Toward Bolhão, 32 of 55 qualify. Ermesinde B.V. to Vasco da Gama toward Codiceira is approximately 106 m. It is a candidate for checking access and boardings across the neighbouring stops. No stop was removed in the simulations above. Test one relocation or merger with boarding and alighting reassigned to accessible stops. Compare in-vehicle time, walking distance, gradients, crossings, transfer access and effects on lines sharing each stop. [London 300–400 m guidance](https://tfl.gov.uk/cdn/static/cms/documents/streetscape-guidance-2022-revision-2.pdf#page=195) · [French guidance on typical urban spacing](https://www.senat.fr/questions/base/2024/qSEQ241001829.html)

Apply the departure rule and test shared waiting space first. Check stop spacing alongside targeted signal priority and short queue bypasses. Use field arrivals, departures and headways to decide where time allowances, terminal recovery or headway control can address the remaining misses. UK passenger research found that early departures were particularly unacceptable on less frequent scheduled services. Hamburg describes waiting at a suitable stop to recover early running. Dutch bus GPS research identified scheduled holding and locations with persistent early running. [Transport Focus evidence](https://committees.parliament.uk/writtenevidence/95158/html/) · [Hochbahn explanation](https://dialog.hochbahn.de/gute-fahrt/busse-die-zu-frueh-fahren/) · [Dutch bus study](https://link.springer.com/article/10.1007/s12469-015-0114-7)

## Randomness and field checks

The comparison with real trips matches the same official trip ID, stop ID and scheduled second across the 11 GPS brackets and the timing-point-only simulation. The chart compares the whole simulated occupation interval (or a pass instant) to each street passage bracket. Ten observations come from one trip and one from another. None overlap. Real-world departure compliance and line-wide prevalence remain unmeasured.

Six additional SUMO 1.28.0 runs kept the original timetable, network, requested vehicles and passengers, and changed only the random seed within each operating rule. See [repeat inputs and results](repeat-traffic.json). Reproduce with the same three arguments as editorial_data.py followed by a fresh output directory, using repeat_traffic.py. The timetable rule gained 4,414, 4,445 and 4,591 passing visits for seeds 17, 29 and 43. The marginal Feira effect was +43, −5 and +9 respectively, including +38, +7 and +27 at peak. These runs test stochastic variation for one demand day.
