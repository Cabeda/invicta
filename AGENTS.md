# Invicta

Start with `git status -sb` and the source for the task. Use `rtk git status`, `rtk git diff --stat` and `rtk gain` when RTK is installed. Use plain Git for exact patches, raw logs for failures and unfiltered data for numerical checks.

## Where to work

- 701 report — `prototypes/line-701/editorial/`. Start with `article.mjs` for composition, `mandate.mjs` for the opening and public action, and `article.css` for layout. Keep Portuguese (Portugal) and English in sync.
- Home page — `prototypes/line-701/pilot.template.html`. Network — `web/network/`.
- Evidence and calibration limits — `docs/research/701-areosa-verification/porto-traffic-baseline.md`. Check `prototypes/traffic_counts.py` for how counts enter the simulation. Keep measured counts, simulated outcomes and policy scenarios clearly labelled.
- Site assembly — `prototypes/line-701/build_site.py`. Regenerate the tracked output under `prototypes/costa-cabral/proposal/` with `npm run build` after source edits.

## Keep reads small

Use `rg -l 'term' web prototypes docs`, then `rg -n -M 180 'term' path`. For published files or archives hidden by `.rgignore`, pass the exact file or use `rg --no-ignore` on a narrow path. Query large JSON by key with Python or jq. Keep long logs in a temporary file and inspect the failing step or final summary.

Run `npm run check` for code, evidence and publication checks, plus `npm run test:browser` for UI changes. Use Python 3.12 with `requirements-simulation.txt` for the full check.
