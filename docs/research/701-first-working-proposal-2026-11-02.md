# First working 701 proposal — 2 November 2026

A complete native SUMO run now meets the agreed operational timetable target with simulated traffic, passengers and walkers. It is a concrete concept for urbanist review. **Only one of four tested seeds passes every gate; the package is not robustly qualified or field validated.**

## What works in the reference case

The frozen official 28 October 2026 reference retains all 127 published workings and 6,024 served calls in both directions. The additional 05:35 inbound working adds 56 calls, rather than replacing a published service. All 6,080 operating calls are present in native stop output, including explicitly skipped on-demand calls.

The operational rule is no early departures at designated timing points and at most 60 seconds late. The terminal measure is arrival; other designated checkpoints use departure. This is the project's explicit criterion, not an STCP contractual standard. Ordinary API/interpolated stop times are not treated as independently exact published timing points.

| Reference comparison, seed 17 | Starting package | Candidate |
|---|---:|---:|
| Published trips completed | 127/127 | 127/127 |
| Origins within target | 127/127 | 127/127 |
| Terminals within target | 125/127 | 127/127 |
| Timing checks within target | 708/714 | 714/714 |
| Early departures / missing timing checks | 0 / 0 | 0 / 0 |
| Recorded collisions | 0 | 0 |

The candidate completes all 4,107 other vehicle journeys, 6,172 passenger journeys and 3,042 walking journeys. Capacity remains 70 and the buses retain native 12 m dimensions and original driving parameters. Strict exact-second checking still finds 18 late timing events (126/127 exact starts and 123/127 exact terminal arrivals); a strict zero-lateness claim would be false.

## Declared proposal

- Advance traffic-light priority: bus detection up to 400 m before the junction and green extension capped at 30 seconds, with early-green logic retaining the frozen programme's phase order, minimum service and clearance intervals.
- One additional inbound departure at 05:35, copied from the official 05:45 working with all served calls shifted ten minutes earlier. It consumes 35.5 observed vehicle-minutes, excluding deadheading, turnaround, driver allocation and depot travel. It is not proof that exactly one extra physical bus is sufficient.
- Faster boarding, assumed at 0.6 seconds per passenger through multiple doors/prevalidated tickets. This needs operator validation; it is not observed STCP throughput.
- Zero new static lane restrictions in this package. The selected model is V18; the separately tested additional Combatentes permissive stage (V19) is **not** part of the selected package.

The paired starting package already has the same faster boarding assumption and basic 120 m / 10 s traffic-light priority. This is a controlled comparison between two concept packages, not a measured before/after of today's Porto traffic. All physical vehicle/person requests and the published timetable are identical within the pair; eligibility to board the added service changes explicitly. Mean simulated journey differences are -0.147 s for other vehicles, +0.036 s for walkers and -1.523 s for passengers including waiting. These small averages do not establish neighbourhood or doorway-to-doorway impacts.

## Repeat results: same candidate, different seeds

| Seed | Origins within target | Terminals within target | Checks over 60 s | Collisions | People completed | All gates |
|---|---:|---:|---:|---:|---:|---|
| 17 | 127/127 | 127/127 | 0 | 0 | 9214/9214 | Pass |
| 29 | 127/127 | 127/127 | 0 | 2 | 9183/9185 | Fail |
| 41 | 127/127 | 125/127 | 4 | 1 | 9271/9271 | Fail |
| 53 | 127/127 | 127/127 | 2 | 0 | 9257/9258 | Fail |

All four cases retain all 127 published buses and all 6,080 operating calls. Seed 29 misses two passenger completions and records two collisions; seed 41 has four late timing events and a collision; seed 53 has two late timing events and one unfinished passenger journey. These are disqualifications, not excluded outliers. Four empty-network prerequisites with working signals also pass the operational timetable checks; that establishes a model prerequisite, not traffic robustness.

## Model corrections and rejected alternatives

The outbound Codiceira road sequence previously took a different street from the official shape. V18 uses the source-supported -1124001683 road sequence and binds COD3 to frozen OSM platform 6143667230 v6. The strict stop footprint spans a 6.62 m road fragment plus 5.38 m of its route-compatible predecessor. A separate native meeting test completes 50 opposing vehicles and 25 actual 20-second COD3 stop services with no collision. The front-door placement remains an explicit approximation requiring site review.

Those source corrections apply identically to comparison and candidate. They are not counted as a proposed street benefit. Signal plans remain inferred; source locations do not supply official cycle coordination.

Twenty-one full-day trials are retained, including failed packages: basic priority, an added static Combatentes release window, longer-range detection, and six extra workings. The larger-service alternative left passengers unfinished, and the extra static signal window did not outperform the selected V18 case. The record supports a sufficient reference-case candidate; it does not prove a globally minimal change or cost.

## Share and reproduce

- Public review page: https://invicta.cabeda.dev/701-proposal/?lang=pt (English switch available).
- Machine-readable counts and conditions: `prototypes/line-701/urbanist/report.json`, indexed by `report-index.json` SHA-256.
- Full raw native evidence, models, frozen implementations and all failed trials: [study.json](701-first-working-proposal-2026-11-02/study.json), with compressed content-addressed objects.
- Native service replay windows: 06:50–07:10 around Combatentes. Both starting and candidate recordings are recreated from their frozen full-trial inputs/controllers. All completed native stop events before each cutoff match the corresponding parent execution (485 starting / 546 candidate). The bounded visuals do not replace full-day results.
- Shared links preserve language, map direction, candidate/starting package, 2D/3D, selected actor, recorded frame and report identity. A stale report or mismatched replay parent is rejected visibly.

Run `npm run build`, `npm run prepare:deploy`, `npm run check` and `npm run test:browser`. To inspect the archived cases, use `load_trial(study_path, trial_id)` and the shared `run_diagnostics.execution_acceptance` evaluator. It verifies hashes, full-day coverage, timetable checks, complete served-call multiplicity, every vehicle/person request, normal signal control, zero collisions and zero unroutable requests.

## Next decision for the urbanist

Review whether 400 m detection/30 s extension is appropriate at each junction, validate the 70-person capacity and 0.6 s boarding assumption, and cost/roster the 05:35 service. Diagnose the three failed repetitions from their native collisions and first added-delay intervals before expanding demand or claiming network reliability. Traffic uses 10% of a synthetic catalogue, 0.05 passengers/minute per generated stop process and 0.02 crossing persons/minute; that catalogue fraction is not a measured percentage of actual Porto traffic. Other bus lines, shared vehicle blocks, measured signal plans and observed passenger volumes are not calibrated here.
