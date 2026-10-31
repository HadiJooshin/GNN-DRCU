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
