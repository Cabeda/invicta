# STCP 701 | Areosa verification and all-day retest

10 December 2026 · Native SUMO 1.28.0 · Frozen STCP timetable of 28 October 2026

**The first intervention worth costing is a timing change at installation 177.** The new evidence confirms where to request the controller programme and which crossings the model needs to represent. The simulation still needs measured turning proportions and actual phase and clearance times before a timing can be recommended for the street. The retest did not establish a package that keeps every trip on time all day and meets the safety and service gates.

## What we verified

- **Traffic.** Porto measured 520 inbound and 21 outbound passenger-car equivalents from 07:45 to 08:45 and 399 inbound and 43 outbound from 17:15 to 18:15 in the June 2024 survey campaign. The figures are directional totals. Gondomar's original Areosa mobility study has an identified contract, and its report and count appendices were unavailable from the public record. The public Porto traffic broker contained 126 latest observations. The nearest geocoded one was about 1.8 km from the junction and dated August 2021. These records leave the turn split and most of the day unmeasured. [Porto PMUS table 15](https://mobilidade.cm-porto.pt/files/uploads/cms/PMUS%20Diagnostico.pdf#page=135) · [Porto public traffic feed](https://broker.fiware.urbanplatform.portodigital.pt/v2/entities?type=TrafficFlowObserved&limit=1000) · [Source verification](sources.md)
- **Signals.** Twenty-four equipment points near the junction identify Porto installation **177**. The asset export has no phase, detector or clearance times. Gondomar's signed 2026 plan corroborates the opposite-direction public transport lane. The street's operating timings and movement-to-signal mapping remain unverified. In this retest, 13 and 25 seconds are modelled protected-green minima. [Porto signal inventory](https://dadosabertos.cm-porto.pt/pt_PT/dataset/sistema-de-gestao-de-trafego-semaforos) · [Gondomar sign plan](https://www.cm-gondomar.pt/wp-content/uploads/2026/08/2026.08.04-Edital-Rua-Dom-Afonso-Henriques-e-envolventes-Rio-Tinto.pdf#page=3)
- **Zebras.** DGT's 2025 orthophotos show one stripe band across Rua Dom Afonso Henriques at each audited site. SUMO had drawn two offset crossings at each. The sensitivity retains the closer alignment in each case and keeps pedestrian priority. It gives the same single path to both walking directions. The north crossing's visible painted span is about 11.5 m, compared with SUMO's 6.4 m crossing. The south's visible span is about 5.2 m, with shadows near the kerbs. The model still needs surveyed crossing endpoints, approach sight lines and verification of any connection to rail or road signals. [Crossing coordinates and orthophotos](sources.md#rua-dom-afonso-henriques-zebras)

## Full-day simulation

On the one-crossing layout, all four bus-only controls retained **127 trips, 6,024 recorded stop calls and 714 timetable checks** per run. All checks met the target and there were zero collisions. The target allows no early departures at designated times and at most 60 seconds late. With traffic, a full pass also requires all vehicle and person requests to complete and zero recorded collisions. [Bus-only results](bus-only.json)

Every traffic comparison keeps the published timetable and the same ordinary routes, trip requests and walking requests for its demand profile and seed. The two PMUS count windows cover one hour of each commute period. The wider assessment scores 07:00–09:00 and 16:00–19:00, with **524** checks across two runs. The count-hour assessment scores **210**. Other hours and the share of turns are inherited from the earlier model or varied explicitly. The off-peak programme sensitivity switches between the 13-second and 25-second minima at a cycle boundary, after the final all-red phase. It keeps existing modelled amber and all-red intervals. [SUMO programme switching](https://sumo.dlr.de/docs/Simulation/Traffic_Lights.html#defining-program-switch-times-and-procedure)

**44 further complete traffic simulations. Zero full-day passes.** The comparison below uses the one-crossing layout and the two matched primary runs. The imported turn assignment sent about 98% of added demand to one movement. The two 50/50 cases test how much the result depends on that assumption.

| Operating option | Resources to cost | Count hours | Wider commute windows | Full-day late | Collisions | Unfinished people |
|---|---|---:|---:|---:|---:|---:|
| Imported timing, ordinary boarding | 0 new changes | 193/210 | 494/524 | 87 | 4 | 1 |
| Areosa 25 s | 1 timing change | 210/210 | 522/524 | 41 | 4 | 2 |
| Areosa 25 s at commute times, 13 s otherwise | 1 timing change | 209/210 | 519/524 | 46 | 7 | 2 |
| Areosa 25 s and final-bus holds | 1 timing change, 2 holds | 210/210 | 522/524 | 41 | 4 | 0 |
| Areosa 25 s and bounded Combatentes priority | 2 controllers | 210/210 | 522/524 | 43 | 2 | 1 |
| Areosa 25 s and faster boarding | 1 timing change, boarding | 209/210 | 522/524 | 15 | 5 | 2 |
| Areosa 25 s, basic priority, boarding and holds | 2 controllers, boarding, 2 holds | 209/210 | 522/524 | 18 | 5 | 0 |
| Areosa 25 s, bounded Combatentes priority, boarding and holds | 2 controllers, boarding, 2 holds | 210/210 | 524/524 | 10 | 4 | 0 |
| Areosa 25 s, corridor priority, boarding and holds | 22 controllers used, boarding, 2 holds | 210/210 | 524/524 | 9 | 6 | 0 |
| Corridor package and extra 05:35 bus | 22 controllers used, boarding, 2 holds, 1 daily working | 210/210 | 524/524 | 5 | 5 | 0 |
| Areosa only, 50/50 turn split | 1 timing change | 189/210 | 476/524 | 157 | 3 | 2 |
| Combatentes package, 50/50 turn split | 2 controllers, boarding, 2 holds | 189/210 | 478/524 | 122 | 8 | 0 |

**Lowest-resource option that passed both full commute windows in the primary runs.** The two-controller package leaves Areosa at a 25-second protected minimum, gives the 701 bounded advance priority at Combatentes, assumes boarding improves from 1.8 to 0.6 seconds per passenger and holds the last services at Crespo and Coriscos. It preserves modelled phase order and clearances. Across four runs with the inherited turn split it passed **420/420 timetable checks during the count hours and 1,047/1,048 in the wider commute windows**. The wider-window miss was 63 seconds late at Marquês at 07:03. There were **16 full-day late checks, 11 simulated collisions and two unfinished passengers** across the four runs. Its two 50/50 tests passed only **478/524** wider-window checks.

The one-controller option moved about **475–494 UVLE inbound in the morning and 395–396 in the evening** in the primary runs, against 520 and 399 observed. Outbound it carried about **9 and 12–13**, below the observed 21 and 43. The slower off-peak setting gave no overall punctuality or safety improvement in the matched runs. The two last-bus holds restored both missed passenger journeys in the timing-only pair without adding a bus. The two-controller package cut average modelled ordinary journey time including insertion wait by roughly 231–240 seconds versus the imported timing. Average walking time changed by at most 0.06 seconds. These averages describe the simulated requests. They leave opposing-approach queues and the crossing conflicts to verify.

The network audit exposed a duplicate in the model. Keeping one crossing did not eliminate conflicts. With one crossing and the 25-second timing, all four collisions in the primary pair involved pedestrians at one of the two audited zebras. The corridor package with an extra 05:35 bus left **five late checks and five collisions** in its two runs. Lower-impact timing and boarding trials are therefore the first comparison to refresh after acquiring field evidence. There is no sufficient full-day option to price or approve yet.

## Minimum-cost path to a qualifying trial

1. **Acquire the existing records first.** Request the five hours of raw PMUS observations and the current installation 177 programme, including the movement diagram, pedestrian clearances and any detector data. Request the original turning-count appendices under Gondomar contract **2496811**. If the records cannot establish a current turn split, measure 15-minute turn-by-class volumes and queues on a typical weekday and retain a separate day for validation. A dated, ready-to-send request covers the named authorities and both crossing locations. [Data request in Portuguese](pedido-dados.pt.md)
2. **Cost the one-controller change and retest it with measured demand.** Ask which settings can be changed through the existing controller. The first budget is staff time for field measurement, programming review and pilot monitoring, with zero new lane metres and zero extra bus workings. Use the actual crossing lengths and stop positions to resolve the simulated conflicts. Confirm the smallest protected turn allocation that carries both directions, then check all-day punctuality, queues and pedestrian delay on the held-out day.
3. **Target any remaining delay before adding service.** Compare boarding observations from the 05:55 Ermesinde call and the Areosa–Marquês approach, including the last inbound trips. Test a targeted adjustment where observed dwell or signal waiting explains the misses. Cost confirmed changes to dispatch, boarding and equipment before comparing with the recurring cost of the 05:35 extra bus. Keep the two last-bus holds in the comparison where they protect confirmed access. Local labour, equipment and operating rates are required for a euro estimate.

## Reproduce or replace the observations

The report's Traffic panel validates replacement count CSVs. The same compiler can be used for other STCP lines with their own network and reviewed station mapping. Use the standard Areosa mapping for the inherited turn split and the 50/50 mapping for the sensitivity. A measured turn matrix can replace those weights after the lanes and movements have been checked. The crossing alignment in these tests requires the network hashes in the files linked below.

```sh
.venv/bin/python prototypes/line-701/full/peak_followup.py \
  v18-lookahead400-combined-s17 .cache/new-areosa/one-controller-s17 \
  --variant count-capacity-only --areosa-turn-seconds 25 \
  --zebra-priority --single-crossing --fixed-routes \
  --traffic-counts docs/research/701-counted-traffic/traffic-counts.csv \
  --traffic-sites docs/research/701-areosa-verification/traffic-sites-single.json

.venv/bin/python prototypes/traffic_proposal.py .cache/new-areosa .cache/new-areosa/results.json \
  --line 701 --assessment-window 07:00-09:00 --assessment-window 16:00-19:00
```

[Station mapping](traffic-sites-single.json) · [50/50 sensitivity mapping](traffic-sites-single-turn-sensitivity.json) · [Verified run ledger](results.json)
