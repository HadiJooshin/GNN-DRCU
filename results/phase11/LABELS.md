# Phase 11 part A: labels

Per design: positives, overlap with y_persist12, and how well net size alone (est_vertices) ranks each label. `frac p12` / `frac any` = fraction of the label's positives that are y_persist12 / y_any (rerouted at least once). `size P@K` = precision of the size ranking at K = positives (random = base rate). Built by scripts/p11_labels.py (labels) and scripts/p11_label_stats.py.

- `y_drv`: net named in a violation of the baseline's Innovus verify_drc report. Violations that name no net (cell pin vs cell blockage inside a cell) cannot be attributed and are excluded; power nets (VDD/VSS) named in a short are not signal nets (the 'unmatched names' in labels_build.log), and the signal net of such a short is counted. ispd18_test1/2 have only cell-internal violations and ispd19_test1/3 have none, so y_drv has no positives there.
- `y_detour`: top 10% of routed wirelength / pin HPWL within the design and pin-count bucket.

## y_drv

| design        |   pos |   rate |   frac p12 |   frac any |   Jaccard p12 |   size P@K |   p12 pos |   p12 size P@K |
|:--------------|------:|-------:|-----------:|-----------:|--------------:|-----------:|----------:|---------------:|
| ispd18_test1  |     0 |  0     |    nan     |    nan     |       nan     |    nan     |        13 |          0     |
| ispd18_test10 |  2921 |  0.016 |      0.78  |      0.883 |         0.522 |      0.027 |      3722 |          0.033 |
| ispd18_test2  |     0 |  0     |    nan     |    nan     |       nan     |    nan     |       242 |          0.012 |
| ispd18_test3  |  8380 |  0.229 |      0.034 |      0.081 |         0.033 |      0.352 |       659 |          0.033 |
| ispd18_test4  |   716 |  0.01  |      0.292 |      0.478 |         0.11  |      0.054 |      1398 |          0.17  |
| ispd18_test5  |   516 |  0.007 |      0.24  |      0.295 |         0.117 |      0.027 |       669 |          0.01  |
| ispd18_test6  |   618 |  0.006 |      0.108 |      0.181 |         0.078 |      0.055 |       307 |          0.055 |
| ispd18_test7  |   645 |  0.004 |      0.546 |      0.605 |         0.201 |      0.047 |      1457 |          0.033 |
| ispd18_test8  |   677 |  0.004 |      0.554 |      0.616 |         0.206 |      0.038 |      1517 |          0.036 |
| ispd18_test9  |   393 |  0.002 |      0.219 |      0.29  |         0.117 |      0.038 |       426 |          0.049 |
| ispd19_test1  |     0 |  0     |    nan     |    nan     |       nan     |    nan     |       405 |          0.593 |
| ispd19_test10 | 38445 |  0.043 |      0.373 |      0.554 |         0.203 |      0.392 |     46701 |          0.331 |
| ispd19_test2  |  9116 |  0.126 |      0.301 |      0.5   |         0.216 |      0.389 |      6331 |          0.47  |
| ispd19_test3  |     0 |  0     |    nan     |    nan     |       nan     |    nan     |       417 |          0.35  |
| ispd19_test4  |  2565 |  0.017 |      0.632 |      0.884 |         0.26  |      0.228 |      5288 |          0.439 |
| ispd19_test5  |   578 |  0.02  |      0.633 |      0.654 |         0.361 |      0.081 |       801 |          0.282 |
| ispd19_test6  |  8514 |  0.047 |      0.547 |      0.791 |         0.255 |      0.423 |     14400 |          0.444 |
| ispd19_test7  | 25464 |  0.071 |      0.242 |      0.454 |         0.158 |      0.498 |     19522 |          0.368 |
| ispd19_test8  | 20000 |  0.037 |      0.354 |      0.558 |         0.163 |      0.356 |     30486 |          0.336 |
| ispd19_test9  | 38356 |  0.043 |      0.398 |      0.581 |         0.213 |      0.395 |     48765 |          0.343 |

Designs with >= 100 positives: 16. Mean over them: frac p12 0.391, frac any 0.525, size P@K 0.213 (y_persist12 on the same designs: 0.215).

## y_detour

| design        |   pos |   rate |   frac p12 |   frac any |   Jaccard p12 |   size P@K |   p12 pos |   p12 size P@K |
|:--------------|------:|-------:|-----------:|-----------:|--------------:|-----------:|----------:|---------------:|
| ispd18_test1  |   319 |  0.101 |      0.006 |      0.022 |         0.006 |      0.107 |        13 |          0     |
| ispd18_test10 | 18196 |  0.1   |      0.058 |      0.084 |         0.051 |      0.146 |      3722 |          0.033 |
| ispd18_test2  |  3640 |  0.1   |      0.007 |      0.029 |         0.006 |      0.105 |       242 |          0.012 |
| ispd18_test3  |  3660 |  0.1   |      0.014 |      0.045 |         0.012 |      0.103 |       659 |          0.033 |
| ispd18_test4  |  7231 |  0.1   |      0.008 |      0.042 |         0.006 |      0.113 |      1398 |          0.17  |
| ispd18_test5  |  7296 |  0.101 |      0.002 |      0.015 |         0.002 |      0.104 |       669 |          0.01  |
| ispd18_test6  | 10695 |  0.099 |      0.001 |      0.021 |         0.001 |      0.112 |       307 |          0.055 |
| ispd18_test7  | 17855 |  0.099 |      0.002 |      0.022 |         0.002 |      0.109 |      1457 |          0.033 |
| ispd18_test8  | 17974 |  0.1   |      0.003 |      0.023 |         0.003 |      0.107 |      1517 |          0.036 |
| ispd18_test9  | 17975 |  0.1   |      0.002 |      0.015 |         0.002 |      0.108 |       426 |          0.049 |
| ispd19_test1  |   319 |  0.101 |      0.15  |      0.301 |         0.071 |      0.107 |       405 |          0.593 |
| ispd19_test10 | 89513 |  0.1   |      0.068 |      0.204 |         0.047 |      0.095 |     46701 |          0.331 |
| ispd19_test2  |  7231 |  0.1   |      0.096 |      0.248 |         0.054 |      0.104 |      6331 |          0.47  |
| ispd19_test3  |   867 |  0.1   |      0.055 |      0.15  |         0.039 |      0.093 |       417 |          0.35  |
| ispd19_test4  | 15035 |  0.099 |      0.039 |      0.082 |         0.029 |      0.076 |      5288 |          0.439 |
| ispd19_test5  |  2908 |  0.099 |      0.044 |      0.063 |         0.036 |      0.13  |       801 |          0.282 |
| ispd19_test6  | 17970 |  0.1   |      0.078 |      0.234 |         0.045 |      0.106 |     14400 |          0.444 |
| ispd19_test7  | 35858 |  0.1   |      0.065 |      0.167 |         0.044 |      0.089 |     19522 |          0.368 |
| ispd19_test8  | 53745 |  0.1   |      0.082 |      0.219 |         0.055 |      0.1   |     30486 |          0.336 |
| ispd19_test9  | 89513 |  0.1   |      0.076 |      0.215 |         0.052 |      0.1   |     48765 |          0.343 |

Designs with >= 100 positives: 20. Mean over them: frac p12 0.043, frac any 0.110, size P@K 0.106 (y_persist12 on the same designs: 0.219).

