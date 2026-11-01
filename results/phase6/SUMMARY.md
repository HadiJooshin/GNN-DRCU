# Phase 6: does the predictor help routing?

**Short answer: no.**

- **D5 (route the top-K nets first):** using the model's list changes vertex-work by −0.6% to +0.6% and score by −0.4% to +0.2% on all four designs.
  - The model's list does no better than an arbitrary net set of the same size, and on test4 it is worse.
  - Even the true list (oracle) never improves both vertex-work and score on the same design.
- **D6 with history maps built from guide segments:** routing gets worse on every design, for every net list including the true labels, and at strengths from 1× to 0.01×. That approach is closed.
- **The oracle's own final history map (D6) does help on the two larger-congestion designs:** −3.9% vertex-work on test9 and −1.7% on test5. It hurts on test3 and test4. No predictor-derived map recovers any of that gain.

Full tables with every run, reroutes per round, unresolved nets and score components are in [REPORT.md](REPORT.md). Per-run metrics are in metrics.csv.

## Setup

- **Router:** Dr. CU 2.0 at 8 threads per run, with the existing D5/D6 options only.
  - Built from a copy of the source (`src_p6`) that adds only a guide-grid dump at iteration 0 ([drcu_dump_guidegrid.patch](drcu_dump_guidegrid.patch)).
  - Its baselines reproduce the label-source runs exactly: identical maze-call census and identical score on test5 and test9.
- **K:** the number of y_persist12 positives in each design (test3 417, test4 5,288, test5 801, test9 48,765).
- **Net lists:**
  - (a) oracle: the true labels.
  - (b) size sort: top-K by est_vertices.
  - (c) model: GBDT + neighbor stats, residual, leave-one-family-out, mean of 3 seeds. This is the same configuration as FINAL_SUMMARY.
- **Precision of the top-K lists (b / c):**

  | Design | Size sort (b) | Model (c) | b–c overlap |
  |---|---|---|---|
  | test3 | 0.35 | 0.38 | 71% |
  | test4 | 0.44 | 0.48 | 45% |
  | test5 | 0.28 | 0.45 | 43% |
  | test9 | 0.343 | 0.346 | **90%** |

  On test9 the model's list is essentially the size-sort list.
- **Metrics:** all deterministic.
  - Vertex-work = Σ estimatedNumOfVertices over every maze call. This is the router's own estimate of search size and serves as the runtime proxy.
  - Score = Dr. CU's built-in estimate of the ISPD-19 score: 0.5·WL + 2·vias + 500·short area + 500·#spacing. Innovus is not installed, so this is not the official evaluator.
  - Lower is better for both. Wall clock is in REPORT.md as context only.
- **Random lists:** K uniformly random nets, seeds 1–3, run through the same D5 and D6-guide pipeline. They were run on test3, test4 and test5, not on test9.
  - Dr. CU is deterministic, and baseline reruns are identical. So these runs measure **the effect of reordering (D5) or warm-starting (D6) an arbitrary net set of the same size**, not run-to-run noise.

## D5: route the top-K nets first (two-phase)

Each cell is Δ vertex-work % / Δ score % vs baseline. **WORSE** means worse than baseline on that quantity.

| Design | Oracle nets (a) | Size sort (b) | **Model (c)** | Random nets, 3 lists (min…max) |
|---|---|---|---|---|
| test3 | −6.21 / −1.14 | −8.95 / **+0.91 WORSE** | **+0.60 WORSE / −0.15** | −0.84…+4.42 / +1.12…+3.77 |
| test4 | −4.81 / **+1.29 WORSE** | **+2.97 WORSE** / −1.23 | **−0.23 / −0.19** | −2.52…−1.96 / −1.20…+0.58 |
| test5 | −0.72 / **+0.11 WORSE** | **+0.95 WORSE** / −0.06 | **−0.56 / −0.43** | −0.89…−0.19 / −0.26…+0.48 |
| test9 | **+0.02 WORSE** / −0.34 | −0.36 / **+0.25 WORSE** | **−0.25 / +0.15 WORSE** | not run |

### Model vs baseline

- **Vertex-work:** −0.56% to +0.60%.
- **Score:** −0.43% to +0.15%.
- **Unresolved nets:** slightly worse than baseline on test3 (154 vs 152) and test4 (2,500 vs 2,497), better on test5 (758 vs 775), and clearly worse on test9 (41,686 vs 39,938, +4.4%; persist12 also rises from 48,765 to 51,753).

### Model vs random lists of the same size

Reported separately from the baseline comparison.

| Design | Model Δ vw % | Random Δ vw % | Model on vw | Model Δ score % | Random Δ score % | Model on score |
|---|---|---|---|---|---|---|
| test3 | +0.60 | −0.84…+4.42 | inside range | −0.15 | +1.12…+3.77 | better than all 3 |
| test4 | −0.23 | −2.52…−1.96 | **worse than all 3** | −0.19 | −1.20…+0.58 | inside range |
| test5 | −0.56 | −0.89…−0.19 | inside range | −0.43 | −0.26…+0.48 | better than all 3 |

- The model's list beats the random lists on score on test3 and test5.
  - On test3 this is mainly because reordering a random set hurts there; the model's list is only −0.15% vs baseline.
  - On test5 it beats them by 0.49 pp over the random mean.
