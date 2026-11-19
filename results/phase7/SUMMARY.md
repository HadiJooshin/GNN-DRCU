# Phase 7: can critical-net prediction cut routing runtime?

**Short answer: no, not better than rules that use no prediction.**

- Skipping the reroutes of nets that are expected to stay unresolved cuts maze work by 19–45%, but it raises the score on every design.
- The model's list never beats plain size sort, and on test9 they are 90% the same nets.
- On every design, a rule with no prediction (one fewer RRR round, or a per-net reroute cap) gives at least as good a trade-off as the model's list, and usually a better one.
- Only on test5 would a perfect list pay off: 47% less work for +0.26% score.

Full tables are in [REPORT.md](REPORT.md), and per-run values are in metrics.csv.

## Why this lever

In the baseline runs, some nets are rerouted in every RRR round and are still unresolved at the end. They take a large share of all maze vertex-work:

| Design | Hopeless nets (K) | Their share of total vertex-work |
|---|---|---|
| test3 | 169 | 29% |
| test4 | 2,859 | 48% |
| test5 | 777 | 47% |
| test9 | 48,765 | 41% |

This is the same kind of waste as drt's discarded tail windows (see the parked early-stop notes). It is far larger than the D5/D6 levers of Phase 6.

**Literature.** I found no published method for this lever in Dr. CU:

- RL net ordering (IJCAI 2025; a TCAD paper against Dr. CU 2.0) targets quality, not runtime.
- The one runtime result I found (1.56×, DATE 2026) learns cost-weight schedules for a router with a long iteration tail. Dr. CU has only 2–5 RRR rounds.

## What was added to the router

The changes live in a new copy (`src_p7`, built as `build_p7`); the patch is [drcu_skip_reroute.patch](drcu_skip_reroute.patch). All flags are off by default.

- **`-skipRerouteNetsFile F -skipRerouteFromIter R`:** the listed nets keep their current, still-violating route from RRR iteration R on.
  - They are not ripped up or rerouted, and other nets still see their wires.
  - They stay in the list passed to `updateCost()`, so history-cost bookkeeping is unchanged.
- **`-rrrNetRerouteCap k`:** an online rule with no prediction. A net is no longer rerouted once it has been rerouted in k RRR iterations.
- **Verification:** with the flags off, the census and score are identical to the Phase 6 baseline on test3, test4 and test5. The test9 baseline is the Phase 6 run, which uses the same code path with these flags off.

## Variants

- **Skip lists, from RRR iteration 1 (f1) or 2 (f2), each with K nets:**

  | List | Contents | Precision vs the hopeless set (test3 / test4 / test5 / test9) |
  |---|---|---|
  | oracle | the true hopeless set | 1.0 |
  | model | top-K by the Phase 5 model (GBDT + nbr stats, residual, LOFO, 3 seeds; trained on y_persist12) | 0.24 / 0.35 / 0.43 / 0.35 |
  | size | top-K by est_vertices | 0.18 / 0.29 / 0.28 / 0.34 |
  | random | 3 lists of K random nets | — |

- **Online caps:** 1 and 2 reroutes per net.
- **One fewer RRR iteration:** the existing `-rrrIters 3` option.
  - This is not a clean early stop. It also changes the per-iteration violation-cost ramp, and Dr. CU adds or removes one iteration by design size.
- **test9:** only the oracle, model and size lists from iteration 1, cap 1, and one fewer iteration. Each test9 run takes about 2 h.

## Results

Each cell is Δ vertex-work % / Δ score % vs baseline. Lower is better for both. **Every variant below is worse than baseline on score and on unresolved nets.**

