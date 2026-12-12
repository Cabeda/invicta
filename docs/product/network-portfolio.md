# STCP network proposals

The network catalogue lists **71 bus lines and 5,632 scheduled trips** on Wednesday 28 October 2026. All 71 bus line IDs also appeared in STCP's directory on 11 December. The directory additionally lists three tram lines, outside this bus study. Use the same GTFS service date across joint runs. The November feed covers 26 October to 26 November and reproduces all 127 native 701 trip times and stop sequences for the selected date. [Official GTFS snapshot](https://dadosabertos.cm-porto.pt/dataset/71490e40-9e19-11f1-84ed-6abdb6d5cf34/resource/94ad1662-e033-4ccf-b63c-8806f124c3dc/download/gtfs_feed.zip) · [STCP line directory](https://stcp.pt/pt/linhas)

## First paired results

The [16-line 701 follow-up](../research/701-full-transit/report.md) extends this screen to every scheduled visit sharing a stop ID with the 701. The shared timetable rule holds early buses at each continuing stop. The [early arrival analysis](../research/701-full-transit/holding.md) measures the waits and screens shared stopping locations for an off-lane berth.

Line 702 maps **125 trips, 4,593 stop calls and four patterns** onto the existing 701 native network. The routes overlap on **300 directed road edges and 56 stop IDs**. The joint input compiler shares those 56 berths and checks each lane and position before merging. It stopped on the disagreement at **Travagem TVG4**. The imported outbound finish is on Rua Simões Lopes and the inbound start is on Rua Elias Garcia. The same GTFS stop code covers both. The screening below explicitly uses provisional separate arrival and departure berths. Confirm both berth locations and the terminal manoeuvre with the operator before adopting the geometry. [STCP Travagem stop timetable](https://www.stcp.pt/fotos/horarios/702/volta/702_volta_tvg4.pdf#page=1) · [Valongo terminal proposal](https://www.cm-valongo.pt/uploads/document/file/2574/1615-RelPropostas_V0.pdf#page=121)

| Signal-enabled bus-only screening | 701 on time | 702 on time | Trips completed | Collisions |
| --- | ---: | ---: | ---: | ---: |
| Imported signal programme | 708/714 | 621/621 | 252/252 | 0 |
| Registered Areosa 25-second protected-green change | 709/714 | 621/621 | 252/252 | 0 |

The two runs use seed 17 and identical network and vehicle request bytes. They allow up to and including **60 seconds of lateness**, and require designated departures at or after their published time. These screens apply no background traffic, passenger demand or other intervention. The 701 had passed 714/714 on its own. In the joint control, its first two failures appeared at Areosa Mercado around 19:00, with departures 252 and 317 seconds late. The timing change helps one check downstream and those two delays remain. Diagnose the two interleaved bus movements and any shared stopping lane before changing boarding, adding a bus or increasing protected green. Measured turning counts and the real signal programme for installation 177 remain needed for the traffic workload. [Paired screening evidence](../../studies/stcp/screening-imported.json) · [Areosa timing evidence](../../studies/stcp/screening-areosa.json) · [Areosa data request](../research/701-areosa-verification/pedido-dados.pt.md)

## Add a line or a change

1. Use [the line intake](add-a-line.md) for timetable and network geometry. A catalogue entry already exists for each STCP bus line. Add preparation evidence in `studies/stcp/plan.json` when the exact dated feed has been mapped. Keep berth reviews and timetable tests in the line's evidence.
2. Register each physical asset once, using its controlling authority and inventory ID. Each change claims its asset for an explicit half-open interval of Lisbon service-day seconds. Reuse an existing change ID whenever two lines need the same setting. The compiler counts it once and names both beneficiaries. Two different change IDs on the same asset at overlapping times flag a conflict. An engineer must agree a single setting before the changes can be combined.
3. Bind a line proposal to its exact change definitions and verified native case IDs. The catalogue displays the local results. A passing local case cannot qualify a joint plan. Use `master-study.json` to inspect the full roster, shared changes and outstanding line evidence. The master has no regional network or joint result yet. The code only applies the registered Areosa timing action in the two-line screening adapter.
4. Build and verify with `npm run build:network` and `python3 prototypes/stcp_portfolio.py --check`. Neither command starts SUMO. The website reads the same generated data as the planner.

## Keep iteration small

- Start with `python3 prototypes/stcp_portfolio.py --line 701` or `--line 702`. Each command prints one small record from the generated catalogue.
- Review an existing ledger or regenerate the network page when the evidence is unchanged. For fresh results, repeat `--case DIRECTORY_NAME` on `prototypes/traffic_proposal.py` to verify just the selected native output directories into a separate ledger. Omit `--case` for the whole matrix. Keep native logs in the trial folders and inspect the first affected checkpoint before launching another bundle of runs.
- Use a controlled run without traffic to isolate geometry, then compare paired demand and seeds. Advance from 701/702 to the next overlapping routes before building one regional network. Disjoint stand-alone inputs cannot be added together when they share road demand, fleet blocks or signal resources.

### Reproduce the two-line timing screen

Prepare the 702 from the pinned GTFS and the corrected 701 network using `gtfs_line.py --map-network`. Then run the compiled policy on the same verified signals-on 701 bus-only folder. Omit `--master` and `--change` for its matched control. Use a fresh output folder for each run.

```sh
.venv/bin/python prototypes/joint_bus_control.py \
  .cache/areosa-verification/bus-only/bus-only-single-s17 701 \
  .cache/stcp-portfolio/new-joint-areosa .cache/stcp-portfolio/702/native-draft.json \
  --split-terminal TVG4 \
  --master prototypes/costa-cabral/proposal/network/master-study.json \
  --change areosa-protected-turn-25s
```

The [Porto traffic baseline audit](../research/701-areosa-verification/porto-traffic-baseline.md) links the 22-site peak count CSV and explains which inputs are needed to reproduce queues before comparing bus lanes or measures to reduce car trips.

The full master will need one pinned regional network, reviewed physical signal/lane/berth mappings, one shared demand definition per traffic case and exact dated supply for all active lines. Use a full native day for morning and evening peaks, early and late trips, and overnight service. Grade each line and the network on the same run. Require zero missing, early or more-than-60-seconds-late checks, complete service and zero collisions. Review delay on other lines and approaches and shared vehicle availability before comparing measured intervention and operating costs.

## Compare the active shared proposals

The current corridor package uses the union of changes sponsored by all lines under `joint_proposals` in the central plan. The earlier five-change 701 candidate is marked historical. A new line candidate is included in the union unless explicitly marked historical. A stop change uses a canonical physical GTFS stop ID. The compiler joins it to all lines serving that stop on the inventory date. A corridor-wide operating rule reaches every member. A supported simulation requires all registered members, applies every compatible selected change once, and rejects unsupported actions or overlapping claims. The network page identifies direct users and shows measured outcomes for every simulated line, including indirect effects. Passing a stand-alone screen does not qualify the corridor.

Use the 16-line command above with `--shared-plan prototypes/costa-cabral/proposal/network/master-study.json`, the full dated supply and matched traffic. Remove individual intervention overrides. The runner checks the source plan and records its shared signature and applied IDs. Moving to a different feed requires regenerating the stop-user index with the inventory. Changed definitions, membership or conflicting claims invalidate the displayed joint comparison until it is rerun. Road users without a common stop need a verified road-asset mapping before registering a shared road intervention.

The first package has a departure floor at each continuing stop and one shared off-lane space at AFEI2. The registered timetable lists 5M, 701, 702, 703 and 704 there. The 701, 702 and 703 operate simultaneously in the 16-line model. Only corridor sections of the 703 are modeled, with synthetic boundaries scored on the event in scope. This study leaves the Sonhos detour unmodeled. The citywide master is pending.

Generate the published stop-level comparison from hash-checked inputs with `prototypes/corridor_comparison.py --master MASTER --base BASE --base-line 701 --supply SUPPLY --gtfs GTFS --start TIMING_POINTS_RUN --wait ALL_STOP_RUN --package REGISTERED_RUN --repeats REPEAT_RUN_DIR --output studies/stcp/corridor-comparison.json`. Bind the resulting file hash under `corridor_evidence` and rebuild the network. The three seeds test the same generated demand day. Performance trade-offs are distinct from incompatible physical claims.
