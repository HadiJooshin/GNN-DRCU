# Phase 12: route the model's critical nets LAST within each RRR round, 20 designs

Criterion fixed in [PLAN.md](PLAN.md) before the runs. Official Innovus score (lower is better). Arms: baseline; LAST with the Phase 5 model's top-K list (K = y_persist12 positives); LAST with size top-K; LAST with a random fraction f of each round's violating nets (f = share of baseline round-1 violators covered by the model list), seeds 1 and 2. Binary build_p8b (`-rrrPriorityLast 1`).

Designs with all 5 arms scored and valid: **20 / 20**.

## Verdict: **criterion not met**

- (1) model-LAST < baseline on 8/20 designs (needed ≥ 14): **not met**
- (2) model-LAST < both random-LAST on 11/20 (needed ≥ 12): **not met**
- (3) mean gain over random +1.088% vs random spread 0.214%: **met**

### Summary (size-LAST shown against the same rules, for reference)

| arm        | subset                |   designs |   < baseline |   < both random | mean gain vs random   | random spread   | gain > spread   | mean Δ vs baseline   |   sign test vs baseline p |
|:-----------|:----------------------|----------:|-------------:|----------------:|:----------------------|:----------------|:----------------|:---------------------|--------------------------:|
| last_model | all scored            |        20 |            8 |              11 | +1.088%               | 0.214%          | True            | -0.180%              |                      0.65 |
| last_model | 3 Phase 8 dev designs |         3 |            1 |               1 | +3.190%               | 0.888%          | True            | -0.034%              |                      1    |
| last_model | other 17              |        17 |            7 |              10 | +0.717%               | 0.095%          | True            | -0.206%              |                      0.8  |
| last_size  | all scored            |        20 |           11 |              11 | +1.138%               | 0.214%          | True            | -0.231%              |                      0.65 |
| last_size  | 3 Phase 8 dev designs |         3 |            2 |               2 | +3.845%               | 0.888%          | True            | -0.742%              |                      1    |
| last_size  | other 17              |        17 |            9 |               9 | +0.660%               | 0.095%          | True            | -0.140%              |                      0.8  |

## Per design: Innovus score and vertex-work vs baseline

|               | dev   | Δ score model   | Δ score size   | Δ score rand1   | Δ score rand2   | Δ vw model   | Δ vw size   | Δ vw rand1   | Δ vw rand2   |
|:--------------|:------|:----------------|:---------------|:----------------|:----------------|:-------------|:------------|:-------------|:-------------|
| ispd18_test1  | False | +0.000%         | +0.000%        | +0.000%         | +0.000%         | +0.000%      | +0.000%     | +0.000%      | +0.000%      |
| ispd18_test2  | False | +0.006%         | +0.007%        | +0.005%         | +0.021%         | +0.062%      | -0.043%     | -0.324%      | -0.034%      |
| ispd18_test3  | False | +0.013%         | +0.003%        | +0.081%         | +0.080%         | +3.161%      | +0.652%     | -0.050%      | +1.109%      |
| ispd18_test4  | False | -0.055%         | +0.024%        | +0.006%         | -0.014%         | +2.676%      | -0.474%     | +1.136%      | +5.519%      |
| ispd18_test5  | False | +0.003%         | -0.002%        | -0.001%         | +0.001%         | +0.178%      | +0.046%     | +0.039%      | +0.234%      |
| ispd18_test6  | False | +0.003%         | +0.040%        | -0.014%         | -0.013%         | -0.082%      | +0.149%     | -0.130%      | -0.013%      |
| ispd18_test7  | False | +0.006%         | +0.002%        | -0.018%         | -0.010%         | -0.200%      | +0.392%     | -0.570%      | -0.260%      |
| ispd18_test8  | False | +0.018%         | -0.006%        | +0.028%         | -0.009%         | -0.638%      | -0.441%     | -0.500%      | -0.892%      |
| ispd18_test9  | False | -0.008%         | +0.002%        | +0.004%         | -0.007%         | +0.191%      | +0.207%     | -0.235%      | -0.070%      |
| ispd18_test10 | False | -2.365%         | -0.247%        | +6.928%         | +6.767%         | +0.407%      | -0.051%     | +9.668%      | +10.357%     |
| ispd19_test1  | False | +0.374%         | +0.349%        | +0.547%         | +0.331%         | +3.664%      | +4.084%     | +6.949%      | +3.810%      |
| ispd19_test2  | False | +0.061%         | -0.005%        | +1.459%         | +0.974%         | -1.219%      | -1.054%     | +2.372%      | +2.389%      |
| ispd19_test3  | True  | +0.005%         | -0.100%        | -0.080%         | -0.028%         | +6.566%      | +4.945%     | +3.405%      | -0.313%      |
| ispd19_test4  | True  | -0.689%         | -2.476%        | +10.617%        | +8.961%         | +6.061%      | -0.894%     | +22.547%     | +23.830%     |
| ispd19_test5  | True  | +0.582%         | +0.349%        | +0.113%         | +1.223%         | -1.170%      | -1.715%     | -0.289%      | -0.051%      |
| ispd19_test6  | False | -0.258%         | -0.453%        | +0.403%         | +0.959%         | +0.122%      | +0.258%     | +1.394%      | +1.439%      |
| ispd19_test7  | False | +0.113%         | -0.175%        | +0.399%         | +0.401%         | -1.194%      | -1.528%     | -0.992%      | -0.687%      |
| ispd19_test8  | False | -0.348%         | -0.577%        | -0.068%         | +0.001%         | -1.972%      | -2.068%     | -1.844%      | -1.445%      |
| ispd19_test9  | False | -0.726%         | -0.852%        | -0.229%         | -0.243%         | -1.011%      | -1.152%     | -0.579%      | -0.434%      |
| ispd19_test10 | False | -0.337%         | -0.497%        | -0.057%         | -0.097%         | -0.778%      | -0.891%     | -0.221%      | -0.542%      |

