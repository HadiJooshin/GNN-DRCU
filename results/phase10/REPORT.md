# Phase 10: tuned GNNs / graph transformer vs tuned GBDT (ISPD-19, leave-one-family-out)

Label `y_persist12`; metric P@K per design (K = number of positives), averaged over designs (>= 100 positives) within a family, then over the 6 families (fam-macro). Every model is tuned with the same protocol: Optuna TPE, 24 completed/pruned trials, scored on the inner split of the training families only (both directions); the selected configuration is retrained with 3 seeds and tested on the held-out family. Intervals: paired Poisson bootstrap (B = 200, nets resampled within design, the same weights for every model). Δ matched = difference to the tuned GBDT on the neural models' input set (`gbdtT_base_nbr_gc`); Δ best = difference to the best tuned GBDT (`gbdtT_base_nbr`). Architectures: `ARCHITECTURES.md`; selected configurations: `SELECTED_CONFIGS.md`.

## Verdict (criterion fixed in PLAN.md before the runs)

Success = a neural model beats the matched tuned GBDT with the paired 95% interval excluding 0 and >= 4 of 6 families positive.

| model                     | Δ vs matched tuned GBDT   | families > 0   | interval excludes 0 (above)   | significantly worse   | success   |
|:--------------------------|:--------------------------|:---------------|:------------------------------|:----------------------|:----------|
| MLP                       | -0.021 [-0.027, -0.016]   | 2/6            | no                            | yes                   | no        |
| GraphSAGE (mean)          | -0.027 [-0.033, -0.021]   | 2/6            | no                            | yes                   | no        |
| GraphSAGE (area-weighted) | -0.052 [-0.058, -0.045]   | 1/6            | no                            | yes                   | no        |
| GCN                       | -0.035 [-0.042, -0.028]   | 1/6            | no                            | yes                   | no        |
| GATv2 + edge features     | -0.019 [-0.025, -0.012]   | 2/6            | no                            | yes                   | no        |
| hop-token transformer     | -0.025 [-0.031, -0.017]   | 1/6            | no                            | yes                   | no        |

**No neural model meets the criterion: the kill outcome applies (negative result).**

## What it means

- **Every tuned neural model is significantly worse than the matched tuned GBDT** (all six intervals lie below 0; GATv2 is closest at -0.019, area-weighted GraphSAGE furthest at -0.052). None is ahead on more than 2 of 6 families.
- **The best predictor is a tuned GBDT on size + 1-hop neighbour statistics (0.463)**, statistically tied with the Phase 4 bar (0.461) and with the untuned Phase 4 hyperparameters (0.462): tuning the GBDT adds nothing measurable, so the limit is the information in the inputs rather than the learner.
- **Graph learning does not recover more than the hand-built neighbour statistics.** The MLP (no graph) and the best GNN differ by 0.003; deeper / attention / multi-hop / global-attention models do not help.
- **The neural models generalise worse to unseen families**, most visibly on F8 (GBDT 0.461, neural 0.31-0.38) and F7 for the GraphSAGE variants.
- **The G-cell congestion features hurt** (tuned GBDT 0.463 -> 0.450 when added, significant): the guide-based congestion proxy does not transfer across families.
- Size sort alone reaches 0.416; the best model adds +0.047 [+0.040, +0.055].

## Deviations from PLAN.md

- GINE was not implemented; GATv2 with edge features is the edge-aware model.
- Shared GPUs (another user held 52-58 GB per card): trials that ran out of memory were first recorded as failures, which biased the search toward small models. Runs were stopped and restarted with (a) wait-and-retry of the same configuration, (b) a budget counting only completed/pruned trials, (c) gradient accumulation when a training step does not fit, (d) chunked exact global attention. The first MLP F3 result (19 of 24 trials failed) is kept on disk as `*_INVALID_19of24oom` and excluded; aborted logs are in `logs/aborted_*`.
- MLP F1/F5 come from the first launch (no failed trials, so unaffected).

## P@K

