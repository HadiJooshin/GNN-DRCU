# Phase 11 plan: routing-time inputs, labels that matter, and a use other than ordering

Starts after the Phase 10 runs (and the Phase 10 report) are finished. Approved by the user on 2026-11-22.

## Why

Phase 10 (preliminary): a tuned GBDT on size plus 1-hop neighbour aggregates (0.463 family-macro P@K, lofo19) is not beaten
by tuned GNNs or graph transformers. Size alone gives 0.416. Phase 9: an oracle critical-nets-first ordering gives no consistent
gain in the official Innovus score and is no better than random. Earlier router experiments with oracle inputs (D5 priority
nets, D6 history warm start, D7 overlap seed, D10 combined) gave at most ~0.2-0.3%.
The bottleneck is the information available before routing and the lever used, not the model. Three changes, in this order.

## A. Labels that matter (no new router runs)

Built from outputs that already exist for all 20 designs (`run/nn_v1/<d>/`, `run/nn_p9_eval/<d>/baseline/`):

| Label | Source | Notes |
|---|---|---|
| `y_drv` | Innovus `eval_eval.geo.rpt`, nets named in a violation (`of Net <name>`), baseline arm | Excludes cell-internal pin/blockage shorts, which no router can fix. Also `drv_count`, `drv_short_area` per net |
| `y_unresolved` | router's own end-of-RRR check (D8 `checkViolation`) | Needs the per-net dump in B (the D8 hook only prints a count) |
| `y_detour` | routed wirelength (`routedgeom.csv`) / guide-based estimate (iteration-0 guides), top decile per design | Also `detour_ratio` continuous |

Report the overlap of each label with `y_persist12` and size, and the per-design positive counts. A label with too few positives
on most designs (fewer than 100) is used only on the designs where it has enough.

## B. Routing-time inputs (one instrumented router run per design)

Dump-only router hook behind a default-off flag (`--dumpNetVioFile`): at the start of every RRR iteration >= 1 and after the
last one, write `iter, netIdx, vioCost, n_short, n_spacing, n_minarea, wl, n_via, out_of_guide` for every net that
`checkViolation` flags. No routing change: the routed output must be bit-identical to the baseline (checked by sha256 of the DEF).

Prediction task 1 (online, the setting where the router could act on it; extends Phase 7's finding that a pre-routing model
reaches AUC 0.74-0.76 for 'hopeless' among round-1 violators on test4/test5 but ~0.52 on test3/test9): at the start of iteration 1, among the nets in the
iteration-1 rip-up set, predict which will still be violating at iteration 2 (`y_persist12` restricted to that set; base rate
~30% on test5 instead of ~1%) and at the end (`y_unresolved`). Inputs: pre-routing features + iteration-0 outcome of the net
(vioCost and types, its iteration-0 wirelength/vias vs guide) + iteration-0 outcome of its guide-overlap neighbours (how many
are also in the rip-up set, their summed vioCost) + G-cell maps rebuilt from iteration-0 routed geometry instead of guides.
Baselines: vioCost alone, size alone, the Phase 10 pre-routing GBDT. Same protocol as Phases 4-10 (lofo19 primary, nested
tuning on training families, paired bootstrap, family-macro). GBDT first; a GNN only if GBDT shows the routing-time
inputs carry signal the pre-routing ones do not.

Prediction task 2 (offline): `y_drv` and `y_detour` from pre-routing inputs, to see whether a label that matters is more
predictable than `y_persist12`.

## C. A different use of the prediction (router change behind default-off flags; oracle first)

Each lever is tried first with an **oracle** net set (the real label from the baseline run) on 4 dev designs (ispd18_test5,
ispd18_test10, ispd19_test7, ispd19_test4) against a **random set of the same size** and the baseline. Official Innovus score,
all solutions must be valid. Go/no-go before any predicted set is used: if the oracle is not better than random by a margin
outside the run-to-run spread, the lever is dropped and that is reported.

1. **Extra guide margin** (`--extraGuideExpandFile`, `--extraGuideExpand k`, k in {2, 4}): listed nets get
   `defaultGuideExpand + k` pitches from iteration 0, i.e. the room they would otherwise only get after failing.
   Oracle set: `y_unresolved` / `y_drv` nets.
2. **Extra rip-up effort** (`--extraRrrIters n`, `--extraRrrNetsFile`): after the normal RRR iterations, up to n more
   iterations that reroute only listed nets still violating. Controls: the same n iterations on all violating nets (equivalent
   to `rrrIterLimit + n`, the cost ceiling) and on a random set of the same size.
