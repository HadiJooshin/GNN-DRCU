# Predicting routing-critical nets in Dr. CU 2.0: results and analysis, Phases 0–11

This is the short version; the full report with every table and the detailed analysis is
[PROJECT_REPORT.md](PROJECT_REPORT.md). This file collects every phase's question, setup, result and analysis, together with the structure of every model
used, for presentations. Each phase ends with a **Takeaway** line that can serve as a slide headline. The detailed
reports are linked in the file index at the end.

## The project in one slide

- **Question.** Can machine learning, and graph neural networks in particular, predict which nets a detailed router
  will struggle with? And does that prediction make the router faster or better?
- **Router.** Dr. CU 2.0, an academic detailed router. It routes every net once (iteration 0), then runs rip-up and
  reroute (RRR) rounds on nets that still violate design rules.
- **Answer, prediction.** Yes, but modestly.
  - **Before routing:** a GBDT with simple neighbourhood statistics reaches P@K 0.463 on ISPD-19, against 0.416 for
    sorting nets by size.
  - **During routing:** routing-time inputs raise P@K to 0.673–0.679 on the online task.
  - **GNNs and a graph transformer**, even tuned with the same budget, never beat the GBDT.
- **Answer, use.** No. Seven different ways of using the critical-net list inside the router were tested, most of them
  with the **true** list (an oracle). None improved routing quality or the work/quality trade-off beyond a random or
  rule-based control.
- **Main lesson.** The limit is the lever, not the predictor: in Dr. CU, knowing the critical nets in advance does not
  translate into better routing.

## 1. Common setup

### Router and benchmarks
- **Benchmarks:** 20 designs from the ISPD-2018 and ISPD-2019 detailed-routing contests (ispd18_test1–10,
  ispd19_test1–10); 4.18 M nets in total.
- **Determinism:** Dr. CU is deterministic, so a rerun gives a byte-identical solution. Differences between runs
  therefore come from the change being tested, not noise. Random-list controls measure the effect of changing *some*
  net set of the same size.
- **Router changes:** every router change is behind a flag that defaults to off. With the flag off, each modified
  binary was checked to reproduce the baseline solution byte-for-byte.

### Labels (what is predicted)

| Label | Meaning | Used in |
|---|---|---|
| `y_persist12` (main) | Net rerouted in both RRR iteration 1 and iteration 2 | Phases 1–10 |
| `y_any` | Rerouted at least once | Phase 5 |
| `y_resolved` | Rerouted, but fixed before the last round | Phase 5 |
| `y_drv` | Named in an Innovus DRC violation of the final solution | Phase 11 (oracle list) |
| `y_detour` | Top 10 % routed wirelength / pin HPWL | Phase 11 (analysed only) |
| `y_in2`, `y_unres` | Online: among nets ripped up at iteration 1, still ripped up at iteration 2 / still violating at the end | Phase 11 |

### Netlist families and evaluation protocol
- **Families.** Several benchmarks share a netlist: exact copies, renamed copies, and ISPD-19 test7–10 contain
  replicated copies of ispd18_test7. Matching nets and pin lists grouped the designs into **8 netlist families**:
  F1{18_1, 19_1}, F2{18_2, 18_3}, F3{18_4, 18_5, 19_2}, F4{18_6}, F5{18_7–10, 19_6–10}, F6{19_3}, F7{19_4}, F8{19_5}.
- **Split.** Every result is **leave-one-family-out within one contest**: 6 folds for ISPD-19 (main protocol,
  `lofo19`) and 4 for ISPD-18. A model is never tested on a netlist family it saw during training or tuning. A random
  split would leak copies of the test netlist into training.
- **Metric.** P@K: precision of the top-K ranked nets, where K is the design's number of positives. It is averaged over
  the designs in a family, then over families (family-macro). PR-AUC is also reported. Accuracy is not used, because
  positive rates are 0.2–13 %.
- **Intervals.** 95 % intervals come from a paired Poisson bootstrap over nets within each design (B = 200, the same
  weights for every model), averaged over 3 training seeds. Family-to-family spread is reported separately as
  "families better".
- **Fixed criteria.** From Phase 8 on, success and kill criteria were written down before the runs.
- **Routing quality.**
  - **Phases 6–8:** Dr. CU's built-in score estimate.
  - **Phases 9 and 11:** the official ISPD Innovus evaluation.
  - **Runtime proxy:** **vertex-work**, the summed `estimatedNumOfVertices` over all maze-routing calls, which is
    deterministic.
  - **Wall-clock time was never used for conclusions**, because the machine was shared.