| model                             |    F1 |    F3 |    F5 |    F6 |    F7 |    F8 | fam-macro [95%]      |   design-macro | Δ matched [95%]         | fams>0 (matched)   | Δ best [95%]            | fams>0 (best)   | Δ size [95%]            |
|:----------------------------------|------:|------:|------:|------:|------:|------:|:---------------------|---------------:|:------------------------|:-------------------|:------------------------|:----------------|:------------------------|
| size sort                         | 0.593 | 0.47  | 0.364 | 0.35  | 0.439 | 0.282 | 0.416 [0.405, 0.429] |          0.396 |                         |                    |                         |                 | nan                     |
| Phase 4 GBDT+nbr (bar)            | 0.595 | 0.503 | 0.369 | 0.374 | 0.483 | 0.444 | 0.461 [0.448, 0.472] |          0.424 | +0.011 [+0.007, +0.017] | 5/6                | -0.002 [-0.006, +0.003] | 4/6             | +0.045 [+0.038, +0.053] |
| tuned GBDT base+nbr               | 0.602 | 0.501 | 0.369 | 0.366 | 0.482 | 0.461 | 0.463 [0.451, 0.474] |          0.425 | +0.013 [+0.009, +0.018] | 4/6                |                         |                 | +0.047 [+0.040, +0.055] |
| tuned GBDT base+nbr+gc            | 0.591 | 0.482 | 0.369 | 0.369 | 0.471 | 0.419 | 0.450 [0.438, 0.461] |          0.418 |                         |                    | -0.013 [-0.018, -0.009] | 2/6             | +0.034 [+0.026, +0.040] |
| tuned GBDT base+gc                | 0.598 | 0.499 | 0.366 | 0.363 | 0.467 | 0.383 | 0.446 [0.436, 0.456] |          0.414 | -0.004 [-0.008, +0.001] | 2/6                | -0.017 [-0.023, -0.012] | 0/6             | +0.030 [+0.023, +0.035] |
| GBDT base+nbr (Phase 4 params)    | 0.61  | 0.501 | 0.368 | 0.363 | 0.484 | 0.444 | 0.462 [0.451, 0.472] |          0.424 | +0.012 [+0.007, +0.017] | 4/6                | -0.001 [-0.006, +0.003] | 3/6             | +0.045 [+0.038, +0.055] |
| GBDT base+nbr+gc (Phase 4 params) | 0.589 | 0.503 | 0.363 | 0.352 | 0.494 | 0.407 | 0.452 [0.440, 0.461] |          0.416 | +0.001 [-0.003, +0.005] | 2/6                | -0.012 [-0.017, -0.008] | 2/6             | +0.035 [+0.027, +0.042] |
| GBDT base+gc (Phase 4 params)     | 0.582 | 0.502 | 0.358 | 0.337 | 0.466 | 0.394 | 0.440 [0.430, 0.450] |          0.407 | -0.010 [-0.015, -0.004] | 1/6                | -0.024 [-0.029, -0.018] | 1/6             | +0.023 [+0.018, +0.029] |
| MLP                               | 0.594 | 0.501 | 0.331 | 0.351 | 0.454 | 0.344 | 0.429 [0.417, 0.439] |          0.39  | -0.021 [-0.027, -0.016] | 2/6                | -0.034 [-0.041, -0.028] | 1/6             | +0.013 [+0.005, +0.019] |
| GraphSAGE (mean)                  | 0.597 | 0.504 | 0.338 | 0.352 | 0.385 | 0.365 | 0.423 [0.411, 0.434] |          0.389 | -0.027 [-0.033, -0.021] | 2/6                | -0.040 [-0.045, -0.034] | 1/6             | +0.007 [-0.001, +0.015] |
| GraphSAGE (area-weighted)         | 0.561 | 0.507 | 0.324 | 0.314 | 0.37  | 0.313 | 0.398 [0.386, 0.409] |          0.368 | -0.052 [-0.058, -0.045] | 1/6                | -0.065 [-0.072, -0.059] | 1/6             | -0.018 [-0.026, -0.011] |
| GCN                               | 0.54  | 0.493 | 0.331 | 0.34  | 0.432 | 0.357 | 0.415 [0.403, 0.426] |          0.382 | -0.035 [-0.042, -0.028] | 1/6                | -0.048 [-0.055, -0.042] | 0/6             | -0.001 [-0.010, +0.008] |
| GATv2 + edge features             | 0.555 | 0.501 | 0.345 | 0.369 | 0.478 | 0.343 | 0.432 [0.418, 0.443] |          0.397 | -0.019 [-0.025, -0.012] | 2/6                | -0.032 [-0.039, -0.025] | 1/6             | +0.015 [+0.007, +0.024] |
| hop-token transformer             | 0.526 | 0.502 | 0.354 | 0.322 | 0.465 | 0.38  | 0.425 [0.414, 0.435] |          0.397 | -0.025 [-0.031, -0.017] | 1/6                | -0.039 [-0.045, -0.031] | 1/6             | +0.008 [+0.000, +0.018] |

