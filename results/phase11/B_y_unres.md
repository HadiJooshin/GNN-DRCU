# Phase 11 B: online prediction among the iteration-1 rip-up set, label `y_unres`

Population: the nets Dr. CU rips up at the start of RRR iteration 1 (ISPD-19 designs). Label `y_unres` = still violating after the last RRR iteration (router's own check). Metric P@K per design (K = positives in the set), averaged within family, then over the 6 families. Leave-one-family-out, nested tuning (24 Optuna trials on the inner split of the training families), 3 seeds; paired Poisson bootstrap (B = 200). Reference = GBDT on the pre-routing features (Phase 10's best set), tuned and trained on this same task.

## Verdict (criterion fixed in PLAN.md)

GBDT pre-routing + routing-time vs pre-routing GBDT: Δ fam-macro P@K = +0.056 [+0.044, +0.069], families positive 5/6 -> **success**.

### Against the routing-time GBDT (gbdtT_route), same bootstrap replicates

| model                                    | Δ fam-macro P@K vs gbdtT_route [95%]   | fams > gbdtT_route   | verdict             |
|:-----------------------------------------|:---------------------------------------|:---------------------|:--------------------|
| GBDT pre + routing-time + conflict graph | -0.000 [-0.010, +0.011]                | 5/6                  | no clear difference |
| GBDT routing-time + conflict graph       | -0.001 [-0.011, +0.008]                | 3/6                  | no clear difference |

## P@K

| model                                    |    F1 |    F3 |    F5 |    F6 |    F7 |    F8 | fam-macro [95%]      | Δ size [95%]            | Δ pre-routing GBDT [95%]   | fams > ref   |
|:-----------------------------------------|------:|------:|------:|------:|------:|------:|:---------------------|:------------------------|:---------------------------|:-------------|
| size alone                               | 0.55  | 0.569 | 0.392 | 0.212 | 0.314 | 0.832 | 0.478 [0.462, 0.496] |                         | +0.001 [-0.007, +0.014]    | 3/6          |
| own violation cost alone                 | 0.728 | 0.443 | 0.346 | 0.277 | 0.365 | 0.975 | 0.522 [0.504, 0.538] | +0.044 [+0.022, +0.063] | +0.046 [+0.026, +0.065]    | 4/6          |
| neighbours' violation cost alone         | 0.609 | 0.485 | 0.311 | 0.182 | 0.44  | 0.896 | 0.487 [0.471, 0.503] | +0.009 [-0.008, +0.023] | +0.010 [-0.003, +0.023]    | 3/6          |
| Phase 10 GBDT (all-nets model, as is)    | 0.523 | 0.564 | 0.393 | 0.219 | 0.349 | 0.876 | 0.487 [0.473, 0.502] | +0.009 [+0.000, +0.017] | +0.010 [+0.002, +0.022]    | 3/6          |
| GBDT pre-routing (reference)             | 0.562 | 0.553 | 0.394 | 0.185 | 0.286 | 0.881 | 0.477 [0.460, 0.491] | -0.001 [-0.014, +0.007] |                            |              |
| GBDT pre-routing + routing-time          | 0.629 | 0.55  | 0.405 | 0.27  | 0.382 | 0.96  | 0.533 [0.516, 0.545] | +0.055 [+0.041, +0.067] | +0.056 [+0.044, +0.069]    | 5/6          |
| GBDT routing-time only                   | 0.544 | 0.544 | 0.436 | 0.307 | 0.374 | 0.951 | 0.526 [0.510, 0.541] | +0.048 [+0.034, +0.061] | +0.049 [+0.037, +0.063]    | 4/6          |
| GBDT pre + routing-time + conflict graph | 0.554 | 0.561 | 0.426 | 0.304 | 0.384 | 0.965 | 0.532 [0.515, 0.547] | +0.054 [+0.038, +0.066] | +0.056 [+0.041, +0.068]    | 5/6          |
| GBDT routing-time + conflict graph       | 0.58  | 0.564 | 0.42  | 0.299 | 0.369 | 0.956 | 0.531 [0.515, 0.546] | +0.053 [+0.039, +0.066] | +0.055 [+0.043, +0.067]    | 6/6          |

