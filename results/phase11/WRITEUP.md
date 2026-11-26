# Phase 11 write-up: online prediction during routing, and levers other than ordering

Phase 11 asked two questions:
1. Can a model tell, **while Dr. CU 2.0 is routing**, which ripped-up nets will keep failing?
2. Does knowing those nets, even perfectly, give the router a better result through a lever other than ordering?

**Answers.**
1. **Yes, modestly.** Routing-time inputs improve prediction significantly over the best pre-routing model, on both
   labels. The GBDT remains the best model.
2. **No.** With the true list of critical nets, neither lever (extra guide margin, extra rip-up iterations) beats a
   random list of the same size. A router-only idea that came out of the oracle runs did not generalize to 20 designs.

All criteria were written into [PLAN.md](PLAN.md) before the corresponding runs.

## Why Phase 11

Phases 1–10 predicted, from pre-routing inputs only, which nets the router reroutes in RRR iterations 1 and 2
(`y_persist12`).
- The best model, a GBDT with neighbour statistics, reached P@K 0.463, against 0.416 for sorting nets by size.
- Tuned GNNs and a graph transformer were all significantly worse than that GBDT (Phase 10).
- Using critical nets to change the order of routing did not help, even with the true list (Phases 6, 8, 9).

Phase 11 therefore changed three things at once:
- **A:** labels closer to final quality;
- **B:** inputs available at routing time;
- **C:** levers that give critical nets more resources, rather than an earlier slot in the order.

## A. Labels

Built by `scripts/p11_labels.py`; details in [LABELS.md](LABELS.md).

| Label | Definition | Main facts |
|---|---|---|
| `y_drv` | Net named in a violation of the baseline's Innovus `verify_drc` report | 16 of 20 designs have ≥ 100 positives. 39 % of positives are also `y_persist12`. Size sort P@K 0.21. |
| `y_detour` | Top 10 % of routed wirelength / pin HPWL, per pin-count bucket | Barely overlaps `y_persist12` (4 %). Size sort ranks it at chance (0.106 vs base rate 0.10). |
| `y_in2` | Online: among nets ripped up at iteration 1, still ripped up at iteration 2 | 457 k nets in the set over 10 ISPD-19 designs, 36–83 % positive |
| `y_unres` | Online: among the same nets, still violating after the last RRR iteration | 20–27 % positive on most designs |

`y_drv` became the oracle list for part C. `y_detour` was not modelled; it is the remaining offline task.

## B. Online prediction with routing-time inputs

**Router hook.** A read-only hook in `src_p11` (default-off flag `-dumpNetVioFile`) writes, for each iteration:
- the rip-up set, with each net's violation cost;
- the nets still violating at the end;
- the iteration-0 routed geometry.

All 20 hooked runs produced a solution DEF byte-identical to the baseline ([dump_bitidentity.txt](dump_bitidentity.txt)).

**Routing-time features** (`scripts/p11_routefeat.py`), all known at the start of iteration 1:
- the net's own iteration-0 outcome: violation cost, violating edges, routed wirelength and vias, detour ratio;
- its guide-overlap neighbours that were also ripped up: count, fraction, area-weighted fraction, their violation cost;
- G-cell maps rebuilt from the routed wires;
- within-set percentiles of all of these.

**Conflict-graph features** (`scripts/p11_conflict.py`). A second read-only hook (`-dumpVioEdgesFile`) lists every
violating routing edge with its type. Each edge is matched to the other nets' wires and vias within one pitch, giving
a net-to-net conflict graph. Per net, the features are:
- edge counts by type;
- conflict degree;
- partners' violation cost and size;
- the share of violation cost on wrong-way or partnerless edges.

**Protocol.** Unchanged from Phase 10:
- leave-one-family-out over the 6 ISPD-19 families;
- 24-trial Optuna tuning on the training families only, then 3 seeds;
- paired Poisson bootstrap, B = 200.

### Results, `y_in2` (family-macro P@K)

