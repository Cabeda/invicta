# Invicta

The application explains bus-reliability proposals, compares their evidence and plays the same native traffic trajectories in 2D and 3D. Public goals, simulated outcomes and field validation remain distinct.

Application modules live in `web/`; registered studies are listed in `web/lines.json`. See [adding a line](docs/product/add-a-line.md), the [production specification](docs/product/production-spec.md) and [retrospective](docs/product/retro-2026-10-29.md).

When changing the experiment workflow or investigating slow preparation, read the [simulation-loop retrospective](docs/product/simulation-loop-retro-2026-10-29.md). It identifies the missing model audit, diagnostic and search interfaces and the measured spatial-index dependency issue.

The first audit/diagnosis slice is now available through `prototypes/line-701/full/investigate.py`: audit a model, diagnose one frozen execution, reproduce a bounded prefix or inspect saved state without advancing traffic. See [the commands](prototypes/line-701/full/README.md#investigate-before-another-priority-search-run), [recorded results](docs/research/701-investigation-results-2026-10-30.md) and [bus reliability research](docs/research/bus-reliability-best-practices-2026-10-30.md). A first complete traffic case now meets the agreed one-minute timetable target. The [urbanist proposal](https://invicta.cabeda.dev/701-proposal/?lang=pt) shows its source-bound 2D/3D replay; [results and all repeats](docs/research/701-first-working-proposal-2026-11-02.md) make clear that only one of four candidate seeds passes every gate. Robustness and field validation remain unresolved.

Install development dependencies with `npm ci` and Python simulation dependencies with `python -m pip install -r requirements-simulation.txt` in your virtual environment. Use `npm run build`, `npm run prepare:deploy`, `npm run check` and `npm run test:browser` before publishing. CI uses the same pinned Python requirements and checks that the native spatial index loads; an existing `.venv` is used locally. CI runs these acceptance checks on pushes and pull requests.

[Live demo](https://invicta-dusky.vercel.app/?lang=pt#route) · [Open in 3D](https://invicta-dusky.vercel.app/?lang=pt&dimension=3d&camera=combatentes&view=compare#replay)

A bilingual, interactive Porto mobility demo: help buses meet their schedules while keeping everyday access workable for residents, shoppers and other travellers.

Switch between **2D traffic simulation** (animated vehicles and queues from above) and **3D inspection**, retaining the same direction, scenario and clock. Both views use the same verified SUMO trajectories and support baseline/proposal comparison and video export. Drag or use arrow keys to pan the 2D map; scroll or use + / − to zoom. The route and timetable explorer remains below the simulation.

Explore **the full 701 in both directions**, including Codiceira and Ermesinde, on an interactive street map. Each direction keeps its own selected section and trip. Shared links restore those selections, language, scenario and camera; the public summary expands into timetable and source detail. In 3D, camera movement defaults to **3×**, with **1× / 3× / 10×** controls and an additional **Shift boost**.

The native traffic study runs **the complete 701 in both directions in the same regional simulation**: 56 inbound stops, 54 outbound stops and all 127 scheduled workings, including short trips and service after midnight. Baseline and priority policies use identical requested demand. Full-day results are paired with a 16:50–18:20 native replay across the entire line, viewable in 2D or 3D. A separate inbound passenger/berth model explores dwell, capacity and bunching feedback.

**Exploratory prototype:** traffic, passenger demand, signals, dwell and recovery are uncalibrated. The short GPS sample does not establish recurring delays or causes. Connectivity checks need field verification. Both directions and regional road traffic are simulated with synthetic demand. Other bus routes and shared physical vehicle rotations are not modelled. The strict zero-lateness goal can be tested, but actual punctuality is not guaranteed.

## Open locally

```sh
python3 -m http.server 8765 --directory prototypes/costa-cabral/proposal
# http://127.0.0.1:8765/?lang=pt
```

Switch between Portuguese and English, select journeys and scenarios, export a policy or explanation, and record either replay view as WebM. Browser uploads stay in memory and are included only when you explicitly share or export the proposal. The earlier street study, films and metropolitan transition calculator are under `legacy.html`.

## Source and reproducibility

- [701 pilot and commands](prototypes/line-701/README.md)
- [Full traffic study and reproduction](prototypes/line-701/full/README.md)
- [Priority search: signals, crossings, boarding and every timetable checkpoint](prototypes/line-701/full/PRIORITY_SEARCH.md)
- [Official Porto/AMP signal and crossing open-data audit](docs/research/701-signals-crossings-open-data.md)
- [701 findings and limitations](prototypes/line-701/REPORT.md)
- [Architecture and validation](docs/ARCHITECTURE.md)
- [Official route and timetable research](docs/research/line-701-data-and-direction.md)
- [Outbound route, timetable matching and source dates](docs/research/line-701-outbound.md)
- [First checkpoint, route-matching corrections and public-data calibration audit](docs/research/701-first-checkpoint-audit.md)
- [Project objectives](docs/PROJECT_BRIEF.md)
- [Earlier Costa Cabral experiment](prototypes/costa-cabral/README.md)

SUMO owns vehicle movement. Website controls select precomputed runs; new combinations require a local native rerun. Inputs retain source URLs, timestamps and hashes. OSM, STCP, Porto Digital and third-party software retain their respective attribution and licence terms.

## Deploy on Vercel

From this repository's root:

```sh
vercel login
vercel link
node scripts/prepare-deployment.mjs
# Commit and push the updated site and deployment manifest first.
vercel deploy --prod --yes --scope jos-cabedas-projects --build-env INVICTA_ASSET_COMMIT="$(git rev-parse HEAD)"
```

[`vercel.json`](vercel.json) serves the checked-in `prototypes/costa-cabral/proposal` folder, with no install step, simulation job or server. The build restores large assets from the exact pushed public GitHub commit and checks their hashes. New proposals are generated locally, committed and deployed as static assets. Keep the asset folders and `vendor/` together. Compressed replay files are fetched and decompressed by the viewer; do not add a `Content-Encoding: gzip` header to those stored gzip payloads.

The live project is `invicta` in `jos-cabedas-projects`. It uses direct CLI deployment; pushing to GitHub does not automatically publish a new website version. See [deployment details](docs/DEPLOYMENT.md).

Vercel configuration reference: [project configuration](https://vercel.com/docs/project-configuration/vercel-json).