## Per design: unresolved nets (router) and Innovus DRC counts (shorts / spacing / total)

|               | unres base   | DRC base (short/spc/total)   | unres model   | DRC model (short/spc/total)   | unres size   | DRC size (short/spc/total)   | unres rand1   | DRC rand1 (short/spc/total)   | unres rand2   | DRC rand2 (short/spc/total)   |
|:--------------|:-------------|:-----------------------------|:--------------|:------------------------------|:-------------|:-----------------------------|:--------------|:------------------------------|:--------------|:------------------------------|
| ispd18_test1  | 7            | 0 / 102 / 642                | 7             | 0 / 102 / 642                 | 7            | 0 / 102 / 642                | 7             | 0 / 102 / 642                 | 7             | 0 / 102 / 642                 |
| ispd18_test2  | 200          | 0 / 4,800 / 11,919           | 202           | 0 / 4,800 / 11,919            | 202          | 0 / 4,800 / 11,919           | 201           | 0 / 4,800 / 11,919            | 199           | 0 / 4,800 / 11,919            |
| ispd18_test3  | 563          | 2,092 / 4,898 / 33,206       | 563           | 2,083 / 4,898 / 33,185        | 560          | 2,081 / 4,899 / 33,194       | 563           | 2,099 / 4,905 / 33,224        | 571           | 2,110 / 4,906 / 33,237        |
| ispd18_test4  | 424          | 2,095 / 622 / 4,081          | 406           | 2,080 / 605 / 4,052           | 399          | 2,073 / 617 / 4,057          | 401           | 2,086 / 614 / 4,069           | 414           | 2,072 / 611 / 4,052           |
| ispd18_test5  | 540          | 3,911 / 364 / 5,274          | 548           | 3,915 / 366 / 5,280           | 549          | 3,912 / 361 / 5,275          | 539           | 3,912 / 363 / 5,272           | 543           | 3,912 / 368 / 5,277           |
| ispd18_test6  | 92           | 36 / 547 / 780               | 97            | 34 / 547 / 782                | 117          | 44 / 550 / 797               | 83            | 32 / 543 / 773                | 85            | 32 / 545 / 775                |
| ispd18_test7  | 1,140        | 7,768 / 199 / 13,812         | 1,120         | 7,753 / 199 / 13,795          | 1,146        | 7,760 / 201 / 13,808         | 1,117         | 7,730 / 193 / 13,766          | 1,102         | 7,736 / 201 / 13,773          |
| ispd18_test8  | 1,147        | 7,778 / 189 / 11,711         | 1,140         | 7,768 / 182 / 11,696          | 1,176        | 7,778 / 182 / 11,705         | 1,132         | 7,773 / 181 / 11,696          | 1,099         | 7,754 / 184 / 11,680          |
| ispd18_test9  | 125          | 34 / 116 / 3,986             | 121           | 40 / 117 / 3,983              | 122          | 39 / 118 / 3,988             | 122           | 37 / 112 / 3,989              | 108           | 31 / 117 / 3,984              |
| ispd18_test10 | 2,441        | 3,372 / 960 / 4,602          | 2,175         | 2,283 / 1,162 / 3,701         | 2,375        | 3,221 / 915 / 4,413          | 2,935         | 7,116 / 1,086 / 8,488         | 2,948         | 7,050 / 1,062 / 8,391         |
| ispd19_test1  | 188          | 0 / 0 / 0                    | 252           | 0 / 0 / 0                     | 236          | 0 / 0 / 0                    | 218           | 0 / 0 / 0                     | 211           | 0 / 0 / 0                     |
| ispd19_test2  | 3,377        | 1,626 / 7,992 / 10,273       | 3,183         | 1,821 / 7,886 / 10,222        | 3,109        | 1,758 / 7,984 / 10,263       | 3,390         | 2,016 / 8,026 / 10,622        | 3,299         | 1,984 / 7,937 / 10,502        |
| ispd19_test3  | 152          | 0 / 0 / 0                    | 207           | 0 / 0 / 0                     | 193          | 0 / 0 / 0                    | 178           | 0 / 0 / 0                     | 155           | 0 / 0 / 0                     |
| ispd19_test4  | 2,497        | 2,551 / 299 / 2,895          | 2,292         | 2,387 / 252 / 2,668           | 2,003        | 1,941 / 296 / 2,264          | 3,941         | 5,362 / 325 / 5,740           | 3,689         | 4,723 / 317 / 5,089           |
| ispd19_test5  | 775          | 1,227 / 180 / 1,409          | 783           | 1,257 / 183 / 1,443           | 769          | 1,248 / 178 / 1,428          | 770           | 1,235 / 173 / 1,410           | 788           | 1,292 / 194 / 1,488           |
| ispd19_test6  | 7,001        | 4,157 / 3,675 / 8,570        | 6,698         | 4,039 / 3,711 / 8,459         | 6,656        | 4,031 / 3,559 / 8,311        | 7,017         | 4,410 / 3,629 / 8,752         | 7,153         | 4,616 / 3,594 / 8,952         |
| ispd19_test7  | 13,326       | 2,518 / 27,799 / 32,367      | 8,037         | 2,646 / 27,560 / 32,050       | 7,833        | 2,470 / 27,573 / 31,880      | 11,131        | 2,784 / 27,606 / 32,298       | 10,796        | 2,740 / 27,711 / 32,353       |
| ispd19_test8  | 19,564       | 3,042 / 14,352 / 20,291      | 10,357        | 2,861 / 13,631 / 18,946       | 10,168       | 2,833 / 13,401 / 18,700      | 14,905        | 2,989 / 14,134 / 19,776       | 15,128        | 3,055 / 14,106 / 19,712       |
| ispd19_test9  | 39,938       | 6,753 / 25,051 / 36,993      | 20,911        | 6,635 / 22,730 / 33,770       | 20,572       | 6,546 / 22,413 / 33,388      | 33,118        | 6,892 / 24,204 / 35,768       | 33,084        | 6,939 / 24,074 / 35,744       |
| ispd19_test10 | 38,524       | 6,943 / 25,143 / 37,169      | 21,228        | 7,250 / 23,585 / 35,349       | 20,932       | 7,181 / 23,166 / 34,857      | 32,777        | 7,285 / 24,429 / 36,518       | 32,502        | 7,035 / 24,573 / 36,391       |