| Model | P@K [95 %] | Δ vs pre-routing GBDT | Families better |
|---|---|---|---|
| size alone | 0.635 | −0.008 | 2/6 |
| own violation cost alone | 0.641 | −0.001 | 3/6 |
| GBDT, pre-routing inputs (reference) | 0.642 [0.632, 0.651] | — | — |
| **GBDT, pre-routing + routing-time** | **0.673** [0.663, 0.682] | **+0.031** [+0.025, +0.038] | 5/6 |
| GBDT, routing-time only | 0.675 | +0.033 | 5/6 |
| **GBDT, pre + routing-time + conflict graph** | **0.679** [0.669, 0.686] | +0.037 | 5/6 |
| GATv2, routing-time inputs | 0.666 | +0.024 | 5/6 |
| GraphSAGE, routing-time inputs | 0.665 | +0.023 | 5/6 |
| GCN, routing-time inputs | 0.663 | +0.021 | 5/6 |
| MLP, routing-time inputs | 0.658 | +0.016 | 5/6 |

Compared with the routing-time GBDT (0.673) on the same bootstrap replicates:
- conflict-graph features add **+0.005** [+0.001, +0.010] (5/6 families): small, but the interval excludes 0;
- every neural model is significantly worse: GATv2 −0.007, GraphSAGE −0.009, GCN −0.010, MLP −0.015.

### Results, `y_unres` (family-macro P@K)

| Model | P@K | Δ vs pre-routing GBDT | Families better |
|---|---|---|---|
| size alone | 0.478 | +0.001 | 3/6 |
| own violation cost alone | 0.522 | +0.046 | 4/6 |
| GBDT, pre-routing (reference) | 0.477 | — | — |
| **GBDT, pre-routing + routing-time** | **0.533** | **+0.056** [+0.044, +0.069] | 5/6 |
| GBDT, pre + routing-time + conflict graph | 0.532 | +0.056 | 5/6 |

### What B shows

- **The criterion is met for both labels:** the interval excludes 0 and 5 of 6 families improve.
- **The gain is small in absolute terms.** For `y_unres`, the net's own violation cost alone gets most of it
  (0.522 of 0.533).
- **The GBDT is still the best learner.** Message passing on the guide-overlap graph does not beat it, as in
  Phase 10.
- **The conflict graph adds little.** It helps `y_in2` slightly and does nothing for `y_unres`. On the large ISPD-19
  designs, about 60 % of violating edges have no partner net and are not pin or obstacle edges; most are wrong-way
  edges. Many violations are not net-to-net conflicts that a graph would capture.

## C. Oracle stage: does knowing the critical nets help?

The rule in PLAN.md: test each lever with the **true** list first. Only if the oracle clearly beats random lists is a
predicted list worth running.

**Two levers**, added to `src_p11` behind default-off flags:
- **L1, guide margin.** Listed nets get k extra pitches of guide expansion in iteration 0 (k = 2, 4).
- **L2, extra RRR effort.** Two extra RRR iterations after the normal four, rerouting only listed nets that still
  violate.

**Arms** (4 dev designs × 10 arms, official Innovus score):

| Arm | Lever | Net list |
|---|---|---|
| g2_drv, g4_drv | L1 | oracle (`y_drv`) |
| g2_rs1/2, g4_rs1/2 | L1 | size-matched random, 2 seeds |
| x2_drv | L2 | oracle (`y_drv`) |
| x2_ru1/2 | L2 | random nets drawn from the baseline's unresolved nets, as many as oracle ∩ unresolved |
| x2_all | L2 | every violating net |

**Go criterion:** the oracle beats the baseline on ≥ 3/4 designs, beats both random lists on ≥ 3/4, and its mean gain
over random exceeds the spread between the two random lists. For L2 it must also beat x2_all, or match it at lower cost.

| Lever | Oracle < baseline | Oracle < both random | Mean gain vs random | Random spread | Verdict |
|---|---|---|---|---|---|
| L1 k = 2 | 3/4 | 2/4 | +0.24 % | 0.17 % | **NO-GO** |
| L1 k = 4 | 3/4 | 2/4 | +0.06 % | 0.62 % | **NO-GO** |
| L2 n = 2 | 4/4 | 3/4 | −0.06 % | 0.35 % | **NO-GO** |

- All 40 solutions are valid. Five runs killed by the memory watchdog were rerun; the killed runs are kept as
  `*_FAILED_watchdog`.
