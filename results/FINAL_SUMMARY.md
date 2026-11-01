# Predicting rip-up-and-reroute nets in Dr. CU 2.0 at iteration 0: GNNs vs per-net models

## Task and setup

Dr. CU 2.0 is a detailed router. It routes every net once (iteration 0) and then runs rounds of rip-up-and-reroute (RRR) on nets that still have violations. We predict, **from iteration-0 information only**, which nets will be rerouted in both RRR iteration 1 and iteration 2 (label `y_persist12`). Each net is ranked by the model's score.

- **Data:** 20 designs from the ISPD-18 and ISPD-19 contests, 4.18 M nets, 183.5 K positives. The positive rate is 2.7–12.8 % on ISPD-19 and 0.2–2.0 % on ISPD-18.
- **Features:** 31 per-net features. They describe the guide geometry, pins, overlap density, and `est_vertices`, the router's own size estimate. Each feature is used both raw and as a percentile within its design.
- **Graph:** nets are connected when their iteration-0 route guides overlap on the same layer. This gives 495 M directed edges.
- **Split:** designs are grouped into netlist families. Every result is **leave-one-family-out**, trained on the same contest only (6 families for ISPD-19, 4 for ISPD-18). No design from the test netlist family is seen in training.
- **Metric:** P@K (precision in the top K, where K = number of positives in the design) and PR-AUC. Both are averaged over the designs in a family, then over families ("family-macro"). "Design-macro" averages over designs directly. Accuracy is not reported, because it is meaningless at these positive rates.
- **Intervals:** 95 % intervals come from a paired Poisson bootstrap over nets within each design (B = 200), averaged over 3 seeds. They do **not** cover variation across families. That spread is reported separately as the mean ± SD of the per-family deltas.
- **Baseline: size sort.** This ranks nets by `est_vertices`, which is what the router already schedules by.

**Models**

| Model | What it is |
|---|---|
| GBDT | LightGBM with fixed hyperparameters (not tuned), 3 seeds. |
| GBDT + nbr stats | GBDT plus precomputed 1- and 2-hop neighborhood statistics: mean and max of the neighbors' size and area percentiles, and overlap ratios. |
| MLP | Encoder → head, H = 128. Same network as the GNNs without the neighbor term. |
| GraphSAGE, GCN, GAT | Encoder → 1 or 2 message-passing layers → head, with mean or degree-normalized aggregation. Trained with neighbor sampling (fanout 10) and evaluated exactly on the full graph. |
| `_res` (residual) | The model outputs a correction on top of logit(`est_vertices` percentile), so it starts from size sort. |
| `_sel` | Learning rate and depth chosen on an inner split of the *training* families. These numbers are honest. |

## 1. Main results

### ISPD-19, trained on ISPD-19 only (6 families)

Per-family cells are P@K. `+` / `-` means the paired 95 % interval vs size sort excludes 0.