## Mechanism check: priority (LAST) nets per RRR round, from the router log

| design        | last_model              | last_rand1             | last_rand2             | last_size               |
|:--------------|:------------------------|:-----------------------|:-----------------------|:------------------------|
| ispd18_test1  | 0 / 0 / 0 / 0           |                        |                        | 0 / 0 / 0 / 0           |
| ispd18_test2  | 56 / 7 / 4              | 56 / 12 / 9            | 56 / 13 / 9            | 48 / 2 / 2              |
| ispd18_test3  | 360 / 335 / 306         | 360 / 159 / 127        | 360 / 162 / 130        | 146 / 23 / 15           |
| ispd18_test4  | 870 / 649 / 415         | 872 / 317 / 115        | 872 / 320 / 115        | 656 / 326 / 91          |
| ispd18_test5  | 564 / 514 / 512         | 565 / 168 / 144        | 565 / 168 / 140        | 91 / 8 / 4              |
| ispd18_test6  | 115 / 21 / 4            | 114 / 14 / 6           | 114 / 14 / 5           | 72 / 15 / 6             |
| ispd18_test7  | 1,238 / 1,082 / 1,048   | 1,236 / 307 / 242      | 1,236 / 315 / 246      | 261 / 59 / 28           |
| ispd18_test8  | 1,255 / 1,087 / 1,057   | 1,256 / 338 / 258      | 1,256 / 330 / 253      | 272 / 58 / 20           |
| ispd18_test9  | 134 / 26 / 13           | 136 / 15 / 6           | 136 / 15 / 6           | 90 / 22 / 10            |
| ispd18_test10 | 1,498 / 859 / 679       | 1,496 / 693 / 570      | 1,496 / 696 / 571      | 661 / 136 / 57          |
| ispd19_test1  | 303 / 266 / 223 / 187   | 303 / 211 / 157 / 123  | 303 / 200 / 148 / 111  | 296 / 265 / 222 / 195   |
| ispd19_test2  | 4,544 / 3,533 / 2,706   | 4,545 / 2,390 / 1,484  | 4,545 / 2,398 / 1,486  | 4,229 / 3,237 / 2,505   |
| ispd19_test3  | 264 / 185 / 142 / 88    | 264 / 121 / 82 / 55    | 264 / 125 / 70 / 50    | 246 / 159 / 113 / 89    |
| ispd19_test4  | 3,442 / 3,371 / 2,199   | 3,438 / 2,386 / 1,775  | 3,438 / 2,406 / 1,783  | 3,226 / 2,760 / 1,810   |
| ispd19_test5  | 384 / 362 / 349         | 384 / 325 / 318        | 384 / 322 / 318        | 251 / 224 / 214         |
| ispd19_test6  | 10,246 / 7,841 / 5,683  | 10,253 / 4,868 / 2,951 | 10,253 / 4,908 / 2,952 | 9,727 / 7,268 / 5,425   |
| ispd19_test7  | 11,864 / 7,812 / 6,212  | 11,875 / 4,998 / 3,408 | 11,875 / 4,951 / 3,348 | 11,850 / 7,757 / 6,085  |
| ispd19_test8  | 17,885 / 10,955 / 8,334 | 17,855 / 7,082 / 4,539 | 17,855 / 7,199 / 4,577 | 17,625 / 10,793 / 8,174 |
| ispd19_test9  | 29,246 / 17,927         | 29,299 / 11,254        | 29,299 / 11,244        | 28,861 / 17,668         |
| ispd19_test10 | 27,232 / 16,724         | 27,273 / 10,239        | 27,273 / 10,195        | 27,003 / 16,577         |