- **L1:** the oracle is not consistently better than random nets of the same size.
- **L2:** the oracle beats x2_all on 4/4 designs (+0.36 %) with less vertex-work on all 4. But random lists drawn from
  the unresolved nets do just as well. The useful information is "nets that are still unresolved", which the router
  already knows; the Innovus DRC list adds nothing.
- **No predicted-list runs were made**, as the rule requires.

## D. Router-only follow-up: freeze the extra-iteration set

C suggested a heuristic that needs no prediction: restrict the extra iterations to the nets that are violating when
the normal four iterations end. It was implemented as `-extraRrrFreeze 1` (`src_p11d`; with the flag off the output is
byte-identical) and tested on all 20 designs against x2_all.

**Success criterion:** x2_frz better than x2_all on ≥ 14 of 20 designs, and mean relative change < 0.

| Designs | Frozen better | Frozen worse | Identical | Mean change | Sign test p |
|---|---|---|---|---|---|
| All 20 | 8 | 6 | 6 | −0.105 % | 0.79 |
| 16 not used to find the idea | 5 | 6 | 5 | −0.018 % | 1.00 |
| 4 dev designs | 3 | 0 | 1 | −0.454 % | 0.25 |

- **Criterion not met.** On the 16 clean designs the result is a coin flip. The C observation came mostly from
  ispd19_test4 (−1.28 %) and ispd18_test10 (−0.47 %).
- **Identical scores** mean no net became newly violating during the extra iterations, so freezing changed nothing.
- **Small saving, no quality gain.** Where freezing differs, it needs 0.3–3.9 % less vertex-work, with no consistent
  quality change.
- **Extra iterations alone help.** x2_all improves the score by 1.3–3.6 % on the large ISPD-19 designs (ispd19_test4,
  6, 9, 10). That is a larger `rrrIterLimit`, an existing knob, not a contribution.
- All 60 solutions are valid. Ten runs broken by a /home disk-full window (not caused by these runs) were rerun; the
  broken runs are kept as `*_FAILED_diskfull`.

## Conclusions

1. **Routing-time inputs help prediction:** +0.031 P@K for `y_in2` and +0.056 for `y_unres`. Most of that gain is in
   the net's own violation cost, which is a simple signal.
2. **Graph learning still does not beat a GBDT on hand-built features.** This holds at routing time as it did before
   routing, and conflict-graph features add only +0.005.
3. **Knowing the critical nets does not improve Dr. CU's result** through guide margin or extra rip-up effort. Together
   with Phases 6–9 (ordering, skipping, in-round priority), no lever tested has turned perfect knowledge into better
   routing than a random or rule-based control.
4. **The bottleneck is the lever, not the predictor.** Improving the predictor further would not change point 3,
   because the oracle itself does not help.

## Limitations

- **Small dev set.** C used 4 dev designs. D extended the one positive signal to 20 designs, and it did not hold.
- **One router.** All results are for Dr. CU 2.0 in its shipped configuration; other routers may expose levers where
  critical-net knowledge matters.
- **Few families.** Prediction results cover 6 ISPD-19 families. Bootstrap intervals cover net sampling, not family
  variation.
- **Deterministic quantities only.** Conclusions use the official Innovus score and router vertex-work. Wall-clock
  times on the shared machine were not used.

## Files

| What | Where |
|---|---|
| Plan and fixed criteria | [PLAN.md](PLAN.md) |
| Labels | [LABELS.md](LABELS.md), `label_stats.csv` |
| Online prediction | [B_y_in2.md](B_y_in2.md), [B_y_unres.md](B_y_unres.md), `*_per_design.csv`, `*_boot_family*.csv` |
| Oracle levers | [C_oracle.md](C_oracle.md), `C_oracle.csv` |
| Frozen extra iterations | [D_freeze.md](D_freeze.md), `D_freeze.csv` |
| Router patches | `drcu_p11.patch` (dump hook + levers), `drcu_p11c_conflict.patch`, `drcu_p11d_freeze.patch` |
| Model definitions | [../../ARCHITECTURES.md](../../ARCHITECTURES.md), section 6 |
