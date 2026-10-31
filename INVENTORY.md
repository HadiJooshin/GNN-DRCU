# Phase 0 inventory (2026-10-31)

## Router

| Item | Value |
|---|---|
| Source | `/home/hadi/drcu/src` (CMake home dir; Rsyn in `/home/hadi/drcu/rsyn`) |
| Binary | `/home/hadi/drcu/build/ispd19dr`, built 2026-07-23 17:19 |
| Build type | Release, `-g -O3 -DNDEBUG -std=gnu++14`, statically linked, **no ASan** (`build_asan/` is the separate ASan build and is not used) |
| Up to date? | yes: `make -n` has nothing to rebuild; the newest source file has the same mtime as the binary |
| Version control | **`/home/hadi/drcu` is not a git repository** (no commit hash exists). A content manifest is used as the version id instead: `provenance/router_src_manifest.sha256` (60 files, manifest sha256 prefix `4022c67862cfd098`); binary sha256 prefix `d4e6f1c9991abf0b` (`provenance/router_binary.sha256`) |

### Existing instrumentation (always on, paths derived from `-output X`)

| File | Columns | Written by |
|---|---|---|
| `X.census.csv` | `iter,batchId,netIdx,t_maze_ms,estimatedNumOfVertices,status` | `Router::routeSubset` maze lambda (thread-local buffer, flushed per batch), `utils/log.cpp` |
| `X.timing.csv` | `benchmark,iter,phase,wall_s` | `utils::recordPhase` |
| `X.guides.csv` | `iter,netIdx,layerIdx,xlo,ylo,xhi,yhi` (DBU) | `Scheduler::dumpGuideBoxes` at the start of every `schedule()`, so after `preRoute()` and for every RRR iteration |
| `X.routedgeom.csv` | `netIdx,layerIdx,xlo,ylo,xhi,yhi` | `Database::writeRoutedGeomCSV` after the RRR loop |

Other experiment flags (D3–D10) are present and off by default: `-microtest`, `-dumpNetGraphDir`, `-priorityNetsFile`, `-priorityNetsTwoPhase`, `-dumpHistCostFile`, `-histWarmStartFile`, `-grOverflowSeed*`, `-reportFinalUnresolvedNets`.

**No existing dump has pins or a netIdx → net-name mapping.** A pin dump hook is needed for Phase 1.

### Facts from the source that matter for this project

1. **RRR iteration count depends on the design.** `Setting::adapt()` (`src/db/Setting.cpp`) runs after database init: designs with fewer than 10,000 nets get `rrrIterLimit + 1`, and designs with more than 800,000 nets get `rrrIterLimit - 1`. With the default `-rrrIters 4`, test5 runs iterations 0–3 (3 RRR rounds) and test9 runs iterations 0–2 (**2 RRR rounds**). So "persistent" has meant 3 rounds on test5 and 2 rounds on test9.
2. Other per-iteration settings also depend on the design: `addDiffLayerGuides` is only enabled for designs with fewer than 200,000 nets; `setUnitVioCost` ramps over `rrrIterLimit`.
3. **Scheduler order** (`src/multi_net/Scheduler.cpp`): all nets are sorted by `localNet.estimatedNumOfVertices` **descending** (`multiNetScheduleSortAll=true`). Batches are filled greedily from that order (a net joins a batch if its guides plus `mtSafeMargin/2` do not overlap any net already in it). Within a batch, nets are sorted by vertices descending. Then **the batch list is reversed** (`multiNetScheduleReverse=true`), so the batches seeded by the largest nets are routed last in each iteration.
4. Iteration 0 routes every net with more than one pin. Iterations 1 and later route only nets for which `UpdateDB::checkViolation` is true. Each net appears at most once per iteration in the census (verified: no duplicates).
5. Census rows: every row in the existing runs has `status = 0` (SUCC_NORMAL).

## Benchmarks

The full ISPD-2018/2019 set (LEF/DEF/guide) is in `/home/hadi/drcu/DART/benchmarks/ispd/<design>/`. `/home/hadi/drcu/benchmarks/ispd2019/` has only test1, 5, 7, 8 and 9 (test5 checked md5-identical to the DART copy).

| Design | DEF nets | Effective RRR iterations at default `-rrrIters 4` | Existing reusable run |
|---|---:|---|---|
| ispd18_test1 | 3,153 | 5 (0–4) | – |
| ispd18_test2 | 36,834 | 4 | – |
| ispd18_test3 | 36,700 | 4 | – |
| ispd18_test4 | 72,410 | 4 | – |
| ispd18_test5 | 72,394 | 4 | – |
| ispd18_test6 | 107,701 | 4 | – |
| ispd18_test7 | 179,863 | 4 | – |
| ispd18_test8 | 179,863 | 4 | – |
| ispd18_test9 | 178,858 | 4 | – |
| ispd18_test10 | 182,000 | 4 | – |
| ispd19_test1 | 3,153 | 5 | run0710/9t1 has a solution only, no census |
| ispd19_test2 | 72,410 | 4 | – |
| ispd19_test3 | 8,953 | 5 | – |
| ispd19_test4 | 151,612 | 4 | – |
| ispd19_test5 | 29,416 | 4 | **yes**: census + guides + routedgeom + timing |
| ispd19_test6 | 179,863 | 4 | – |
| ispd19_test7 | 358,720 | 4 | run0712/9t7 is partial (killed in iteration 0 after 262k of 358k nets, no guides): not usable |
| ispd19_test8 | 537,577 | 4 | – |
| ispd19_test9 | 895,253 | **3** | **yes** (with 3 iterations): census + guides (3.0 GB, all iterations) + routedgeom |
| ispd19_test10 | 895,253 | **3** | – |

## Existing runs checked (all 8 threads, `-tat 2000000000`, default `-rrrIters`, `-multiNetVerbose HIGH -dbVerbose MIDDLE`)

| Run | Iterations | Iter-0 nets | Rows per iteration | y_any | y_persist |
|---|---|---:|---|---:|---:|
| run0712/9t5 | 0–3 | 29,416 | 29416 / 966 / 835 / 793 | 1,006 | 777 |
| run0722/9t5_baseline | 0–3 | 29,416 | same | 1,006 | 777 |
| run0723/9t5_baseline_dump | 0–3 | 29,416 | same | 1,006 | 777 |
| run0722/9t9_baseline | 0–2 | 895,074 | 895074 / 132573 / 55050 | 138,858 | 48,765 |
| run0723/9t9_baseline_dump | 0–2 | 895,074 | same | 138,858 | 48,765 |

- The known facts reproduce exactly.
- **Labels are deterministic**: the (iter, netIdx) sets and the batchId of every row are identical between repeat runs, for both designs. The run0723 `_dump` runs also passed `-dumpHistCostFile`, which only writes after the loop and does not change routing.
- test9: the DEF has 895,253 nets, but only 895,074 are routed in iteration 0. The other 179 are skipped as one-pin or degenerate nets.

## Machine

- 64 logical CPUs. Load average about 61 at inventory time (shared). Our total stays at 32 threads or fewer.
- 250 GB RAM, about 208 GB available at inventory time. `/home` has 264 GB free.
- 2× RTX PRO 6000 Blackwell (97.9 GB each, sm_120), idle. User-site `torch 2.8.0+cu128` works on them (CUDA matmul tested). `uv` 0.12 is available for a project venv. sklearn, pyarrow, lightgbm and PyG are not installed yet.
