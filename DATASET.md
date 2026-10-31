# Dataset (v1, router tag `nn-dataset-v1`)

One node table and one edge set per design, in `data/<design>/` (not in git, because of size; regenerate with `scripts/build_all.sh`). Per-design metadata (counts, degree distribution, tech) is in `results/dataset/<design>_meta_d0.json`.

- `nodes.parquet`: one row per net routed in RRR iteration 0 (nets skipped as one-pin or degenerate are excluded; for example 179 nets on ispd19_test9).
- `edges_d<d>.npz`: arrays `u, v` (netIdx, `u < v`, undirected, one row per pair), `area` (float32), `nshared` (int8).

## Source runs

Baseline Dr. CU: 8 threads, `-tat 2000000000`, **default `-rrrIters 4`**, with the shipped `Setting::adapt()` left in place. Designs with fewer than 10k nets get 4 RRR rounds, designs with more than 800k nets get 2, and all others get 3. Runs are in `/home/hadi/drcu/run/nn_v1/<design>/` (manifest in `results/runs/manifest.tsv`). ispd19_test9 reuses `run/run0722/9t9_baseline` (same config; verified bit-identical labels to run0723). Its pins come from `run/nn_v1/ispd19_test9_pinsonly` (`-exitAfterDumpNetPins`). netIdx alignment was checked: 99.5% of nets have their pin bbox inside the guide bbox, and the rest are 1–16 pitches off.

## Units

All lengths are in **M2 pitches** of that design (`(DBU) / pitch_dbu[layer 1]`), and areas are in M2 pitch². Strips are track-snapped and often degenerate (a single track, so zero height or zero width), so a strip's area is measured on the track lattice: `(w + p_l)(h + p_l) / p_M2²`, where `p_l` is that layer's pitch.

## Leakage rule

A feature may use only information that exists before the first maze search of iteration 0:
1. Iteration-0 route-guide strips (`guides.csv` rows with `iter == 0`). These are written by `Scheduler::schedule()` after `preRoute()` and before any maze search.
2. The iteration-0 census `estimatedNumOfVertices`, computed in `preRoute()`.
3. Pins from the parsed database (`-dumpNetPinsFile`, written right after `database.init()`).
4. LEF/DEF technology (pitches, DBU).

**Forbidden:** anything from iteration ≥ 1, iteration-0 `t_maze_ms` (measured during routing), routed geometry, solution DEF, and anything evaluated after routing.

`sched_batch_frac` (the iteration-0 batch index ÷ max batch index) is also known before routing, since the whole iteration-0 schedule is computed first. But it is the router's own ordering, so it is kept as a separate group and **excluded from all default feature sets**.

## Columns

| Column | Group | Definition |
|---|---|---|
| `design`, `netIdx` | id | design name, Dr. CU `db::Net::idx` |
| `y_persist` | label (primary) | 1 if the net is rerouted in **every** RRR round that design ran (iterations 1..R, R = 2–4) |
| `y_any` | label | 1 if the net is rerouted in at least one RRR round |
| `y_persist12` | label | 1 if the net is rerouted in both iteration 1 and iteration 2. Means the same thing on every design. Equals `y_persist` when R = 2 |
| `reroute_rounds` | label | number of RRR rounds (iterations ≥ 1) the net appears in |
| `reroute_ms` | label (secondary, noisy) | sum of `t_maze_ms` over iterations ≥ 1. Wall clock on a shared machine, so use with care |
| `reroute_vertices` | label (secondary, deterministic) | sum of `estimatedNumOfVertices` over iterations ≥ 1 (proxy for reroute work) |
| `status0` | diagnostic | iteration-0 route status (all 0 = SUCC_NORMAL so far) |
| `est_vertices` | est | iteration-0 `estimatedNumOfVertices`; **the router's own scheduling key** |
| `sched_batch_frac` | sched (excluded by default) | iteration-0 batch index / max. Batch execution order after the scheduler reverses the batch list |
| `g_nstrips` | geom | number of iteration-0 guide strips |
| `g_area` | geom | total strip area (lattice area, pitch²) |
| `g_bbox_w`, `g_bbox_h`, `g_bbox_area` | geom | bbox of all strips (+1 pitch per side, lattice convention) |
| `g_aspect` | geom | max(w,h)/min(w,h) of the bbox |
| `g_nlayers`, `g_minlayer`, `g_maxlayer` | geom | distinct layers spanned, lowest and highest layer index |
| `g_fill` | geom | `g_area / g_bbox_area` |
| `g_area_L0` … `g_area_L8` | geom | strip area per routing layer (0 = metal1; ispd19_test4/5 have only 5 layers) |
| `p_count` | pins | pin count |
| `p_bbox_w`, `p_bbox_h`, `p_hpwl`, `p_bbox_area` | pins | bbox of pin centers (center of each pin's largest access box) |
| `p_spread` | pins | mean Euclidean distance of pin centers to their centroid |
| `p_minlayer`, `p_maxlayer` | pins | layer range over all pin access boxes |
| `p_acc_mean`, `p_acc_min` | pins | mean and min number of access boxes per pin |
| `p_frac_L0` | pins | fraction of pins whose largest access box is on metal1 |
| `dens_deg` | density (ablatable) | number of other nets with a same-layer strip overlap (graph degree at d = 0, uncapped) |
| `dens_ovl_area` | density | summed same-layer strip-overlap area with all other nets |
| `dens_ovl_ratio` | density | `dens_ovl_area / g_area` |

## Graph

- Node = net (same rows as `nodes.parquet`).
- Edge between nets u and v if some iteration-0 strip of u and some strip of v are on the **same layer** and their closed boxes intersect (d = 0), or lie within d M2 pitches (`--d`). Built by `tools/guide_edges.cpp` (boost R-tree per layer, OpenMP), checked against brute force on 150 random test5 nets (10,574 pairs, 0 mismatches).
- `area`: summed lattice overlap area over all strip pairs (pitch²; 0 for "near but not touching" pairs when d > 0). `nshared`: number of layers on which the pair overlaps.
- No degree cap is applied in storage (mean degree 73–120, max 16,102 on test9). GNN training uses neighbor sampling. A top-k-by-area cap can be applied at load time if needed.

## Decisions after Checkpoint 1 (2026-10-31)

- **Primary label: `y_persist12`.** `y_persist` and `y_any` are secondary.
- **Netlist families** (`scripts/nnlib.py: FAMILIES`, evidence in `results/dataset/netlist_families.md`). Every split holds out whole families:
  F1 {18_1, 19_1}; F2 {18_2, 18_3}; F3 {18_4, 18_5, 19_2}; F4 {18_6};
  F5 {18_7, 18_8, 18_9, 18_10, 19_6, 19_7, 19_8, 19_9, 19_10}; F6 {19_3}; F7 {19_4}; F8 {19_5}.
- **Design-level group (optional, off by default)**, added at load time by `nnlib.load_nodes`: `d_nlayers`, `d_m2pitch_um`, `d_contest19`.
- **Macro averages** use only designs with at least 100 `y_persist12` positives (every design except ispd18_test1). Pooled (micro) metrics rank all held-out nets together.
- **Feature transform for linear and neural models:** `log1p` on heavy-tailed non-negative features (`nnlib.LOG_FEATS`), then a StandardScaler fit on the training designs only. Trees get raw features.
- **Training weights:** each training design gets equal total weight, split 50/50 between its positives and negatives (`nnlib.design_balanced_weights`).