| model | F1 | F3 | F5 | F6 | F7 | F8 | **P@K fam-macro [95 %]** | P@K design-macro | PR-AUC fam-macro | Δ P@K vs size [95 %] | per-family Δ, mean ± SD (# families > 0) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| size sort | 0.593 | 0.470 | 0.364 | 0.350 | 0.439 | 0.282 | 0.416 [0.405, 0.429] | 0.396 | 0.373 | — | — |
| GBDT | 0.602 | 0.478+ | 0.371+ | 0.379+ | 0.373- | 0.392+ | 0.433 [0.420, 0.443] | 0.408 | 0.399 | +0.016 [+0.008, +0.022] | +0.016 ± 0.056 (5/6) |
| GBDT residual | 0.598 | 0.500+ | 0.367+ | 0.367 | 0.406- | 0.449+ | 0.448 [0.435, 0.459] | 0.416 | 0.413 | +0.031 [+0.024, +0.037] | +0.031 ± 0.070 (5/6) |
| GBDT + nbr stats | 0.607 | 0.479+ | 0.368+ | 0.384+ | 0.447 | 0.360+ | 0.441 [0.428, 0.453] | 0.412 | 0.419 | +0.025 [+0.017, +0.033] | +0.025 ± 0.028 (6/6) |
| **GBDT + nbr stats, residual** | 0.595 | 0.503+ | 0.369+ | 0.374 | 0.483+ | 0.444+ | **0.461 [0.448, 0.472]** | **0.424** | **0.437** | **+0.045 [+0.038, +0.053]** | +0.045 ± 0.060 (6/6) |
| MLP | 0.602 | 0.496+ | 0.357- | 0.345 | 0.315- | 0.429+ | 0.424 [0.414, 0.436] | 0.397 | 0.378 | +0.008 [−0.000, +0.015] | +0.008 ± 0.087 (3/6) |
| MLP residual | 0.561- | 0.498+ | 0.324- | 0.366 | 0.442 | 0.444+ | 0.439 [0.429, 0.451] | 0.393 | 0.395 | +0.023 [+0.015, +0.031] | +0.023 ± 0.073 (4/6) |
| GraphSAGE | 0.598 | 0.504+ | 0.351- | 0.363 | 0.319- | 0.471+ | 0.434 [0.423, 0.445] | 0.401 | 0.401 | +0.018 [+0.009, +0.025] | +0.018 ± 0.100 (4/6) |
| **GraphSAGE residual** | 0.596 | 0.500+ | 0.348- | 0.381+ | 0.415- | 0.464+ | 0.451 [0.439, 0.462] | 0.409 | 0.408 | +0.034 [+0.026, +0.042] | +0.034 ± 0.076 (4/6) |
| GAT | 0.609 | 0.495+ | 0.341- | 0.352 | 0.381- | 0.376+ | 0.426 [0.414, 0.437] | 0.392 | 0.377 | +0.009 [+0.002, +0.017] | +0.009 ± 0.051 (4/6) |
| GAT residual | 0.601 | 0.493+ | 0.353- | 0.375+ | 0.442 | 0.407+ | 0.445 [0.434, 0.456] | 0.408 | 0.400 | +0.029 [+0.022, +0.036] | +0.029 ± 0.049 (5/6) |
| GCN | 0.543- | 0.467 | 0.296- | 0.346 | 0.447 | 0.322+ | 0.404 [0.392, 0.416] | 0.361 | 0.351 | −0.013 [−0.020, −0.005] | −0.013 ± 0.040 (2/6) |
| GCN residual | 0.588 | 0.471 | 0.357- | 0.354 | 0.488+ | 0.287 | 0.424 [0.413, 0.435] | 0.398 | 0.384 | +0.008 [+0.002, +0.012] | +0.008 ± 0.021 (4/6) |

- **Optimistic:** the best GraphSAGE-residual configuration, picked on the test fold, reaches 0.476 family-macro and 0.430 design-macro. It is an upper bound, not a result.
- **Paired comparison, GraphSAGE residual vs the reference GBDT:** +0.018 [+0.012, +0.024].
- **Paired comparison, GraphSAGE residual vs GBDT + nbr stats, residual:** the GNN is 0.010 lower (family-macro).
- **Re-ranking:** if a model only re-orders size sort's top-2K candidates, every model reaches about 0.40–0.42 design-macro, against a ceiling of 0.504.

### ISPD-18, trained on ISPD-18 only (4 families)

| model | F2 | F3 | F4 | F5 | **P@K fam-macro [95 %]** | P@K design-macro | PR-AUC fam-macro | Δ P@K vs GBDT [95 %] |
|---|---|---|---|---|---|---|---|---|
| size sort | 0.023 | 0.090 | 0.055 | 0.038 | 0.052 [0.045, 0.060] | 0.048 | 0.042 | −0.288 |
| GBDT | 0.248 | 0.563 | 0.075 | 0.472 | 0.340 [0.329, 0.348] | 0.398 | 0.341 | — |
| GBDT residual | 0.251 | 0.548 | 0.079 | 0.460 | 0.335 [0.324, 0.343] | 0.391 | 0.326 | −0.005 [−0.009, −0.001] |
| GBDT + nbr stats, residual | 0.245 | 0.559 | 0.080 | 0.429 | 0.329 [0.319, 0.337] | 0.379 | 0.325 | −0.011 [−0.015, −0.007] |
| **MLP** | 0.245 | 0.574 | 0.086 | 0.497 | **0.351 [0.341, 0.359]** | **0.413** | **0.349** | +0.011 [+0.005, +0.017] |
| MLP residual | 0.230 | 0.572 | 0.074 | 0.491 | 0.342 [0.332, 0.350] | 0.404 | 0.329 | +0.002 [−0.005, +0.008] |
| GraphSAGE | 0.242 | 0.563 | 0.087 | 0.496 | 0.347 [0.338, 0.356] | 0.409 | 0.348 | +0.008 [+0.002, +0.013] |
| GraphSAGE residual | 0.241 | 0.552 | 0.096 | 0.477 | 0.341 [0.330, 0.350] | 0.399 | 0.338 | +0.002 [−0.006, +0.008] |
| GAT | 0.253 | 0.567 | 0.085 | 0.423 | 0.332 [0.322, 0.340] | 0.380 | 0.332 | −0.007 [−0.015, −0.000] |
| GCN | 0.221 | 0.502 | 0.097 | 0.459 | 0.320 [0.308, 0.329] | 0.375 | 0.307 | −0.020 [−0.030, −0.011] |
| GCN residual | 0.207 | 0.411 | 0.071 | 0.229 | 0.229 [0.220, 0.238] | 0.247 | 0.193 | −0.110 [−0.121, −0.100] |

On ISPD-18, net size carries almost no signal: size sort reaches P@K 0.05. So the relevant bar there is the GBDT, at about 0.40 design-macro. Every learned model beats size sort significantly on F2, F3 and F5; on F4 every model stays below 0.10 and no gain is significant except GraphSAGE residual and GCN. The per-family delta vs size sort is +0.29 ± 0.21 for the GBDT, MLP and GraphSAGE alike.

### Verdict on the project question

**Message passing does not beat a per-net GBDT that is given simple neighborhood statistics.**

- **ISPD-19:**
  - The best model is GBDT + nbr stats with the residual: P@K 0.461 family-macro, 0.424 design-macro, versus size sort at 0.416 / 0.396.
  - It has the highest family-macro score, its point delta vs size sort is positive on all six families, and its interval does not overlap size sort's.
  - The best GNN is GraphSAGE residual at 0.451. It also beats size sort with non-overlapping intervals, but it is below that GBDT control and loses to size sort on F5 and F7.
  - Most of the GNN's gain over a plain GBDT comes from two things a GBDT can also use: the residual-over-size formulation and the neighborhood information.
- **ISPD-18:**
  - The plain MLP is best (0.413 design-macro), slightly above the GBDT (+0.011 family-macro).
  - GraphSAGE does not add to the MLP.
  - The residual formulation and neighbor statistics hurt here, because size is uninformative on ISPD-18.

## 2. Figure: family-average P@K by model

![Family-average P@K with 95 % intervals](figures/fig1_family_pak.png)

*Figure 1.* Family-macro P@K with paired-bootstrap 95 % intervals. Left: ISPD-19, trained on ISPD-19 only. Right: ISPD-18, trained on ISPD-18 only. The dashed line is size sort. Colors mark the model class: GBDT blue, MLP orange, GNN green. The exact values are in the tables above. The green marks have low contrast on the light background, so read those numbers from the tables.

## 3. Figure: per-family delta vs size sort

![Per-family delta vs size sort](figures/fig2_family_delta.png)

*Figure 2.* P@K minus size sort's P@K for each held-out family, with paired 95 % intervals. Left (ISPD-19): the best model of each class (GBDT + nbr stats residual, MLP residual, GraphSAGE residual). Right (ISPD-18): GBDT, MLP, GraphSAGE.

The across-family spread is much larger than the bootstrap intervals. On ISPD-19:

| Model | Per-family Δ, mean ± SD | Families with Δ > 0 |
|---|---|---|
| GBDT + nbr stats residual | +0.045 ± 0.060 | 6 / 6 |
| GraphSAGE residual | +0.034 ± 0.076 | 4 / 6 |
| MLP residual | +0.023 ± 0.073 | 4 / 6 |

- **F5** contains the 5 large designs (test6–test10). Only the GBDTs beat size sort there, by +0.003 to +0.007. Every neural model is below size sort on F5 (−0.007 to −0.068).
- **F7 and F8** decide most of the ranking between models.

## 4. GBDT feature importances

![GBDT gain importances](figures/fig3_gbdt_importance.png)

*Figure 3.* Top-12 features by share of LightGBM split gain. Bars are the mean over held-out folds (3 seeds each); lines span the minimum and maximum over folds. Left: ISPD-19, GBDT + nbr stats residual. Right: ISPD-18, plain GBDT.

| rank | ISPD-19, GBDT + nbr stats residual | gain % (fold min–max) | ISPD-18, GBDT | gain % (fold min–max) |
|---|---|---|---|---|
| 1 | `est_vertices_pct` (size estimate, percentile) | 16.9 (3.8–24.2) | `p_spread_pct` (pin spread, percentile) | 16.9 (7.5–25.4) |
| 2 | `g_area_L2_pct` (guide area on metal3) | 9.1 (1.4–13.9) | `p_hpwl_pct` (pin bounding box HPWL) | 11.5 (6.8–17.6) |
| 3 | `est_vertices` | 4.6 (2.3–7.0) | `dens_ovl_ratio` (overlap area / own area) | 4.9 (4.0–5.3) |
| 4 | `p_acc_mean_pct` (access boxes per pin) | 4.1 (2.0–5.7) | `g_area_pct` | 4.7 (1.5–10.6) |
| 5 | `p_maxlayer_pct` | 2.8 (1.1–4.4) | `p_hpwl` | 3.6 (2.1–8.5) |
| 6 | `g_nstrips_pct` | 2.7 (1.7–3.1) | `dens_deg` (overlap degree) | 3.3 (2.3–3.9) |
| 7 | `p_frac_L0` (pins on metal1) | 2.6 (0.0–5.7) | `p_acc_mean` | 3.0 (1.6–4.3) |
| 8 | `dens_ovl_ratio` | 2.5 (1.4–4.7) | `p_acc_mean_pct` | 3.0 (1.7–3.5) |
| 9 | `p_acc_min_pct` | 2.2 (1.4–2.8) | `dens_ovl_ratio_pct` | 2.7 (2.4–3.5) |
| 10 | `nb2_mean_area_pct` (2-hop mean area) | 2.1 (1.6–3.5) | `p_bbox_h_pct` | 2.1 (1.4–3.1) |

**Gain by feature group (ISPD-19 model).** Summed over each group:

| Feature group | Share of total gain |
|---|---|
| Size features | 22 % |
| The 11 neighborhood statistics | 12 % (21 % in the F5 fold) |
| Density features | 9 % |

Gain is not causal, and correlated features split credit between them. So the **ablation** below is the more reliable evidence.

**Ablation: which neighborhood information matters.** ISPD-19, residual GBDT, family-macro P@K:

| Variant | Family-macro P@K | Change |
|---|---|---|
| Residual GBDT, no neighborhood stats | 0.448 | baseline |
| + 1-hop stats only | 0.458 | +0.010 |
| + size-based stats only (1- and 2-hop) | 0.462 | |
| + area-based stats only (1- and 2-hop) | 0.461 | |
| + all stats (1- and 2-hop) | 0.461 | |
| All stats, but every degree/density feature removed | 0.443 | −0.018 vs all stats |

- 2-hop statistics add little over 1-hop: +0.003, within noise.
- Size-based and area-based statistics are interchangeable.
- The overlap-density features (`dens_*`, `deg_pct`) matter most. Removing them hurts F8 most: 0.444 → 0.373.

On ISPD-18, pin geometry dominates (pin spread, HPWL), and size features do not appear in the top 12. This matches size sort being uninformative there.

## 5. Additional Phase 5 results (ISPD-19)

**Aggregation over large neighborhoods** (GraphSAGE residual, depth 1 / 2, learning rate selected on the inner split):

| Aggregation | Depth 1 | Depth 2 |
|---|---|---|
| Uniform mean | 0.450 | 0.451 |
| Overlap-area-weighted mean | 0.455 | 0.458 [0.445, 0.469] |
| Max | 0.428 | 0.439 |
| Mean over top-32 neighbors by overlap area | 0.438 | 0.435 |
| Mean over top-64 neighbors by overlap area | 0.432 | 0.433 |

- The area-weighted mean is the best variant: depth 2, 0.458 family-macro and 0.411 design-macro. It is still not above GBDT + nbr stats residual (0.461 / 0.424). It was also picked as the best of 10 variants after the fact.
- Top-k truncation hurts F5 badly: 0.27–0.31 vs 0.364 for size sort.
- Depth 2 vs depth 1 changes results by at most 0.011.

**Other labels.** The GBDTs were retrained per label. The neural models reuse the configuration selected for `y_persist12`. Family-macro P@K:

| Label | size sort | GBDT | GBDT + nbr res | MLP res | SAGE res |
|---|---|---|---|---|---|
| `y_persist12` (main) | 0.416 | 0.433 | **0.461** | 0.439 | 0.451 |
| `y_any` (rerouted at least once) | 0.448 | 0.484 | **0.507** | 0.474 | 0.471 |
| `y_resolved` (rerouted, but fixed before the last round) | 0.271 | 0.283 | 0.289 | **0.299** | 0.287 |

- For `y_any`, the ranking is the same as for the main label.
- `y_resolved` is hard for every model: about 0.29, with F8 near 0.05.

## Limitations

- **Few families.** There are 6 netlist families for ISPD-19 and 4 for ISPD-18. Within-design bootstrap intervals are tight (about ±0.01), but the across-family SD of the deltas is 0.06–0.10. With so few families, a claim like "model A beats model B on unseen netlists" cannot be made with confidence beyond the paired within-design comparison.
- **F5 dominates design-macro numbers.** F5 holds the 5 largest ISPD-19 designs, and size sort is hard to beat on it.
- **The bootstrap covers net sampling only.** It does not cover family, design or training-seed variation; seeds are averaged inside each replicate.
- **Coarse configuration selection.** The neural sweep was small (2 depths × 2 learning rates), and selection used a 2-fold inner split over the training families (5 for ISPD-19, 3 for ISPD-18). The inner and test scores disagree: best-of-sweep reaches 0.476 vs 0.451 selected. GBDT hyperparameters were fixed and never tuned, which favors neither side in a clear way.
- **One router, one configuration.** Labels come from a single Dr. CU 2.0 configuration and thread count. They may not transfer to other routers or settings. ISPD-18 and ISPD-19 behave so differently (size works on one and not the other) that results from one contest should not be assumed for the other.
- **Prediction quality only.** This study measures prediction quality only. Whether a better ranking would make routing faster or better was not tested, and wall-clock timings on the shared machine were not used for any conclusion.
- **Figure colors.** The class colors are the documented colorblind-safe reference palette. The automated palette validator could not be run, because Node.js is not installed. Identity is also given by labels and tables.
