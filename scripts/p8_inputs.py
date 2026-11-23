#!/usr/bin/env python3
"""Phase 8 RRR-priority lists (from the Phase 6 baseline census, identical to the label-source run).
oracle_static: nets rerouted in every RRR iteration ("remaining through RRR"); K = its size.
oracle_round:  "iter netIdx" lines; in round r the nets rerouted again in round r+1 (last round: nets that were
               also rerouted in the previous round).
model / size:  top-K by the Phase 5 model (gbdt_nbr_res, lofo19, 3 seeds) / by est_vertices.
summary.json also gives f = share of baseline round-1 violators covered by the model list, used for the
online (violation cost) and random-violating controls so all priority sets are about the same size.
Outputs: /home/hadi/drcu/run/nn_p8/<design>/inputs/"""
import json, os, sys
import numpy as np, pandas as pd
from nnlib import load_nodes
from p6_inputs import model_scores, topk


def main(design):
    out = f"/home/hadi/drcu/run/nn_p8/{design}/inputs"
    if os.path.exists(out):
        sys.exit(f"refusing: {out} exists")
    c = pd.read_csv(f"/home/hadi/drcu/run/nn_p6/{design}/baseline/{design}.solution.def.census.csv",
                    usecols=["iter", "netIdx"])
    its = sorted(i for i in c.iter.unique() if i >= 1)
    S = {i: set(c.netIdx[c.iter == i]) for i in its}
    hop = np.array(sorted(set.intersection(*S.values())))
    k = len(hop)
    nodes = load_nodes([design]).set_index("netIdx")
    model = np.sort(topk(model_scores(design).rename("score"), k))
    size = np.sort(topk(nodes.est_vertices.rename("score"), k))
    os.makedirs(out)
    np.savetxt(f"{out}/oracle_static.txt", hop, fmt="%d")
    np.savetxt(f"{out}/model.txt", model, fmt="%d")
    np.savetxt(f"{out}/size.txt", size, fmt="%d")
    rows = []
    for j, i in enumerate(its):
        nxt = S[its[j + 1]] if j + 1 < len(its) else (S[its[j - 1]] if j > 0 else set())
        rows += [(i, n) for n in sorted(S[i] & nxt)]
    np.savetxt(f"{out}/oracle_round.txt", np.array(rows, dtype=int).reshape(-1, 2), fmt="%d")
    r1 = S[its[0]]
    summ = {"design": design, "K": k, "round1_violators": len(r1),
            "f_model": round(len(r1 & set(model)) / len(r1), 3),
            "f_size": round(len(r1 & set(size)) / len(r1), 3),
            "f_oracle_static": round(len(r1 & set(hop)) / len(r1), 3),
            "oracle_round_entries": len(rows)}
    json.dump(summ, open(f"{out}/summary.json", "w"), indent=1)
    print(json.dumps(summ))


if __name__ == "__main__":
    main(sys.argv[1])