### Inputs (all available before routing unless stated)

| Set | # | Contents |
|---|---|---|
| base (`both+dens`) | 68 | Per-net size and shape: estimated maze vertices (`est_vertices`, the router's own size estimate), guide strips/area/bbox, per-layer guide area, pin count/HPWL/spread/access, local guide-overlap density. Each feature raw and as a within-design percentile |
| neighbour statistics (`nbr`) | 11 | Mean/max of neighbours' size and area percentiles over 1 and 2 hops, overlap ratios, degree percentile |
| G-cell (`gc`) | 36 | Congestion on a 15-pitch grid built from all guides and pins (Phase 10) |
| routing-time | 31 | Iteration-0 outcome of the net and its neighbours, G-cell maps from routed wires (Phase 11) |
| conflict graph | 23 | Net-to-net violation graph at iteration 1: 19 raw + 4 within-set percentiles (Phase 11) |

**Graph.** Nets are connected when their global-routing guides overlap on the same metal layer. The edge attribute is
the overlap area. The graph has 495 M directed edges and is block-diagonal per design.

## 2. Model structures

Full definitions, with enough detail to reproduce them, are in [ARCHITECTURES.md](../ARCHITECTURES.md). The selected
hyperparameters and parameter counts per fold are in [phase10/SELECTED_CONFIGS.md](phase10/SELECTED_CONFIGS.md).

### Baselines and per-net models

| Model | Structure | Phase |
|---|---|---|
| Size sort | Rank by `est_vertices`, the order the router itself schedules by | all |
| Best single feature | Best of 34 features, either sign (optimistic) | 2 |
| Logistic regression | Linear model on the base features; full-batch L-BFGS | 2–3 |
| **GBDT (LightGBM)** | Gradient-boosted decision trees. Default: lr 0.05, 63 leaves, min_child 200, colsample 0.8, subsample 0.8, λ 1, 400 trees, design-balanced weights. Phase 10–11: tuned (lr 0.01–0.2, 15–255 leaves, 100–1200 trees, …) | 2–11 |
| GBDT residual | GBDT whose output is added to logit(`est_vertices` percentile), so it learns a correction to size sort | 4–10 |
| MLP (Phase 3) | 3 hidden layers 256-256-128, GELU, dropout 0.1, AdamW 2e-3 with cosine decay, 4000 steps × 4096 | 3 |

### Graph neural networks, Phase 4 (simple)

```
h0 = GELU(Linear(x))  →  L layers h' = GELU(MSG(h))  (L = 1 or 2, H = 128)  →  Linear head
```
- **Message functions:** MLP (no neighbour term), GraphSAGE (mean), GCN (degree-normalised), GAT (4 heads, no edge
  features).
- **Variants:** plain, or residual over size.
- **Training:** sampled neighbours (fanout 10).
- **Inference:** exact, on the full graph.

### Graph neural networks and transformer, Phase 10–11 (tuned, all share one skeleton)

```
h0  = GELU(Linear(d_in, H)(x))                                   encoder
h_l = h_{l-1} + Dropout(GELU(MSG_l(Norm(h_{l-1}))))  l = 1..L     pre-norm residual blocks
z   = h_L  or  concat(h0..h_L)                                   jumping knowledge (tuned)
y   = Linear(GELU(Linear(Norm(z))))  [+ size logit if residual]  head
```

| Model | Message function MSG(h)_i |
|---|---|
| MLP | W_s h_i (no graph; same depth, width and head) |
| GraphSAGE (mean) | W_s h_i + W_n · mean_{j∈N(i)} h_j |
| GraphSAGE (area-weighted) | W_s h_i + W_n · Σ_j a_ij h_j / Σ_j a_ij (a = overlap area) |
| GCN | W(h_i/d̃_i + Σ_j h_j/√(d̃_i d̃_j)), self-loop, symmetric normalisation |
| GATv2 + edge features | 4-head attention; score aᵀ LeakyReLU(W_s h_i + W_n h_j + W_e f_ij), f_ij = log overlap area and overlap/own area |
| Hop-token graph transformer (NAGphormer-style) | Each net gets tokens [x, Mx, …, M^K x] (+ area-weighted hops); Transformer encoder over its own tokens; attention readout; optional SGFormer-style linear global attention over all nets of the design |

**Training (all neural models):**
- **Batches:** design-balanced, 1,024 seed nets per step.
- **Neighbourhoods:** sampled during training, exact at inference.
- **Loss:** BCE, or BCE + pairwise ranking loss.
- **Optimiser:** AdamW with warm-up and cosine decay; checkpoint chosen by AP on a 5 % hold-out.

**Search space and tuning.** One search space covers every model:
- hidden 64–512, 1–4 layers, LayerNorm, jumping knowledge, fanout;
- learning rate, weight decay, dropout, steps;
- residual over size, neighbour statistics as inputs, loss.

Tuning is identical for every model, the GBDT included: Optuna TPE with 24 trials, scored on an inner split of the
*training* families, then retrained with 3 seeds.

**Phase 11 neural inputs.** The same architectures, using base + routing-time features + a rip-up-set flag. Messages
pass over the full guide-overlap graph; the loss and the scores use rip-up-set nets only.

## 3. Phase by phase

### Phase 0–1: infrastructure and dataset
- **Router hooks.** A read-only pin-dump hook was added to Dr. CU. Its output was verified byte-identical to the
  baseline (census, guides, solution DEF).
- **Guide-overlap graph builder.** Written in C++ with an R-tree and OpenMP, and checked against brute force: 0
  mismatches on 10,574 pairs.
- **Dataset.** 20 router runs and a dataset of 4.18 M nets and 183.5 K `y_persist12` positives.
- **ISPD-18 differs from ISPD-19.**
  - **ISPD-19:** size sort reaches P@K 0.18–0.55.
  - **ISPD-18:** size sort is near useless (0.004–0.04).
  - **Why:** persistent ISPD-18 nets are I/O and macro-pin nets with huge guides and upper-layer pins. They make up
    30 % of positives vs 0.3 % of all nets.
- **Netlist families** were found (section 1). F5 alone holds 3.39 M of the 4.18 M nets.
- **Ceiling.** The RRR work that a perfect predictor could address, meaning nets that are rerouted but resolve before
  the last round, is 2.5–28 % of vertex-work per design.

**Takeaway:** the data contain hidden netlist copies, and the two contests behave differently, so the protocol must
split by family and keep the contests separate.

### Phase 2: classical baselines (leave-one-family-out, both contests mixed)

| Model | ISPD-18 P@K | ISPD-19 P@K |
|---|---|---|
| Size sort | 0.048 | **0.396** |
| Best single feature | 0.152 | 0.328 |
| Logistic regression | 0.223 | 0.385 |
| GBDT | 0.373 | 0.326 |
| GBDT + design features | **0.391** | 0.381 |

- **ISPD-19:** size sort matches the best learned model.
- **ISPD-18:** the GBDT is far better than size sort. The gain comes from macro-pin-heavy designs.
- **Training on one contest and testing on the other fails** in both directions.

**Takeaway:** the router's own size estimate is a strong baseline on ISPD-19; the models must beat it, not random
ranking.

### Phase 3: percentile features, per-contest training, MLP

Two changes: within-design percentile features, and training on one contest only (`lofo19`, `lofo18`).

| | ISPD-19 P@K | ISPD-18 P@K |
|---|---|---|
| Size sort | 0.396 | 0.048 |
| GBDT, percentiles + density, contest-only | **0.408** | 0.403 |
| MLP (256-256-128), same inputs | 0.388 | **0.405** |

- **Per-contest training was the larger fix.** The GBDT on ISPD-19 rose from 0.326 to 0.390.
- **On F5 (the large designs), the GBDT ties size sort:** it has essentially learned size sort.
- **The raw-feature MLP breaks on F5** (0.15 vs 0.34): it extrapolates in scale where trees saturate. Percentile
  features reduce the problem.

**Takeaway:** a per-net MLP does not beat a GBDT; scale-free (percentile) features matter for unseen large designs.

### Phase 4: graph neural networks vs GBDT controls (ISPD-19, family-macro P@K)

| Model | P@K [95 %] | Δ vs size sort | Families better |
|---|---|---|---|
| Size sort | 0.416 [0.405, 0.429] | — | — |
| GBDT | 0.433 | +0.016 | 5/6 |
| GBDT residual | 0.448 | +0.031 | 5/6 |
| **GBDT + nbr stats, residual** | **0.461** [0.448, 0.472] | **+0.045** | **6/6** |
| MLP residual | 0.439 | +0.023 | 4/6 |
| **GraphSAGE residual** (best GNN) | 0.451 [0.439, 0.462] | +0.034 | 4/6 |
| GAT residual | 0.445 | +0.029 | 5/6 |
| GCN residual | 0.424 | +0.008 | 4/6 |

- **ISPD-19:** the best GNN beats size sort but stays below the GBDT that is given 1- and 2-hop neighbour statistics.
  The GNN's gain is explained by two things a GBDT can also use: the residual-over-size formulation and neighbourhood
  information.
- **ISPD-18:** the plain MLP is best (0.351), GraphSAGE adds nothing (0.347), and the residual formulation hurts,
  because size carries no signal there.
- **Only the GBDTs beat size sort on F5;** every neural model is below it there.

**Takeaway:** message passing does not beat a per-net GBDT given simple neighbourhood statistics.

### Phase 5: ablations, importances, other labels
- **Aggregation variants for GraphSAGE.** The area-weighted mean is best (0.458) but still below the GBDT (0.461).
  Top-k neighbour truncation hurts F5 badly. Depth 2 vs 1 changes results by at most 0.011.
- **GBDT neighbour ablation:**
  - no neighbour statistics: 0.448;
  - 1-hop only: 0.458;
  - all: 0.461;
  - all, minus the density features: 0.443.

  2-hop statistics add nothing, size- and area-based statistics are interchangeable, and **overlap density matters
  most**.
- **Importances.** ISPD-19: size percentile (17 % of gain), metal-3 guide area (9 %). ISPD-18: pin spread (17 %) and
  pin HPWL (12 %); size is not in the top 12.
- **Other labels:** `y_any` follows the same ranking (best 0.507). `y_resolved` is hard for every model (≈ 0.29).

**Takeaway:** the useful graph information is local, one hop of overlap density, and a hand-built feature captures it.

### Phase 6: does the predicted list help the router? (iteration-0 levers)

Designs ispd19_test3, 4, 5 and 9; K = number of positives. Lists: model top-K, oracle, and 3 random lists of the same
size.

| Lever | Result |
|---|---|
| D5: route the top-K nets first in iteration 0 | Model list: Δ vertex-work −0.6 to +0.6 %, Δ score −0.4 to +0.15 %. Never better than random lists on work; better than all random lists on score on test3 and test5 only; the **oracle list itself never improves both work and score** |
| D6: warm-start the history cost from guide-based maps | Worse on every design and list, including the true labels: +0.7 to +41 % work |

**Takeaway:** at iteration 0, neither existing intervention turns the critical-net list into a faster or better run.

### Phase 7: skip rerouting predicted-hopeless nets (runtime lever)
- **New flags:** skip the reroutes of listed nets from round R on, or cap the reroutes per net.
- **Why it could matter:** nets rerouted in every round take 29–48 % of vertex-work.
- **Effect on work:** skipping cuts vertex-work by 19–45 %.
- **Effect on score:** **score gets worse on every design, for every list, including the oracle.**
- **Against rules without prediction:** "one fewer RRR round" or "cap 1 reroute per net" give an equal or better
  work/score trade-off. The model's list is 90 % the same nets as size sort on test9.

**Takeaway:** prediction does not buy a better runtime/quality trade-off than simple rules.

### Phase 8: route critical nets first within each RRR round
- **New flags:** each round's violating nets are split into a priority set, routed first (or last), and the rest.
- **Sets tested:** oracle variants, the GBDT list, size, online signals, and random subsets.
- **Result:** no set improves work and score together on more than one design.
  - The oracle is worse on test3 (+1.4 % score) and test5 (+0.6 %).
  - It is better on test4 (−1.6 %), but at +5.4 % work.
  - Online signals are worse than random.

**Takeaway:** reordering inside RRR rounds is not a usable lever in Dr. CU, with any set.

### Phase 9: oracle critical-first on all 20 designs, official Innovus score
- **Arms:** the true `y_persist12` nets routed first, against a random list of the same size; 60 valid solutions.
- **13 of 20 designs:** both are within ±0.1 % of the baseline.
- **Elsewhere:** the oracle and random move together:
  - ispd18_test10: −1.42 % / −1.16 %;
  - ispd19_test4: oracle +1.24 % (worse), random −0.91 %.

**Takeaway:** even perfect knowledge of the critical nets does not improve routing through ordering.

### Phase 10: tuned GNNs and a graph transformer vs a tuned GBDT (ISPD-19)

Every model got the same 24-trial Optuna budget and nested protocol. The criterion, fixed beforehand: a neural model
must beat the tuned GBDT on the same inputs, with the interval above 0 and ≥ 4/6 families better.

| Model | P@K | Δ vs matched tuned GBDT (0.450) | Families better |
|---|---|---|---|
| **Tuned GBDT base+nbr (best)** | **0.463** [0.451, 0.474] | — | — |
| GATv2 + edge features | 0.432 | −0.019 [−0.025, −0.012] | 2/6 |
| MLP | 0.429 | −0.021 | 2/6 |
| Hop-token transformer | 0.425 | −0.025 | 1/6 |
| GraphSAGE (mean) | 0.423 | −0.027 | 2/6 |
| GCN | 0.415 | −0.035 | 1/6 |
| GraphSAGE (area-weighted) | 0.398 | −0.052 | 1/6 |
| Size sort | 0.416 | | |

- **Kill criterion met.** Every neural model is *significantly worse* than the GBDT.
- **Tuning the GBDT adds nothing:** tuned 0.463 vs untuned 0.462. The limit is the information in the inputs, not the
  learner.
- **The best GNN is no better than the MLP** (0.432 vs 0.429): the graph adds nothing beyond the per-net features.
- **G-cell congestion features hurt** (0.463 → 0.450): they do not transfer across families.

**Takeaway:** with a fair, equal tuning budget, GNNs and graph transformers lose to a GBDT on this task.

### Phase 11: online prediction during routing, and new levers

Full write-up: [phase11/WRITEUP.md](phase11/WRITEUP.md).

**B, online prediction** (rip-up set at iteration 1, ISPD-19, family-macro P@K):

| Model | `y_in2` | `y_unres` |
|---|---|---|
| Size alone | 0.635 | 0.478 |
| Own violation cost alone | 0.641 | 0.522 |
| GBDT, pre-routing inputs (reference) | 0.642 | 0.477 |
| **GBDT + routing-time inputs** | **0.673** (+0.031, 5/6) | **0.533** (+0.056, 5/6) |
| GBDT + routing-time + conflict graph | **0.679** (+0.005 more) | 0.532 |
| GATv2 / GraphSAGE / GCN / MLP, routing-time | 0.666 / 0.665 / 0.663 / 0.658 (all significantly below the GBDT) | — |

**C, oracle levers** (4 dev designs, Innovus score; the oracle is the true DRC-violating nets):

| Lever | Result |
|---|---|
| L1: k = 2 or 4 extra pitches of guide margin for listed nets | Oracle beats both random lists on only 2/4 designs → NO-GO |
| L2: 2 extra RRR iterations for listed nets | Oracle beats extra iterations on all nets (4/4, +0.36 %), but random unresolved nets do as well → NO-GO |

**D, router-only follow-up** (20 designs): freezing the extra-iteration set to the nets still violating gives 8
better / 6 worse / 6 identical (needed 14 better; p = 0.79). Criterion not met. Extra RRR iterations alone help the
large ISPD-19 designs by 1.3–3.6 %, which is just the existing iteration-limit knob.

**Takeaway:** routing-time inputs help prediction, but even the oracle cannot turn critical-net knowledge into better
routing through these levers.

## 4. Cross-phase analysis

**Prediction.**
1. **Net size dominates on ISPD-19.** `est_vertices` alone gets 0.416; the best pre-routing model gets 0.463, a gain of
   +0.047 that holds on 6/6 families. On ISPD-18, size carries no signal, and pin geometry (macro and I/O pins) is what
   matters.
2. **The GBDT wins every comparison:** before routing, during routing, untuned or tuned. The best GNN is always 0.01–0.03
   below it, and never better than an MLP by a meaningful margin.
3. **Why the graph adds little.** The useful neighbourhood signal is local and simple: one hop of overlap density.
   One-hop statistics capture it, and 2-hop, attention and global attention add nothing. Neural models also generalise
   worse to unseen families (F5, F7, F8).
4. **Routing-time information helps more than model capacity.** Moving from pre-routing to routing-time inputs gains
   +0.03 to +0.06. No architecture change in Phases 4–10 gained more than +0.015 over the matched baseline.

**Use in the router.**
5. **No lever worked.** Seven were tested:
   - iteration-0 ordering;
   - history-cost warm start;
   - skipping reroutes;
   - in-round priority;
   - oracle ordering on all 20 designs;
   - guide margin;
   - extra RRR effort.

   None beat a random or rule-based control with the oracle list. When the oracle cannot help, a better predictor
   cannot help either.
6. **Why, briefly.** Dr. CU already handles critical nets adaptively: its history costs and RRR loop react to
   violations as they appear. Where extra effort pays off, it pays off for any violating net, and "still violating"
   is information the router already has.
7. **Positive by-products:**
   - a family-aware evaluation protocol;
   - byte-identical instrumentation hooks;
   - online-prediction features;
   - evidence that extra RRR iterations help the large ISPD-19 designs.

## 5. Limitations

- **Few families.** 6 ISPD-19 and 4 ISPD-18 netlist families. Bootstrap intervals cover net sampling, not family
  variation; family spread is reported as "families better".
- **One router.** All results are for Dr. CU 2.0 in its shipped configuration. Other routers may expose levers where
  critical-net knowledge matters.
- **Small router-experiment sets.** Phases 6–8 used 3–4 designs and Phase 11 C used 4. The two positive-looking signals
  were each checked on all 20 designs (Phases 9 and 11 D) and did not hold.
- **Score estimates.** Phases 6–8 used the router's built-in score estimate; Phases 9 and 11 used the official Innovus
  evaluation.

## 6. Suggested presentation outline

1. Problem and motivation: detailed routing, RRR, why critical nets matter (Phase 0 ceiling: 2.5–28 % of work).
2. Data and protocol: 20 designs, netlist families, leave-one-family-out, P@K, paired bootstrap.
3. Models: the GBDT, the MLP, the GNN skeleton, the transformer (section 2).
4. Prediction results: Phase 4 table, then Phase 10 (fair tuning) → the GBDT wins.
5. Why the graph doesn't help: Phase 5 ablations and importances.
6. Online prediction: Phase 11 B (+0.031 / +0.056).
7. Using predictions in the router: Phases 6–9 and 11 C/D. The oracle doesn't help → the lever is the bottleneck.
8. Conclusions and limitations.

Existing figures: [figures/fig1_family_pak.png](figures/fig1_family_pak.png) (family-macro P@K, Phase 4),
[figures/fig2_family_delta.png](figures/fig2_family_delta.png) (per-family Δ vs size sort),
[figures/fig3_gbdt_importance.png](figures/fig3_gbdt_importance.png) (GBDT importances).

## 7. File index

| Phase | Report |
|---|---|
| 0–1 | [../INVENTORY.md](../INVENTORY.md), [../DATASET.md](../DATASET.md), [dataset/checkpoint1_summary.md](dataset/checkpoint1_summary.md), [dataset/netlist_families.md](dataset/netlist_families.md), [ceiling.md](ceiling.md), [diag/pin_access.md](diag/pin_access.md) |
| 2 | [phase2/REPORT.md](phase2/REPORT.md) |
| 3 | [phase3/REPORT.md](phase3/REPORT.md) |
| 4 | [phase4/REPORT.md](phase4/REPORT.md) |
| 5 | [phase5/REPORT.md](phase5/REPORT.md), [FINAL_SUMMARY.md](FINAL_SUMMARY.md) (Phases 1–5) |
| 6 | [phase6/SUMMARY.md](phase6/SUMMARY.md), [phase6/REPORT.md](phase6/REPORT.md) |
| 7 | [phase7/SUMMARY.md](phase7/SUMMARY.md), [phase7/REPORT.md](phase7/REPORT.md) |
| 8 | [phase8/PLAN.md](phase8/PLAN.md), [phase8/REPORT.md](phase8/REPORT.md) |
| 9 | [phase9/REPORT.md](phase9/REPORT.md) |
| 10 | [phase10/PLAN.md](phase10/PLAN.md), [phase10/REPORT.md](phase10/REPORT.md), [phase10/SELECTED_CONFIGS.md](phase10/SELECTED_CONFIGS.md) |
| 11 | [phase11/WRITEUP.md](phase11/WRITEUP.md), [phase11/PLAN.md](phase11/PLAN.md), B/C/D reports in [phase11/](phase11/) |
| Models | [../ARCHITECTURES.md](../ARCHITECTURES.md) |
| Running log | [../LOG.md](../LOG.md) |
