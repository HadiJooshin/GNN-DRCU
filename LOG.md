# LOG

## 2026-10-31 Phase 0: inventory
- Located the source, the release binary and all 20 ISPD-18/19 benchmarks (in DART/benchmarks/ispd). See INVENTORY.md.
- /home/hadi/drcu is not a git repo. Recorded sha256 manifests in provenance/, and snapshotted src/ into router/src, tagged router-baseline. The user created the private GitHub repo HadiJooshin/GNN-DRCU and asked for pushes after each run, which overrides the original "do not push" rule.
- Recomputed labels from 5 existing census files. Known facts reproduce exactly, and labels are bit-identical across repeat runs.
- Found that Setting::adapt() changes the RRR iteration count by design size (<10k nets: +1, >800k nets: -1). test9's "persistent" label covers 2 RRR rounds; test5's covers 3. This needs a decision before Phase 1 runs.
- Found the scheduler order: vertices descending, greedy batches, then the batch order is reversed (largest-seeded batches run last).
- Decision (user): keep the shipped iteration defaults. y_persist = present in every RRR round that design ran (2–4 rounds depending on size). Also add y_persist12 = present in both iteration 1 and iteration 2, which is comparable across all designs.

## 2026-10-31 Phase 1: pin dump hook
- Added `-dumpNetPinsFile <csv>` and `-exitAfterDumpNetPins <bool>` (Setting.h, main.cpp, Database::writeNetPinsCSV). The hook writes one row per pin right after database.init(), before routing, and does not touch routing state. The old binary is kept at build/ispd19dr.router-baseline.
- Validation: reran ispd19_test5 with the new binary and the hook on (run/nn_v1/ispd19_test5). The census (all columns except timing), guides CSV and solution DEF are byte-identical to run0723/9t5_baseline_dump, so the hook is routing-neutral. Pins: 80,757 rows covering all 29,416 nets; no pin lacks access boxes; no net name contains a comma.
- Run driver: scripts/run_design.sh (8 threads, nice 10, waits for memory, refuses to overwrite, appends to results/runs/manifest.tsv).

