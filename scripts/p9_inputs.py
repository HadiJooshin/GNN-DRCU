#!/usr/bin/env python3
"""Phase 9 (route the true critical nets first, every benchmark): oracle = y_persist12 positives of the
dataset baseline run (checked against that run's census: nets routed in RRR iterations 1 and 2); random =
K random nets (np.random.default_rng(1), same rule as Phase 6 p6_random.py seed 1).
Outputs: /home/hadi/drcu/run/nn_p9/<design>/inputs/{oracle.txt, rand1.txt, summary.json}"""
import json, os, sys
import numpy as np, pandas as pd
from nnlib import load_nodes


def baseline_dir(design):
    return (f"/home/hadi/drcu/run/nn_p6/{design}/baseline" if design == "ispd19_test9"
            else f"/home/hadi/drcu/run/nn_v1/{design}")


def main(design):
    out = f"/home/hadi/drcu/run/nn_p9/{design}/inputs"
    if os.path.exists(out):
        sys.exit(f"refusing: {out} exists")
    nodes = load_nodes([design]).set_index("netIdx")
    y = nodes.y_persist12.astype(int)
    c = pd.read_csv(f"{baseline_dir(design)}/{design}.solution.def.census.csv", usecols=["iter", "netIdx"])
    p12 = set(c.netIdx[c.iter == 1]) & set(c.netIdx[c.iter == 2])
    oracle = np.array(sorted(y.index[y == 1]))
    assert set(oracle) == p12, f"{design}: labels ({len(oracle)}) != census persist12 ({len(p12)})"
    k = len(oracle)
    rand = np.sort(np.random.default_rng(1).choice(nodes.index.values, k, replace=False))
    os.makedirs(out)
    np.savetxt(f"{out}/oracle.txt", oracle, fmt="%d")
    np.savetxt(f"{out}/rand1.txt", rand, fmt="%d")
    s = {"design": design, "nets": len(nodes), "K": k, "rand1_precision": float(y.loc[rand].mean())}
    json.dump(s, open(f"{out}/summary.json", "w"), indent=1)
    print(json.dumps(s))


if __name__ == "__main__":
    main(sys.argv[1])
