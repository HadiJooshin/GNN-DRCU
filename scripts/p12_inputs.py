#!/usr/bin/env python3
"""Phase 12 (results/phase12/PLAN.md): priority lists for the model-LAST validation, per design ->
/home/hadi/drcu/run/nn_p12/<d>/inputs/ (refuses to overwrite).

 model.txt     top-K by the Phase 5 model (gbdt_nbr_res, mean of 3 seeds, leave-one-family-out;
               ISPD-19: preds/phase5/y_persist12/lofo19, ISPD-18: preds/phase4/lofo18)
 size.txt      top-K by est_vertices
 summary.json  K (= y_persist12 positives), f_model (share of baseline round-1 violators in model.txt; the random-LAST
               fraction), f_size, list precision
Ties: score descending, then netIdx ascending. Baseline round-1 set: run/nn_p11/<d>/dump census (byte-identical to
the label-source baseline).
Usage: p12_inputs.py design ..."""
import glob, json, os, sys
import numpy as np, pandas as pd
from nnlib import DATA, load_nodes
from p6_inputs import topk

R = "/home/hadi/drcu/run/nn_p12"


def model_scores(d):
    pat = (f"{DATA}/preds/phase5/y_persist12/lofo19/*/gbdt_nbr_res_s[0-9].parquet" if d.startswith("ispd19")
           else f"{DATA}/preds/phase4/lofo18/*/gbdt_nbr_res_s[0-9].parquet")
    z = pd.concat([p[p.design == d] for p in (pd.read_parquet(f) for f in glob.glob(pat))])
    assert z.groupby("netIdx").size().eq(3).all(), "expected 3 seeds"
    return z.groupby("netIdx").score.mean()


def one(d):
    od = f"{R}/{d}/inputs"
    if os.path.exists(od):
        print(f"{d}: {od} exists, skipped"); return
    nodes = load_nodes([d]).set_index("netIdx")
    pos = set(nodes.index[nodes.y_persist12 == 1]); k = len(pos)
    ms = model_scores(d)
    assert set(ms.index) == set(nodes.index)
    model = np.sort(topk(ms.rename("score"), k))
    size = np.sort(topk(nodes.est_vertices.rename("score"), k))
    c = pd.read_csv(f"/home/hadi/drcu/run/nn_p11/{d}/dump/{d}.solution.def.census.csv", usecols=["iter", "netIdx"])
    r1 = set(c.netIdx[c.iter == 1])
    os.makedirs(od)
    np.savetxt(f"{od}/model.txt", model, fmt="%d")
    np.savetxt(f"{od}/size.txt", size, fmt="%d")
    s = {"design": d, "K": k, "round1_violators": len(r1),
         "f_model": round(len(r1 & set(model)) / len(r1), 3), "f_size": round(len(r1 & set(size)) / len(r1), 3),
         "precision_model": round(len(pos & set(model)) / k, 3), "precision_size": round(len(pos & set(size)) / k, 3)}
    json.dump(s, open(f"{od}/summary.json", "w"), indent=1)
    print(json.dumps(s), flush=True)


if __name__ == "__main__":
    for d in sys.argv[1:]:
        one(d)