## 2026-10-31 Phase 1: dataset builder
- tools/guide_edges.cpp builds same-layer strip overlaps with a boost R-tree and OpenMP. Checked against brute force on 150 random test5 nets: 10,574 pairs, 0 mismatches. test9: 46.0M iteration-0 strips, 52.1M edges, 28 s on 8 threads.
- scripts/build_dataset.py: labels, pre-route features and the graph go to data/<design>/{nodes.parquet, edges_d0.npz}. Lengths are normalized to M2 pitch because DBU/um (1000 vs 2000) and pitches differ across designs.
- Bug fixed: the LEF parser treated `LAYER <prop> STRING ;` lines inside PROPERTYDEFINITIONS (ISPD-19 LEFs) as layer starts. Real layer headers have exactly 2 tokens.
- Reproduced the known per-net rankings (P@K, K = #positives, y_persist): test5 g_bbox_area 0.322 (known 0.32); test9 est_vertices 0.343 (known 0.34, "vertices per guide box" = estimatedNumOfVertices). Vertices divided by strip count is near zero on both (0.001 / 0.035), so the known 0.34 was not a ratio.
- test9 pins-only run (-exitAfterDumpNetPins): 8.5 min, 21 GB peak. It ran alongside the small designs of the batch (only one large design at a time). The batch's own PINS9 step will later refuse because the output dir exists; that is expected.
- Observation: designs with fewer than 10k nets get 4 RRR rounds, so they have very few y_persist positives (ispd18_test1: 7). Their per-design P@K will be noisy.

## 2026-10-31 Phase 1 complete (CHECKPOINT 1)
- The batch finished at 09:22: 19 router runs, all exit 0 (manifest in results/runs/manifest.tsv). Peak RSS: ispd19_test10 49 GB, test8 30 GB, test7 20 GB. Wall time: test10 2h17m, test8 1h32m, test7 1h09m. The batch's PINS9 step refused because its output dir already existed, as planned.
- Built the datasets for all 20 designs: 4.18M nets, 247.7M edges (d=0). No NaNs; no non-zero iteration-0 status; pin/guide alignment >= 99.5% on every design. Summary: results/dataset/checkpoint1_summary.md.
- Surprise: on ISPD-18, size sort (est_vertices) is near useless for y_persist (P@K 0.004–0.04), while on ISPD-19 it gets 0.18–0.55. ISPD-18 persistent nets have huge guide bboxes (median 3.2M vs 2.7k pitch² on 18_test5) and fewer metal1 pins. On 18_test5, ranking by low p_frac_L0 gives P@K 0.67 (best of 34 features with either sign, so optimistic). These look like I/O-port nets with upper-layer pins.
- Small or easy designs have very few positives: 18_test1 7, 18_test6 132, 18_test9 194, 19_test3 169.

## 2026-10-31 Pre-Phase-2 checks requested at Checkpoint 1
- Repo: HadiJooshin/GNN-DRCU is PRIVATE. Tracked: code, docs, logs, gzipped census (largest 9.8 MB), summaries. No LEF/DEF/guide files, solution DEFs, guides or routedgeom CSVs, parquet or npz. .git is 36 MB.
- Netlist families (scripts/netlist_families.py, results/dataset/netlist_families.md). Net and instance names are anonymized (netN/instN), so name overlap alone is meaningless: unrelated designs share 40–67% of names, at a chance-level ~40% pin-count agreement. Used exact (net name + sorted instance/pin list) matching, plus cell-master/degree histograms for renamed copies.
  - Exact copies: 18_1=19_1; 18_4=19_2; 18_7=18_8=19_6. 19_7/8/9/10 contain the full 179,863-net 18_7 netlist (100% of its nets) as replicated copies, and 19_7 ⊂ 19_8 ⊂ 19_9 ≈ 19_10. 18_9 and 18_10 match 18_7 on 99.7% and 98.6% of nets.
  - Renamed copies (exact share 0, master histogram similarity 0.997/0.998 against ≤0.66 for all other ISPD-18 pairs): 18_2~18_3 and 18_4~18_5.
  - Families used (8): F1{18_1,19_1} F2{18_2,18_3} F3{18_4,18_5,19_2} F4{18_6} F5{18_7,18_8,18_9,18_10,19_6,19_7,19_8,19_9,19_10} F6{19_3} F7{19_4} F8{19_5}. This is larger than the user's 4 groups (they asked to check for other matches). F5 alone holds 3.39M of the 4.18M nets.
- ISPD-18 Innovus eval (scripts/eval_ispd18.sh, DART wrapper): every design took 15–70 s. "DEFPARS-6002 Incomplete def" fires at EOF of the trimmed DEF because evaluator method a writes no END DESIGN. It is harmless: wires are loaded (13,971 wire violations on 18_test3, connectivity clean), and the same error appears in the DART-suite eval logs.
- Pin-access diagnostic (scripts/diag_pins.py, results/diag/pin_access.md), y_persist12, ISPD-18 pooled: macro-pin nets 30% (base 0.3%), I/O 3.3% (base 0.8%), off-track pin 38% (base 17.5%), still violating in the final solution 36.5% (base 1.4%; nets rerouted only temporarily 3.7%), final violation involving a pin 1.1%. ISPD-19 persistent nets: macro 1.3%, I/O 2.9%, off-track 29% (base 27.6%).

## 2026-10-31 Ceiling table (user request)
- scripts/ceiling.py -> results/ceiling.md, from each design's own census and timing (no cross-run comparison). Addressable pool (RRR maze time of nets that resolve before the last round): 2.7% (19_5) to 30.5% (18_4) of maze time, 1.6% to 12.3% of run thread-time (wall x 8). The deterministic vertex-work version agrees: 2.5% to 27.8%.

## 2026-10-31 Phase 2 complete (CHECKPOINT 2)
- scripts/phase2.py (16 threads, about 1.5 h; 0 errors) and scripts/phase2_report.py -> results/phase2/REPORT.md. Held-out predictions are in data/preds/phase2/ (not in git).
- LOFO, y_persist12, macro P@K (ISPD-18 / ISPD-19): size_sort 0.048 / 0.396; best_single 0.152 / 0.328; logreg 0.223 / 0.385; gbdt 0.373 / 0.326; gbdt+dens 0.386 / 0.325; gbdt+design 0.391 / 0.381; logreg+dens 0.243 / 0.398.
- **ISPD-19: size sort matches the best per-net model** (P@K 0.396 vs best 0.398; it has the best PR-AUC, 0.337). On the F5 ISPD-19 designs (19_7–19_10), GBDT trained on the remaining 0.8M nets is clearly worse than size sort (0.19–0.22 vs 0.33–0.37).
- ISPD-18: GBDT is far above size sort (0.37 vs 0.05). The gain is concentrated in 18_3, 18_5, 18_7 and 18_8 (0.43–0.74), the macro-pin-heavy designs. 18_2, 18_6 and 18_9 stay below 0.09 for every model.
- Cross-contest: 19->18 fails (gbdt 0.058, logreg+dens 0.121 vs within-contest LOFO 0.37). 18->19: no model beats size sort (logreg 0.348 vs 0.396).
- Within-design 70/30 (optimistic): gbdt ISPD-19 0.443, ISPD-18 0.466. Much of the remaining gap to LOFO is netlist-specific.
- best_single picks: y_persist12 g_bbox_area/g_area/g_area_L1/p_bbox_area (+); y_persist p_frac_L0 (-) in every fold (a macro/upper-layer pin proxy that fails on ISPD-19, P@K 0.093); y_any g_area (+).

## 2026-10-31 Improved baselines + Phase 3 MLP (CHECKPOINT 3)
- User requests before Phase 3: per-design percentile features (`<f>_pct`, rank within design), raw/pct/both feature sets; ISPD-19-only (lofo19) and ISPD-18-only (lofo18) leave-one-family-out training; est_vertices percentile; a top-2K re-rank metric; F5 columns; contests kept separate.
- Code: nnlib (PCT, FEATSETS, protocol_folds, top_by, rerank_pak), scripts/phase3_base.py, phase3_mlp.py, phase3_eval.py, run_phase3.sh. Held-out scores are in data/preds/phase3 (not in git). All tables are in results/phase3/REPORT.md.
- LR now runs as exact full-batch L-BFGS on the GPU (same objective as sklearn). It reproduces Phase 2 logreg on F7: Spearman 0.9998, P@K 0.377 vs 0.373. GBDT raw reproduces Phase 2 exactly. The machine was shared (another user's router jobs held about 50 cores); my jobs used 28 threads.
- MLP: 256-256-128, GELU, dropout 0.1, AdamW 2e-3 with cosine decay, 4000 steps x 4096, design-balanced sampling, checkpoint chosen by macro AP on a 5% hold-out of the training nets, 3 seeds. About 11 s per fit, seed std of macro P@K 0.002–0.02.
- ISPD-19 (bar: size sort 0.396):
  - Mixed training (lofo): nothing beats size sort. Best: p2 logreg+dens 0.398 and lr_raw 0.386.
  - Percentiles help GBDT under mixed training (0.326 -> 0.375; F5 0.258 -> 0.316), but do not close the gap.
  - ISPD-19-only training is the bigger fix. gbdt_raw 0.326 -> 0.390. On F5, GBDT trained on ISPD-19 only ties size sort (0.364 vs 0.364), so it has essentially learned size sort.
  - Best: lofo19 gbdt_both+dens P@K 0.408, PR-AUC 0.346 vs 0.337, re-rank 0.419 (ceiling 0.504). By family: +0.107 F8, +0.029 F6, +0.017 F1, +0.008 F3, +0.007 F5, -0.070 F7.
  - The gain comes from 19_5 and is small elsewhere. The configuration was picked as the best of about 12, so the 0.012 margin is optimistic.
  - MLP: best 0.388 ± 0.011 (lofo19 both+dens), below size sort. Raw MLP breaks on F5 when trained only on the small ISPD-19 designs (0.15 vs 0.34; it extrapolates in scale where trees saturate). Percentiles reduce this to 0.25–0.30.
  - The re-ranker trained only on top-2K candidates (gbdt_rr) is no better than using the global model as a re-ranker (0.408 vs 0.419).
- ISPD-18: ISPD-18-only training is best. gbdt_raw 0.396, gbdt_both+dens 0.403, mlp_both+dens 0.405 ± 0.005. Percentiles hurt under mixed training (0.373 -> 0.305) and are neutral under 18-only. The re-rank ceiling is 0.090, so a re-ranking approach is pointless on ISPD-18.
- Within split (optimistic): the MLP matches GBDT (ISPD-19 0.472 vs 0.467; ISPD-18 0.578 vs 0.575). Cross-contest: the MLP is worse than LR (x18to19 0.27 vs 0.35).

## 2026-10-31 Phase 4: GNNs (CHECKPOINT 4)
- New: scripts/nbr_features.py (global CSR cache data/graph_d0_csr.npz, 495M directed edges; neighborhood statistics data/nbr_d0.parquet), phase4_gbdt.py (GBDT controls, 3 seeds), phase4_nn.py (MLP/SAGE/GCN/GAT, plain or residual over logit(est_vertices_pct)), phase4_eval.py (paired Poisson bootstrap, B=200), run_phase4.sh. Tables: results/phase4/REPORT.md; per_design.csv; boot_family.csv.
- Neural setup: encoder -> L layers -> head, H=128; the MLP is the same network without the neighbor term. Training uses GPU neighbor sampling (fanout 10, with replacement) and design-balanced seeds; inference is exact full-neighborhood (sparse matmul). Sweep: layers {1,2} x lr {1e-3,3e-3}. Selection: 2 inner folds over the training families (greedy split by positives), scored by family-macro P@K; the selected config is then trained on all training families with 3 seeds. Best-of-sweep (picked on the test fold, seed 0) is reported as optimistic.
- Deviation: training uses sampling as asked, but inference does not, because the full graph fits on the GPU (12–20 GB per process).
- GBDT hyperparameters are fixed from Phase 2 (not swept).
- ISPD-19 (19-only training), family-macro P@K [95%]: size 0.416 [0.405,0.429]; gbdt 0.433; gbdt_nbr 0.441; gbdt_res 0.448; **gbdt_nbr_res 0.461 [0.448,0.472]** (design-macro 0.424); sage_res_sel 0.451 [0.439,0.462] (0.409); gat_res_sel 0.445 (0.408); mlp_res_sel 0.439 (0.393); sage_sel 0.434; gcn_sel 0.404. Best-of-sweep sage_res 0.476 (0.430), optimistic.
  - Every model loses to size sort on F5 (0.32–0.36 vs 0.364), except the GBDTs (0.367–0.371).
  - F7 is the most sensitive family: plain neural models 0.32 vs 0.44; residual and neighbor-statistic models up to 0.48.
- **The success bar is not met.** sage_res_sel beats size sort with non-overlapping intervals and is significantly better on 3 families (F3, F6, F8), but it is below the no-message-passing control gbdt_nbr_res (0.451 vs 0.461 family-macro; 0.409 vs 0.424 design-macro). The residual formulation and simple neighbor statistics explain the GNN's gain.
- Re-rank design-macro ≈ 0.40–0.42 for every model (ceiling 0.504).
- ISPD-18 (18-only training): mlp_sel 0.413 design / 0.351 family; sage_sel 0.409 / 0.347; gbdt 0.398 / 0.340. SAGE does not beat the MLP. Residual and neighbor statistics hurt on ISPD-18 (size carries no signal there). GCN with the residual collapses (0.247).

## 2026-10-31 Phase 5: focused ablations + final summary
- New: scripts/labels_extra.py (y_resolved = last rerouted in an RRR round before the final round), phase5_gbdt.py (GBDT neighborhood ablations + gain importances), phase5_eval.py, final_figures.py, run_phase5.sh. phase4_nn.py gained `--agg {mean,wmean,max}`, `--topk`, `--layers`, `--label`, `--use-selection`; nnlib gained load_graph_area / load_graph_topk / add_labels_extra. Tables: results/phase5/REPORT.md; summary: results/FINAL_SUMMARY.md; figures: results/figures/.
- Determinism check: the Phase 5 rerun of gbdt_nbr_res reproduces Phase 4 exactly (0.461 / 0.424).
- Aggregation (SAGE residual, lofo19, fam-macro P@K): mean 0.450/0.451 (L1/L2); area-weighted mean 0.455/0.458; max 0.428/0.439; top-32 0.438/0.435; top-64 0.432/0.433. None beats GBDT + nbr stats residual (0.461). Top-k truncation hurts F5 badly (0.27–0.31 vs size sort 0.364). Depth changes results by at most 0.011.
- GBDT ablation (residual): no nbr 0.448; 1-hop only 0.458; size-stats only 0.462; area-stats only 0.461; all 0.461; all minus every degree/density feature 0.443. 2-hop adds nothing. Size- and area-based stats are redundant. Overlap density matters most (F8 0.444 -> 0.373 without it).
- Importances (gain): ISPD-19 gbdt_nbr_res: est_vertices_pct 17 %, g_area_L2_pct 9 %; group shares size 22 %, the 11 nbr stats 12 %, density 9 %. ISPD-18 gbdt: p_spread_pct 17 %, p_hpwl_pct 12 %; size is not in the top 12.
- Labels (fam-macro P@K, size / gbdt / gbdt_nbr_res / mlp_res / sage_res): y_any 0.448 / 0.484 / 0.507 / 0.474 / 0.471; y_resolved 0.271 / 0.283 / 0.289 / 0.299 / 0.287 (hard for every model; F8 about 0.05). Neural models reuse the y_persist12 selection.
- Family spread (Δ vs size, mean ± SD over 6 families): gbdt_nbr_res +0.045 ± 0.060 (6/6 > 0), sage_res +0.034 ± 0.076 (4/6), mlp_res +0.023 ± 0.073 (4/6).
- Conclusion: on ISPD-19, message passing does not beat a GBDT that is given neighborhood statistics and the residual-over-size formulation. On ISPD-18, the MLP is best and GraphSAGE adds nothing.

## 2026-11-01 Phase 6: does the predictor help routing?
- New: scripts/run_p6.sh (one router run, memory gate, nice, refuses existing dirs), p6_inputs.py (top-K lists a/b/c and guide-based hist maps), p6_random.py (3 random K-net lists), p6_metrics.py, drivers run_phase6_par.sh (3 flock slots x 8 threads = 24 threads; at most 2 concurrent test9 runs), run_phase6_rand_extra.sh, run_phase6_scale.sh. Outputs: run/nn_p6/<design>/<variant>/ (not committed). Tables: results/phase6/REPORT.md; summary: results/phase6/SUMMARY.md; metrics.csv.
- Router: copy src_p6 with only an iteration-0 guide-grid dump (results/phase6/drcu_dump_guidegrid.patch). Baselines reproduce the label-source census and score exactly on test5 and test9.
- Designs: test3, test4, test5, test9; K = y_persist12 positives (417 / 5,288 / 801 / 48,765). Random lists of the same size on test3/4/5. Since Dr. CU is deterministic, these measure the effect of reordering an arbitrary net set of the same size, not noise.
- D5 (route top-K first), model list, Δ vw / Δ score vs baseline: test3 +0.60 / −0.15; test4 −0.23 / −0.19; test5 −0.56 / −0.43; test9 −0.25 / +0.15.
  - Never better than random lists on vw; on test4 all random lists save more (−2.0 to −2.5 %).
  - Better than all random lists on score on test3 and test5.
  - The oracle list itself never improves both vw and score.
  - Fraction of oracle recovered: test3 −0.10 vw / +0.13 score; test4 +0.05 vw; test5 +0.78 vw (random lists 0.26–1.24); test9 −0.43 score. The rest are undefined because the oracle is no better than baseline.
- D6:
  - Oracle final hist map: −3.87 % vw test9, −1.69 % test5; +5.46 % test3, +1.45 % test4.
  - Guide-segment maps are WORSE on every design and net list, including the true labels: +0.7 to +41 % vw, +0.4 to +34 % score. The ≥2-overlap restriction doesn't fix it.
  - test3 true-label guide map at 0.1x / 0.01x strength: +32.6 / +31.9 % vw, +34.3 / +28.5 % score, no better than 1x. D6-from-guides closed.
  - Likely cause: footprint. The guide maps cover 70–3,800x more grid points than the final hist map. Strength-insensitivity is unexplained.
- Conclusion: at iteration 0, the predictor's top-K list doesn't make Dr. CU faster or better through either existing intervention.

## 2026-11-19 Phase 7: skip rerouting predicted-hopeless nets (runtime)
- Approved by the user: new routing behavior behind flags that default to off. Copy src_p7 / build_p7 (patch: results/phase7/drcu_skip_reroute.patch). Flags:
  - `-skipRerouteNetsFile F -skipRerouteFromIter R`: listed nets keep their route from RRR iteration R on. They stay in updateCost(), so hist bookkeeping is unchanged.
  - `-rrrNetRerouteCap k`: online cap on RRR reroutes per net.
  - Flags off reproduces the Phase 6 baseline census and score exactly on test3/4/5.
- New: scripts/run_p7.sh, p7_inputs.py, p7_metrics.py, run_phase7.sh, run_phase7_t9.sh, run_p7_iters.sh. Results: results/phase7/{SUMMARY.md, REPORT.md, metrics.csv}.
  - run_p7_iters.sh used a wrong option name (-rrrIterLimit; the real one is -rrrIters). Those dirs were renamed *_FAILED_unknown_option and never ran.
  - Some early run.log lines show rc=3 from a broken failure check; all of those runs have final scores.
- Lever: nets rerouted in every RRR round take 29/48/47/41 % of total vertex-work (test3/4/5/9).
- Result: skipping cuts vw 19–45 %, but score is worse on every design and for every list, including the oracle.
  - Score cost per 1 % vw saved: test5: no-ML best 0.015 (one fewer iteration), model 0.045, oracle 0.006. test9: cap1 0.014 (skips exactly the hopeless set in iteration 2), model 0.10. test3/test4: everything costs +4 to +36 % score; the model f2 ratio 0.31/0.24 is no better than size (0.17 on test4) or within the random-list swing (test3).
  - Model ≈ size everywhere (test9 lists 90 % equal). Within round-1 violators, model AUC for hopeless is 0.76/0.74 on test5/test4 and ~0.52 on test3/test9.
- Conclusion: iteration-0 critical-net prediction does not give a better runtime/quality trade-off than one fewer RRR iteration or a per-net reroute cap.

## 2026-11-20 Phase 8: route critical nets first within RRR rounds
- Plan and critique of Phase 6: results/phase8/PLAN.md. Dr. CU has no priority mechanism inside RRR rounds; Phase 6 only reordered iteration 0. New flags (off by default) split each round's violating nets into a priority set routed first (or LAST) and the rest; the census confirms the split on every run.
- Designs ispd19_test3/4/5 (+ test9 baseline/oracle/model). Sets: oracle (remaining through all rounds; remaining after this round; fixable-late), Phase 5 GBDT top-K, size top-K, online (top by violation cost; failed in an earlier round), 3 random subsets of the violating nets of the same size. Tables: results/phase8/REPORT.md; metrics.csv. Run dirs results/phase8/runs/ are not committed.
- Result: no set improves vertex-work and score together on more than one design. The oracle is worse on test3 (+1.4 % score) and test5 (+0.6 %), better on test4 score (−1.6 %) at +5.4 % vertex-work. Online signals are worse than the random controls on score. Routing LAST helps on some designs and hurts on others (test4 model LAST −4.1 % score; test5 +0.6 %).
- Conclusion: reordering inside RRR rounds is not a usable lever for Dr. CU, with predicted, oracle or online sets.

## 2026-11-21 Phase 9: oracle critical-first on all 20 benchmarks, official Innovus scores
- Oracle = y_persist12 nets routed first in iteration 0 (D5 two-phase); control = the same number of random nets. All 20 ISPD-18/19 designs; baseline, oracle and random each scored with Innovus (scripts/run_phase9_eval.sh; ispd19_test1/2/3/6 use `<d>.guide`, the first attempt without the fallback was renamed *_FAILED_noguide). All 60 solutions valid, 0 open nets. Tables: results/phase9/REPORT.md; metrics.csv.
- Official Δ score oracle / random: within ±0.1 % on 13 designs; ispd18_test10 −1.42 / −1.16 %; ispd19_test4 +1.24 / −0.91 %; ispd19_test1 +0.89 / +0.40 %; ispd19_test9 −0.10 / −0.11 %. The oracle is not better than random.
- Conclusion: even perfect knowledge of the critical nets does not improve routing quality through ordering.

## 2026-11-23 Phase 10: tuned GNNs and a graph transformer vs tuned GBDT
- Plan: results/phase10/PLAN.md (success/kill fixed beforehand). Architectures: ARCHITECTURES.md; selected configurations: results/phase10/SELECTED_CONFIGS.md (scripts/arch_selected.py). Report: results/phase10/REPORT.md (scripts/phase10_eval.py).
- New inputs: G-cell congestion features from iteration-0 guides and pins (scripts/gcell_features.py, data/<d>/gcell.parquet, gcell_maps.npz; percentile thresholds because guide counts overstate track use ~3x).
- Models (scripts/phase10_nn.py): MLP, GraphSAGE mean / area-weighted, GCN, GATv2 with edge features, hop-token transformer with optional within-design global linear attention; residual pre-norm blocks, LayerNorm, jumping knowledge. Tuned LightGBM (scripts/phase10_gbdt.py) on base+nbr, base+gc, base+nbr+gc. Same protocol for all: Optuna TPE, 24 completed/pruned trials on the inner split of the training families, 3-seed retrain, lofo19.
- Shared GPUs: out-of-memory trials were first recorded as failures (biasing the search to small models). Fixed with retry-and-wait, a budget that counts completed/pruned trials only, gradient accumulation, chunked global attention; runs restarted (aborted logs in results/phase10/logs/aborted_*). The first MLP F3 result (19/24 failed) is kept as *_INVALID_19of24oom and excluded. Two area-weighted SAGE F8 trials that still failed were re-scored on a free GPU (0.338, 0.364 < selected 0.425; selection unchanged; results/phase10/rerun_failed/).
- Result (fam-macro P@K, paired bootstrap): best = tuned GBDT base+nbr 0.463 (= Phase 4 bar 0.461, = untuned 0.462). Every neural model is significantly worse than the tuned GBDT on its own inputs (base+nbr+gc, 0.450): GATv2 −0.019, MLP −0.021, transformer −0.025, SAGE −0.027, GCN −0.035, area-weighted SAGE −0.052; none positive on more than 2/6 families. G-cell features lower the tuned GBDT by 0.013 (significant). Kill criterion met: negative result.
- Next: Phase 11 (results/phase11/PLAN.md): labels that matter (DRV, unresolved, detour), routing-time inputs for online prediction, and levers other than ordering (guide margin, extra RRR effort), oracle-first.

## 2026-11-24 Phase 11 A/B: labels that matter; routing-time inputs for online prediction
- Plan: results/phase11/PLAN.md (approved 2026-11-22; success/kill fixed beforehand). Architectures: ARCHITECTURES.md section 6.
- A (scripts/p11_labels.py, p11_label_stats.py -> results/phase11/LABELS.md): `y_drv` (net named in an Innovus verify_drc violation of the baseline) and `y_detour` (top 10 % routed WL / pin HPWL per pin-count bucket). y_drv: 16 designs with >= 100 positives, 39 % of them are y_persist12; y_detour barely overlaps y_persist12 (4 %) and size ranks it at chance.
- B router hook (src_p11, build_p11; default-off flag `-dumpNetVioFile`; also default-off levers `-extraGuideExpand*`, `-extraRrrIters`/`-extraRrrNetsFile` for part C): per-iteration rip-up set with violation cost, nets still violating at the end, iteration-0 routed geometry. All 20 dump runs bit-identical to the baseline solution DEF (results/phase11/dump_bitidentity.txt).
- 2026-11-23 the first dump driver ran ispd19_test9 and test10 concurrently (~48 GB each); the shared machine stalled and was rebooted. Interrupted dirs renamed dump_FAILED_hang_reboot; relaunched with one large design at a time and a live memory watchdog (scripts/run_phase11_dump2.sh), no kills.
- Online task (scripts/p11_routefeat.py, p11_gbdt.py, p11_eval.py -> results/phase11/B_y_in2.md, B_y_unres.md): among the iteration-1 rip-up set of ISPD-19 designs, rank nets still violating at iteration 2 (`y_in2` = y_persist12 on the set) or at the end (`y_unres`). lofo19, tuned LightGBM (24 trials), paired bootstrap.
- Result `y_in2`: pre-routing GBDT 0.642, + routing-time 0.673 (Δ +0.031 [+0.025, +0.038], 5/6 families), routing-time only 0.675; size alone 0.635, own violation cost alone 0.641. `y_unres`: pre-routing 0.477, + routing-time 0.533 (Δ +0.056 [+0.044, +0.069], 5/6), own violation cost alone 0.522. Success criterion met for both labels, but the absolute gain is small and the one-feature baseline (violation cost) gets most of it for y_unres.
- Neural models on the online task (scripts/p11_nn.py: GATv2, MLP, GraphSAGE, GCN; same protocol) running.

## 2026-11-24 Phase 11 B: conflict-graph features, first neural results (online task)
- Conflict-graph dump (-dumpVioEdgesFile, build_p11c) on all 20 designs: rc=0, no watchdog kills, routed DEFs
  byte-identical to the dump runs. Features: scripts/p11_conflict.py (+ wrong-way/extension edge counts: on the large
  ISPD-19 designs ~60% of violating edges have no partner and are not pin/obstacle; mostly wrong-way).
- GBDT + conflict features (results/phase11/B_<label>.md, table "against gbdtT_route"):
  y_in2: pre+route+cg 0.679 vs route 0.673, Δ +0.005 [+0.001, +0.010], 5/6 families (small but clear);
         routeonly+cg 0.667 (no clear difference).
  y_unres: no gain (Δ -0.000 [-0.010, +0.011]).
- Neural, routing-time inputs, guide-overlap graph, y_in2: GraphSAGE 0.665 (Δ vs gbdtT_route -0.009 [-0.014, -0.002]),
  GCN 0.663 (-0.010 [-0.016, -0.004]). Both beat the pre-routing GBDT but lose to the routing-time GBDT. GAT at F7, MLP started.

## 2026-11-25 Phase 11: all four neural models done; C oracle runs (35/40 scored)
- y_in2, vs gbdtT_route (0.673): GATv2 0.666 (-0.007 [-0.011, -0.001]), GraphSAGE -0.009, GCN -0.010, MLP -0.015;
  all significantly worse than the routing-time GBDT, all better than the pre-routing GBDT.
- C: the memory watchdog killed 5 router runs on 2026-11-24 20:21-20:39 (another user's jobs; dirs kept as
  *_FAILED_watchdog); rerunning them 2026-11-25. Verdict after all 40 arms are scored.

## 2026-11-25 Phase 11 C oracle stage: NO-GO for both levers (results/phase11/C_oracle.md)
- 40/40 arms valid (5 rerun after watchdog kills). L1 guide margin k=2/4: oracle beats both random sets on 2/4 designs
  only -> NO-GO. L2 extra RRR n=2: oracle beats extra iterations on all violating nets 4/4 (+0.36 %, less vertex-work),
  but random lists from the unresolved nets do as well (-0.06 % vs random) -> NO-GO. No predicted-set runs.
- Side observation: restricting extra iterations to nets violating at the end of the normal iterations is at least as
  good as rerouting every violating net, and cheaper (router-only heuristic, no prediction needed).

## 2026-11-26 Phase 11 D: frozen extra-iteration set, 20 designs: criterion not met (results/phase11/D_freeze.md)
- -extraRrrFreeze (src_p11d, flags-off byte-identical). x2_frz vs x2_all: 8 better / 6 worse / 6 identical (needed 14);
  on the 16 non-dev designs 5/6/5, mean -0.018 %. The C observation does not generalize. 10 runs hit a /home disk-full
  window on 2026-11-25 ~18:12 (not caused by these runs; dirs kept as *_FAILED_diskfull) and were rerun.

## 2026-11-27 Phase 12: model-LAST within RRR rounds on 20 designs: criterion not met (results/phase12/REPORT.md)
- Plan and criterion fixed before the runs (results/phase12/PLAN.md, commit 511ed21). build_p8b `-rrrPriorityLast 1`;
  arms model top-K (K = y_persist12 positives; ISPD-19 phase5 lofo19, ISPD-18 phase4 lofo18 gbdt_nbr_res), size
  top-K, random fraction of violating nets (2 seeds); baseline reused (byte-identical); official Innovus score.
  80 runs, all valid, no watchdog kills.
- model-LAST < baseline 8/20 (needed 14), < both random 11/20 (needed 12), gain over random +1.09 % > spread 0.21 %
  (only because random-LAST is harmful on ispd18_test10 and ispd19_test4). Size-LAST is as good (11/20, mean −0.23 %).
  Dev designs: test3 +0.005 %, test4 −0.69 %, test5 +0.58 %.
- List-independent effect: LAST with large nets roughly halves the router's unresolved count on ispd19_test6–10
  (test9 39,938 → ~20.7 k vs ~33.1 k random), but the official score moves only −0.3 to −0.9 %.

## 2026-12-02 Disk cleanup (user request)
- Deleted the bulky router outputs in run/nn_v1, nn_p6–p9, nn_p11, nn_p12: guides CSVs, solution DEFs, routed-geometry
  CSVs (final and iteration 0), Phase 6 guide/history maps. 1,419 files, 556.7 GB; list with sizes in
  results/cleanup_2026-12-02_deleted_files.tsv.gz. Kept: logs, census CSVs, netvio/vioedges, input lists, summaries,
  all Innovus reports (run/nn_p*_eval), code, results/, data/. p11c/p11d/p12 reports regenerate with identical tables.
  Deleted solutions can be reproduced only by rerunning the router (deterministic).
- Same day, at the user's request: deleted the July pre-project runs (run/run0710–run0723_d10, run/d4_gpu_offload;
  D0–D10): 3,347 files, 83.5 GB, list in results/cleanup_2026-12-02_july_deleted_files.tsv.gz. Kept their 61 small
  report files (Innovus .rpt, d0–d2 reports, logs, cmdlines). Code in run/*.py untouched.
