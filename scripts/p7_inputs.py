#!/usr/bin/env python3
"""Phase 7 skip-reroute lists. hopeless = nets rerouted in every RRR iteration of the baseline (the Phase 6
baseline, whose census equals the label-source run); K = number of hopeless nets.
Lists (one netIdx per line): skip_a oracle hopeless set; skip_b top-K by est_vertices; skip_c top-K by the
Phase 5 model (gbdt_nbr_res, lofo19, mean of 3 seeds, trained on y_persist12); skip_r<s> K random nets.
Outputs: /home/hadi/drcu/run/nn_p7/<design>/inputs/{skip_*.txt, summary.json}"""
import json, os, sys
import numpy as np, pandas as pd
from nnlib import load_nodes
from p6_inputs import model_scores, topk


def main(design):
    out = f"/home/hadi/drcu/run/nn_p7/{design}/inputs"
    if os.path.exists(out):
        sys.exit(f"refusing: {out} exists")
    c = pd.read_csv(f"/home/hadi/drcu/run/nn_p6/{design}/baseline/{design}.solution.def.census.csv",
                    usecols=["iter", "netIdx", "estimatedNumOfVertices"])
    its = sorted(i for i in c.iter.unique() if i >= 1)
    hop = np.array(sorted(set.intersection(*[set(c.netIdx[c.iter == i]) for i in its])))
    k = len(hop)
    nodes = load_nodes([design]).set_index("netIdx")
    lists = {"a": hop,
             "b": np.sort(topk(nodes.est_vertices.rename("score"), k)),
             "c": np.sort(topk(model_scores(design).rename("score"), k))}
    for s in (1, 2, 3):
        lists[f"r{s}"] = np.sort(np.random.default_rng(s).choice(nodes.index.values, k, replace=False))
    os.makedirs(out)
    hs = set(hop)
    vw = c.estimatedNumOfVertices.sum()
    summ = {"design": design, "K": k, "rrr_iters": [int(i) for i in its],
            "oracle_vw_share_rrr_ge1": float(c[(c.iter >= 1) & c.netIdx.isin(hs)].estimatedNumOfVertices.sum() / vw),
            "oracle_vw_share_rrr_ge2": float(c[(c.iter >= 2) & c.netIdx.isin(hs)].estimatedNumOfVertices.sum() / vw)}
    for n, l in lists.items():
        np.savetxt(f"{out}/skip_{n}.txt", l, fmt="%d")
        summ[f"{n}_precision"] = float(np.mean([x in hs for x in l]))
        # baseline vertex-work these nets spend in RRR (what skipping them would remove if nothing else changed)
        summ[f"{n}_vw_share_rrr_ge1"] = float(c[(c.iter >= 1) & c.netIdx.isin(set(l))].estimatedNumOfVertices.sum() / vw)
    json.dump(summ, open(f"{out}/summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
