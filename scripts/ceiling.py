#!/usr/bin/env python3
"""Per-design RRR ceiling from the census of each design's single baseline run (no cross-run comparison).
maze = sum of per-net t_maze_ms (thread time); work = sum of estimatedNumOfVertices (deterministic).
Addressable pool = RRR-round (iter >= 1) maze time/work of nets whose last census appearance is before
the last round R (they eventually resolve). Run time = sum of the iter=-1 phases in timing.csv
(io_read + db_init + run_total + io_write), as thread-seconds = wall x 8 threads.
Output: results/ceiling.md"""
import glob, pandas as pd, pyarrow.csv as pacsv, json
P = "/home/hadi/drcu/nnproj"
rows = []
for m in sorted(glob.glob(f"{P}/data/*/meta_d0.json"), key=lambda f: json.load(open(f))["n_nodes"]):
    meta = json.load(open(m)); d = meta["design"]; run = meta["run_dir"]
    c = pacsv.read_csv(glob.glob(f"{run}/*.census.csv")[0]).to_pandas()
    tm = pd.read_csv(glob.glob(f"{run}/*.timing.csv")[0])
    R = c.iter.max()
    last = c.groupby("netIdx").iter.max()
    resolve = set(last[(last >= 1) & (last < R)].index)
    rr = c[c.iter >= 1]; pool = rr[rr.netIdx.isin(resolve)]
    run_wall = tm[tm.iter == -1].wall_s.sum(); thread_s = run_wall * 8
    r = dict(design=d, R=R,
             maze_total_s=c.t_maze_ms.sum() / 1e3,
             maze_rrr_pct=100 * rr.t_maze_ms.sum() / c.t_maze_ms.sum(),
             pool_pct_maze=100 * pool.t_maze_ms.sum() / c.t_maze_ms.sum(),
             run_wall_s=run_wall,
             pool_pct_run=100 * pool.t_maze_ms.sum() / 1e3 / thread_s,
             work_rrr_pct=100 * rr.estimatedNumOfVertices.sum() / c.estimatedNumOfVertices.sum(),
             work_pool_pct=100 * pool.estimatedNumOfVertices.sum() / c.estimatedNumOfVertices.sum(),
             resolving_nets=len(resolve), persist_last_round_nets=int((last == R).sum()))
    rows.append(r)
t = pd.DataFrame(rows)
txt = ("Per-design ceiling (each design's own baseline run; maze = summed per-net thread time, work = summed estimatedNumOfVertices).\n"
       "pool = RRR-round maze time of nets that resolve before the last round R. pool_pct_run = pool / (run wall x 8 threads).\n\n"
       + t.to_markdown(index=False, floatfmt=".3g"))
open(f"{P}/results/ceiling.md", "w").write(txt + "\n"); print(txt)