## PR-AUC

| model                                    |    F1 |    F3 |    F5 |    F6 |    F7 |    F8 | fam-macro [95%]      | Δ size [95%]            | Δ pre-routing GBDT [95%]   | fams > ref   |
|:-----------------------------------------|------:|------:|------:|------:|------:|------:|:---------------------|:------------------------|:---------------------------|:-------------|
| size alone                               | 0.503 | 0.524 | 0.378 | 0.164 | 0.302 | 0.853 | 0.454 [0.440, 0.472] |                         | -0.007 [-0.014, +0.002]    | 2/6          |
| own violation cost alone                 | 0.821 | 0.416 | 0.342 | 0.187 | 0.333 | 0.994 | 0.515 [0.504, 0.527] | +0.061 [+0.042, +0.076] | +0.055 [+0.036, +0.070]    | 3/6          |
| neighbours' violation cost alone         | 0.561 | 0.42  | 0.3   | 0.143 | 0.428 | 0.926 | 0.463 [0.450, 0.481] | +0.009 [-0.005, +0.020] | +0.002 [-0.012, +0.016]    | 3/6          |
| Phase 10 GBDT (all-nets model, as is)    | 0.488 | 0.536 | 0.366 | 0.18  | 0.331 | 0.905 | 0.468 [0.455, 0.485] | +0.014 [+0.009, +0.020] | +0.007 [+0.001, +0.014]    | 3/6          |
| GBDT pre-routing (reference)             | 0.528 | 0.524 | 0.371 | 0.191 | 0.287 | 0.862 | 0.461 [0.447, 0.480] | +0.007 [-0.002, +0.014] |                            |              |
| GBDT pre-routing + routing-time          | 0.548 | 0.553 | 0.42  | 0.244 | 0.393 | 0.992 | 0.525 [0.510, 0.544] | +0.071 [+0.060, +0.085] | +0.065 [+0.054, +0.078]    | 6/6          |
| GBDT routing-time only                   | 0.48  | 0.538 | 0.453 | 0.271 | 0.355 | 0.974 | 0.512 [0.498, 0.532] | +0.058 [+0.046, +0.071] | +0.051 [+0.038, +0.067]    | 5/6          |
| GBDT pre + routing-time + conflict graph | 0.576 | 0.571 | 0.457 | 0.27  | 0.424 | 0.993 | 0.549 [0.536, 0.565] | +0.095 [+0.080, +0.107] | +0.088 [+0.074, +0.101]    | 6/6          |
| GBDT routing-time + conflict graph       | 0.537 | 0.569 | 0.452 | 0.243 | 0.381 | 0.988 | 0.528 [0.517, 0.545] | +0.074 [+0.063, +0.087] | +0.068 [+0.055, +0.082]    | 6/6          |

## Rip-up set per design

| design        | family   |   pos |    set |   rate |
|:--------------|:---------|------:|-------:|-------:|
| ispd19_test1  | F1       |   169 |    729 |  0.232 |
| ispd19_test10 | F5       | 34968 | 129256 |  0.271 |
| ispd19_test2  | F3       |  2856 |  14566 |  0.196 |
| ispd19_test3  | F6       |   137 |   1110 |  0.123 |
| ispd19_test4  | F7       |  2077 |  10354 |  0.201 |
| ispd19_test5  | F8       |   766 |    966 |  0.793 |
| ispd19_test6  | F5       |  5517 |  37016 |  0.149 |
| ispd19_test7  | F5       | 12028 |  50964 |  0.236 |
| ispd19_test8  | F5       | 18123 |  79709 |  0.227 |
| ispd19_test9  | F5       | 36360 | 132573 |  0.274 |
