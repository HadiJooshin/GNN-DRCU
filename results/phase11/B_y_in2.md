# Phase 11 B: online prediction among the iteration-1 rip-up set, label `y_in2`

Population: the nets Dr. CU rips up at the start of RRR iteration 1 (ISPD-19 designs). Label `y_in2` = still in the rip-up set at iteration 2 (= y_persist12 restricted to the set). Metric P@K per design (K = positives in the set), averaged within family, then over the 6 families. Leave-one-family-out, nested tuning (24 Optuna trials on the inner split of the training families), 3 seeds; paired Poisson bootstrap (B = 200). Reference = GBDT on the pre-routing features (Phase 10's best set), tuned and trained on this same task.

## Verdict (criterion fixed in PLAN.md)

GBDT pre-routing + routing-time vs pre-routing GBDT: Δ fam-macro P@K = +0.031 [+0.025, +0.038], families positive 5/6 -> **success**.

## P@K

| model                                 |    F1 |    F3 |    F5 |    F6 |    F7 |    F8 | fam-macro [95%]      | Δ size [95%]            | Δ pre-routing GBDT [95%]   | fams > ref   |
|:--------------------------------------|------:|------:|------:|------:|------:|------:|:---------------------|:------------------------|:---------------------------|:-------------|
| size alone                            | 0.699 | 0.597 | 0.459 | 0.484 | 0.694 | 0.874 | 0.635 [0.624, 0.645] |                         | -0.008 [-0.017, +0.000]    | 2/6          |
| own violation cost alone              | 0.696 | 0.568 | 0.456 | 0.523 | 0.645 | 0.959 | 0.641 [0.631, 0.650] | +0.007 [-0.005, +0.017] | -0.001 [-0.011, +0.009]    | 3/6          |
| neighbours' violation cost alone      | 0.669 | 0.583 | 0.451 | 0.482 | 0.72  | 0.926 | 0.639 [0.627, 0.650] | +0.004 [-0.005, +0.015] | -0.004 [-0.013, +0.006]    | 3/6          |
| Phase 10 GBDT (all-nets model, as is) | 0.693 | 0.612 | 0.466 | 0.49  | 0.717 | 0.907 | 0.647 [0.638, 0.658] | +0.013 [+0.007, +0.022] | +0.005 [-0.001, +0.013]    | 3/6          |
| GBDT pre-routing (reference)          | 0.709 | 0.566 | 0.461 | 0.512 | 0.692 | 0.914 | 0.642 [0.632, 0.651] | +0.008 [-0.000, +0.017] |                            |              |
| GBDT pre-routing + routing-time       | 0.737 | 0.614 | 0.484 | 0.576 | 0.683 | 0.946 | 0.673 [0.663, 0.682] | +0.039 [+0.032, +0.047] | +0.031 [+0.025, +0.038]    | 5/6          |
| GBDT routing-time only                | 0.719 | 0.622 | 0.5   | 0.588 | 0.686 | 0.934 | 0.675 [0.665, 0.683] | +0.040 [+0.032, +0.048] | +0.033 [+0.024, +0.041]    | 5/6          |

## PR-AUC

| model                                 |    F1 |    F3 |    F5 |    F6 |    F7 |    F8 | fam-macro [95%]      | Δ size [95%]            | Δ pre-routing GBDT [95%]   | fams > ref   |
|:--------------------------------------|------:|------:|------:|------:|------:|------:|:---------------------|:------------------------|:---------------------------|:-------------|
| size alone                            | 0.797 | 0.697 | 0.529 | 0.524 | 0.701 | 0.892 | 0.690 [0.677, 0.700] |                         | -0.001 [-0.008, +0.006]    | 3/6          |
| own violation cost alone              | 0.811 | 0.623 | 0.485 | 0.613 | 0.669 | 0.993 | 0.699 [0.688, 0.709] | +0.009 [-0.001, +0.020] | +0.008 [-0.002, +0.019]    | 4/6          |
| neighbours' violation cost alone      | 0.779 | 0.637 | 0.456 | 0.508 | 0.784 | 0.945 | 0.685 [0.672, 0.696] | -0.005 [-0.015, +0.004] | -0.006 [-0.015, +0.005]    | 2/6          |
| Phase 10 GBDT (all-nets model, as is) | 0.801 | 0.714 | 0.522 | 0.538 | 0.734 | 0.94  | 0.708 [0.696, 0.718] | +0.018 [+0.013, +0.024] | +0.017 [+0.012, +0.022]    | 4/6          |
| GBDT pre-routing (reference)          | 0.795 | 0.67  | 0.529 | 0.557 | 0.668 | 0.927 | 0.691 [0.679, 0.701] | +0.001 [-0.006, +0.008] |                            |              |
| GBDT pre-routing + routing-time       | 0.849 | 0.713 | 0.534 | 0.663 | 0.719 | 0.976 | 0.743 [0.732, 0.752] | +0.053 [+0.044, +0.062] | +0.052 [+0.044, +0.059]    | 6/6          |
| GBDT routing-time only                | 0.839 | 0.725 | 0.537 | 0.651 | 0.705 | 0.968 | 0.738 [0.727, 0.747] | +0.048 [+0.040, +0.056] | +0.047 [+0.039, +0.055]    | 6/6          |

## Rip-up set per design

| design        | family   |   pos |    set |   rate |
|:--------------|:---------|------:|-------:|-------:|
| ispd19_test1  | F1       |   405 |    729 |  0.556 |
| ispd19_test10 | F5       | 46701 | 129256 |  0.361 |
| ispd19_test2  | F3       |  6331 |  14566 |  0.435 |
| ispd19_test3  | F6       |   417 |   1110 |  0.376 |
| ispd19_test4  | F7       |  5288 |  10354 |  0.511 |
| ispd19_test5  | F8       |   801 |    966 |  0.829 |
| ispd19_test6  | F5       | 14400 |  37016 |  0.389 |
| ispd19_test7  | F5       | 19522 |  50964 |  0.383 |
| ispd19_test8  | F5       | 30486 |  79709 |  0.382 |
| ispd19_test9  | F5       | 48765 | 132573 |  0.368 |
