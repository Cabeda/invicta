# STCP 701 | Areosa signal pilot proposal

**Start with one existing signal controller at Areosa.** Verify its real timings and the turning counts before trialling a longer protected green. The first budget request is for signal engineer time, traffic measurement and pilot monitoring. It includes zero new bus workings, zero lane reallocation and zero construction. Obtain a local quote for controller changes, commissioning and monitoring. The timetable remains the frozen STCP reference for 28 October 2026.

**The timetable is still a full-day requirement.** The native tests grade each of the 714 designated checks, with no early departures and at most 60 seconds late. A package also needs complete service to every requested vehicle and person, preservation of served calls and zero collisions. A candidate that succeeds in both measured peak hours can enter a pilot design review. Full-day qualification also requires those remaining checks and safety evidence.

## Map and bus-only baseline

The compiled network retains the Combatentes correction that removed duplicated internal signal controls and the two corrected zebra-yield rules on Rua Dom Afonso Henriques. The signal-enabled bus-only control completed all 127 scheduled trips and passed all 714 designated timetable checks in each of four runs. It recorded zero collisions. The measured-traffic runs keep that timetable and corrected network. Actual controller timings, stop lines and remaining zebra geometry still need field confirmation.

## What was measured

Porto's PMUS reports directional passenger-car-equivalent volumes (UVLE) at the municipal cordon. Station 14 is the D. Afonso Henriques approach from Gondomar at Areosa. The two measured weekday peak windows are 07:45–08:45 and 17:15–18:15. June 2024 counts provide a historical reference for this junction. The map and OSM network identify the approach, with an approximate detector position on the compiled network. [PMUS survey and periods](https://mobilidade.cm-porto.pt/files/uploads/cms/PMUS%20Diagnostico.pdf#page=132) · [Count station map](https://mobilidade.cm-porto.pt/files/uploads/cms/PMUS%20Diagnostico.pdf#page=134) · [Directional counts](https://mobilidade.cm-porto.pt/files/uploads/cms/PMUS%20Diagnostico.pdf#page=135)

| Direction | Morning observed | Evening observed |
| --- | ---: | ---: |
| Into Porto | 520 | 399 |
| Out of Porto | 21 | 43 |

The compiler keeps the original background requests and adds car equivalents to fill the gap between each inbound target and estimated existing traffic. Each policy sees the same requests. SUMO detectors record actual passages in the peak windows so queues at insertion and the junction can expose a calibration failure. The near-cordon outbound link is restricted in the network, so the model measures the difference there without introducing general traffic against the restriction.

The route shares inside the count are unknown. The inherited catalogue sends most extra arrivals into the protected Circunvalação turn. The sensitivity test uses a 50/50 split between that turn and continuing to Costa Cabral, with explicitly checked alternative paths. That is a stress assumption. Traffic through the rest of the 701 corridor, other STCP lines, passenger loads and pedestrian counts still require measurements. The complete simulations use fixed ordinary routes with no en-route recalculation.

## Simulation results

The 55 full-day runs preserve the same official timetable. This comparison shows outcomes for the two measured count hours. Each seed has 48 morning and 57 evening checks. The recorded count target is 520 / 399 UVLE into Porto.

| Option | Inbound simulated AM / PM | Peak checks on time | Full-day late checks | Collisions | Unfinished people |
|---|---:|---:|---:|---:|---:|
| Current control, 1.8 s boarding | 270.6 / 273.2 | 95/105 | 42 | 2 | 0 |
| Final-bus holds only | 270.6 / 273.2 | 95/105 | 42 | 2 | 0 |
| Holds plus limited priority and turn protection | 275.6 / 273.2 | 96/105 | 42 | 1 | 0 |
| Add faster boarding | 276.6 / 271.2 | 96/105 | 23 | 0 | 0 |
| Extend priority to the corridor | 266.6 / 268.2 | 99/105 | 24 | 3 | 0 |
| Add the 05:35 bus to corridor priority | 268.6 / 264.2 | 98/105 | 25 | 1 | 0 |
| Areosa 25 s timing-only pilot | 487.6 / 395.8 | 105/105 | 21 | 2 | 0 |
| Areosa 25 s timing-only pilot, second seed | 502.2 / 398.0 | 105/105 | 19 | 3 | 0 |
| Areosa 25 s with faster boarding and local priority | 505.6 / 394.8 | 105/105 | 5 | 5 | 0 |
| Areosa 25 s timing-only, alternate 50/50 turn split | 176.6 / 164.2 | 93/105 | 78 | 1 | 0 |
| Areosa 25 s timing-only, 50/50 split, second seed | 177.2 / 177.0 | 95/105 | 74 | 0 | 2 |

With the inherited turn split, **25 seconds was the shortest protected green in the 13–30 s sweep that hit every peak timetable check in both seeds**. The inferred minimum is 13 seconds in the imported programme. The 25-second version carried 487.6–502.2 UVLE in the morning and 395.8–398.0 in the evening, using the existing clearance durations. The outbound simulations measured 8.6 UVLE in the morning and 12.0–12.6 in the evening, below 21 and 43 observed.

