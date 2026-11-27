# Phase 12 plan: validate the Phase 8 "model LAST" observation on all 20 designs

Fixed 2026-11-26, before any Phase 12 input list was built or any run started. Nothing is tuned after the results
are seen; the phase stops after the report.

## Question

Does routing the model's predicted critical nets LAST within each RRR round improve final quality, beyond the same
mechanism with random or size-based lists?

Origin: in Phase 8, "LAST: model top-K" gave −4.1 % score (Dr. CU's estimate) on ispd19_test4, but +0.4 % on test3
and +0.6 % on test5.

## Setup

- **Binary:** `build_p8b` (src_p8b, patch `results/phase8/drcu_rrr_priority_8b.patch`), flag `-rrrPriorityLast 1`.
  In every RRR round, the round's violating nets that are in the priority set are routed as a sub-phase after all
  other violating nets. Iteration 0 is unchanged. The flags-off output was verified identical to the baseline in
  Phase 8.
- **Designs:** all 20 (ispd18_test1–10, ispd19_test1–10), 8 router threads.
- **K:** the design's number of `y_persist12` positives. This differs from Phase 8, which used the "rerouted in every
  round" set; the two are equal on 2-round designs.
- **Arms per design:**

  | arm | flags |
  |---|---|
  | baseline | existing baseline run (original binary). Innovus: `run/nn_p9_eval/<d>/baseline`; router numbers: `run/nn_p11/<d>/dump`, byte-identical solution DEF |
  | last_model | `-rrrPriorityNetsFile model.txt -rrrPriorityLast 1`; model.txt = top-K by the Phase 5 model (GBDT + nbr stats, residual over size, leave-one-family-out, mean of 3 seeds). ISPD-19: `preds/phase5/y_persist12/lofo19`. ISPD-18: `preds/phase4/lofo18` (the same model and configuration; Phase 5 reproduced Phase 4 exactly) |
  | last_size | `-rrrPriorityNetsFile size.txt -rrrPriorityLast 1`; top-K by est_vertices |
  | last_rand1, last_rand2 | `-rrrPriorityRandomFrac f -rrrPriorityRandomSeed {1,2} -rrrPriorityLast 1`; a random fraction f of each round's violating nets, where f = share of the baseline's round-1 violators that the model list covers (Phase 8 rule, so the random set has about the model set's size) |

- **Ties in top-K:** score descending, then netIdx ascending.
- **Scoring:** official Innovus evaluation (DART `run_innovus_eval.sh`), one evaluation at a time.

## Reported per design

- Δ Innovus score vs baseline;
- Δ vertex-work vs baseline (Σ estimatedNumOfVertices over all maze calls);
- unresolved nets (router's final check);
- Innovus DRC counts: shorts (#metal/cut shorts), spacing (#PRL + #EOL spacing + #cut spacing + #adjacent-cut spacing
  + #corner spacing), total (spacing + shorts + #min-area);
- validity;
- a check that the LAST split happened (log line per round, census batch order).

## Criterion (fixed now)

Model-LAST counts as a real improvement only if **all three** hold over the 20 designs (lower score is better):

1. last_model < baseline on Innovus score on **≥ 14 of 20** designs;
2. last_model < both last_rand1 and last_rand2 on **≥ 12 of 20** designs;
3. mean gain over random-LAST > spread between the two random seeds, where
   - gain = mean over designs of (mean(rand1, rand2) − model) / mean(rand1, rand2),
   - spread = mean over designs of |rand1 − rand2| / mean(rand1, rand2).

Also reported, not part of the criterion:
- the 3 Phase 8 dev designs (ispd19_test3, 4, 5) separately from the other 17;
- last_size against the same rules.

Any arm whose solution is not valid counts as a failure for that design.

## Runs and safety

- 80 new router runs + 80 Innovus evaluations.
- **Slot A:** ispd19_test7–10, strictly one after another.
- **Slot B:** the other 16 designs.
- **Evaluations:** one Innovus at a time, started as solutions appear (2 × 8 router threads + 8 Innovus = 24 threads).
- **Watchdog:** kills the newest Phase 12 router run if MemAvailable < 20 GB.
- **Disk gate:** a run waits while /home has < 100 GB free.
- **Output:** `run/nn_p12/<d>/<arm>`, `run/nn_p12_eval/<d>/<arm>`, `results/phase12/`. Existing dirs are never
  overwritten; failed runs are renamed `*_FAILED_<reason>` and rerun.
