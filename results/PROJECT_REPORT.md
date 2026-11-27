# Predicting routing-critical nets in Dr. CU 2.0, and testing whether the predictions help routing

**Full report: Phases 0–11 (October–November 2026)**

This report covers every phase of the project. For each one it gives the motivation, the exact method, the full result
tables and the analysis behind each conclusion. A short version for slides is in
[PROJECT_SUMMARY.md](PROJECT_SUMMARY.md). Each phase's original report, with every run and column, is linked in
section 12.

## Contents

1. Background and research questions
2. Results at a glance
3. Methodology common to all phases
4. Model structures
5. Prediction phases (0–5)
6. Router-use phases (6–9)
7. Fair-tuning comparison (Phase 10)
8. Online prediction and new levers (Phase 11)
9. Cross-phase analysis
10. Threats to validity
11. Conclusions and future work
12. File index

---

## 1. Background and research questions

### 1.1 Detailed routing and Dr. CU 2.0

Detailed routing turns the coarse route guides from global routing into exact wires and vias that obey the design
rules: no shorts, enough spacing, minimum area, and so on. Dr. CU 2.0 is a state-of-the-art academic detailed router,
and it ranked first in the ISPD-2019 contest. It works in iterations:

- **Iteration 0.** Every net is routed once by maze search inside its guide. Nets are scheduled by their estimated
  search size (`estimatedNumOfVertices`) and grouped into batches that run in parallel.
- **RRR iterations 1..R.** Nets that still have violations are ripped up and rerouted. Each round raises the cost of
  violations and adds a "history" cost to congested grid points. The shipped `Setting::adapt()` sets R by design size:
  4 rounds below 10 k nets, 2 rounds above 800 k nets, and 3 otherwise.
- **End of routing.** Violations still present after the last round remain in the solution and cost score.

Maze search is about 95 % of routing time. RRR rounds take 12–86 % of that maze time, depending on the design (Phase 0
ceiling table).

### 1.2 The idea

Some nets are rerouted over and over, and some never get fixed. If a model could identify them early (before routing,
or at the start of the RRR loop), the router could treat them differently. It could route them first, give them more
room, spend more effort on them, or stop wasting effort on them. That could make routing faster or improve the final
quality.

### 1.3 Research questions

- **RQ1, prediction.** Can these nets be predicted from information available before routing, on netlists the model
  has never seen?
- **RQ2, graph learning.** Does a graph neural network (GNN), which sees each net's neighbourhood in the guide-overlap
  graph, predict better than a per-net model?
- **RQ3, online prediction.** Does information available during routing (after iteration 0) predict better?
- **RQ4, use.** Can the router use the prediction, or even a perfect (oracle) list, to route faster or better?

---

## 2. Results at a glance

| RQ | Answer | Main evidence |
|---|---|---|
| RQ1 | **Yes, modestly** on ISPD-19; **yes, clearly** on ISPD-18 (size carries no signal there) | ISPD-19: best model P@K 0.463 vs size sort 0.416 (+0.047 [+0.040, +0.055], 6/6 families). ISPD-18: 0.34–0.35 vs 0.05 |
| RQ2 | **No** | Phase 4: best GNN 0.451 < GBDT with neighbour statistics 0.461. Phase 10, equal tuning budget: all six neural models significantly worse than the GBDT (−0.019 to −0.052) |
| RQ3 | **Yes** | Phase 11: +0.031 P@K (`y_in2`) and +0.056 (`y_unres`) over the best pre-routing model, 5/6 families |
| RQ4 | **No** | Seven levers tested (Phases 6–9, 11), most with the oracle list; none beats a random or rule-based control |

---

## 3. Methodology common to all phases

### 3.1 Benchmarks and baseline runs

- **Benchmarks.** The 20 designs of the ISPD-2018 and ISPD-2019 detailed-routing contests: ispd18_test1–10 and
  ispd19_test1–10.
- **Baseline runs.** Dr. CU 2.0 at 8 threads, default `-rrrIters 4`, shipped `adapt()` left in place.
- **Determinism.** Dr. CU is deterministic: rerunning a configuration gives a byte-identical solution and census.
  - Every difference between two runs is caused by the change, not by noise.
  - "Random list" controls therefore do not measure noise. They measure what happens when the same change is applied to
    an arbitrary net set of the same size. That is the right control for "is it the *right* nets that matter?".

| design | R | nets | y_persist12 % | y_any % | edges (M) | mean degree | size-sort P@K |
|---|---|---|---|---|---|---|---|
| ispd18_test1 | 4 | 3,152 | 0.41 | 2.5 | 0.16 | 98 | 0.000 |
| ispd18_test2 | 3 | 36,374 | 0.67 | 3.6 | 2.19 | 120 | 0.011 |
| ispd18_test3 | 3 | 36,576 | 1.80 | 5.0 | 2.18 | 119 | 0.017 |
| ispd18_test4 | 3 | 72,286 | 1.93 | 7.1 | 3.97 | 110 | 0.042 |
| ispd18_test5 | 3 | 72,258 | 0.93 | 3.2 | 3.69 | 102 | 0.004 |
| ispd18_test6 | 3 | 107,589 | 0.29 | 2.7 | 6.15 | 114 | 0.015 |
| ispd18_test7 | 3 | 179,703 | 0.81 | 3.3 | 9.74 | 108 | 0.016 |
| ispd18_test8 | 3 | 179,703 | 0.84 | 3.3 | 9.34 | 104 | 0.015 |
| ispd18_test9 | 3 | 178,858 | 0.24 | 2.3 | 9.04 | 101 | 0.026 |
| ispd18_test10 | 3 | 182,000 | 2.05 | 4.9 | 11.3 | 124 | 0.014 |
| ispd19_test1 | 4 | 3,152 | 12.8 | 27.3 | 0.12 | 78 | 0.547 |
| ispd19_test2 | 3 | 72,286 | 8.76 | 22.8 | 3.65 | 101 | 0.543 |
| ispd19_test3 | 4 | 8,638 | 4.83 | 14.4 | 0.32 | 73 | 0.183 |
| ispd19_test4 | 3 | 151,612 | 3.49 | 7.6 | 8.47 | 112 | 0.294 |
| ispd19_test5 | 3 | 29,416 | 2.72 | 3.4 | 1.12 | 76 | 0.277 |
| ispd19_test6 | 3 | 179,703 | 8.01 | 23.3 | 9.08 | 101 | 0.473 |
| ispd19_test7 | 3 | 358,560 | 5.44 | 15.4 | 25.4 | 142 | 0.330 |
| ispd19_test8 | 3 | 537,417 | 5.67 | 15.8 | 31.5 | 117 | 0.307 |
| ispd19_test9 | 2 | 895,074 | 5.45 | 15.5 | 52.1 | 116 | 0.343 |
| ispd19_test10 | 2 | 895,075 | 5.22 | 15.0 | 58.1 | 130 | 0.331 |

Total: 4.18 M nets and 247.7 M undirected edges (495 M directed). Peak memory of a baseline run: 49 GB (ispd19_test10).
Peak memory is why the large designs were always run one at a time.

### 3.2 Labels

All labels come from the baseline run's per-iteration census of maze calls. The router logs which nets it routes in
each iteration.

| Label | Definition | Notes |
|---|---|---|
| `y_persist12` | Rerouted in RRR iteration 1 **and** iteration 2 | **Main label, Phases 1–10.** Means the same on every design, whatever R is |
| `y_persist` | Rerouted in every RRR round the design ran | Depends on R (2–4); designs with 4 rounds have very few positives (ispd18_test1: 7) |
| `y_any` | Rerouted at least once | |
| `y_resolved` | Rerouted, and last rerouted before the final round (i.e. fixed) | Phase 5 |
| `y_drv` | Named in a violation of Innovus `verify_drc` on the final solution | Phase 11; nets in cell-internal violations cannot be attributed |
| `y_detour` | Top 10 % of routed wirelength / pin HPWL, per pin-count bucket | Phase 11 |
| `y_in2` | Online: among nets ripped up at iteration 1, still ripped up at iteration 2 | Phase 11 |
| `y_unres` | Online: among the same nets, still violating after the last round | Phase 11 |

### 3.3 Inputs and the leakage rule

A pre-routing feature may use only what exists before the first maze search of iteration 0:
- the iteration-0 route-guide strips;
- the router's own size estimate `estimatedNumOfVertices` (computed in `preRoute()`);
- the pins, from a read-only dump hook;
- LEF/DEF technology data.

**Forbidden:** anything from iteration ≥ 1, iteration-0 maze time, routed geometry, the solution DEF, and anything
evaluated after routing. The router's own iteration-0 batch index is also known before routing, but it was excluded
from every feature set, because it encodes the router's ordering.

**Units.** Lengths are normalised to the design's M2 pitch, and areas to M2 pitch². The DBU per micron (1000 vs 2000)
and the pitches differ across designs.

**Per-net features (34 raw):**