| Protected green | Both count hours | Wider commute windows | Full-day late | Crossing or junction collisions | Unfinished people |
|---:|---:|---:|---:|---:|---:|
| 13 s | 194/210 | 495/524 | 82 | 5 | 2 |
| 14 s | 194/210 | 502/524 | 71 | 5 | 1 |
| 15 s | 195/210 | 505/524 | 63 | 4 | 2 |
| 16 s | 195/210 | 505/524 | 65 | 3 | 1 |
| 17 s | 201/210 | 512/524 | 52 | 7 | 2 |
| 18 s | 207/210 | 519/524 | 42 | 2 | 2 |
| 19 s | 207/210 | 518/524 | 47 | 1 | 2 |
| 20 s | 208/210 | 521/524 | 43 | 4 | 1 |
| 21 s | 209/210 | 521/524 | 40 | 3 | 2 |
| 22 s | 208/210 | 521/524 | 41 | 4 | 2 |
| 23 s | 209/210 | 521/524 | 38 | 5 | 2 |
| 24 s | 209/210 | 521/524 | 43 | 3 | 1 |
| 25 s | 210/210 | 523/524 | 40 | 5 | 0 |
| 26 s | 210/210 | 523/524 | 39 | 1 | 2 |
| 27 s | 210/210 | 522/524 | 41 | 3 | 2 |
| 28 s | 210/210 | 522/524 | 41 | 7 | 2 |
| 29 s | 210/210 | 522/524 | 41 | 3 | 2 |
| 30 s | 210/210 | 520/524 | 45 | 2 | 1 |

Across 07:00–09:00 and 16:00–19:00, the 25-second setting passed **523 of 524** checks. The remaining miss was the 07:03 inbound departure from Marquês, which was 68 seconds late in one run. The two traffic counts cover one hour of each commute window. No single-controller setting passed the wider commute windows in both runs.

At 25 seconds the ordinary-vehicle mean journey including insertion wait fell by about 236–247 seconds in the two matched runs. Walking mean times changed by at most 0.05 seconds and passenger mean journey times fell by about 5–8 seconds. These averages reflect the modelled locations and turn mix. The opposite approaches still need movement-level queue observations before choosing a timing.

At 26 and 30 seconds the simulations recorded fewer collisions than at 25 seconds, and left some people unfinished. Across the two 25-second runs, five simulated pedestrian collisions occurred at the two corrected zebras on Rua Dom Afonso Henriques. Of the 40 full-day late checks, 26 were at Marquês or Bolhão and 11 were at Codiceira. The largest delay was 253 seconds at Marquês. The result is sensitive to turning proportions. Measure how much traffic actually takes each turn before selecting a permanent interval. Neither signal changes alone nor the higher-resource combinations passed every gate.

The public PortoMove performance export returned HTTP 500 for both the reference week and a recent December period when checked. Bus GPS and passenger dwell are still independent validation inputs to obtain. [PortoMove data and export method](https://portomove.cabeda.dev/analytics/data)

## Lowest-impact pilot

1. **Obtain the Areosa turning and clearance data.** Request 15-minute counts by direction, turn and vehicle class in both peaks, plus a detector plan and controller log. Confirm whether the inferred protected turn and shared approach match the actual junction. Compare measured queues, discharge and pedestrian clearance with the observed volumes.
2. **Test a timing-only adjustment on the existing controller.** Retest the smallest green interval that carries the measured demand and keeps the 701 punctual, with all original yellow and all-red intervals preserved. Cost only the verified changes to the existing installation. Use a matched count day and a separate holdout date. The pilot also depends on clearing the recorded zebra-crossing conflicts in the model and reviewing field safety.
3. **Prove full-day performance before buying more service.** Retest late-evening inbound delays through Combatentes and Marquês and protect the final journeys at Crespo and Coriscos if the observed last buses depart early. Evaluate boarding improvements or relief service only if measured passenger dwell or service availability requires them. Compare driver and vehicle costs, ordinary traffic and pedestrian delay, and peak and off-peak punctuality on the same demand.

The decision should use costs for actual work items. Signal engineering time, site validation and any necessary upgrade are one-off items. Extra vehicle-hours and additional driver/roster time would be recurring costs. No street works or additional bus costs are included in the initial signal-only proposal. The existing model can estimate impacts before a quote is obtained.

## Supply better counts and rerun

In the report's **Traffic** section, download the sample [traffic count CSV](traffic-counts.csv), update the directional intervals, and open the file in the local validator. Download the validated file and use it in the command below. The file stays in the browser until you download it. Include a measurement date and record identifier in `source`. Use `vehicles` for integer vehicle counts or `uvle` for passenger-car equivalents, with `start` inclusive and `end` exclusive in Europe/Lisbon service-day time. Use 15-minute intervals where available. Stations that are new or have moved need a reviewed [network station mapping](traffic-sites.json). The separate [turning-flow sensitivity mapping](traffic-sites-turn-sensitivity.json) shows how to specify movement shares and checked alternative paths.

```sh
.venv/bin/python prototypes/line-701/full/peak_followup.py \
  v18-lookahead400-combined-s17 .cache/new-counts/areosa-s17 \
  --variant count-capacity-only --areosa-turn-seconds 25 --zebra-priority --fixed-routes \
  --traffic-counts /path/to/traffic-counts.csv \
  --traffic-sites docs/research/701-counted-traffic/traffic-sites.json

.venv/bin/python prototypes/traffic_proposal.py .cache/new-counts .cache/new-counts/results.json \
  --line 701 --assessment-window 07:00-09:00 --assessment-window 16:00-19:00
```

For another STCP line, run `prototypes/gtfs_line.py` with its short name, official GTFS ZIP and service date. Use the exported stop and shape bounds to select a regional network. The `--map-network` option produced a native geometry draft covering all 122 trips and 4,362 stop calls on line 702. Lines 500 and 601 passed timetable intake and require a wider map. The traffic CSV and calibration code use the selected line's station mapping. Each new line needs route and berth review and its own bus-only control before traffic policies are tested. [Intake and coverage results](line-intake.json) · [STCP's public GTFS releases](https://dadosabertos.cm-porto.pt/dataset/horarios-paragens-e-rotas-stcp)

[Machine-readable results and input hashes](results.json)
