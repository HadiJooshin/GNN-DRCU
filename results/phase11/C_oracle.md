# Phase 11 C, oracle stage: results

Official ISPD-19 Innovus score (lower is better), relative to the baseline (the dataset run). 4 dev designs, 10 arms each, all solutions valid unless stated. Rule fixed in PLAN.md before the runs. Dr. CU is deterministic; the spread is between the two random sets.

g{k}_*: listed nets get k extra pitches of guide expansion in iteration 0. x2_*: 2 extra RRR iterations after the normal 4, rerouting only listed nets still violating (x2_all: every violating net). drv = oracle (nets in the baseline's Innovus DRC report), rs = size-matched random, ru = random among the baseline's unresolved nets.

## Verdict

| lever   | oracle < baseline   | oracle < both random   | mean gain vs random   | random spread   | valid   | verdict   | oracle < x2_all   | mean gain vs x2_all   |   vertex-work < x2_all (all 4) |
|:--------|:--------------------|:-----------------------|:----------------------|:----------------|:--------|:----------|:------------------|:----------------------|-------------------------------:|
| L1 k=2  | 3/4                 | 2/4                    | +0.24%                | 0.17%           | True    | NO-GO     | nan               | nan                   |                            nan |
| L1 k=4  | 3/4                 | 2/4                    | +0.06%                | 0.62%           | True    | NO-GO     | nan               | nan                   |                            nan |
| L2 n=2  | 4/4                 | 3/4                    | -0.06%                | 0.35%           | True    | NO-GO     | 4/4               | +0.36%                |                              1 |

## Innovus score vs baseline

|               | g2_drv   | g2_rs1   | g2_rs2   | g4_drv   | g4_rs1   | g4_rs2   | x2_all   | x2_drv   | x2_ru1   | x2_ru2   |
|:--------------|:---------|:---------|:---------|:---------|:---------|:---------|:---------|:---------|:---------|:---------|
| ispd18_test5  | -0.00%   | +0.01%   | -0.00%   | -0.03%   | +0.02%   | +0.02%   | -0.00%   | -0.01%   | -0.00%   | -0.00%   |
| ispd18_test10 | +0.08%   | -0.95%   | -1.09%   | -0.84%   | -0.59%   | -1.01%   | -1.67%   | -1.96%   | -0.99%   | -1.89%   |
| ispd19_test7  | -0.13%   | -0.11%   | -0.07%   | -0.14%   | -0.11%   | -0.06%   | +0.27%   | -0.26%   | -0.14%   | +0.05%   |
| ispd19_test4  | -0.65%   | +1.16%   | +1.67%   | +0.07%   | +1.17%   | -0.86%   | -3.62%   | -4.20%   | -5.03%   | -5.27%   |

## Details per arm

| design        | arm      | valid   |       score | score_rel   |   drv_score | drv_score_rel   |   n_drv |    wl_score |   via_score |   unresolved |   reroutes | vertex_work_rel   |
|:--------------|:---------|:--------|------------:|:------------|------------:|:----------------|--------:|------------:|------------:|-------------:|-----------:|:------------------|
| ispd18_test5  | baseline | True    | 9.87437e+07 | +0.00%      | 8.07279e+07 | +0.00%          |    5274 | 1.3901e+07  | 3.86218e+06 |          540 |       3506 | +0.00%            |
| ispd18_test5  | g2_drv   | True    | 9.87416e+07 | -0.00%      | 8.07241e+07 | -0.00%          |    5272 | 1.39004e+07 | 3.8623e+06  |          543 |       3554 | +1.51%            |
| ispd18_test5  | g2_rs1   | True    | 9.87509e+07 | +0.01%      | 8.07342e+07 | +0.01%          |    5292 | 1.39002e+07 | 3.86271e+06 |          551 |       3540 | +1.09%            |
| ispd18_test5  | g2_rs2   | True    | 9.874e+07   | -0.00%      | 8.07267e+07 | -0.00%          |    5280 | 1.3899e+07  | 3.86094e+06 |          545 |       3576 | +1.98%            |
| ispd18_test5  | g4_drv   | True    | 9.87189e+07 | -0.03%      | 8.07033e+07 | -0.03%          |    5228 | 1.39001e+07 | 3.86196e+06 |          542 |       3460 | +2.23%            |
| ispd18_test5  | g4_rs1   | True    | 9.87595e+07 | +0.02%      | 8.07426e+07 | +0.02%          |    5298 | 1.38999e+07 | 3.86165e+06 |          538 |       3450 | +1.38%            |
| ispd18_test5  | g4_rs2   | True    | 9.87593e+07 | +0.02%      | 8.07419e+07 | +0.02%          |    5296 | 1.38997e+07 | 3.86227e+06 |          545 |       3530 | +2.01%            |
| ispd18_test5  | x2_all   | True    | 9.87405e+07 | -0.00%      | 8.07201e+07 | -0.01%          |    5263 | 1.39009e+07 | 3.86238e+06 |          530 |       4577 | +22.19%           |
| ispd18_test5  | x2_drv   | True    | 9.87363e+07 | -0.01%      | 8.07164e+07 | -0.01%          |    5263 | 1.3901e+07  | 3.86226e+06 |          530 |       3750 | +8.24%            |
| ispd18_test5  | x2_ru1   | True    | 9.87391e+07 | -0.00%      | 8.07229e+07 | -0.01%          |    5269 | 1.3901e+07  | 3.86224e+06 |          534 |       3754 | +7.21%            |
| ispd18_test5  | x2_ru2   | True    | 9.87433e+07 | -0.00%      | 8.07257e+07 | -0.00%          |    5270 | 1.3901e+07  | 3.86227e+06 |          534 |       3755 | +7.63%            |
| ispd18_test10 | baseline | True    | 4.95658e+07 | +0.00%      | 3.68564e+06 | +0.00%          |    4602 | 3.40491e+07 | 1.03828e+07 |         2441 |      15598 | +0.00%            |
| ispd18_test10 | g2_drv   | True    | 4.9607e+07  | +0.08%      | 3.75276e+06 | +1.82%          |    4588 | 3.40443e+07 | 1.03802e+07 |         2402 |      15635 | -1.04%            |
| ispd18_test10 | g2_rs1   | True    | 4.90973e+07 | -0.95%      | 3.23976e+06 | -12.10%         |    4343 | 3.40468e+07 | 1.03795e+07 |         2369 |      15483 | +0.85%            |
| ispd18_test10 | g2_rs2   | True    | 4.90259e+07 | -1.09%      | 3.14318e+06 | -14.72%         |    4091 | 3.40493e+07 | 1.03815e+07 |         2334 |      15419 | +0.53%            |
| ispd18_test10 | g4_drv   | True    | 4.91502e+07 | -0.84%      | 3.27083e+06 | -11.25%         |    4189 | 3.40504e+07 | 1.03812e+07 |         2320 |      15340 | +0.68%            |
| ispd18_test10 | g4_rs1   | True    | 4.92758e+07 | -0.59%      | 3.39074e+06 | -8.00%          |    4167 | 3.40483e+07 | 1.03795e+07 |         2369 |      15775 | +2.02%            |
| ispd18_test10 | g4_rs2   | True    | 4.90646e+07 | -1.01%      | 3.18609e+06 | -13.55%         |    4090 | 3.40486e+07 | 1.0379e+07  |         2298 |      15431 | +2.28%            |
| ispd18_test10 | x2_all   | True    | 4.87362e+07 | -1.67%      | 2.60816e+06 | -29.23%         |    2993 | 3.40642e+07 | 1.04126e+07 |         1743 |      19742 | +65.93%           |
| ispd18_test10 | x2_drv   | True    | 4.85946e+07 | -1.96%      | 2.50614e+06 | -32.00%         |    2820 | 3.40617e+07 | 1.04103e+07 |         1629 |      19303 | +59.57%           |
| ispd18_test10 | x2_ru1   | True    | 4.90757e+07 | -0.99%      | 2.92961e+06 | -20.51%         |    3253 | 3.40675e+07 | 1.04129e+07 |         1776 |      19351 | +60.16%           |
| ispd18_test10 | x2_ru2   | True    | 4.86272e+07 | -1.89%      | 2.49227e+06 | -32.38%         |    2939 | 3.40672e+07 | 1.04159e+07 |         1648 |      19304 | +59.48%           |
| ispd19_test7  | baseline | True    | 9.88755e+07 | +0.00%      | 1.66051e+07 | +0.00%          |   32367 | 6.12774e+07 | 1.93359e+07 |        13326 |      90127 | +0.00%            |
| ispd19_test7  | g2_drv   | True    | 9.87441e+07 | -0.13%      | 1.65056e+07 | -0.60%          |   32217 | 6.12775e+07 | 1.93495e+07 |        13442 |      89782 | +2.59%            |
| ispd19_test7  | g2_rs1   | True    | 9.87644e+07 | -0.11%      | 1.65276e+07 | -0.47%          |   32209 | 6.12767e+07 | 1.93412e+07 |        13091 |      88756 | +1.56%            |
| ispd19_test7  | g2_rs2   | True    | 9.88033e+07 | -0.07%      | 1.65627e+07 | -0.26%          |   32095 | 6.12816e+07 | 1.93479e+07 |        13085 |      88900 | +1.19%            |
| ispd19_test7  | g4_drv   | True    | 9.87339e+07 | -0.14%      | 1.64967e+07 | -0.65%          |   32134 | 6.12749e+07 | 1.93362e+07 |        13581 |      89828 | +7.26%            |
| ispd19_test7  | g4_rs1   | True    | 9.87664e+07 | -0.11%      | 1.65226e+07 | -0.50%          |   32146 | 6.12756e+07 | 1.93354e+07 |        12725 |      86860 | +4.32%            |
| ispd19_test7  | g4_rs2   | True    | 9.88112e+07 | -0.06%      | 1.65618e+07 | -0.26%          |   32264 | 6.12742e+07 | 1.93347e+07 |        12734 |      86808 | +3.96%            |
| ispd19_test7  | x2_all   | True    | 9.91441e+07 | +0.27%      | 1.66516e+07 | +0.28%          |   31813 | 6.12521e+07 | 1.93034e+07 |        10839 |     114903 | +73.71%           |
| ispd19_test7  | x2_drv   | True    | 9.86183e+07 | -0.26%      | 1.61821e+07 | -2.55%          |   31062 | 6.12504e+07 | 1.92874e+07 |        11706 |     100408 | +53.94%           |
| ispd19_test7  | x2_ru1   | True    | 9.87337e+07 | -0.14%      | 1.63806e+07 | -1.35%          |   31622 | 6.12624e+07 | 1.93031e+07 |        11710 |     100836 | +31.19%           |
| ispd19_test7  | x2_ru2   | True    | 9.89296e+07 | +0.05%      | 1.65794e+07 | -0.15%          |   31591 | 6.12631e+07 | 1.93041e+07 |        11814 |     100968 | +31.11%           |
| ispd19_test4  | baseline | True    | 2.24781e+07 | +0.00%      | 2.37349e+06 | +0.00%          |    2895 | 1.52459e+07 | 4.12586e+06 |         2497 |      20599 | +0.00%            |
| ispd19_test4  | g2_drv   | True    | 2.23318e+07 | -0.65%      | 2.22986e+06 | -6.05%          |    2616 | 1.52428e+07 | 4.12367e+06 |         2277 |      20503 | -0.56%            |
| ispd19_test4  | g2_rs1   | True    | 2.27381e+07 | +1.16%      | 2.64237e+06 | +11.33%         |    3065 | 1.52469e+07 | 4.12619e+06 |         2513 |      20246 | -2.71%            |
| ispd19_test4  | g2_rs2   | True    | 2.28526e+07 | +1.67%      | 2.75543e+06 | +16.09%         |    3327 | 1.52458e+07 | 4.12474e+06 |         2525 |      20396 | -2.57%            |
| ispd19_test4  | g4_drv   | True    | 2.24939e+07 | +0.07%      | 2.3725e+06  | -0.04%          |    2927 | 1.52489e+07 | 4.12881e+06 |         2479 |      20538 | -0.26%            |
| ispd19_test4  | g4_rs1   | True    | 2.27405e+07 | +1.17%      | 2.61924e+06 | +10.35%         |    3062 | 1.52478e+07 | 4.12637e+06 |         2542 |      20723 | -0.87%            |
| ispd19_test4  | g4_rs2   | True    | 2.22856e+07 | -0.86%      | 2.18298e+06 | -8.03%          |    2691 | 1.52447e+07 | 4.12808e+06 |         2359 |      20325 | -0.09%            |
| ispd19_test4  | x2_all   | True    | 2.16647e+07 | -3.62%      | 1.43508e+06 | -39.54%         |    1090 | 1.52465e+07 | 4.1475e+06  |          986 |      24357 | +65.61%           |
| ispd19_test4  | x2_drv   | True    | 2.15334e+07 | -4.20%      | 1.33541e+06 | -43.74%         |     931 | 1.52467e+07 | 4.14562e+06 |          865 |      23656 | +55.45%           |
| ispd19_test4  | x2_ru1   | True    | 2.13485e+07 | -5.03%      | 1.13682e+06 | -52.10%         |     945 | 1.52484e+07 | 4.14842e+06 |          886 |      23809 | +52.68%           |
| ispd19_test4  | x2_ru2   | True    | 2.12926e+07 | -5.27%      | 1.08192e+06 | -54.42%         |     881 | 1.52466e+07 | 4.14652e+06 |          820 |      23753 | +55.60%           |

## Interpretation

- **Guide margin (L1), NO-GO at k = 2 and 4.** The oracle beats both size-matched random sets on only 2 of 4 designs.
  On ispd18_test10 at k = 2 the oracle is worse than baseline (+0.08 %) while both random sets gain about 1 %. The two
  random sets differ by up to 2.5 % on ispd19_test4, so most of the movement is the chaotic response of the router to any
  change of guides, not a benefit of choosing the right nets.
- **Extra rip-up on listed nets (L2), NO-GO.** The oracle list beats plain extra iterations on every violating net on
  4 of 4 designs (mean +0.36 %) with less vertex-work, but the random lists drawn from the baseline's unresolved nets do as
  well or better (mean oracle gain vs random -0.06 %; ispd19_test4: oracle -4.20 %, random -5.03 % and -5.27 %).
  So the gain comes from restricting the extra iterations to a fixed set of nets, not from which nets the oracle picks.
- Caveat: on ispd18_test10 and ispd19_test4 the oracle overlaps the unresolved set almost completely (2,389 of 2,441 and
  2,350 of 2,497), so the "random" lists there cover ~95 % of the unresolved nets and are close to "every net still
  violating after the normal iterations". On ispd18_test5 nothing moves (all arms within 0.03 %).
- Side observation (not a prediction result): on all 4 designs, extra iterations restricted to nets that were already
  violating when the normal iterations ended were at least as good as extra iterations on every violating net, and
  cheaper. x2_all reroutes nets that become newly violating during the extra iterations; on ispd19_test7 that made the
  score worse than baseline (+0.27 %). This needs no predictor: the router knows that set when the normal iterations end.
- Per the plan, no predicted-set runs follow. Together with Phases 6-9 (ordering, history, seeds, skip/cap), no lever
  tested so far turns a known list of critical nets into a better official score than a comparable random list.