| Group | Features |
|---|---|
| Size | `est_vertices` (the router's scheduling key) |
| Guide geometry | strip count, total strip area, bbox width/height/area, aspect, layers spanned, min/max layer, fill (area/bbox), strip area per layer L0–L8 |
| Pins | pin count, pin-bbox width/height/HPWL/area, spread (mean distance to centroid), min/max pin layer, mean/min access boxes per pin, fraction of pins on metal1 |
| Density | guide-overlap degree, summed overlap area, overlap area / own area |

**Feature sets used later:**

| Set | # | Contents | Phases |
|---|---|---|---|
| raw | 34 | as above | 2 |
| `both+dens` (base) | 68 | raw + within-design percentile of each feature | 3–11 |
| `nbr` | 11 | Neighbourhood statistics over the overlap graph: mean/max of neighbours' size and area percentiles over 1 and 2 hops, overlap ratios, degree percentile | 4–11 |
| `gc` | 36 | G-cell congestion: 15-pitch grid built from all nets' guides and pins; utilisation by other nets on the net's cells (mean, percentile-thresholded), per layer, pin density; raw + percentile | 10 |
| routing-time | 31 | Iteration-0 outcome of the net and of its ripped-up neighbours; G-cell maps from routed wires; within-set percentiles | 11 |
| conflict graph | 23 | 19 raw features of the net-to-net violation graph + 4 within-set percentiles | 11 |

**Percentile features** (each feature's rank within its design) were added in Phase 3. Without them, models trained on
small designs see unfamiliar scales on the large ones.

### 3.4 The guide-overlap graph

- **Nodes and edges.** Each node is a net. Nets u and v are connected if some iteration-0 guide strip of u and some
  strip of v lie on the **same metal layer** and their boxes intersect.
- **Edge attributes.** The overlap area (in the track-lattice convention) and the number of shared layers.
- **Builder.** `tools/guide_edges.cpp`: one boost R-tree per layer, parallelised with OpenMP. It was checked against
  brute force on 150 random ispd19_test5 nets (10,574 pairs, 0 mismatches). ispd19_test9 has 46 M strips and 52 M
  edges, built in 28 s.
- **Degree.** Mean degree is 73–142 per design; the maximum is 18,600 (ispd19_test10). No cap is applied in storage.
  GNNs sample neighbours during training and use the full neighbourhood at inference.

### 3.5 Netlist families and the split

The benchmarks are not independent:
- the ISPD-19 contest reused ISPD-18 netlists;
- ISPD-19 test7–10 contain several copies of the ispd18_test7 netlist.

Net and instance names are anonymised (netN/instN), so name overlap alone means nothing: unrelated designs share
40–67 % of names. Two tests were used instead:
- exact matching of (net name + sorted instance/pin list);
- cell-master and degree histograms, to catch renamed copies.

**Exact copies and supersets found:**
- 18_1 = 19_1; 18_4 = 19_2; 18_7 = 18_8 = 19_6;
- 19_7 ⊂ 19_8 ⊂ 19_9 ≈ 19_10, all containing the full 179,863-net 18_7 netlist;
- 18_9 and 18_10 share 99.7 % and 98.6 % of nets with 18_7.

**Renamed copies:** 18_2 ~ 18_3 and 18_4 ~ 18_5 (master-histogram similarity 0.997–0.998, against ≤ 0.66 for every
other pair).

**Families:** F1{18_1, 19_1}, F2{18_2, 18_3}, F3{18_4, 18_5, 19_2}, F4{18_6}, F5{18_7, 18_8, 18_9, 18_10, 19_6–10},
F6{19_3}, F7{19_4}, F8{19_5}. F5 alone holds 3.39 M of the 4.18 M nets.

**Protocols:**

| Protocol | Training | Test | Use |
|---|---|---|---|
| `lofo` | All other families, both contests | Held-out family | Phase 2–3 |
| **`lofo19`** | Other ISPD-19 families only | Held-out ISPD-19 family (6 folds: F1, F3, F5, F6, F7, F8) | **Main protocol from Phase 3 on** |
| `lofo18` | Other ISPD-18 families only | Held-out ISPD-18 family (4 folds: F2, F3, F4, F5) | Phase 3–4 |
| x18to19 / x19to18 | One contest | The other contest (test family removed from training) | Phase 2–3 |
| within | 70 % of each design's nets | Other 30 % | Optimistic reference only |

A random split of nets would leak copies of the test netlist into training. The "within" rows show how optimistic that
would be: GBDT 0.443 vs 0.390 on ISPD-19.

### 3.6 Metrics

- **P@K.** Within each design, nets are ranked by the model's score, and P@K is the fraction of positives among the
  top K, where K is the number of positives. It equals recall at K, and with a perfect ranking it is 1. It matches the
  use case "pick a list of K nets".
- **PR-AUC** (average precision) is reported alongside.
- **Averaging.** A design's value enters only if it has ≥ 100 positives (this excludes ispd18_test1).
  - **Family-macro** averages over the designs in a family, then over families. It is the main number: every netlist
    family counts once, so F5's five large copies do not dominate.
  - **Design-macro** averages over designs.
  - **Pooled** ranks all held-out nets together.
- **Accuracy is not reported:** at positive rates of 0.2–13 %, predicting "no" for every net would score 87–99.8 %.
- **Re-rank P@K.** The model may only re-order size sort's top-2K nets. This measures how much a model could add on top
  of the router's own order. The ceiling is 0.504 on ISPD-19 and 0.090 on ISPD-18.

### 3.7 Statistics

- **Paired Poisson bootstrap, B = 200.** Each replicate gives every net within each design a Poisson(1) weight; the same
  weights are used for every model. Metrics are recomputed, then averaged over the 3 training seeds inside each
  replicate. The 95 % interval of a difference comes from the paired replicates.
- **Limitation.** This interval covers net sampling only, not variation across families, designs or seeds. The spread
  across families is reported separately: the number of families where the model is better, and the mean ± SD of the
  per-family deltas.
- **Fixed criteria.** From Phase 8 on, every experiment had success and kill criteria written into a PLAN.md before the
  runs.

### 3.8 Router-experiment methodology (Phases 6–9, 11)

- **Behaviour changes.** Every router change lives in a separate source copy (`src_p6`, `src_p7`, `src_p8`, `src_p11`,
  `src_p11d`), behind flags that default to off. With the flags off, each binary was verified to reproduce the baseline
  census and score exactly (Phase 11: byte-identical solution DEF on all 20 designs).
- **Quality.**
  - **Phases 6–8:** Dr. CU's built-in ISPD-19 score estimate, 0.5·WL + 2·vias + 500·short area + 500·#spacing
    violations.
  - **Phases 9 and 11:** the official ISPD Innovus evaluation, through the DART wrapper. Every solution was checked to
    be valid.
- **Runtime proxy.** Vertex-work is Σ `estimatedNumOfVertices` over every maze call. It is deterministic and follows
  maze time.
- **Wall-clock time is never used for conclusions.** The machine was shared; the same configuration ranged from 45 s to
  90 s on different days.
- **Controls.** Random lists of the same size (2–3 seeds), size-matched where the lever depends on net size. Comparisons
  are against the baseline **and** against these controls.
- **Fraction of oracle recovered** = (method − baseline) / (oracle − baseline). It is undefined when the oracle itself
  is not better than the baseline.

---

## 4. Model structures

All models output one score per net, and nets are ranked within their design. Full specifications are in
[ARCHITECTURES.md](../ARCHITECTURES.md). The configuration selected for each fold, with parameter counts, is in
[phase10/SELECTED_CONFIGS.md](phase10/SELECTED_CONFIGS.md).

### 4.1 Baselines

| Model | Definition |
|---|---|
| Random | Exact expectation (P@K = base rate) |
| **Size sort** | Rank by `est_vertices`, descending. This is the order Dr. CU itself uses to schedule nets, so it is the "free" baseline every model must beat |
| Best single feature | Of the 34 raw features, with either sign, the one with the best macro AP on the training designs |

### 4.2 Logistic regression

- **Model:** a linear model on log1p-transformed, standardised features, with design-balanced weights (each training
  design has equal total weight, split 50/50 between positives and negatives).
- **Solver:** Phase 2 used sklearn. From Phase 3 it ran as exact full-batch L-BFGS on the GPU, with the same objective;
  this reproduces the Phase 2 numbers (Spearman 0.9998).

### 4.3 Gradient-boosted decision trees (GBDT, LightGBM)

A GBDT builds an ensemble of shallow decision trees. Each new tree fits the errors (gradients) of the ensemble so far.
Trees handle features with different scales and heavy tails without any transformation, and they saturate rather than
extrapolate on unseen scales.

- **Default configuration (Phases 2–9):** binary objective, learning rate 0.05, 63 leaves, min_child_samples 200,
  colsample 0.8, subsample 0.8, λ 1, 400 trees, design-balanced sample weights, 3 seeds.
- **Residual over size (Phase 4–10 option):** the GBDT starts from `init_score = logit(est_vertices percentile)`. It
  learns a correction to "bigger nets first" instead of learning the ranking from scratch.
- **Tuned version (Phases 10–11):** Optuna search over:

  | Hyperparameter | Range |
  |---|---|
  | learning rate | 0.01–0.2 |
  | leaves | 15–255 |
  | min_child_samples | 20–3000 |
  | colsample | 0.3–1 |
  | subsample | 0.5–1 |
  | λ | 1e-3–100 |
  | trees | 100–1200 |
  | residual | on/off (Phase 10 only) |

  Trial 0 is the default configuration.

### 4.4 Per-net MLP (Phase 3)

```
x (68 features, log1p + standardised)
 → Linear(68, 256) → GELU → Dropout 0.1
 → Linear(256, 256) → GELU → Dropout 0.1
 → Linear(256, 128) → GELU → Dropout 0.1
 → Linear(128, 1)   → score
```

- **Optimiser:** AdamW with lr 2e-3 and cosine decay; 4000 steps of 4096 nets, design-balanced sampling.
- **Checkpoint:** chosen by macro AP on a 5 % hold-out of the training nets; 3 seeds.
- **Cost:** about 11 s per fit.

### 4.5 Phase 4 GNNs (simple design)

```
h0 = GELU(Linear(d_in, 128)(x))                encoder
h_{l} = GELU(MSG(h_{l-1})),  l = 1..L,  L ∈ {1, 2}
y  = Linear(128, 1)(h_L)  [+ logit(size pct) if residual]
```

| Model | MSG(h)_i |
|---|---|
| MLP | W h_i (no neighbour term; the control for "does the graph help?") |
| GraphSAGE | W_s h_i + W_n · mean_{j ∈ N(i)} h_j |
| GCN | W · Σ_{j ∈ N(i) ∪ {i}} h_j / √(d̃_i d̃_j) |
| GAT | 4-head attention over N(i) ∪ {i}, no edge features |

- **Training:** GPU neighbour sampling, 10 neighbours per layer with replacement; design-balanced seed nets.
- **Inference:** exact full-neighbourhood sparse matrix products. The whole graph fits on the GPU at 12–20 GB.
- **Sweep:** layers {1, 2} × lr {1e-3, 3e-3}.
- **Selection:** 2 inner folds over the training families (split greedily, balanced by positives), scored by
  family-macro P@K. The selected configuration is retrained with 3 seeds.
- **Optimistic reference:** best-of-sweep, picked on the test fold, is reported as an upper bound only.
- **Phase 5 aggregation variants:** area-weighted mean (Σ a_ij h_j / Σ a_ij), max, and mean over the top-32 or top-64
  neighbours by overlap area.

### 4.6 Phase 10–11 neural models (modern design, shared skeleton)

```
h0  = GELU(Linear(d_in, H)(x))                                     encoder
h_l = h_{l-1} + Dropout(GELU(MSG_l(Norm(h_{l-1}))))   l = 1..L       pre-norm residual blocks
z   = h_L                      (jk = last)
    | concat(h0, h1, …, h_L)   (jk = cat, jumping knowledge)
y   = Linear(H/2, 1)(GELU(Linear(·, H/2)(Norm(z))))  [+ size logit if residual]
```

`Norm` is LayerNorm or identity (tuned). N(i) are the graph neighbours of net i, d_i their number, and W_s, W_n learned
H×H matrices.

| Model | MSG(h)_i | Idea |
|---|---|---|
| **MLP** | W_s h_i | Same network without the graph |
| **GraphSAGE (mean)** | W_s h_i + W_n · mean_{j ∈ N(i)} h_j | Average of neighbours, kept separate from self |
| **GraphSAGE (area-weighted)** | W_s h_i + W_n · Σ_j a_ij h_j / Σ_j a_ij | Neighbours weighted by guide-overlap area a_ij |
| **GCN** | W (h_i / d̃_i + Σ_j h_j / √(d̃_i d̃_j)), d̃ = d + 1 | Symmetric degree normalisation with a self-loop |
| **GATv2 + edge features** | concat over 4 heads of Σ_{j ∈ N(i) ∪ {i}} α^k_ij (W_n h_j)^k | Learned attention per neighbour |

**GATv2 attention:**
- score `e^k_ij = a_kᵀ LeakyReLU_0.2((W_s h_i + W_n h_j + W_e f_ij)^k)`;
- edge features `f_ij = [log(1 + a_ij), log(1 + a_ij / guide_area_i)]`, standardised;
- softmax over N(i) ∪ {i}; the self-loop uses `W_s h_i + W_n h_i` with no edge term.

**Hop-token graph transformer** (NAGphormer-style, with optional SGFormer-style global attention):
1. **Tokens.** Each net gets T = 1 + K (or 1 + 2K) tokens, computed once and exactly over the whole graph:
   `[x, Mx, M²x, …, M^K x]`, plus `[Wx, …, W^K x]` if area tokens are on. `M = D⁻¹A` is mean aggregation and `W` is
   area-weighted aggregation. K ∈ {2, 3, 4} and the area tokens are tuned.
2. **Encoder.** Each token is projected with `Linear(d_in, H)`, a learned position embedding per hop is added, then L
   pre-norm Transformer encoder layers (4 heads, feed-forward 2H, GELU) attend over the net's own tokens.
3. **Readout.** `r = [z₀, Σ_t softmax_t(w · [z₀, z_t]) z_t]`, i.e. the node token plus attention-pooled hop tokens.
4. **Global attention (tuned on/off).** Linear attention over all nets of the same design:
   - `φ(u) = ELU(u) + 1`, `q_i = φ(W_q z₀_i)`, `k_j = φ(W_k x_j)`, `v_j = W_v x_j`;
   - `g_i = q_i (Σ_j k_jᵀ v_j / n) / (q_i · Σ_j k_j / n)`;
   - training samples 8,192 nets per design; inference is exact (chunked);
   - then `r ← [r, g]`.
5. **Head.** `LayerNorm → Linear(·, H/2) → GELU → Linear(H/2, 1)` (+ size logit if residual).

**Training (all Phase 10–11 neural models):**
- **Batches:** 1,024 seed nets per step. A design is drawn uniformly, then a positive or a negative with probability ½
  each.
- **Neighbourhoods:** GNN training samples F neighbours per layer, uniform, with replacement. Inference is exact.
- **Loss:** BCE, or BCE + λ · pairwise ranking loss, where the ranking loss is the mean of `softplus(−(s_pos − s_neg))`
  over same-design positive/negative pairs in the batch.
- **Optimiser:** AdamW with linear warm-up (min(200, steps/10)) and cosine decay; gradient-norm clip 5.
- **Checkpoint:** the best design-macro AP on a 5 % hold-out of the training nets, checked 6 times per fit.
- **Memory:** steps that don't fit in GPU memory are split into micro-batches with gradient accumulation. The effective
  batch is unchanged.

**Search space (24 trials, the same for every model):**

| Hyperparameter | Range |
|---|---|
| learning rate | 3e-4 – 1e-2 (log) |
| weight decay | 1e-6 – 1e-2 (log) |
| dropout | 0 – 0.5 |
| steps | 1000, 2000, 4000, 6000 |
| hidden H | 64, 128, 256, 512 |
| layers L | 1 – 4 |
| LayerNorm, jumping knowledge | on/off; last/cat |
| fanout F | 5/10/15 (L < 3), 5/8 (L ≥ 3) |
| transformer K, area tokens, global attention | 2–4; on/off; on/off |
| residual over size, neighbour statistics as inputs | on/off; on/off |
| loss | BCE / BCE + ranking (λ 0.1–2) |

**Tuning protocol (identical for every model, GBDT included):**
1. For each outer fold, the training families are split into two halves, balanced by positives.
2. A trial trains on one half, scores family-macro P@K on the other, and repeats in the other direction; its value is
   the mean.
3. Optuna TPE (seed 0) with a median pruner after 8 trials; the budget is 24 completed or pruned trials.
4. The best configuration is retrained on all training families with 3 seeds and scored on the held-out family.

**Selected sizes.** Configurations varied a lot by fold: 13 k to 2.3 M parameters, 1–4 layers, H 64–512. Large models
were often chosen for GraphSAGE (512 hidden) and small ones for GCN on F5 (13 k). No architecture setting was
consistently preferred, which suggests no structural prior was being exploited.

**Phase 11 neural inputs.** Base features + routing-time features (within-set percentiles are 0 outside the rip-up
set) + a rip-up-set flag, with neighbour statistics as a tuned option. Messages pass over the full guide-overlap graph
of all nets, while the loss, early stopping and test scores use rip-up-set nets only.

---

## 5. Prediction phases (0–5)

### Phase 0: inventory, provenance, label definition

**What was done:**
- Located the source code, binary and benchmarks; recorded sha256 manifests in `provenance/`.
- Snapshotted the router source with the tag `router-baseline`.
- Recomputed labels from existing census files: known facts reproduce exactly, and labels are bit-identical across
  repeated runs.

**Findings that shaped the project:**
- **The number of RRR rounds depends on design size** (`adapt()`: 2–4 rounds). A label "rerouted in every round" would
  therefore mean different things on different designs. The fixed-meaning label `y_persist12` became the main label.
- **The scheduler routes nets by size, descending,** in greedy batches, and the batch order is then reversed. Size is
  therefore both the router's key and the natural baseline.

**Ceiling: how much RRR work could a perfect predictor address?** The addressable pool is the RRR maze work of nets that
are rerouted but resolve before the last round. These are the nets where earlier or better treatment could save work.

| design | R | RRR share of maze time | pool, % of maze time | pool, % of vertex-work |
|---|---|---|---|---|
| ispd19_test5 | 3 | 54 % | 2.7 % | 2.5 % |
| ispd18_test1 | 4 | 12 % | 7.4 % | 7.8 % |
| ispd18_test9 | 3 | 20 % | 14.7 % | 10.9 % |
| ispd19_test9 | 2 | 60 % | 10.7 % | 10.3 % |
| ispd19_test2 | 3 | 80 % | 12.5 % | 13.2 % |
| ispd19_test4 | 3 | 80 % | 17.5 % | 16.5 % |
| ispd19_test3 | 4 | 63 % | 27.5 % | 27.0 % |
| ispd18_test4 | 3 | 63 % | 30.5 % | 27.8 % |

(Selected rows. All 20 are in [ceiling.md](ceiling.md); the range is 2.5–27.8 % of vertex-work.)

**Analysis.** Even a perfect predictor can only touch a minority of the work, and only if the lever is efficient. This
set realistic expectations before any model was trained.

### Phase 1: router hooks and dataset

**Router hook.** `-dumpNetPinsFile` writes one row per pin right after the database is initialised, before routing.
Validation: the census, the guides and the solution DEF are byte-identical to an earlier run without the hook. The hook
does not change routing.

**Dataset builder.**
- `scripts/build_dataset.py` writes labels, the 34 features and the graph to `data/<design>/`.
- A LEF parser bug was found and fixed: `LAYER` lines inside PROPERTYDEFINITIONS were being read as layer headers.
- Two published per-net rankings were reproduced: g_bbox_area P@K 0.322 on ispd19_test5 (known 0.32), and est_vertices
  0.343 on ispd19_test9 (known 0.34).

**Main data finding: ISPD-18 and ISPD-19 behave differently.**
- Size sort P@K is 0.18–0.55 on ISPD-19 but 0.004–0.04 on ISPD-18.
- Persistent ISPD-18 nets have huge guide bounding boxes (median 3.2 M vs 2.7 k pitch² on ispd18_test5) and fewer
  metal1 pins.
- A pin-access diagnostic, among `y_persist12` nets (ISPD-18, pooled), shows what they are:

| group | nets | I/O | macro-pin | any pin not on M1 | off-track pin | violating in final solution |
|---|---|---|---|---|---|---|
| ISPD-18 `y_persist12` = 1 | 10,410 | 3.3 % | **30 %** | 33 % | 38 % | **36.5 %** |
| ISPD-18 rerouted, not persistent | 28,050 | 3.7 % | 0 % | 3.7 % | 32 % | 3.7 % |
| ISPD-18 all nets | 1,048,499 | 0.8 % | 0.3 % | 1.1 % | 17.5 % | 1.4 % |
| ISPD-19 `y_persist12` = 1 | 173,116 | 2.9 % | 1.3 % | 4.3 % | 29 % | n/a |
| ISPD-19 all nets | 3,130,933 | 0.5 % | 0.3 % | 1.3 % | 28 % | n/a |

On some ISPD-18 designs, 70–80 % of persistent nets touch a macro pin (ispd18_test5 78 %, test7 71 %, test8 69 %).

**Analysis.**
- On ISPD-18, persistent nets are mostly hard-to-access macro-pin nets, and size says nothing about them.
- On ISPD-19 they are mostly large nets in congested regions, which is what size captures.
- The two contests therefore need separate treatment. This was confirmed in Phase 2: training on one contest and
  testing on the other fails.

### Phase 2: classical baselines

**Setup.** Label `y_persist12`; leave-one-family-out over both contests (`lofo`). Models: random, size sort, best single
feature, logistic regression and GBDT, with and without density features, plus a GBDT with design-level features
(layer count, pitch, contest).

**Main results (macro P@K over designs with ≥ 100 positives):**

| model | ISPD-18 P@K | ISPD-18 PR-AUC | ISPD-19 P@K | ISPD-19 PR-AUC |
|---|---|---|---|---|
| random | 0.011 | 0.011 | 0.062 | 0.062 |
| size sort | 0.048 | 0.045 | **0.396** | **0.337** |
| best single feature | 0.152 | 0.117 | 0.328 | 0.264 |
| logistic regression | 0.223 | 0.184 | 0.385 | 0.281 |
| logistic regression + density | 0.243 | 0.195 | **0.398** | 0.292 |
| GBDT | 0.373 | 0.376 | 0.326 | 0.262 |
| GBDT + density | 0.386 | 0.381 | 0.325 | 0.265 |
| GBDT + design features | **0.391** | **0.390** | 0.381 | 0.304 |

**Per design (P@K):**

| design | family | positives | size sort | logreg | GBDT | GBDT + dens |
|---|---|---|---|---|---|---|
| ispd18_test2 | F2 | 242 | 0.012 | 0.008 | 0.012 | 0.058 |
| ispd18_test3 | F2 | 659 | 0.033 | 0.175 | 0.426 | 0.382 |
| ispd18_test4 | F3 | 1,398 | 0.170 | 0.381 | 0.268 | 0.260 |
| ispd18_test5 | F3 | 669 | 0.010 | 0.468 | 0.691 | 0.695 |
| ispd18_test6 | F4 | 307 | 0.055 | 0.055 | 0.085 | 0.078 |
| ispd18_test7 | F5 | 1,457 | 0.033 | 0.295 | 0.741 | 0.743 |
| ispd18_test8 | F5 | 1,517 | 0.036 | 0.277 | 0.721 | 0.717 |
| ispd18_test9 | F5 | 426 | 0.049 | 0.052 | 0.047 | 0.061 |
| ispd18_test10 | F5 | 3,722 | 0.033 | 0.294 | 0.362 | 0.481 |
| ispd19_test1 | F1 | 405 | 0.593 | 0.598 | 0.593 | 0.504 |
| ispd19_test2 | F3 | 6,331 | 0.470 | 0.456 | 0.463 | 0.471 |
| ispd19_test3 | F6 | 417 | 0.350 | 0.312 | 0.285 | 0.242 |
| ispd19_test4 | F7 | 5,288 | 0.439 | 0.373 | 0.337 | 0.392 |
| ispd19_test5 | F8 | 801 | 0.282 | 0.351 | 0.295 | 0.347 |
| ispd19_test6 | F5 | 14,400 | 0.444 | 0.435 | 0.441 | 0.453 |
| ispd19_test7 | F5 | 19,522 | 0.368 | 0.344 | 0.211 | 0.209 |
| ispd19_test8 | F5 | 30,486 | 0.336 | 0.328 | 0.221 | 0.216 |
| ispd19_test9 | F5 | 48,765 | 0.343 | 0.337 | 0.222 | 0.221 |
| ispd19_test10 | F5 | 46,701 | 0.331 | 0.318 | 0.193 | 0.200 |

**Cross-contest and optimistic references (macro P@K):**

| protocol | ISPD-18 test, best model | ISPD-19 test, best model |
|---|---|---|
| lofo (main) | GBDT + design 0.391 | logreg + dens 0.398 |
| train on the other contest | logreg + dens 0.121 (GBDT 0.058) | logreg 0.348 (below size sort 0.396) |
| within-design 70/30 (optimistic) | GBDT + dens 0.473 | GBDT 0.443 |

**Best single feature per fold.** For `y_persist12` it is always a size or area feature (g_bbox_area, g_area,
g_area_L1, p_bbox_area). For `y_persist` it is always *low* p_frac_L0 (few pins on metal1): a macro and upper-layer pin
proxy, which works on ISPD-18 but scores 0.093 on ISPD-19.

**Analysis.**
1. **ISPD-19: size sort is as good as any classical model.** The GBDT is even clearly worse. On the F5 designs
   (19_7–19_10), the GBDT, trained when F5 is held out on only the remaining 0.8 M small-design nets, gets 0.19–0.22
   against 0.33–0.37 for size sort. Raw sizes on the large designs lie outside the training range.
2. **ISPD-18: the GBDT is far better than size sort** (0.37–0.39 vs 0.05). The gain is concentrated in the macro-pin
   designs (18_3, 18_5, 18_7, 18_8: 0.43–0.74). 18_2, 18_6 and 18_9 stay below 0.09 for every model; their persistent
   nets have no macro pins.
3. **The contests don't transfer.** Training on ISPD-19 and testing on ISPD-18 collapses to 0.06–0.12.
4. **The gap between within-design (0.44–0.47) and leave-family-out results** shows how much is netlist-specific.
   Random splits would overstate performance.

**Takeaway:** on ISPD-19 the router's own size estimate is a strong baseline, and the problem is generalising across
scale and netlist.

### Phase 3: percentile features, per-contest training, per-net MLP

**Changes (requested after Checkpoint 2):**
- within-design percentile features (`_pct`), in three sets: raw, pct, both;
- training on one contest only (`lofo19`, `lofo18`);
- `est_vertices_pct` as a feature;
- re-rank P@K;
- a separate F5 column;
- the per-net MLP of section 4.4.

**ISPD-19, `lofo19` (macro over 10 designs):**

| model | P@K | PR-AUC | F5 P@K | re-rank P@K | designs better than size |
|---|---|---|---|---|---|
| size sort | 0.396 | 0.337 | 0.364 | 0.396 | — |
| GBDT raw | 0.390 | 0.313 | 0.364 | 0.406 | 4/10 |
| GBDT pct | 0.403 | 0.337 | 0.362 | 0.411 | 4/10 |
| GBDT both | 0.405 | 0.331 | 0.368 | 0.413 | 6/10 |
| **GBDT both + dens** | **0.408** | **0.346** | **0.372** | **0.419** | **9/10** |
| GBDT re-ranker trained on top-2K only | 0.395 | 0.325 | 0.361 | 0.408 | 3/10 |
| logreg both + dens | 0.388 | 0.318 | 0.363 | 0.408 | 4/10 |
| MLP raw | 0.316 ± 0.018 | 0.269 | 0.223 | 0.376 | 2.3/10 |
| MLP pct | 0.366 ± 0.011 | 0.312 | 0.296 | 0.386 | 3.7/10 |
| MLP both + dens | 0.388 ± 0.011 | 0.318 | 0.340 | 0.408 | 4.7/10 |

Re-rank ceiling (positives in size sort's top-2K / K): 0.504.

**ISPD-18, `lofo18` (macro over 9 designs):**

| model | P@K | PR-AUC | F5 P@K |
|---|---|---|---|
| size sort | 0.048 | 0.045 | 0.038 |
| GBDT raw | 0.396 | 0.400 | 0.474 |
| GBDT both + dens | 0.403 | 0.405 | 0.482 |
| logreg both + dens | 0.306 | 0.281 | 0.286 |
| **MLP both + dens** | **0.405 ± 0.005** | **0.412** | **0.494** |

**ISPD-19 per design, `lofo19` (P@K):**

| design | size sort | GBDT both + dens | MLP raw | MLP both + dens |
|---|---|---|---|---|
| ispd19_test1 (F1) | 0.593 | 0.610 | 0.593 | 0.607 |
| ispd19_test3 (F6) | 0.350 | 0.379 | 0.316 | 0.345 |
| ispd19_test5 (F8) | 0.282 | **0.390** | 0.309 | 0.403 |
| ispd19_test4 (F7) | 0.439 | 0.369 | 0.350 | 0.322 |
| ispd19_test2 (F3) | 0.470 | 0.477 | 0.472 | 0.505 |
| ispd19_test6 (F5) | 0.444 | 0.472 | 0.448 | 0.457 |
| ispd19_test7 (F5) | 0.368 | 0.368 | **0.222** | 0.337 |
| ispd19_test8 (F5) | 0.336 | 0.339 | **0.155** | 0.303 |
| ispd19_test10 (F5) | 0.331 | 0.332 | **0.140** | 0.294 |
| ispd19_test9 (F5) | 0.343 | 0.346 | **0.151** | 0.307 |

**Analysis.**
1. **Per-contest training was the larger fix.** GBDT raw on ISPD-19 rose from 0.326 (mixed) to 0.390 (19-only).
   Percentiles help under mixed training (0.326 → 0.375) but hurt ISPD-18 under mixed training (0.373 → 0.305).
2. **On F5 the GBDT ties size sort exactly (0.364):** it has learned size sort. The overall gain of +0.012 comes mostly
   from ispd19_test5 (F8, +0.108); on F7 it loses (−0.070). The margin was also the best of about 12 configurations, so
   it is optimistic.
3. **The MLP extrapolates in scale; trees saturate.** On raw features the MLP collapses on the large F5 designs
   (0.14–0.22 vs 0.33–0.37), because their sizes are far beyond the small training designs. Percentile features shrink
   the damage, but the MLP still stays below size sort on ISPD-19 (0.388).
4. **ISPD-18: the MLP matches the GBDT** (0.405 vs 0.403). Here size is uninformative and pin geometry matters; both
   learners capture it.
5. **Re-ranking.** A model that only re-orders size sort's top-2K reaches 0.419 against a ceiling of 0.504. A dedicated
   re-ranker trained only on those candidates is no better than the global model. On ISPD-18 the ceiling is only 0.090,
   so re-ranking is pointless there.

**Takeaway:** scale-free features and per-contest training matter more than the choice of learner; a per-net MLP does
not beat the GBDT.

### Phase 4: GNNs vs MLP vs GBDT controls

**Setup:**
- `lofo19` and `lofo18`; label `y_persist12`; the models of section 4.5.
- GBDT controls with and without the 11 neighbour statistics, each plain or residual over size.
- Paired bootstrap intervals (B = 200, 3 seeds).
- **The question:** does message passing add information beyond what a GBDT gets from precomputed neighbourhood
  statistics?

**ISPD-19 (per-family P@K; `+`/`−` = paired 95 % interval vs size sort excludes 0):**

| model | F1 | F3 | F5 | F6 | F7 | F8 | **fam-macro [95 %]** | design-macro | PR-AUC | Δ vs size [95 %] | per-family Δ mean ± SD (# > 0) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| size sort | 0.593 | 0.470 | 0.364 | 0.350 | 0.439 | 0.282 | 0.416 [0.405, 0.429] | 0.396 | 0.373 | — | — |
| GBDT | 0.602 | 0.478+ | 0.371+ | 0.379+ | 0.373− | 0.392+ | 0.433 | 0.408 | 0.399 | +0.016 [+0.008, +0.022] | +0.016 ± 0.056 (5/6) |
| GBDT residual | 0.598 | 0.500+ | 0.367+ | 0.367 | 0.406− | 0.449+ | 0.448 | 0.416 | 0.413 | +0.031 [+0.024, +0.037] | +0.031 ± 0.070 (5/6) |
| GBDT + nbr | 0.607 | 0.479+ | 0.368+ | 0.384+ | 0.447 | 0.360+ | 0.441 | 0.412 | 0.419 | +0.025 [+0.017, +0.033] | +0.025 ± 0.028 (6/6) |
| **GBDT + nbr, residual** | 0.595 | 0.503+ | 0.369+ | 0.374 | 0.483+ | 0.444+ | **0.461 [0.448, 0.472]** | **0.424** | **0.437** | **+0.045 [+0.038, +0.053]** | +0.045 ± 0.060 (6/6) |
| MLP | 0.602 | 0.496+ | 0.357− | 0.345 | 0.315− | 0.429+ | 0.424 | 0.397 | 0.378 | +0.008 [−0.000, +0.015] | +0.008 ± 0.087 (3/6) |
| MLP residual | 0.561− | 0.498+ | 0.324− | 0.366 | 0.442 | 0.444+ | 0.439 | 0.393 | 0.395 | +0.023 [+0.015, +0.031] | +0.023 ± 0.073 (4/6) |
| GraphSAGE | 0.598 | 0.504+ | 0.351− | 0.363 | 0.319− | 0.471+ | 0.434 | 0.401 | 0.401 | +0.018 [+0.009, +0.025] | +0.018 ± 0.100 (4/6) |
| **GraphSAGE residual** | 0.596 | 0.500+ | 0.348− | 0.381+ | 0.415− | 0.464+ | 0.451 [0.439, 0.462] | 0.409 | 0.408 | +0.034 [+0.026, +0.042] | +0.034 ± 0.076 (4/6) |
| GAT | 0.609 | 0.495+ | 0.341− | 0.352 | 0.381− | 0.376+ | 0.426 | 0.392 | 0.377 | +0.009 [+0.002, +0.017] | +0.009 ± 0.051 (4/6) |
| GAT residual | 0.601 | 0.493+ | 0.353− | 0.375+ | 0.442 | 0.407+ | 0.445 | 0.408 | 0.400 | +0.029 [+0.022, +0.036] | +0.029 ± 0.049 (5/6) |
| GCN | 0.543− | 0.467 | 0.296− | 0.346 | 0.447 | 0.322+ | 0.404 | 0.361 | 0.351 | −0.013 [−0.020, −0.005] | −0.013 ± 0.040 (2/6) |
| GCN residual | 0.588 | 0.471 | 0.357− | 0.354 | 0.488+ | 0.287 | 0.424 | 0.398 | 0.384 | +0.008 [+0.002, +0.012] | +0.008 ± 0.021 (4/6) |

- **Optimistic:** the best GraphSAGE-residual configuration, picked on the test fold, reaches 0.476. It is an upper
  bound, not a result.
- **GraphSAGE residual vs the plain GBDT:** +0.018 [+0.012, +0.024].
- **GraphSAGE residual vs GBDT + nbr residual:** −0.010.
- **Re-rank design-macro:** 0.40–0.42 for every model (ceiling 0.504).

**ISPD-18 (per-family P@K):**

| model | F2 | F3 | F4 | F5 | **fam-macro [95 %]** | design-macro | PR-AUC | Δ vs GBDT [95 %] |
|---|---|---|---|---|---|---|---|---|
| size sort | 0.023 | 0.090 | 0.055 | 0.038 | 0.052 | 0.048 | 0.042 | −0.288 |
| GBDT | 0.248 | 0.563 | 0.075 | 0.472 | 0.340 [0.329, 0.348] | 0.398 | 0.341 | — |
| GBDT residual | 0.251 | 0.548 | 0.079 | 0.460 | 0.335 | 0.391 | 0.326 | −0.005 [−0.009, −0.001] |
| GBDT + nbr, residual | 0.245 | 0.559 | 0.080 | 0.429 | 0.329 | 0.379 | 0.325 | −0.011 [−0.015, −0.007] |
| **MLP** | 0.245 | 0.574 | 0.086 | 0.497 | **0.351 [0.341, 0.359]** | **0.413** | **0.349** | +0.011 [+0.005, +0.017] |
| MLP residual | 0.230 | 0.572 | 0.074 | 0.491 | 0.342 | 0.404 | 0.329 | +0.002 [−0.005, +0.008] |
| GraphSAGE | 0.242 | 0.563 | 0.087 | 0.496 | 0.347 | 0.409 | 0.348 | +0.008 [+0.002, +0.013] |
| GraphSAGE residual | 0.241 | 0.552 | 0.096 | 0.477 | 0.341 | 0.399 | 0.338 | +0.002 [−0.006, +0.008] |
| GAT | 0.253 | 0.567 | 0.085 | 0.423 | 0.332 | 0.380 | 0.332 | −0.007 [−0.015, −0.000] |
| GCN | 0.221 | 0.502 | 0.097 | 0.459 | 0.320 | 0.375 | 0.307 | −0.020 [−0.030, −0.011] |
| GCN residual | 0.207 | 0.411 | 0.071 | 0.229 | 0.229 | 0.247 | 0.193 | −0.110 [−0.121, −0.100] |

**Analysis.**
1. **The success bar is not met.** GraphSAGE residual beats size sort with non-overlapping intervals and is
   significantly better on 3 families (F3, F6, F8). But the GBDT control, given neighbour statistics and the same
   residual trick, is higher both family-macro (0.461 vs 0.451) and design-macro (0.424 vs 0.409).
2. **Where the GNN's gain comes from.** Plain GraphSAGE (0.434) ≈ plain GBDT (0.433). The residual formulation adds
   +0.017 to GraphSAGE and +0.015 to the GBDT. Neighbour statistics add +0.008–0.013 to the GBDT. Message passing
   therefore adds nothing that the residual and precomputed neighbourhood statistics don't already give.
3. **F5 decides design-macro.** Only the GBDTs beat size sort on F5 (0.367–0.371 vs 0.364). Every neural model is below
   it (0.296–0.357), and F5 holds 5 of the 10 ISPD-19 designs. Trees saturate on out-of-range scales; neural networks
   don't.
4. **F7 is the most sensitive family.** Plain neural models get 0.32 against 0.44 for size sort; the residual and
   neighbour-statistics models get up to 0.48–0.49. The residual protects the models against unlearning size on an
   unusual family.
5. **ISPD-18: the plain MLP is best.** GraphSAGE does not add to it, and the residual and neighbour statistics hurt,
   because size has no signal there. GCN with the residual collapses (0.229).
6. **The family spread is large.** Per-family deltas have SD 0.05–0.10, so the within-design intervals (±0.01)
   overstate how certain an "A beats B on new netlists" claim is.

**Takeaway:** message passing does not beat a per-net GBDT given simple neighbourhood statistics.

### Phase 5: focused ablations, importances, other labels

**(a) GraphSAGE aggregation over large neighbourhoods** (residual, `lofo19`, family-macro P@K):

| aggregation | depth 1 | depth 2 |
|---|---|---|
| uniform mean | 0.450 | 0.451 |
| **overlap-area-weighted mean** | 0.455 | **0.458** [0.445, 0.469] |
| max | 0.428 | 0.439 |
| mean of top-32 neighbours by overlap area | 0.438 | 0.435 |
| mean of top-64 neighbours by overlap area | 0.432 | 0.433 |

**(b) Which neighbourhood information matters** (GBDT residual, `lofo19`, family-macro P@K):

| variant | P@K | change |
|---|---|---|
| no neighbour statistics | 0.448 | — |
| + 1-hop statistics only | 0.458 | +0.010 |
| + size-based statistics only (1 + 2 hop) | 0.462 | +0.014 |
| + area-based statistics only (1 + 2 hop) | 0.461 | +0.013 |
| + all statistics | 0.461 | +0.013 |
| all statistics, minus every degree/density feature | 0.443 | −0.018 vs all |

Without the density features, F8 drops from 0.444 to 0.373.

**(c) GBDT gain importances** (top 10, mean over folds × 3 seeds, fold min–max in brackets):

| rank | ISPD-19, GBDT + nbr residual | gain % | ISPD-18, GBDT | gain % |
|---|---|---|---|---|
| 1 | `est_vertices_pct` | 16.9 (3.8–24.2) | `p_spread_pct` (pin spread) | 16.9 (7.5–25.4) |
| 2 | `g_area_L2_pct` (metal3 guide area) | 9.1 (1.4–13.9) | `p_hpwl_pct` | 11.5 (6.8–17.6) |
| 3 | `est_vertices` | 4.6 (2.3–7.0) | `dens_ovl_ratio` | 4.9 (4.0–5.3) |
| 4 | `p_acc_mean_pct` (access boxes per pin) | 4.1 (2.0–5.7) | `g_area_pct` | 4.7 (1.5–10.6) |
| 5 | `p_maxlayer_pct` | 2.8 (1.1–4.4) | `p_hpwl` | 3.6 (2.1–8.5) |
| 6 | `g_nstrips_pct` | 2.7 (1.7–3.1) | `dens_deg` | 3.3 (2.3–3.9) |
| 7 | `p_frac_L0` (pins on metal1) | 2.6 (0.0–5.7) | `p_acc_mean` | 3.0 (1.6–4.3) |
| 8 | `dens_ovl_ratio` | 2.5 (1.4–4.7) | `p_acc_mean_pct` | 3.0 (1.7–3.5) |
| 9 | `p_acc_min_pct` | 2.2 (1.4–2.8) | `dens_ovl_ratio_pct` | 2.7 (2.4–3.5) |
| 10 | `nb2_mean_area_pct` (2-hop mean area) | 2.1 (1.6–3.5) | `p_bbox_h_pct` | 2.1 (1.4–3.1) |

Group shares in the ISPD-19 model: size features 22 %, the 11 neighbour statistics 12 % (21 % in the F5 fold), density
features 9 %.

**(d) Other labels** (family-macro P@K, ISPD-19; GBDTs retrained per label, neural models reuse the `y_persist12`
configuration):

| label | size sort | GBDT | GBDT + nbr residual | MLP residual | GraphSAGE residual |
|---|---|---|---|---|---|
| `y_persist12` | 0.416 | 0.433 | **0.461** | 0.439 | 0.451 |
| `y_any` | 0.448 | 0.484 | **0.507** | 0.474 | 0.471 |
| `y_resolved` | 0.271 | 0.283 | 0.289 | **0.299** | 0.287 |

**Analysis.**
1. **The useful graph information is local and simple.** One hop gives almost all the gain (+0.010 of +0.013); 2 hops
   add +0.003, within noise. Size- and area-based statistics are interchangeable. The density features (how crowded
   the net's guide is) matter most.
2. **Weighting neighbours by overlap area is the one aggregation change that helps the GNN** (0.451 → 0.458). It still
   falls short of the GBDT, and it was the best of 10 variants chosen afterwards, so it is optimistic.
3. **Top-k truncation hurts F5 badly** (0.27–0.31 vs 0.364): on large designs the weak, many neighbours carry the
   congestion signal.
4. **What the models learn.** On ISPD-19: size, mid-layer (metal3) guide area, pin access difficulty and pin layer. On
   ISPD-18: pin spread and HPWL, i.e. long nets with spread-out (often macro) pins, and size is not in the top 12. This
   matches the Phase 1 diagnostic.
5. **`y_resolved` is hard for every model** (≈ 0.29; F8 about 0.05). "Fixable but difficult" nets look like other
   rerouted nets before routing. This is a first sign that pre-routing information has a ceiling.

**Takeaway:** neighbourhood information is local, and hand-built features capture it; graph learning has nothing left
to find.

---

## 6. Router-use phases (6–9): does the prediction help routing?

These phases answer RQ4 for levers based on ordering, cost and skipping. The common design:
- **Arms:** the oracle list (true labels), the model's list (Phase 5 GBDT + nbr residual, leave-one-family-out), size
  sort's list, and random lists of the same size (2–3 seeds).
- **Measurements:** deterministic score and vertex-work.
- **List size:** K = number of positives of the relevant label.

### Phase 6: iteration-0 levers that already exist in Dr. CU (D5 ordering, D6 history warm start)

**Setup:**
- **Designs:** ispd19_test3, 4, 5, 9; K = `y_persist12` positives (417 / 5,288 / 801 / 48,765).
- **Router:** a copy (`src_p6`) that adds only an iteration-0 guide-grid dump. Its baselines reproduce the label-source
  census and score exactly.
- **D5:** route the K listed nets first, in a separate first phase of iteration 0.
- **D6:** pre-load the history cost from a map: either the oracle's final history map (leaky upper bound) or maps built
  from the guides of the listed nets.

**Precision of the lists:**

| design | size sort | model | overlap between the two lists |
|---|---|---|---|
| test3 | 0.35 | 0.38 | 71 % |
| test4 | 0.44 | 0.48 | 45 % |
| test5 | 0.28 | 0.45 | 43 % |
| test9 | 0.343 | 0.346 | **90 %** |

**D5: route the top-K nets first** (Δ vertex-work % / Δ score % vs baseline; lower is better):

| design | oracle | size sort | **model** | random, 3 lists (min…max) |
|---|---|---|---|---|
| test3 | −6.21 / −1.14 | −8.95 / +0.91 | **+0.60 / −0.15** | −0.84…+4.42 / +1.12…+3.77 |
| test4 | −4.81 / +1.29 | +2.97 / −1.23 | **−0.23 / −0.19** | −2.52…−1.96 / −1.20…+0.58 |
| test5 | −0.72 / +0.11 | +0.95 / −0.06 | **−0.56 / −0.43** | −0.89…−0.19 / −0.26…+0.48 |
| test9 | +0.02 / −0.34 | −0.36 / +0.25 | **−0.25 / +0.15** | not run |

**D6: history-cost warm start:**

| design | oracle final hist map | guide map, oracle nets | guide map, model | guide map, random (min…max) |
|---|---|---|---|---|
| test3 | +5.46 / +3.31 | +32.4 / +34.2 | +41.0 / +30.3 | +13.6…+24.9 / +12.1…+19.4 |
| test4 | +1.45 / +0.14 | +15.5 / +3.05 | +9.76 / +2.06 | +1.14…+4.78 / +0.10…+2.03 |
| test5 | **−1.69 / −0.27** | +0.65 / +0.62 | +2.56 / +0.43 | −1.06…−0.28 / −0.01…+0.34 |
| test9 | **−3.87 / −0.32** | +12.2 / +19.0 | +18.7 / +24.2 | not run |

The true-label guide map on test3 at 0.1× and 0.01× strength: +32.6 / +34.3 % and +31.9 / +28.5 %, no better than 1×.

**Analysis.**
1. **D5 with the model's list moves results by less than ±0.6 %.** On vertex-work it is never better than a random list
   of the same size; on test4 all three random lists save more (−2.0 to −2.5 % vs −0.2 %). On score it beats all random
   lists on test3 and test5, but on test3 that is mostly because random reordering *hurts* there (+1.1 to +3.8 %).
2. **Even the oracle list doesn't improve both work and score on any design.** It saves work on test3/test4 (−5 to −6 %)
   but worsens score on test4 (+1.3 %). When the target itself is not reachable with perfect knowledge, a better model
   cannot reach it either.
3. **Guide-based history maps are harmful whatever the net list,** including the true labels. The guide footprint is 70×
   to 3,800× larger than the oracle's final history map (test5: 13.4 M grid points vs 3.5 k). The damage barely
   changes over a 100× range of strength, which points to the *presence* of history entries over a large area. The
   exact mechanism inside the router was not traced.
4. **The only gain is the oracle's final history map on the two most congested designs** (−3.9 % work on test9, −1.7 % on
   test5). It comes from the baseline's own final state, so it cannot be produced at iteration 0, and no predictor-built
   map recovers any of it.
5. **Detailed routing is chaotic on small designs.** Reordering an arbitrary net set moves score by several percent on
   test3. Any effect smaller than that needs random-list controls to interpret.

**Takeaway:** at iteration 0, neither existing intervention turns the critical-net list into a faster or better run.

### Phase 7: skip rerouting predicted-hopeless nets (runtime lever)

**Motivation.** Nets that are rerouted in every round and still unresolved at the end take a large share of all maze
work:

| design | hopeless nets | share of total vertex-work |
|---|---|---|
| test3 | 169 | 29 % |
| test4 | 2,859 | 48 % |
| test5 | 777 | 47 % |
| test9 | 48,765 | 41 % |

**Router change** (`src_p7`, default off; flags-off output identical to Phase 6):
- `-skipRerouteNetsFile F -skipRerouteFromIter R`: listed nets keep their current, still-violating route from RRR
  iteration R on. They stay in the cost bookkeeping, so other nets still see them.
- `-rrrNetRerouteCap k`: an online rule with no prediction; a net stops being rerouted after k RRR reroutes.
- **Comparisons:** "one fewer RRR iteration" (`-rrrIters 3`) and random lists.

**Results** (Δ vertex-work % / Δ score %). **Every variant is worse than baseline on score and on unresolved nets.**

| design | model (f1) | size (f1) | oracle (f1) | model (f2) | oracle (f2) | cap 1 | cap 2 | one fewer iteration |
|---|---|---|---|---|---|---|---|---|
| test3 | −28.4 / +14.1 | −28.5 / +13.5 | −23.7 / +11.3 | −24.7 / +7.7 | −22.5 / +6.4 | −45.2 / +36.4 | −27.8 / +9.2 | −15.4 / +8.3 |
| test4 | −19.2 / +16.4 | −21.4 / +17.6 | −28.5 / +25.8 | −20.0 / +4.8 | −31.1 / +14.1 | −54.3 / +35.1 | −27.0 / +16.5 | −31.4 / +10.9 |
| test5 | −35.0 / +1.58 | −32.6 / +1.09 | **−46.7 / +0.26** | −28.7 / +1.41 | −38.3 / +1.20 | −40.0 / +3.27 | −24.5 / +0.44 | −25.0 / +0.37 |
| test9 | −45.1 / +4.55 | −45.2 / +4.46 | −38.0 / +3.40 | — | — | **−26.4 / +0.37** | — | −28.4 / +1.86 |

(f1 / f2 = skip from RRR iteration 1 / 2. List precision vs the hopeless set: model 0.24 / 0.35 / 0.43 / 0.35, size
0.18 / 0.29 / 0.28 / 0.34.)

**Score cost per 1 % of vertex-work saved** (lower is better):

| design | best rule without prediction | model list | size list | oracle list |
|---|---|---|---|---|
| test3 | 0.33 (cap 2) | 0.31 | 0.41 | 0.28 |
| test4 | 0.35 (one fewer iteration) | 0.24 | 0.17 | 0.45 |
| test5 | **0.015** (one fewer iteration) | 0.045 | 0.033 | 0.006 |
| test9 | **0.014** (cap 1) | 0.10 | 0.10 | 0.09 |

**Analysis.**
1. **The repeated reroutes are not wasted.** Skipping them loses quality on every design, even when only the truly
   hopeless nets are skipped (+3 to +26 % score on three of four designs). A likely reason (not traced inside the router)
   is that rerouting a hopeless net still moves its wires, which helps its *neighbours* resolve. The extra score comes mostly from shorts and spacing violations
   left behind.
2. **The model adds nothing over size or online information.** On test9 the model and size lists are 90 % the same nets.
   Among nets that fail round 1, the model separates the hopeless ones with AUC 0.76 / 0.74 (test5 / test4) and about
   0.52 (test3 / test9). After round 1, simply knowing that a net failed is as informative.
3. **The cheapest knobs need no ML.** One fewer iteration or a reroute cap gives about 25 % less work for +0.4 % score on
   test5 and test9. On test9, cap 1 skips exactly the hopeless set from iteration 2, so the online rule *is* the oracle.
4. **On test3 and test4 the model list has a lower ratio,** but only where the score cost is large (+5–8 %), which is
   unacceptable. On test3 the margin is also within the swing of random lists (+0.5 to +7.4 %).

**Takeaway:** prediction does not buy a better runtime/quality trade-off than simple rules.

### Phase 8: route critical nets first *within* each RRR round

**Motivation.** Phase 6 reordered only iteration 0. Dr. CU has no priority mechanism inside RRR rounds, so a new one was
added.

**Router change** (`src_p8`, default off): each round's violating nets are split into a priority set and the rest. The
priority set is routed in its own first sub-phase, or LAST in a variant. The census confirms the split on every run.

**Sets compared:**
- oracle: nets remaining through all rounds; nets remaining after this round; "fixable-late" nets;
- the Phase 5 GBDT top-K, and size top-K;
- online signals: top violation cost; failed in an earlier round;
- 3 random subsets of the violating nets, of the same size.

**Results** (Dr. CU score estimate; Δ vertex-work % / Δ score %; unresolved nets in brackets):

| set | test3 | test4 | test5 |
|---|---|---|---|
| baseline (unresolved) | (152) | (2,497) | (775) |
| oracle: remaining through all rounds | +7.10 / +1.44 (170) | +5.38 / **−1.56** (2,425) | −0.51 / +0.58 (791) |
| oracle: remaining after this round | +2.95 / +3.26 (179) | +7.26 / −0.59 (2,544) | +0.25 / +0.37 (788) |
| oracle: fixable-late | +8.48 / +4.37 (202) | — | −1.24 / −0.07 (786) |
| model top-K | +1.90 / +0.30 (172) | +8.28 / −0.59 (2,463) | −0.33 / +0.20 (778) |
| size top-K | +3.80 / +2.20 (173) | +11.72 / +0.32 (2,589) | +0.46 / +0.00 (770) |
| online: top violation cost | +2.36 / +1.19 (168) | +22.40 / +5.64 (3,159) | −0.23 / +1.10 (791) |
| online: failed earlier | +1.46 / +3.14 (176) | +7.96 / +13.05 (3,614) | +0.13 / +0.67 (795) |
| random subsets (3 seeds) | −0.36…+0.57 / +0.24…+1.33 | +5.96…+7.12 / +4.24…+5.70 | −0.73…−0.27 / −0.21…+0.64 |
| LAST: model top-K | +6.16 / +0.36 | +2.04 / **−4.08** (2,016) | −0.98 / +0.58 |
| LAST: oracle remaining through all | +5.90 / +3.41 | — | −1.46 / −0.23 |

Only the baseline was run on ispd19_test9 for this phase (11.0 G vertex-work, 39,938 unresolved).

**Analysis.**
1. **No set improves work and score together on more than one design,** whether oracle, model, size or online.
2. **The oracle is inconsistent.** It is worse on test3 (+1.4 %) and test5 (+0.6 %), and better on test4 (−1.6 %) but
   at +5.4 % work.
3. **Online signals are worse than random** on score: putting the worst nets first concentrates congestion early.
4. **Routing LAST helps on some designs and hurts on others** (test4 model LAST −4.1 %, test5 +0.6 %). This sign flip,
   with the random controls moving by ±1–6 %, shows that the effect depends on the design and is not systematic.
5. **A likely mechanism (not traced in the code).** Within a round, the router already raises the cost of violations and history. Changing the order
   mainly changes *which* nets take the contested resources first. That reshuffles the outcome rather than improving
   it.

**Takeaway:** reordering inside RRR rounds is not a usable lever in Dr. CU, with any set.

### Phase 9: oracle critical-first on all 20 designs, official Innovus score

**Motivation.** Phases 6–8 used 3–4 designs and the router's score estimate. Phase 9 tests the best case (the true
`y_persist12` list, routed first in iteration 0) on every benchmark, with the official evaluator. The control is a
random list of the same size. All 60 solutions are valid, with 0 open nets.

| design | K | Δ persistent nets, oracle / random | Δ official score, oracle | Δ official score, random | Δ vertex-work, oracle / random |
|---|---|---|---|---|---|
| ispd18_test1 | 13 | +23.1 % / +30.8 % | +0.01 % | +0.01 % | −3.55 % / −0.40 % |
| ispd18_test2 | 242 | −0.8 % / +4.1 % | −0.01 % | +0.00 % | +0.52 % / +0.10 % |
| ispd18_test3 | 659 | +0.3 % / +0.8 % | −0.01 % | −0.03 % | +0.40 % / +2.24 % |
| ispd18_test4 | 1,398 | +0.3 % / −1.3 % | −0.01 % | −0.07 % | +0.16 % / +3.80 % |
| ispd18_test5 | 669 | −5.2 % / −2.4 % | +0.03 % | −0.00 % | −0.36 % / −0.67 % |
| ispd18_test6 | 307 | −5.2 % / +3.3 % | +0.08 % | +0.08 % | −0.92 % / +1.66 % |
| ispd18_test7 | 1,457 | −3.2 % / −1.7 % | −0.01 % | −0.01 % | −0.82 % / −0.64 % |
| ispd18_test8 | 1,517 | −6.5 % / −2.8 % | −0.00 % | −0.01 % | −2.17 % / −1.06 % |
| ispd18_test9 | 426 | −10.3 % / −3.5 % | +0.00 % | +0.02 % | −1.11 % / +0.21 % |
| ispd18_test10 | 3,722 | +0.0 % / −1.0 % | **−1.42 %** | **−1.16 %** | +0.36 % / −0.07 % |
| ispd19_test1 | 405 | +10.4 % / +8.6 % | +0.89 % | +0.40 % | +4.52 % / −0.12 % |
| ispd19_test2 | 6,331 | −1.1 % / −1.5 % | +0.16 % | +0.44 % | −5.18 % / −4.25 % |
| ispd19_test3 | 417 | −10.8 % / −4.6 % | +0.26 % | +0.18 % | −6.21 % / −0.84 % |
| ispd19_test4 | 5,288 | −2.6 % / +1.9 % | **+1.24 %** | **−0.91 %** | −4.81 % / −1.96 % |
| ispd19_test5 | 801 | −1.5 % / −2.5 % | +0.25 % | +0.44 % | −0.72 % / −0.89 % |
| ispd19_test6 | 14,400 | +2.6 % / −0.5 % | +0.13 % | −0.31 % | +0.83 % / −0.89 % |
| ispd19_test7 | 19,522 | −11.6 % / −0.2 % | +0.64 % | +0.28 % | −1.22 % / −0.55 % |
| ispd19_test8 | 30,486 | −12.8 % / −2.3 % | +0.07 % | −0.08 % | −0.45 % / −0.73 % |
| ispd19_test9 | 48,765 | −14.0 % / −1.7 % | −0.10 % | −0.11 % | +0.02 % / −0.50 % |
| ispd19_test10 | 46,701 | −12.6 % / −1.7 % | +0.20 % | −0.04 % | −0.13 % / −0.45 % |

**Analysis.**
1. **Routing the oracle first does reduce the number of persistent nets** on the large ISPD-19 designs (−11.6 to −14.0 %
   on test7–10, vs about −2 % for random). The lever "works" on its own target.
2. **That does not reach the final score.** The official score is within ±0.1 % on 13 of 20 designs for both oracle and
   random. Where it moves, oracle and random move together (ispd18_test10: −1.42 % vs −1.16 %), or the oracle is worse
   (ispd19_test4: +1.24 % vs −0.91 %; ispd19_test7: +0.64 % vs +0.28 %).
3. **Fewer rerouted nets ≠ better routing.** Nets that are fixed earlier free some RRR effort, but the final violations
   are set by local resource conflicts, which the ordering doesn't remove.

**Takeaway:** even perfect knowledge of the critical nets does not improve routing through ordering. This motivated
Phase 10 (is the predictor the bottleneck?) and Phase 11 (other labels, other inputs, other levers).

---

## 7. Fair-tuning comparison (Phase 10): tuned GNNs and a graph transformer vs a tuned GBDT

**Motivation.** Phase 4's GNNs were simple and lightly swept (4 configurations), while the GBDT was never tuned. The
negative RQ2 result could have come from an unfair comparison. Phase 10 gave every model, the GBDT included, the same
modern architecture options and the same tuning budget, with the criterion fixed beforehand.

**Setup:**
- **Models:** the neural models of section 4.6 and the tuned GBDT of section 4.3 on three input sets.
- **New inputs:** G-cell congestion features (`gc`), to give the models information that neighbour statistics lack.
- **Tuning:** Optuna TPE, 24 completed/pruned trials on the inner split of the training families, 3-seed retrain,
  `lofo19`.
- **Matched reference:** the GBDT tuned on the neural models' own inputs (base + nbr + gc).
- **Criterion:** a neural model must beat the matched tuned GBDT with the paired 95 % interval above 0 and ≥ 4/6
  families better.

**Results (P@K):**

| model | F1 | F3 | F5 | F6 | F7 | F8 | fam-macro [95 %] | design-macro | Δ vs matched GBDT [95 %] | fams > 0 | Δ vs size [95 %] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| size sort | 0.593 | 0.470 | 0.364 | 0.350 | 0.439 | 0.282 | 0.416 [0.405, 0.429] | 0.396 | | | |
| Phase 4 GBDT + nbr (bar) | 0.595 | 0.503 | 0.369 | 0.374 | 0.483 | 0.444 | 0.461 | 0.424 | +0.011 | 5/6 | +0.045 |
| **tuned GBDT base+nbr** | 0.602 | 0.501 | 0.369 | 0.366 | 0.482 | 0.461 | **0.463 [0.451, 0.474]** | **0.425** | +0.013 | 4/6 | **+0.047 [+0.040, +0.055]** |
| tuned GBDT base+nbr+gc (matched) | 0.591 | 0.482 | 0.369 | 0.369 | 0.471 | 0.419 | 0.450 [0.438, 0.461] | 0.418 | — | — | +0.034 |
| tuned GBDT base+gc | 0.598 | 0.499 | 0.366 | 0.363 | 0.467 | 0.383 | 0.446 | 0.414 | −0.004 | 2/6 | +0.030 |
| GBDT base+nbr, Phase 4 params | 0.610 | 0.501 | 0.368 | 0.363 | 0.484 | 0.444 | 0.462 | 0.424 | +0.012 | 4/6 | +0.045 |
| MLP | 0.594 | 0.501 | 0.331 | 0.351 | 0.454 | 0.344 | 0.429 | 0.390 | −0.021 [−0.027, −0.016] | 2/6 | +0.013 |
| GraphSAGE (mean) | 0.597 | 0.504 | 0.338 | 0.352 | 0.385 | 0.365 | 0.423 | 0.389 | −0.027 [−0.033, −0.021] | 2/6 | +0.007 |
| GraphSAGE (area-weighted) | 0.561 | 0.507 | 0.324 | 0.314 | 0.370 | 0.313 | 0.398 | 0.368 | −0.052 [−0.058, −0.045] | 1/6 | −0.018 |
| GCN | 0.540 | 0.493 | 0.331 | 0.340 | 0.432 | 0.357 | 0.415 | 0.382 | −0.035 [−0.042, −0.028] | 1/6 | −0.001 |
| GATv2 + edge features | 0.555 | 0.501 | 0.345 | 0.369 | 0.478 | 0.343 | 0.432 | 0.397 | −0.019 [−0.025, −0.012] | 2/6 | +0.015 |
| hop-token transformer | 0.526 | 0.502 | 0.354 | 0.322 | 0.465 | 0.380 | 0.425 | 0.397 | −0.025 [−0.031, −0.017] | 1/6 | +0.008 |

PR-AUC follows the same order: tuned GBDT 0.437; neural models 0.353–0.389.

**Problems during the run, and how they were handled:**
- **GPU memory on shared cards.** Another user held 52–58 GB per GPU. Trials that ran out of memory were first recorded
  as failures, which biased the search toward small models. The runs were stopped and restarted with:
  - wait-and-retry of the same configuration;
  - a budget that counts only completed or pruned trials;
  - gradient accumulation;
  - chunked exact global attention.
- **Invalid result excluded.** The first MLP F3 result (19 of 24 trials failed) is kept as `*_INVALID_19of24oom` and
  excluded.
- **Two still-failing trials** (area-weighted SAGE, F8) were re-scored on a free GPU (0.338 and 0.364, both below the
  selected 0.425), so the selection is unchanged.
- **GINE was not implemented;** GATv2 with edge features is the edge-aware model.

**Analysis.**
1. **Kill criterion met.** Every neural model is *significantly worse* than the matched GBDT; all six intervals lie
   below 0. None is ahead on more than 2 of 6 families.
2. **Tuning the GBDT adds nothing** (tuned 0.463, untuned 0.462, Phase 4 0.461). The limit is the information in the
   inputs, not the learner or its hyperparameters.
3. **The graph adds nothing over the per-net features.** The best GNN (GATv2, 0.432) and the MLP (0.429) differ by
   0.003. Deeper models, attention, multi-hop tokens and global attention did not help.
4. **Neural models generalise worse to unseen families,** most visibly on F8 (GBDT 0.461, neural 0.31–0.38), on F5
   (0.32–0.35 vs 0.369) and on F7 for the GraphSAGE variants. With 5–6 training families, the extra flexibility
   overfits family-specific patterns that trees, with their saturating splits, ignore.
5. **G-cell congestion features hurt** (0.463 → 0.450, significant). The guide-based congestion proxy overstates track
   use about 3× and does not transfer across families.
6. **Selection is unstable.** The selected configurations vary a lot across folds (13 k to 2.3 M parameters), and the
   inner-split scores disagree with the test scores. Both are signs that the ranking signal left after size is weak and
   noisy.

**Takeaway:** with a fair, equal tuning budget, GNNs and graph transformers lose to a GBDT on this task. Pre-routing
prediction has reached its ceiling with these inputs (P@K ≈ 0.46).

---

## 8. Online prediction and new levers (Phase 11)

The full write-up is in [phase11/WRITEUP.md](phase11/WRITEUP.md). The plan and every criterion were fixed in
[phase11/PLAN.md](phase11/PLAN.md) on 2026-11-22, before the runs.

**Motivation.** Phases 1–10 left two possible bottlenecks: the inputs (pre-routing information has a ceiling) and the
lever (ordering doesn't help). Phase 11 changed both:
- **A:** labels closer to final quality;
- **B:** inputs from the router itself during routing;
- **C:** levers that give critical nets *more resources* rather than an earlier slot, tested with the oracle first;
- **D:** a follow-up that grew out of C.

### 8.1 A: labels

| label | designs with ≥ 100 positives | share that are `y_persist12` | share rerouted at all | size-sort P@K (mean) |
|---|---|---|---|---|
| `y_drv` | 16 | 39 % | 53 % | 0.213 (`y_persist12` on the same designs: 0.215) |
| `y_detour` | 20 | 4 % | 11 % | 0.106 (base rate 0.10, i.e. chance) |

- ispd18_test1/2 have only cell-internal DRC violations, and ispd19_test1/3 have none, so `y_drv` has no positives
  there.
- `y_drv` positive rates range from 0.2 % (ispd18_test9) to 22.9 % (ispd18_test3).

**Analysis.** `y_drv` overlaps `y_persist12` only partly: 61 % of DRC nets are not persistent reroutes. It is a
different, quality-related target, and it was used as the oracle list in C. `y_detour` is unrelated to rerouting and
size, so it would need different features; it was not modelled.

### 8.2 B: online prediction with routing-time inputs

**Task.** At the start of RRR iteration 1, rank the nets the router is about to rip up by how likely they are to still
violate at iteration 2 (`y_in2`) or after the last iteration (`y_unres`).
- **Population:** 457 k nets over the 10 ISPD-19 designs.
- **Positive rates:** 36–83 % for `y_in2`, 20–27 % for `y_unres` on most designs.

**Router hooks** (`src_p11`, read-only, default off; output byte-identical to the baseline on all 20 designs):
- `-dumpNetVioFile`: per-iteration rip-up set with violation cost, nets still violating at the end, iteration-0 routed
  geometry;
- `-dumpVioEdgesFile`: every violating routing edge, with its type.

**Features (31 routing-time + 23 conflict-graph):**
- **Own outcome:** violation cost, number of violating edges, routed wirelength and vias, wirelength / pin HPWL.
- **Neighbours in the guide-overlap graph:** how many are also ripped up (count, fraction, area-weighted fraction), and
  their summed and maximum violation cost.
- **G-cell maps from routed wires:** others' track utilisation, fraction of hot cells, excess over the layer's 90th
  percentile, density of violating nets' wires.
- **Conflict graph.** Each violating edge is matched to other nets' wires and vias within one pitch. Per net: edge
  counts by type (short, spacing, via, pin/obstacle, wrong-way, extension), conflict degree and partners also ripped up,
  partners' cost/degree/size, and the share of cost on partnerless or wrong-way edges.
- Percentiles within the rip-up set.

**`y_in2` (family-macro P@K and PR-AUC):**

| model | F1 | F3 | F5 | F6 | F7 | F8 | P@K [95 %] | Δ vs pre-routing GBDT [95 %] | fams | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|---|
| size alone | 0.699 | 0.597 | 0.459 | 0.484 | 0.694 | 0.874 | 0.635 | −0.008 | 2/6 | 0.690 |
| own violation cost alone | 0.696 | 0.568 | 0.456 | 0.523 | 0.645 | 0.959 | 0.641 | −0.001 | 3/6 | 0.699 |
| neighbours' violation cost alone | 0.669 | 0.583 | 0.451 | 0.482 | 0.720 | 0.926 | 0.639 | −0.004 | 3/6 | 0.685 |
| Phase 10 GBDT, as is | 0.693 | 0.612 | 0.466 | 0.490 | 0.717 | 0.907 | 0.647 | +0.005 | 3/6 | 0.708 |
| GBDT pre-routing (reference) | 0.709 | 0.566 | 0.461 | 0.512 | 0.692 | 0.914 | 0.642 [0.632, 0.651] | — | — | 0.691 |
| **GBDT pre + routing-time** | 0.737 | 0.614 | 0.484 | 0.576 | 0.683 | 0.946 | **0.673** [0.663, 0.682] | **+0.031** [+0.025, +0.038] | 5/6 | 0.743 |
| GBDT routing-time only | 0.719 | 0.622 | 0.500 | 0.588 | 0.686 | 0.934 | 0.675 | +0.033 [+0.024, +0.041] | 5/6 | 0.738 |
| **GBDT pre + routing + conflict** | 0.746 | 0.623 | 0.485 | 0.580 | 0.681 | 0.959 | **0.679** [0.669, 0.686] | +0.037 [+0.029, +0.044] | 5/6 | **0.748** |
| GBDT routing + conflict | 0.723 | 0.625 | 0.480 | 0.580 | 0.658 | 0.939 | 0.667 | +0.025 | 5/6 | 0.736 |
| GATv2, routing-time | 0.719 | 0.622 | 0.487 | 0.567 | 0.663 | 0.944 | 0.667 | +0.024 | 5/6 | 0.739 |
| GraphSAGE, routing-time | 0.714 | 0.622 | 0.485 | 0.547 | 0.678 | 0.944 | 0.665 | +0.023 | 5/6 | 0.733 |
| GCN, routing-time | 0.715 | 0.626 | 0.489 | 0.564 | 0.634 | 0.950 | 0.663 | +0.021 | 5/6 | 0.737 |
| MLP, routing-time | 0.719 | 0.621 | 0.481 | 0.534 | 0.661 | 0.932 | 0.658 | +0.016 | 5/6 | 0.722 |

Against the routing-time GBDT (0.673), on the same bootstrap replicates:

| model | Δ [95 %] | fams better | verdict |
|---|---|---|---|
| + conflict graph | +0.005 [+0.001, +0.010] | 5/6 | better |
| routing-time + conflict only | −0.006 [−0.010, +0.000] | 2/6 | no clear difference |
| GATv2 | −0.007 [−0.011, −0.001] | 2/6 | worse |
| GraphSAGE | −0.009 [−0.014, −0.002] | 2/6 | worse |
| GCN | −0.010 [−0.016, −0.004] | 3/6 | worse |
| MLP | −0.015 [−0.020, −0.009] | 1/6 | worse |

**`y_unres`:**

| model | F1 | F3 | F5 | F6 | F7 | F8 | P@K | Δ vs pre-routing GBDT [95 %] | fams | PR-AUC |
|---|---|---|---|---|---|---|---|---|---|---|
| size alone | 0.550 | 0.569 | 0.392 | 0.212 | 0.314 | 0.832 | 0.478 | +0.001 | 3/6 | 0.454 |
| own violation cost alone | 0.728 | 0.443 | 0.346 | 0.277 | 0.365 | 0.975 | 0.522 | +0.046 [+0.026, +0.065] | 4/6 | 0.515 |
| GBDT pre-routing (reference) | 0.562 | 0.553 | 0.394 | 0.185 | 0.286 | 0.881 | 0.477 | — | — | 0.461 |
| **GBDT pre + routing-time** | 0.629 | 0.550 | 0.405 | 0.270 | 0.382 | 0.960 | **0.533** | **+0.056** [+0.044, +0.069] | 5/6 | 0.525 |
| GBDT routing-time only | 0.544 | 0.544 | 0.436 | 0.307 | 0.374 | 0.951 | 0.526 | +0.049 | 4/6 | 0.512 |
| GBDT pre + routing + conflict | 0.554 | 0.561 | 0.426 | 0.304 | 0.384 | 0.965 | 0.532 | +0.056 | 5/6 | **0.549** |
| GBDT routing + conflict | 0.580 | 0.564 | 0.420 | 0.299 | 0.369 | 0.956 | 0.531 | +0.055 | 6/6 | 0.528 |

**Analysis.**
1. **The criterion is met for both labels:** the interval excludes 0 and 5/6 families improve. This is the project's
   clearest positive prediction result.
2. **The gain is small in absolute terms, and simple signals carry much of it.** For `y_unres`, the net's own violation
   cost alone reaches 0.522 of the GBDT's 0.533. The routing-time-only GBDT matches the full one, so the pre-routing
   features add little once the router's own outcome is known.
3. **Routing-time information beats model capacity.** The gain from new inputs (+0.031 / +0.056) is larger than any
   architecture gain in Phases 4–10 (at most +0.015 over the matched baseline).
4. **The GBDT is still the best learner.** All four networks beat the pre-routing GBDT but lose to the routing-time GBDT
   on the same inputs. The Phase 10 pattern repeats.
5. **The conflict graph adds little.** +0.005 on `y_in2`; PR-AUC improves on `y_unres` (0.525 → 0.549) but P@K does not.
   On the large ISPD-19 designs about 60 % of violating edges have no partner net and are not pin or obstacle edges;
   most are wrong-way edges. Many violations are not net-to-net conflicts that a graph would capture.
6. **The positive rate is high in the online task** (36–83 %). P@K values of 0.6–0.9 therefore mean much less than the
   0.46 of the offline task; on F8 (83 % positive) almost everything is positive.

### 8.3 C: oracle stage, guide margin and extra RRR effort

**Levers** (`src_p11`, default off):
- **L1:** `-extraGuideExpandNetsFile` / `-extraGuideExpand k`. Listed nets get k extra pitches of guide expansion in
  iteration 0.
- **L2:** `-extraRrrIters n` / `-extraRrrNetsFile`. After the normal iterations, n more RRR iterations reroute only
  listed nets that still violate (with no list, every violating net).

**Arms** (4 dev designs: ispd18_test5, ispd18_test10, ispd19_test7, ispd19_test4; official Innovus score):

| arm | lever | list |
|---|---|---|
| g2_drv, g4_drv | L1 k = 2, 4 | oracle (`y_drv`) |
| g2_rs1/2, g4_rs1/2 | L1 | size-matched random: for each oracle net, a non-oracle net from the same est_vertices bin (20 quantile bins; shortfall carried to the next smaller bin), 2 seeds |
| x2_drv | L2 n = 2 | oracle |
| x2_ru1/2 | L2 | random nets from the baseline's unresolved set, as many as \|oracle ∩ unresolved\| (the only listed nets L2 can act on), 2 seeds |
| x2_all | L2 | every violating net |

**Go criterion:**
- the oracle beats the baseline on ≥ 3/4 designs;
- it beats both random lists on ≥ 3/4;
- its mean gain over random exceeds the spread between the two random lists;
- for L2, it must also beat x2_all, or match it at lower vertex-work.

**Verdict:**

| lever | oracle < baseline | oracle < both random | mean gain vs random | random spread | oracle < x2_all | verdict |
|---|---|---|---|---|---|---|
| L1 k = 2 | 3/4 | 2/4 | +0.24 % | 0.17 % | — | **NO-GO** |
| L1 k = 4 | 3/4 | 2/4 | +0.06 % | 0.62 % | — | **NO-GO** |
| L2 n = 2 | 4/4 | 3/4 | −0.06 % | 0.35 % | 4/4 (+0.36 %, less work on all 4) | **NO-GO** |

**Innovus score vs baseline, every arm:**

| design | g2_drv | g2_rs1 | g2_rs2 | g4_drv | g4_rs1 | g4_rs2 | x2_all | x2_drv | x2_ru1 | x2_ru2 |
|---|---|---|---|---|---|---|---|---|---|---|
| ispd18_test5 | −0.00 % | +0.01 % | −0.00 % | −0.03 % | +0.02 % | +0.02 % | −0.00 % | −0.01 % | −0.00 % | −0.00 % |
| ispd18_test10 | +0.08 % | −0.95 % | −1.09 % | −0.84 % | −0.59 % | −1.01 % | −1.67 % | −1.96 % | −0.99 % | −1.89 % |
| ispd19_test7 | −0.13 % | −0.11 % | −0.07 % | −0.14 % | −0.11 % | −0.06 % | +0.27 % | −0.26 % | −0.14 % | +0.05 % |
| ispd19_test4 | −0.65 % | +1.16 % | +1.67 % | +0.07 % | +1.17 % | −0.86 % | −3.62 % | −4.20 % | −5.03 % | −5.27 % |

All 40 solutions are valid. Five runs killed by the memory watchdog (another user's jobs) were rerun; the killed runs
are kept as `*_FAILED_watchdog`.

**Analysis.**
1. **L1, guide margin: no list-specific effect.** Extra room for the oracle nets is no better than extra room for random
   nets of the same size. On ispd18_test10, the random lists help (−0.95 %, −1.09 %) while the oracle at k = 2 does not
   (+0.08 %).
2. **L2, extra effort: the effect is real but not specific to the oracle.** Restricting the extra iterations to oracle
   nets beats rerouting every violating net (4/4, less work). But random nets drawn from the *unresolved* set do just as
   well (−0.06 % vs random) and better on ispd19_test4 (−5.0 to −5.3 % vs −4.2 %). The useful information is "still
   unresolved", which the router already has. The Innovus DRC list adds nothing.
3. **No predicted-list runs were made,** as the rule requires: if the oracle doesn't beat random, a prediction can't.
4. **Side observation:** focusing the extra iterations on nets that are still unresolved looked at least as good as
   x2_all and cheaper. This became D.

### 8.4 D: router-only follow-up, freezing the extra-iteration set

**Router change** (`src_p11d`, `-extraRrrFreeze 1`, default off; flags-off output byte-identical). When the normal
iterations end, the set of nets still violating is frozen, and the extra iterations reroute only those nets. Nets that
become newly violating later are not added. No prediction is involved.

**Test:** x2_frz vs x2_all on all 20 designs, Innovus score.
- **Criterion (fixed before the runs):** x2_frz better on ≥ 14 of 20 designs, and mean relative change < 0.
- **Clean subset:** the 4 designs used to spot the effect are reported separately from the 16 that were not.

| designs | frz better | frz worse | identical | mean frz vs all | median | sign test p |
|---|---|---|---|---|---|---|
| all 20 | 8 | 6 | 6 | −0.105 % | +0.000 % | 0.79 |
| 16 not used to find the effect | 5 | 6 | 5 | −0.018 % | +0.000 % | 1.00 |
| 4 dev designs | 3 | 0 | 1 | −0.454 % | −0.269 % | 0.25 |

**Per design:**

| design | dev | x2_all vs base | x2_frz vs base | frz vs all | vertex-work frz vs all | unresolved base / all / frz |
|---|---|---|---|---|---|---|
| ispd18_test1 | | −0.000 % | −0.000 % | +0.000 % | +0.000 % | 7 / 7 / 7 |
| ispd18_test2 | | −0.001 % | −0.001 % | +0.000 % | +0.000 % | 200 / 198 / 198 |
| ispd18_test3 | | −0.102 % | −0.023 % | +0.079 % | −0.793 % | 563 / 509 / 503 |
| ispd18_test4 | | −0.216 % | −0.206 % | +0.010 % | −0.310 % | 424 / 290 / 285 |
| ispd18_test5 | ✓ | −0.003 % | −0.003 % | +0.000 % | +0.000 % | 540 / 530 / 530 |
| ispd18_test6 | | −0.022 % | −0.022 % | +0.000 % | +0.000 % | 92 / 63 / 63 |
| ispd18_test7 | | +0.021 % | +0.020 % | −0.001 % | −0.074 % | 1,140 / 1,102 / 1,101 |
| ispd18_test8 | | −0.012 % | −0.012 % | +0.000 % | +0.000 % | 1,147 / 1,115 / 1,115 |
| ispd18_test9 | | −0.024 % | −0.024 % | +0.000 % | +0.000 % | 125 / 89 / 89 |
| ispd18_test10 | ✓ | −1.674 % | −2.138 % | −0.472 % | −3.429 % | 2,441 / 1,743 / 1,590 |
| ispd19_test1 | | −0.046 % | +0.023 % | +0.069 % | −2.181 % | 188 / 158 / 159 |
| ispd19_test2 | | −0.436 % | −0.779 % | −0.345 % | −2.648 % | 3,377 / 2,465 / 2,469 |
| ispd19_test3 | | −0.053 % | −0.044 % | +0.009 % | −3.260 % | 152 / 126 / 126 |
| ispd19_test4 | ✓ | −3.619 % | −4.850 % | −1.278 % | −3.925 % | 2,497 / 986 / 899 |
| ispd19_test5 | | +0.073 % | +0.052 % | −0.021 % | −0.017 % | 775 / 754 / 754 |
| ispd19_test6 | | −2.626 % | −2.696 % | −0.072 % | −2.812 % | 7,001 / 3,931 / 3,977 |
| ispd19_test7 | ✓ | +0.272 % | +0.205 % | −0.066 % | −1.745 % | 13,326 / 10,839 / 10,841 |
| ispd19_test8 | | +0.114 % | +0.044 % | −0.070 % | −1.188 % | 19,564 / 15,377 / 15,511 |
| ispd19_test9 | | −1.417 % | −1.383 % | +0.035 % | −1.647 % | 39,938 / 28,151 / 28,697 |
| ispd19_test10 | | −1.291 % | −1.278 % | +0.014 % | −1.701 % | 38,524 / 27,451 / 28,000 |

All 60 solutions are valid. Ten runs broken by a /home disk-full window (not caused by these runs) were rerun, with a
disk-space gate added; the broken runs are kept as `*_FAILED_diskfull`.

**Analysis.**
1. **Criterion not met.** On the 16 clean designs the result is a coin flip (5/6/5, mean −0.018 %). The C observation
   came mostly from two dev designs, ispd19_test4 (−1.28 %) and ispd18_test10 (−0.47 %).
2. **Identical scores mean no net became newly violating** during the extra iterations, so the frozen set equals the
   full set. This happens on most small ISPD-18 designs.
3. **Freezing always saves a little work** (0.3–3.9 % less vertex-work where it differs), but quality goes either way.
   On the large ISPD-19 designs, freezing leaves slightly *more* nets unresolved (e.g. 28,697 vs 28,151 on test9),
   because nets that break later can no longer be repaired.
4. **Extra RRR iterations themselves help the large ISPD-19 designs** (x2_all vs baseline: test4 −3.6 %, test6 −2.6 %,
   test9 −1.4 %, test10 −1.3 %). These designs run only 2–3 rounds because of `adapt()`, so they stop with many
   violations still fixable. This is a larger `rrrIterLimit`, an existing knob, and the only consistent quality gain
   seen in the project. It needs no prediction.
5. **The development-set lesson.** An effect found on 4 designs disappeared on 20. Testing it on all 20 against a
   criterion fixed in advance was necessary to catch this.

---

## 9. Cross-phase analysis

### 9.1 Prediction

| setting | best model | P@K | simple baseline | gain |
|---|---|---|---|---|
| ISPD-19, pre-routing, `y_persist12` | tuned GBDT base+nbr | 0.463 | size sort 0.416 | +0.047 (6/6 families in Phase 4) |
| ISPD-18, pre-routing, `y_persist12` | MLP / GBDT | 0.351 / 0.340 | size sort 0.052 | +0.29 |
| ISPD-19, online, `y_in2` | GBDT pre + routing + conflict | 0.679 | own violation cost 0.641 | +0.038 |
| ISPD-19, online, `y_unres` | GBDT pre + routing | 0.533 | own violation cost 0.522 | +0.011 |

1. **Size dominates on ISPD-19.** The router's own size estimate explains most of what can be predicted before routing.
   Every model's gain is a correction on top of size, and the residual-over-size formulation is the most helpful
   modelling choice.
2. **ISPD-18 is a different problem.** There, macro and I/O pin geometry decides persistence, and learned models are far
   better than size.
3. **The GBDT wins every fair comparison:** before routing, during routing, untuned or tuned (Phases 3, 4, 10, 11). The
   best GNN is 0.003–0.03 below it, and never meaningfully better than an MLP on the same inputs. The exception is
   ISPD-18 in Phase 4, where an MLP is slightly better (+0.011).
4. **Why graph learning doesn't help here:**
   - the useful neighbourhood signal is local and simple (one-hop overlap density), and a hand-built feature captures
     it (Phase 5);
   - with only 5–6 training families, flexible models overfit family-specific patterns, so neural models lose most on
     unseen families (F5, F7, F8);
   - trees saturate on out-of-range sizes, while neural networks extrapolate (Phase 3 raw MLP on F5).
5. **Information beats capacity.** Moving from pre-routing to routing-time inputs gains +0.03 to +0.06. No change of
   architecture gained more than +0.015 over its matched baseline.

### 9.2 Using predictions in the router

| lever | phase | best list | result vs control |
|---|---|---|---|
| Route critical nets first, iteration 0 | 6, 9 | oracle | No better than random; 20-design test: ±0.1 % on 13 designs, the oracle sometimes worse |
| History-cost warm start from guides | 6 | oracle | Worse than baseline for every list |
| Skip reroutes of hopeless nets | 7 | oracle | Worse score everywhere; simple rules give a better trade-off |
| Priority within RRR rounds | 8 | oracle | No set helps on more than one design; online signals worse than random |
| Extra guide margin | 11 C | oracle | Oracle beats random on 2/4 designs only |
| Extra RRR effort for listed nets | 11 C | oracle | Random unresolved nets do as well |
| Freeze extra-iteration set (no ML) | 11 D | — | 8/6/6 on 20 designs; criterion not met |

1. **No lever turned perfect knowledge into better routing** than a random or rule-based control. When the oracle can't
   help, no predictor can, so the bottleneck is the lever, not prediction quality.
2. **A likely reason.** Dr. CU already adapts to critical nets online: its history costs and violation-cost ramp react
   to violations as they appear, and every RRR round reroutes exactly the nets that are still violating. Knowing
   *which* nets will struggle adds little to a loop that finds them anyway one round later. Where extra effort pays off
   (more RRR iterations on large designs), it pays off for any violating net.
3. **Small designs are chaotic.** Any change to order or cost moves the score by up to a few percent on small designs.
   Random-list controls and the 20-design checks prevented two false positives (Phase 6 test5, Phase 11 C → D).

### 9.3 Methodological contributions

- **A family-aware evaluation protocol** that removes the netlist leakage present in the ISPD-18/19 benchmarks (exact
  copies and supersets across contests).
- **Byte-identical instrumentation of Dr. CU:** pin dump, guide grid, per-iteration violation sets, a conflict-graph
  dump, and lever flags, all default off and verified routing-neutral.
- **Paired bootstrap with family-level reporting,** equal tuning budgets for all models, and criteria fixed in advance.
- **Oracle-first testing of router levers,** with size-matched and population-matched random controls.

---

## 10. Threats to validity

| threat | effect | mitigation |
|---|---|---|
| Few netlist families (6 ISPD-19, 4 ISPD-18) | Family-level conclusions are uncertain; bootstrap intervals cover net sampling only | Report families better and per-family SD; paired comparisons |
| F5 dominates design-level numbers | Design-macro favours models that do well on the large copies | Family-macro as the main metric |
| One router, one configuration | Results may not transfer to other routers or settings | Stated as scope |
| Labels from one thread count | Parallel batching could change which nets persist | All router runs used 8 threads; Dr. CU's output is deterministic for a given configuration |
| Small router-experiment sets (Phases 6–8: 3–4 designs; C: 4) | Effects could be design-specific | The two promising signals were re-tested on all 20 designs (Phases 9, 11 D) and did not hold |
| Score estimate in Phases 6–8 | Not the official evaluator | Phases 9 and 11 use the official Innovus evaluation |
| Shared machine | Wall-clock noise | Only deterministic quantities used |
| Shared GPUs (Phase 10) | Out-of-memory failures biased the search | Restarted with retry, accumulation and a budget counting completed trials; invalid runs excluded and kept |
| Selection on few folds | Selected configurations unstable | The same protocol for every model; optimistic best-of-sweep reported only as a bound |

---

## 11. Conclusions and future work

### Conclusions
1. **Routing-critical nets can be predicted, modestly.** Before routing on ISPD-19, P@K 0.463 vs 0.416 for the router's
   own size order. On ISPD-18, 0.35 vs 0.05. During routing, +0.03 to +0.06 over the best pre-routing model.
2. **Graph neural networks and a graph transformer do not beat a GBDT** given simple neighbourhood statistics. This holds
   under equal tuning, before and during routing.
3. **In Dr. CU 2.0, knowing the critical nets, even perfectly, does not improve routing** through ordering, cost warm
   starts, skipping, priority, guide margin or extra effort.
4. **The only consistent quality gain is more RRR iterations on the large ISPD-19 designs** (−1.3 to −3.6 %). It needs
   no prediction.

### Future work (not done)
- **Other routers.** Routers with less online adaptation, or a long iteration tail (e.g. TritonRoute, the OpenROAD
  detailed router), may expose levers where early knowledge matters.
- **Learning the lever, not the list.** For example, adapt the number of RRR iterations or the cost schedule per design
  from early-iteration statistics. The x2_all result suggests there is room on large designs.
- **The remaining offline task.** Predicting `y_drv` and `y_detour` from pre-routing inputs.
- **More families.** More diverse benchmarks would make family-level claims stronger.

---

## 12. File index

| topic | file |
|---|---|
| Short summary for slides | [PROJECT_SUMMARY.md](PROJECT_SUMMARY.md) |
| Model definitions | [../ARCHITECTURES.md](../ARCHITECTURES.md), [phase10/SELECTED_CONFIGS.md](phase10/SELECTED_CONFIGS.md) |
| Dataset | [../DATASET.md](../DATASET.md), [dataset/checkpoint1_summary.md](dataset/checkpoint1_summary.md), [dataset/netlist_families.md](dataset/netlist_families.md), [diag/pin_access.md](diag/pin_access.md), [ceiling.md](ceiling.md) |
| Phase 2 | [phase2/REPORT.md](phase2/REPORT.md) |
| Phase 3 | [phase3/REPORT.md](phase3/REPORT.md) |
| Phase 4 | [phase4/REPORT.md](phase4/REPORT.md) |
| Phase 5 and Phases 1–5 summary | [phase5/REPORT.md](phase5/REPORT.md), [FINAL_SUMMARY.md](FINAL_SUMMARY.md), figures in [figures/](figures/) |
| Phase 6 | [phase6/SUMMARY.md](phase6/SUMMARY.md), [phase6/REPORT.md](phase6/REPORT.md) |
| Phase 7 | [phase7/SUMMARY.md](phase7/SUMMARY.md), [phase7/REPORT.md](phase7/REPORT.md) |
| Phase 8 | [phase8/PLAN.md](phase8/PLAN.md), [phase8/REPORT.md](phase8/REPORT.md) |
| Phase 9 | [phase9/REPORT.md](phase9/REPORT.md) |
| Phase 10 | [phase10/PLAN.md](phase10/PLAN.md), [phase10/REPORT.md](phase10/REPORT.md) |
| Phase 11 | [phase11/WRITEUP.md](phase11/WRITEUP.md), [phase11/PLAN.md](phase11/PLAN.md), [phase11/LABELS.md](phase11/LABELS.md), [phase11/B_y_in2.md](phase11/B_y_in2.md), [phase11/B_y_unres.md](phase11/B_y_unres.md), [phase11/C_oracle.md](phase11/C_oracle.md), [phase11/D_freeze.md](phase11/D_freeze.md) |
| Router patches | `phase6/drcu_dump_guidegrid.patch`, `phase7/drcu_skip_reroute.patch`, `phase8/drcu_rrr_priority*.patch`, `phase11/drcu_p11*.patch` |
| Running log | [../LOG.md](../LOG.md) |
