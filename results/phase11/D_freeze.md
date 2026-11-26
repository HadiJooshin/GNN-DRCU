# Phase 11 D: frozen extra-iteration set vs plain extra iterations (20 designs)

x2_all = 2 extra RRR iterations on every violating net; x2_frz = the same, limited to the nets violating when the normal 4 iterations end (`-extraRrrFreeze 1`, router-only, no prediction). Official Innovus score, lower is better; all 60 solutions valid: True. Criterion fixed in PLAN.md section D: x2_frz better than x2_all on >= 14 of 20 designs and mean relative change < 0.

## Verdict: **criterion not met**

| designs                        |   n |   frz better |   frz worse |   identical | mean frz vs all   | median   |   sign test p (ties dropped) |
|:-------------------------------|----:|-------------:|------------:|------------:|:------------------|:---------|-----------------------------:|
| all 20                         |  20 |            8 |           6 |           6 | -0.105%           | +0.000%  |                         0.79 |
| 16 not used to find the effect |  16 |            5 |           6 |           5 | -0.018%           | +0.000%  |                         1    |
| 4 dev designs                  |   4 |            3 |           0 |           1 | -0.454%           | -0.269%  |                         0.25 |

## Per design

|               | dev   | x2_all vs base   | x2_frz vs base   | frz vs all   | vertex-work frz vs all   |   unresolved base |   unresolved all |   unresolved frz |
|:--------------|:------|:-----------------|:-----------------|:-------------|:-------------------------|------------------:|-----------------:|-----------------:|
| ispd18_test1  | False | -0.000%          | -0.000%          | +0.000%      | +0.000%                  |                 7 |                7 |                7 |
| ispd18_test2  | False | -0.001%          | -0.001%          | +0.000%      | +0.000%                  |               200 |              198 |              198 |
| ispd18_test3  | False | -0.102%          | -0.023%          | +0.079%      | -0.793%                  |               563 |              509 |              503 |
| ispd18_test4  | False | -0.216%          | -0.206%          | +0.010%      | -0.310%                  |               424 |              290 |              285 |
| ispd18_test5  | True  | -0.003%          | -0.003%          | +0.000%      | +0.000%                  |               540 |              530 |              530 |
| ispd18_test6  | False | -0.022%          | -0.022%          | +0.000%      | +0.000%                  |                92 |               63 |               63 |
| ispd18_test7  | False | +0.021%          | +0.020%          | -0.001%      | -0.074%                  |              1140 |             1102 |             1101 |
| ispd18_test8  | False | -0.012%          | -0.012%          | +0.000%      | +0.000%                  |              1147 |             1115 |             1115 |
| ispd18_test9  | False | -0.024%          | -0.024%          | +0.000%      | +0.000%                  |               125 |               89 |               89 |
| ispd18_test10 | True  | -1.674%          | -2.138%          | -0.472%      | -3.429%                  |              2441 |             1743 |             1590 |
| ispd19_test1  | False | -0.046%          | +0.023%          | +0.069%      | -2.181%                  |               188 |              158 |              159 |
| ispd19_test2  | False | -0.436%          | -0.779%          | -0.345%      | -2.648%                  |              3377 |             2465 |             2469 |
| ispd19_test3  | False | -0.053%          | -0.044%          | +0.009%      | -3.260%                  |               152 |              126 |              126 |
| ispd19_test4  | True  | -3.619%          | -4.850%          | -1.278%      | -3.925%                  |              2497 |              986 |              899 |
| ispd19_test5  | False | +0.073%          | +0.052%          | -0.021%      | -0.017%                  |               775 |              754 |              754 |
| ispd19_test6  | False | -2.626%          | -2.696%          | -0.072%      | -2.812%                  |              7001 |             3931 |             3977 |
| ispd19_test7  | True  | +0.272%          | +0.205%          | -0.066%      | -1.745%                  |             13326 |            10839 |            10841 |
| ispd19_test8  | False | +0.114%          | +0.044%          | -0.070%      | -1.188%                  |             19564 |            15377 |            15511 |
| ispd19_test9  | False | -1.417%          | -1.383%          | +0.035%      | -1.647%                  |             39938 |            28151 |            28697 |
| ispd19_test10 | False | -1.291%          | -1.278%          | +0.014%      | -1.701%                  |             38524 |            27451 |            28000 |

## Interpretation

The criterion is not met: x2_frz beats x2_all on 8 of 20 designs (6 worse, 6 identical; sign test p = 0.79). On the 16
designs not used to find the effect it is 5 better / 6 worse / 5 identical, mean -0.018 %: no effect. The C-stage
observation came mostly from ispd19_test4 and ispd18_test10. Identical scores = no net became newly violating during the
extra iterations, so the frozen set equals the full set. The frozen set does cost 0.3-3.9 % less vertex-work where it
differs (deterministic), but at no consistent quality gain. The extra iterations themselves (x2_all vs baseline) help on
the large ISPD-19 designs (-1.3 % to -3.6 %), which is just a larger rrrIterLimit, a known knob.