| Design | Model list (f1) | Size list (f1) | Oracle list (f1) | Model list (f2) | Size list (f2) | Oracle list (f2) | Cap 1 | Cap 2 | One fewer iteration |
|---|---|---|---|---|---|---|---|---|---|
| test3 | −28.4 / +14.1 | −28.5 / +13.5 | −23.7 / +11.3 | −24.7 / +7.7 | −24.0 / +9.9 | −22.5 / +6.4 | −45.2 / +36.4 | −27.8 / +9.2 | −15.4 / +8.3 |
| test4 | −19.2 / +16.4 | −21.4 / +17.6 | −28.5 / +25.8 | −20.0 / +4.8 | −24.4 / +4.2 | −31.1 / +14.1 | −54.3 / +35.1 | −27.0 / +16.5 | −31.4 / +10.9 |
| test5 | −35.0 / +1.58 | −32.6 / +1.09 | **−46.7 / +0.26** | −28.7 / +1.41 | −26.7 / +1.47 | −38.3 / +1.20 | −40.0 / +3.27 | −24.5 / +0.44 | −25.0 / +0.37 |
| test9 | −45.1 / +4.55 | −45.2 / +4.46 | −38.0 / +3.40 | — | — | — | **−26.4 / +0.37** | — | −28.4 / +1.86 |

### Score cost per 1% of vertex-work saved

Lower is better.

| Design | Best rule without prediction | Model list (best of f1/f2) | Size list (best of f1/f2) | Oracle list (best of f1/f2) |
|---|---|---|---|---|
| test3 | 0.33 (cap 2) | 0.31 (f2) | 0.41 (f2) | 0.28 (f2) |
| test4 | 0.35 (one fewer iteration) | 0.24 (f2) | 0.17 (f2) | 0.45 (f2) |
| test5 | 0.015 (one fewer iteration) | 0.045 (f1) | 0.033 (f1) | 0.006 (f1) |
| test9 | 0.014 (cap 1) | 0.10 (f1) | 0.10 (f1) | 0.09 (f1) |

- **test5 and test9:** the model's list is 3–7× worse than the simple rules.
  - On test9, cap 1 skips exactly the 48,765 hopeless nets in iteration 2. So the online rule *is* the oracle-from-iteration-2, and it needs no prediction at all.
- **test3 and test4:** the model's list from iteration 2 has a lower ratio than the simple rules.
  - This only happens where the score cost is large (+5–8%), which is unacceptable in practice.
  - On test4 the size list does better still. On test3 the margin over cap 2 (0.31 vs 0.33) is within the swing that reordering an arbitrary net set causes there: random lists alone move the score by +0.5% to +7.4%.
- **Fraction of oracle recovered (vertex-work)** is +0.6 to +1.2 for the model's and size lists on test3, test4 and test5. This is not a success: the lists are mainly large nets, and skipping large nets saves a lot of work whether or not they would have been fixed. The score fraction is undefined, because the oracle itself is worse than baseline on score.
- **Random lists of the same size** skip almost nothing (0–3% less work), because most random nets never violate. On test3 and test4 they still move the score by up to +7%, which shows how sensitive those designs are.

## Conclusions

1. **The repeated reroutes are not wasted.** Every way of skipping them makes the final routing worse.
   - The score loss comes mostly from shorts and spacing violations left behind (see REPORT.md).
   - Even skipping only the truly hopeless nets costs +3% to +26% score on three of four designs.
2. **The iteration-0 predictor adds nothing over size or over online information.**
   - Within the nets that fail RRR round 1, the model separates the hopeless ones with AUC 0.76 (test5), 0.74 (test4) and about 0.52 (test3, test9).
   - After round 1, simply knowing a net failed already is as good as or better than the prediction.
3. **The cheapest speed/quality knobs here need no ML:** one fewer RRR iteration, or a per-net reroute cap of 1–2. They give about 25% less maze work for +0.4% score on test5 and test9, but cost +8% to +16% on test3 and test4.

## Caveats

- **Score:** Dr. CU's built-in estimate, not the official ISPD-19 evaluator (Innovus is not available).
- **Vertex-work:** the router's search-size estimate, not measured time. Wall clock follows it (see REPORT.md) but is context only on this shared machine.
- **Run counts:** one run per variant, and 3 random lists on test3, test4 and test5 only. test9 has a reduced variant set.
- **K:** set to the oracle hopeless count. Other list sizes and thresholds on the model score were not swept, so the model's best possible trade-off may be somewhat better than shown.
- **Scope:** a skipped net is fully frozen. Gentler options, such as a cheaper reroute with a smaller search window, are untested.
