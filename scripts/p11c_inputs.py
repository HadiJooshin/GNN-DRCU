#!/usr/bin/env python3
"""Phase 11 C (oracle levers): net lists for the router flags, per design -> run/nn_p11/<d>/inputs_c/ (refuses to overwrite).
Net indices are the router's netIdx (= nodes.parquet netIdx, verified against the dump runs).

 drv.txt      oracle: nets named in the baseline's Innovus DRC report (labels11.y_drv)
 rs1/rs2.txt  size-matched random controls for lever 1: for every oracle net, one random non-oracle net from the same
              est_vertices bin (20 within-design quantile bins; a bin with too few non-oracle nets passes the shortfall to the
              next smaller bin), seeds 1/2; same size as drv.txt
 ru1/ru2.txt  random controls for lever 2: |drv & unresolved| nets drawn from the nets the baseline leaves unresolved
              (route11.y_unres, netvio iter = -1), seeds 1/2; the extra iterations only reroute listed nets that are still
              violating, so this matches the number of nets the oracle list can actually act on
Usage: p11c_inputs.py design ..."""
import json, os, sys
import numpy as np, pandas as pd
from nnlib import DATA

R = "/home/hadi/drcu/run/nn_p11"


def one(d):
    od = f"{R}/{d}/inputs_c"
    if os.path.exists(od):
        print(f"{d}: {od} exists, skipped"); return
    n = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx", "est_vertices"])
    lab = pd.read_parquet(f"{DATA}/{d}/labels11.parquet", columns=["netIdx", "y_drv"])
    rt = pd.read_parquet(f"{DATA}/{d}/route11.parquet", columns=["netIdx", "y_unres"])
    assert (lab.netIdx.values == n.netIdx.values).all() and (rt.netIdx.values == n.netIdx.values).all()
    idx = n.netIdx.values; drv = lab.y_drv.values == 1; unres = rt.y_unres.values == 1
    b = pd.qcut(n.est_vertices.rank(method="first"), 20, labels=False).values
    sets = {"drv": idx[drv]}
    for s in (1, 2):
        rng = np.random.default_rng(s); pick = []; carry = 0
        for k in range(19, -1, -1):        # largest bin first; a bin short of non-oracle nets passes the rest down
            need = int((drv & (b == k)).sum()) + carry
            pool = idx[~drv & (b == k)]
            take = min(need, len(pool)); carry = need - take
            pick.append(rng.choice(pool, size=take, replace=False))
        sets[f"rs{s}"] = np.concatenate(pick)
        m = int((drv & unres).sum())
        sets[f"ru{s}"] = rng.choice(idx[unres], size=min(m, int(unres.sum())), replace=False)
    os.makedirs(od)
    summ = {"nets": len(idx), "drv": int(drv.sum()), "unres": int(unres.sum()), "drv_and_unres": int((drv & unres).sum())}
    for k, v in sets.items():
        np.savetxt(f"{od}/{k}.txt", np.sort(v), fmt="%d")
        summ[k] = len(v)
        summ[k + "_mean_est_vertices"] = float(n.est_vertices.values[np.isin(idx, v)].mean())
    json.dump(summ, open(f"{od}/summary.json", "w"), indent=1)
    print(d, summ, flush=True)


if __name__ == "__main__":
    for d in sys.argv[1:]:
        one(d)
