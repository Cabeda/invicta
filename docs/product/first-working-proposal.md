# First working 701 proposal

Cabeda needs one clear, shareable proposal for an urbanist: show the buses, simulated traffic and a scenario that meets the published timetable. A concept-level simulation is sufficient; field calibration is not claimed.

## Acceptance

- Preserve the frozen official 127 workings in both directions and all 6,024 served calls. Evaluate the 714 designated timing events, with no early departure and at most 60 seconds late. Retain the exact-second result separately.
- Complete every requested bus, ordinary vehicle, passenger and walker in the declared workload. Any collision, missing call, unreleased demand or bounded execution disqualifies that simulation case.
- Correct source/geometry errors identically in the control and proposal. Do not count source correction as a demonstrated street benefit.
- Declare all changed signal, lane, boarding, service-supply and operating assumptions. Report additional services/resources explicitly if used. Do not alter driver physics or the timetable merely to obtain a pass.
- Use the same requested demand for paired comparisons. Added public transport supply is a declared proposal resource; passengers and ordinary requests cannot disappear.
- Show the conditions under which a proposal passes, and its sensitivity to traffic and random seed. A single passing simulation is a candidate, not a guarantee of real service reliability or proof of global minimum cost.
- Give the urbanist a simple summary, route/direction controls and source-bound 2D/3D traffic replay, followed by expandable assumptions, quantitative results, remaining uncertainties and implementation steps.

## Current implementation focus

The last deployed model takes the wrong outbound road sequence at Codiceira. First correct that route and bind COD3 to its frozen OSM platform, keeping road geometry, complete bus size and official times. Validate the continuous lane footprint and actual stop service before rerunning combined traffic and passengers. The first model correction uses a declared front-door approximation and is not a surveyed boarding location.