## PR-AUC

| model                             |    F1 |    F3 |    F5 |    F6 |    F7 |    F8 | fam-macro [95%]      |   design-macro | Δ matched [95%]         | fams>0 (matched)   | Δ best [95%]            | fams>0 (best)   | Δ size [95%]            |
|:----------------------------------|------:|------:|------:|------:|------:|------:|:---------------------|---------------:|:------------------------|:-------------------|:------------------------|:----------------|:------------------------|
| size sort                         | 0.611 | 0.502 | 0.283 | 0.265 | 0.377 | 0.197 | 0.373 [0.360, 0.387] |          0.337 |                         |                    |                         |                 | nan                     |
| Phase 4 GBDT+nbr (bar)            | 0.634 | 0.537 | 0.278 | 0.308 | 0.453 | 0.415 | 0.437 [0.425, 0.452] |          0.374 | +0.018 [+0.013, +0.022] | 5/6                | +0.001 [-0.003, +0.005] | 5/6             | +0.065 [+0.058, +0.072] |
| tuned GBDT base+nbr               | 0.627 | 0.534 | 0.275 | 0.294 | 0.45  | 0.439 | 0.437 [0.424, 0.452] |          0.372 | +0.017 [+0.013, +0.021] | 5/6                |                         |                 | +0.064 [+0.058, +0.070] |
| tuned GBDT base+nbr+gc            | 0.623 | 0.515 | 0.282 | 0.282 | 0.431 | 0.385 | 0.420 [0.406, 0.435] |          0.364 |                         |                    | -0.017 [-0.021, -0.013] | 1/6             | +0.047 [+0.042, +0.052] |
| tuned GBDT base+gc                | 0.628 | 0.525 | 0.273 | 0.281 | 0.414 | 0.308 | 0.405 [0.393, 0.419] |          0.352 | -0.015 [-0.018, -0.011] | 2/6                | -0.032 [-0.036, -0.027] | 1/6             | +0.032 [+0.027, +0.038] |
| GBDT base+nbr (Phase 4 params)    | 0.633 | 0.537 | 0.275 | 0.302 | 0.449 | 0.41  | 0.434 [0.423, 0.449] |          0.371 | +0.015 [+0.010, +0.020] | 5/6                | -0.002 [-0.006, +0.002] | 3/6             | +0.062 [+0.056, +0.070] |
| GBDT base+nbr+gc (Phase 4 params) | 0.626 | 0.539 | 0.265 | 0.279 | 0.469 | 0.375 | 0.426 [0.412, 0.439] |          0.361 | +0.006 [+0.002, +0.009] | 3/6                | -0.011 [-0.015, -0.007] | 2/6             | +0.053 [+0.047, +0.059] |
| GBDT base+gc (Phase 4 params)     | 0.628 | 0.54  | 0.258 | 0.257 | 0.403 | 0.348 | 0.406 [0.393, 0.420] |          0.347 | -0.014 [-0.019, -0.009] | 2/6                | -0.031 [-0.036, -0.026] | 2/6             | +0.033 [+0.027, +0.040] |
| MLP                               | 0.656 | 0.536 | 0.248 | 0.248 | 0.387 | 0.259 | 0.389 [0.376, 0.403] |          0.333 | -0.030 [-0.037, -0.024] | 2/6                | -0.047 [-0.054, -0.041] | 2/6             | +0.017 [+0.010, +0.024] |
| GraphSAGE (mean)                  | 0.621 | 0.542 | 0.262 | 0.24  | 0.313 | 0.278 | 0.376 [0.364, 0.390] |          0.33  | -0.044 [-0.049, -0.037] | 1/6                | -0.061 [-0.067, -0.054] | 1/6             | +0.003 [-0.004, +0.012] |
| GraphSAGE (area-weighted)         | 0.578 | 0.546 | 0.248 | 0.225 | 0.3   | 0.243 | 0.357 [0.345, 0.369] |          0.313 | -0.063 [-0.070, -0.056] | 1/6                | -0.080 [-0.088, -0.072] | 1/6             | -0.016 [-0.026, -0.008] |
| GCN                               | 0.497 | 0.527 | 0.243 | 0.245 | 0.305 | 0.303 | 0.353 [0.341, 0.368] |          0.309 | -0.066 [-0.073, -0.058] | 1/6                | -0.083 [-0.091, -0.074] | 0/6             | -0.019 [-0.029, -0.010] |
| GATv2 + edge features             | 0.567 | 0.534 | 0.255 | 0.284 | 0.373 | 0.271 | 0.381 [0.369, 0.395] |          0.33  | -0.039 [-0.044, -0.033] | 2/6                | -0.056 [-0.062, -0.049] | 0/6             | +0.008 [+0.002, +0.016] |
| hop-token transformer             | 0.525 | 0.532 | 0.247 | 0.259 | 0.404 | 0.293 | 0.377 [0.365, 0.391] |          0.325 | -0.043 [-0.048, -0.036] | 1/6                | -0.060 [-0.065, -0.052] | 0/6             | +0.004 [-0.003, +0.013] |