Iteration 0 identical to the baseline in every finished run: True. All scored solutions valid: True.


## Interpretation (written after the verdict; nothing was tuned or rerun)

**The criterion is not met.** Two of the three conditions fail:
- (1) model-LAST beats the baseline on only 8 of 20 designs (14 needed); mean −0.18 %, sign test p = 0.65;
- (2) it beats both random-LAST seeds on 11 of 20 (12 needed).

Condition (3) holds, but not because model-LAST helps. Random-LAST is harmful on a few designs: ispd18_test10 +6.8 to
+6.9 % and ispd19_test4 +9.0 to +10.6 %, where it also adds 10–24 % vertex-work. Against a harmful control, any list
that avoids the harm shows a large "gain over random".

**The model adds nothing over size.**
- Size-LAST is at least as good: it beats the baseline on 11/20 designs (mean −0.23 %), and its rows are close to
  model-LAST on every large ISPD-19 design.
- On the 3 Phase 8 dev designs, model-LAST gives +0.005 % (test3), −0.69 % (test4) and +0.58 % (test5). The −4.1 % on
  ispd19_test4 seen in Phase 8 (smaller list, the router's own score estimate) does not reappear with the official
  score and K = y_persist12 positives.
- On the other 17 designs: 7 better than the baseline, mean −0.21 %.

**One real, list-independent effect.** On the 2–3-round ISPD-19 designs (test6–10), routing the largest/predicted nets
last roughly halves the nets the router leaves unresolved:
- ispd19_test9: 39,938 → 20,911 (model) / 20,572 (size), against 33,118 / 33,084 (random);
- test7, test8 and test10 show the same pattern.

The Innovus DRC totals also drop (test9: 36,993 → 33,770 / 33,388), but the official score moves only −0.3 to −0.9 %.
Size does this as well as the model, so it is an effect of the order (large nets last), not of prediction. The router's
own count shrinks much more than the Innovus violations do.

**Checks.**
- Both unresolved-net readouts (router log vs `netvio.csv`) give identical baseline counts on ispd19_test3, 4, 5 and 9,
  so the counts are comparable across arms.
- All 80 solutions are valid; iteration 0 is identical to the baseline in every run.
- The LAST split happened in every round (mechanism table).
- On ispd18_test1 no listed net violates, so every arm reproduces the baseline (byte-identical DEF checked for
  model-LAST).
- No watchdog kills; no failed runs.

**Conclusion.** Routing the predicted critical nets last does not improve final quality beyond size-based or random
lists. The Phase 8 observation came from a single design. Together with Phases 6–9 and 11, no ordering or resource
lever turns critical-net prediction into better Dr. CU results.
