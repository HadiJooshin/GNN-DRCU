#!/usr/bin/env python3
"""Phase 6 noise-floor control: K uniformly random nets (seeds 1-3), same pipeline as p6_inputs (weight 1).
Outputs: /home/hadi/drcu/run/nn_p6/<design>/inputs_rand/{prio_r<s>.txt, map_r<s>_guide.csv, summary.json}"""
import json, os, sys
import numpy as np, pandas as pd
from nnlib import load_nodes
from p6_inputs import per_net_union, sweep, write_map, WSCALE


def main(design):
    root = f"/home/hadi/drcu/run/nn_p6/{design}"
    out = f"{root}/inputs_rand"
    if os.path.exists(out):
        sys.exit(f"refusing: {out} exists")
    os.makedirs(out)
    nodes = load_nodes([design]).set_index("netIdx")
    y = nodes.y_persist12.astype(int)
    k = int(y.sum())
    g = pd.read_csv(f"{root}/baseline/guidegrid.csv")
    g.columns = ["net", "layer", "tlo", "thi", "lo", "hi"]
    summ = {"design": design, "K": k}
    for s in (1, 2, 3):
        nets = np.sort(np.random.default_rng(s).choice(nodes.index.values, k, replace=False))
        np.savetxt(f"{out}/prio_r{s}.txt", nets, fmt="%d")
        summ[f"r{s}_precision"] = float(y.loc[nets].mean())
        gs = g[g.net.isin(set(nets))]
        reps = (gs.thi - gs.tlo + 1).values
        ex = pd.DataFrame({"net": np.repeat(gs.net.values, reps), "layer": np.repeat(gs.layer.values, reps),
                           "track": np.repeat(gs.tlo.values, reps) + (np.arange(reps.sum()) - np.repeat(np.cumsum(reps) - reps, reps)),
                           "lo": np.repeat(gs.lo.values, reps), "hi": np.repeat(gs.hi.values, reps)})
        iv = per_net_union(ex)
        seg = sweep(iv, np.full(len(iv), WSCALE, np.int64))
        summ[f"map_r{s}_guide"] = write_map(seg, f"{out}/map_r{s}_guide.csv")
    json.dump(summ, open(f"{out}/summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