## Tuning records

Per model and held-out family: best inner-split score, trial states (budget = 24 completed + pruned; a FAIL is a trial that still ran out of GPU memory after the retries, which does not use the budget), and the micro-batches the final fits needed.

| model             | fold   |   inner |   complete |   pruned |   failed |   final_microbatches |
|:------------------|:-------|--------:|-----------:|---------:|---------:|---------------------:|
| mlpT              | F1     |  0.4026 |         20 |        4 |        0 |                    1 |
| mlpT              | F3     |  0.3566 |         19 |        5 |        0 |                    1 |
| mlpT              | F5     |  0.4431 |         13 |       11 |        0 |                    1 |
| mlpT              | F6     |  0.442  |         15 |        9 |        0 |                    1 |
| mlpT              | F7     |  0.4194 |         18 |        6 |        0 |                    1 |
| mlpT              | F8     |  0.423  |         19 |        5 |        0 |                    1 |
| sageT             | F1     |  0.4026 |         22 |        2 |        0 |                    1 |
| sageT             | F3     |  0.3606 |         23 |        1 |        0 |                    1 |
| sageT             | F5     |  0.4332 |         16 |        8 |        0 |                    1 |
| sageT             | F6     |  0.4364 |         22 |        2 |        0 |                    1 |
| sageT             | F7     |  0.4338 |         22 |        2 |        0 |                    1 |
| sageT             | F8     |  0.441  |         22 |        2 |        0 |                    1 |
| sagewT            | F1     |  0.4097 |         21 |        3 |        0 |                    1 |
| sagewT            | F3     |  0.3718 |         21 |        3 |        0 |                    1 |
| sagewT            | F5     |  0.4469 |         17 |        7 |        0 |                    1 |
| sagewT            | F6     |  0.4392 |         21 |        3 |        0 |                    1 |
| sagewT            | F7     |  0.42   |         22 |        2 |        0 |                    2 |
| sagewT            | F8     |  0.4251 |         19 |        5 |        2 |                    1 |
| gcnT              | F1     |  0.3771 |         22 |        2 |        0 |                    1 |
| gcnT              | F3     |  0.3618 |         23 |        1 |        0 |                    1 |
| gcnT              | F5     |  0.4842 |         16 |        8 |        0 |                    1 |
| gcnT              | F6     |  0.4247 |         19 |        5 |        0 |                    1 |
| gcnT              | F7     |  0.3993 |         21 |        3 |        0 |                    1 |
| gcnT              | F8     |  0.4178 |         21 |        3 |        0 |                    1 |
| gatT              | F1     |  0.377  |         18 |        6 |        0 |                    1 |
| gatT              | F3     |  0.3812 |         15 |        9 |        0 |                    1 |
| gatT              | F5     |  0.4745 |         16 |        8 |        0 |                    1 |
| gatT              | F6     |  0.4354 |         16 |        8 |        0 |                    1 |
| gatT              | F7     |  0.4172 |         20 |        4 |        0 |                    1 |
| gatT              | F8     |  0.4304 |         22 |        2 |        0 |                    2 |
| hopfT             | F1     |  0.3803 |         20 |        4 |        0 |                    1 |
| hopfT             | F3     |  0.3712 |         16 |        8 |        0 |                    1 |
| hopfT             | F5     |  0.4447 |         10 |       14 |        0 |                    1 |
| hopfT             | F6     |  0.4087 |         18 |        6 |        0 |                    1 |
| hopfT             | F7     |  0.4039 |         20 |        4 |        0 |                    1 |
| hopfT             | F8     |  0.4182 |         20 |        4 |        0 |                    1 |
| gbdtT_base_nbr    | F1     |  0.3921 |         21 |        3 |        0 |                    1 |
| gbdtT_base_nbr    | F3     |  0.4022 |         18 |        6 |        0 |                    1 |
| gbdtT_base_nbr    | F5     |  0.4618 |         20 |        4 |        0 |                    1 |
| gbdtT_base_nbr    | F6     |  0.4232 |         21 |        3 |        0 |                    1 |
| gbdtT_base_nbr    | F7     |  0.4038 |         17 |        7 |        0 |                    1 |
| gbdtT_base_nbr    | F8     |  0.4338 |         19 |        5 |        0 |                    1 |
| gbdtT_base_nbr_gc | F1     |  0.3902 |         23 |        1 |        0 |                    1 |
| gbdtT_base_nbr_gc | F3     |  0.3961 |         22 |        2 |        0 |                    1 |
| gbdtT_base_nbr_gc | F5     |  0.4629 |         23 |        1 |        0 |                    1 |
| gbdtT_base_nbr_gc | F6     |  0.4182 |         21 |        3 |        0 |                    1 |
| gbdtT_base_nbr_gc | F7     |  0.4031 |         17 |        7 |        0 |                    1 |
| gbdtT_base_nbr_gc | F8     |  0.4285 |         20 |        4 |        0 |                    1 |
| gbdtT_base_gc     | F1     |  0.3877 |         21 |        3 |        0 |                    1 |
| gbdtT_base_gc     | F3     |  0.3939 |         15 |        9 |        0 |                    1 |
| gbdtT_base_gc     | F5     |  0.4598 |         17 |        7 |        0 |                    1 |
| gbdtT_base_gc     | F6     |  0.4172 |         21 |        3 |        0 |                    1 |
| gbdtT_base_gc     | F7     |  0.4034 |         21 |        3 |        0 |                    1 |
| gbdtT_base_gc     | F8     |  0.4216 |         11 |       13 |        0 |                    1 |

### Failed trials re-scored on a free GPU

- sagew F8 trial 0: inner 0.3378 (selected configuration: 0.4251)
- sagew F8 trial 1: inner 0.3641 (selected configuration: 0.4251)
- beats the selected configuration: no (the selection is unchanged)