3. ~~Effort saving~~ (dropped: Phase 7 already tested skipping reroutes for predicted-hopeless nets and an online reroute
   cap; both cut vertex-work 19-45 % but made the score worse on every design, including with the oracle list).

Already covered, not repeated: critical-first ordering at iteration 0 (Phases 6, 9, D5/D9), ordering within RRR rounds by
predicted, oracle or online signals (violation cost, failed earlier; Phase 8), history-cost warm start (D6, Phase 6),
guide-overlap seed (D7), skip/cap rerouting (Phase 7).

If a lever passes with the oracle, repeat it with the B predictor's set (lofo19 predictions, so every design's set comes from
a model that never saw its family), then on all 20 designs.

## Success / kill (fixed now)

- B succeeds if routing-time inputs beat the pre-routing GBDT on the online task with the paired 95% CI excluding 0 and >= 4 of 6
  families positive.
- C succeeds if a lever with the predicted set improves the official score on >= 14 of 20 designs vs baseline and beats the
  same-size random set on the mean, with all solutions valid.
- Otherwise report the negative result.

## Constraints

Router behaviour changes only behind default-off flags; dump hooks must leave output bit-identical. New runs in new directories
(`run/nn_p11/...`), never overwrite. Total threads <= 24, RAM gate before each router run (test9 peaks at ~48 GB). nice.
No conclusions from wall clock.

## C, oracle stage: concrete arms and go/no-go (fixed 2026-11-24, before any C run)

Binary build_p11 (flags off = baseline, verified). Dev designs ispd18_test5, ispd18_test10, ispd19_test7, ispd19_test4.
Baseline = the dataset run (byte-identical to the Phase 11 dump runs); its Innovus score is the Phase 9 baseline evaluation.
Net lists: scripts/p11c_inputs.py -> run/nn_p11/<d>/inputs_c/. Dr. CU is deterministic, so the spread between arms
comes from the net set; it is measured with two random sets (seeds 1, 2).

- L1 guide margin, k in {2, 4} (`-extraGuideExpandNetsFile <list> -extraGuideExpand k`, iteration 0 only):
  oracle = y_drv nets (baseline Innovus DRC report); controls rs1, rs2 = same number of non-oracle nets matched on
  est_vertices (20 within-design bins). 6 runs per design: g{k}_drv, g{k}_rs1, g{k}_rs2.
- L2 extra RRR, n = 2 (`-extraRrrIters 2 [-extraRrrNetsFile <list>]`): x2_all (no list = every violating net, the cost
  ceiling), x2_drv (oracle), x2_ru1, x2_ru2 (|y_drv & y_unres| nets drawn from the baseline's unresolved nets, i.e. the
  same number of nets the oracle list can act on). 4 runs per design.
Measured: official Innovus score (all solutions must be valid; DRVs, wirelength, vias), plus deterministic router
quantities (router score estimate, unresolved nets, vertex-work = sum of estimatedNumOfVertices over reroutes).

Go/no-go per lever and k (or n): GO only if the oracle arm (i) improves the Innovus score over the baseline on >= 3 of 4
dev designs and (ii) beats BOTH random arms on >= 3 of 4, and (iii) its mean relative gain over the mean of the two random
arms exceeds the mean relative |rs1 - rs2| (|ru1 - ru2|) spread. For L2 the oracle must additionally beat x2_all on score,
or match it within the random spread at lower vertex-work (otherwise the list adds nothing over plain extra iterations).
NO-GO -> the lever is dropped and reported; no predicted-set runs for it.

## D. Router-only follow-up: frozen extra-iteration set (fixed 2026-11-25, before any D run on the 20 designs)

From the C side observation. New default-off flag `-extraRrrFreeze 1` (src_p11d / build_p11d, patch
results/phase11/drcu_p11d_freeze.patch): with `-extraRrrIters n` and no net list, the extra iterations reroute only the
nets violating at the start of the first extra iteration. No prediction involved.
Checks on ispd18_test5 before the sweep: flags off byte-identical to the baseline DEF; `-extraRrrIters 2` without the
freeze byte-identical to the C run x2_all (build_p11).
Arms on all 20 designs: x2_all (`-extraRrrIters 2`), x2_frz (`-extraRrrIters 2 -extraRrrFreeze 1`); baseline = dataset
run (Phase 9 Innovus evaluation). Official Innovus score, all solutions valid.
Success: x2_frz better than x2_all on >= 14 of 20 designs AND mean relative score change vs x2_all < 0. Reported also:
two-sided sign test, x2_frz vs baseline, vertex-work. Otherwise the negative result is reported.
The 4 dev designs were used to find the effect, so the 16 other designs are reported separately as the clean test.
