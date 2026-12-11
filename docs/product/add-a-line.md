# Add a simulated line

The [STCP network workflow](network-portfolio.md) starts with the dated roster and the shared change register. Use it to attach evidence and coordinate changes before publishing a line proposal.

The public page and both renderers are shared. Line-specific acquisition, timetable matching and native study preparation remain adapters; another line needs real prepared data rather than a copied demonstration.

1. Prepare a native study with explicit directions, scheduled trips including short services, matched road geometry, source hashes, baseline and candidate demand cases. Publish the current data contract (`meta.route`, `native_directions`, `replay_manifest`, `replay_assets`, geometry, colors and sources). Keep relative asset URLs valid from the public site root.
2. Put the study's public files in `prototypes/costa-cabral/proposal/lines/<line-id>/`, using names and namespaces distinct from existing studies. Prepared native scene/captures use the same `invicta.native-replay.v1` contract. Both directions use the same scene origin.
3. Create a registration JSON following an entry in `web/lines.json`: unique ID, operator, PT/EN name and description, root-relative data/reference/report paths, official source URL, study-specific evidence download paths, localized case labels/policy description and optional service-model capability. Runtime coverage, observation dates, sampling and dwell descriptions derive from the selected study; they are not copied from 701. Only the current 701 adapter supplies the separate passenger/berth analysis; use `serviceModel:false` for another line until its own operational model is provided.
4. Run `node scripts/register-line.mjs /absolute/path/registration.json`. It rejects duplicate identities and mismatched prepared data. The build copies the validated registry; the page selector and share links use the line ID.
5. Run `npm run build`, `npm run prepare:deploy`, `npm run check` and `npm run test:browser`. Review sources, access assumptions, failure cases and bilingual explanations before pushing and deploying.

The minimum-change decision ranks only fully tested packages meeting the declared punctuality and access constraints. It does not promise a global optimum or execute SUMO inside a visitor's browser. Additional packages must be natively run and bound to their own demand/source evidence before inclusion. Costs need measured quantities and local rates.

The current published static files retain their historical directory for URL and dataset compatibility. New application/domain modules live in `web/`; `docs/ARCHITECTURE.md` describes the remaining adapter boundaries.

## Prepare a line from STCP GTFS

Use the published [STCP GTFS feed](https://dadosabertos.cm-porto.pt/dataset/horarios-paragens-e-rotas-stcp) that covers the study date. The intake command works from feed identifiers and geometry, independent of municipality.

```sh
.venv/bin/python prototypes/gtfs_line.py /path/to/stcp.zip 500 2026-07-08 .cache/line-500
```

The output includes the feed hash, exact service date and timezone, all active trips and their ordered calls, distinct directions and stop patterns, original shapes, and geographic bounds. It also writes a one-day GTFS ZIP for tools such as SUMO's [GTFS importer](https://eclipse.dev/sumo/docs/Tutorials/GTFS.html). The same command was verified on the official feed for lines 500, 601, 701 and 702, including coastal and airport routes.

Pass `--check-network /path/to/area.net.xml` to report missing stop and shape coverage. Use `--map-network /path/to/area.net.xml` to check coverage and produce `native-draft.json` with connected routes and the original timetable calls. On the existing 701 network, line 702 mapped all 122 trips and 4,362 stop calls across four patterns. The coverage check identified why lines 500 and 601 need a different OSM area. [Intake and coverage results](../research/701-counted-traffic/line-intake.json)

1. Use the shape and stop bounds to acquire a complete OSM network with a buffer for queues, alternative routes and surrounding traffic. Reuse an existing network only after auditing route and count station coverage. Import and review each pattern, including branches and short workings.
2. Check the mapped geometry against the GTFS paths. Require each official trip and stop call to survive the native mapping, including service after midnight. Run the line's signal-enabled bus-only timetable control before adding traffic.
3. Reuse the [traffic count CSV format](../research/701-counted-traffic/traffic-counts.csv) and [mapping format](../research/701-counted-traffic/traffic-sites.json). Give each directional count station the correct lane and position on the new network and bind the mapping to its hash. The shared `prototypes/traffic_counts.py` compiler checks incoming observations, records any explicitly modelled turn shares and measures simulated traffic through the station. A count constrains the mapped road section. Use other counts and AVL data to validate traffic and bus speeds in the rest of the study footprint.
4. Define candidates in terms of actual controller resources, operating hours and changes to street allocation. Retain the same requested demand and original timetable in each comparison. Promote only packages passing all acceptance gates on the measured workload and its validation matrix.

The GTFS intake, traffic count compiler and input panel are reusable now. Native route and berth review, demand outside measured locations and approval of individual interventions remain part of onboarding each line. The extra Areosa control and specific final-stop holds in the 701 study apply to that line only.
