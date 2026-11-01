#!/usr/bin/env python3
"""Extra label y_resolved: rerouted in some RRR round but whose last census appearance is before the last round R
(same definition as the 'addressable pool' of results/ceiling.md). -> data/labels_extra.parquet (df row order)."""
import os, numpy as np, pandas as pd
from nnlib import *

RUN = "/home/hadi/drcu/run"
SRC = {d: f"{RUN}/nn_v1/{d}/{d}.solution.def.census.csv" for d in DESIGNS}
SRC["ispd19_test9"] = f"{RUN}/run0722/9t9_baseline/ispd19_test9.solution.def.census.csv"

out = []
for d in DESIGNS:
    f = SRC[d]
    if not os.path.exists(f):
        import glob; f = glob.glob(os.path.dirname(f) + "/*census.csv")[0]
    c = pd.read_csv(f, usecols=["netIdx", "iter"])
    R = int(c.iter.max()); last = c.groupby("netIdx").iter.max()
    n = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx", "y_any", "y_persist12"])
    li = last.reindex(n.netIdx.values).fillna(0).astype(int).values
    n["y_resolved"] = ((li >= 1) & (li < R)).astype(np.int8)
    n.insert(0, "design", d)
    assert ((n.y_resolved == 1) <= (n.y_any == 1)).all()
    out.append(n[["design", "netIdx", "y_resolved"]])
    print(d, "R", R, "y_any", int(n.y_any.sum()), "y_resolved", int(n.y_resolved.sum()), "y_persist12", int(n.y_persist12.sum()), flush=True)
pd.concat(out, ignore_index=True).to_parquet(f"{DATA}/labels_extra.parquet", index=False)
