# LOG

## 2026-10-31 Phase 0: inventory
- Located the source, the release binary and all 20 ISPD-18/19 benchmarks (in DART/benchmarks/ispd). See INVENTORY.md.
- /home/hadi/drcu is not a git repo, so no commit hash exists. Recorded sha256 manifests of the source and binary in provenance/ instead.
- Recomputed labels from 5 existing census files. Known facts reproduce exactly, and labels are bit-identical across repeat runs.
- Found that Setting::adapt() changes the RRR iteration count by design size (<10k nets: +1, >800k nets: -1). test9's "persistent" label covers 2 RRR rounds; test5's covers 3. This needs a decision before Phase 1 runs.
- Found the scheduler order: vertices descending, greedy batches, then the batch order is reversed (largest-seeded batches run last).