- On vertex-work, the model's list is never better than a random list of the same size. On test4 all three random lists save more vertex-work than the model's list does: −2.0% to −2.5% vs −0.2%.
- With three random lists per design, none of these differences can be called significant.

### Fraction of oracle recovered

Fraction recovered = (model − baseline) / (oracle − baseline), with the oracle-net D5 run as the oracle. "n/a" means the oracle itself was not better than baseline on that quantity, so the fraction is undefined.

| Design | Model, vw | Model, score | Size sort, vw | Size sort, score |
|---|---|---|---|---|
| test3 | −0.10 | +0.13 | +1.44 | −0.80 |
| test4 | +0.05 | n/a | −0.62 | n/a |
| test5 | +0.78 | n/a | −1.32 | n/a |
| test9 | n/a | −0.43 | n/a | −0.73 |

- The defined fractions for the model range from −0.43 to +0.78. The oracle list improves only 5 of the 8 cells, and 2 of those gains are under 1% (test5 vertex-work −0.72%, test9 score −0.34%).
- The test5 vertex-work fraction of +0.78 should not be read as success. The random lists on test5 would score between +0.26 and +1.24 on the same measure.
- The one large oracle gain, −4.8% to −6.2% vertex-work on test3 and test4, is not recovered: −0.10 and +0.05. On test4 the oracle list also makes score worse (+1.29%).

## D6: history-cost warm start

| Design | Oracle final hist map | Guide map, oracle nets | Guide map, size sort | Guide map, model | Guide ≥2-overlap, model | Guide map, random nets (min…max) |
|---|---|---|---|---|---|---|
| test3 | **+5.46 / +3.31 WORSE** | +32.4 / +34.2 | +38.1 / +31.7 | +41.0 / +30.3 | +38.8 / +34.8 | +13.6…+24.9 / +12.1…+19.4 |
| test4 | **+1.45 / +0.14 WORSE** | +15.5 / +3.05 | +14.7 / +1.35 | +9.76 / +2.06 | +8.57 / +1.96 | +1.14…+4.78 / +0.10…+2.03 |
| test5 | −1.69 / −0.27 | +0.65 / +0.62 | +1.25 / +0.64 | +2.56 / +0.43 | +3.09 / +0.75 | −1.06…−0.28 / −0.01…+0.34 |
| test9 | −3.87 / −0.32 | +12.2 / +19.0 | +18.3 / +23.9 | +18.7 / +24.2 | +18.2 / +23.0 | not run |

(Δ vertex-work % / Δ score %. Every guide-map cell is WORSE than baseline on both vertex-work and score.)

### Test3 strength check

The guide map from the true labels was rerun at lower strengths:

| Strength | Δ vertex-work | Δ score |
|---|---|---|
| 1× (0.01 per covering net) | +32.4% | +34.2% |
| 0.1× | +32.6% | +34.3% |
| 0.01× | +31.9% | +28.5% |

Neither lower strength beats baseline, so **D6-from-guides is closed.**

### Fraction of oracle recovered

- **Against the guide map built from the true labels:** that map is itself worse than baseline on every design, so the fraction is undefined everywhere.
- **Against the oracle final hist map:** it is defined only on test5 and test9, where that map helps. The model's guide map recovers:
  - test5: −1.51 (vertex-work) and −1.60 (score)
  - test9: −4.83 (vertex-work) and −75.5 (score)

  Negative means it moves routing the wrong way, by a multiple of the oracle's gain.

### Why the guide maps fail

The guide maps failed even with the true nets, and the damage barely changes over a 100× range of strength. So the main problem is likely the guide-region footprint, not the strength.

The final history map marks only the grid points that actually had violations. A map built from route guides marks the whole guide region of each top-K net. That region is 70× to 3,800× larger:

| Design | Oracle final hist map (segments / grid points) | Guide map, oracle nets (grid points) | Ratio (grid points) |
|---|---|---|---|
| test3 | 25.1K / 43K | 3.06M | 71× |
| test4 | 49.2K / 87K | 67.9M | 777× |
| test5 | 2.0K / 3.5K | 13.4M | 3,800× |
| test9 | 2.53M / 7.06M | 1.28G | 182× |

- **Correction:** the ~2K-segment oracle map is test5's. The test9 oracle map that worked has 2.5M segments.
- **Caveat:** the strength-insensitivity is itself unexplained.
  - A cost penalty of 1e-4 per point should matter far less than one of 1e-2.
  - The harm may come from the presence of history entries over a large area rather than from their size.
  - I did not trace the mechanism inside the router. The footprint explanation is likely but not proven.

## Caveats

- **Score:** Dr. CU's own estimate, not the official evaluator. Vertex-work is the router's search-size estimate, not measured time.
- **Detailed routing is chaotic:**
  - Any change to the order or cost moves the result by a few percent on small designs. On test3, random D5 lists change score by +1.1% to +3.8%.
  - There are only 3 random lists per design and none on test9, so the "model vs random" comparisons are coarse.
- **The oracle final hist map is leaky:** it comes from the baseline's own final state, so it is an upper bound, not something a predictor could produce at iteration 0.
- **The guide-map design (union per net, weighted sum, 0.01 per net) is my choice.** Other map designs were not tried; for example, marking only cells whose guides overlap by much more than 2 nets.
- **test9 has only 2 effective RRR rounds,** so there is little room for D5 to change anything.
- **Wall clock (context only):** test9 runs took 7,300–8,700 s each. The other designs are in REPORT.md.
