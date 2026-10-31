#!/usr/bin/env python3
"""Phase 4 GBDT controls (Phase 2 hyperparameters, not swept): both+dens, + precomputed neighborhood statistics
(G_NBR), and residual-over-size versions (LightGBM init_score = size_logit). 3 seeds.
Usage: phase4_gbdt.py --protocol lofo19|lofo18 [--threads 8]
Writes data/preds/phase4/<protocol>/<fold>/<model>_s<seed>.parquet."""
import argparse, os, time
import numpy as np, pandas as pd, lightgbm as lgb
from nnlib import *
from phase2 import GBDT_PARAMS

PRED = os.path.join(DATA, "preds", "phase4")
FITS = os.path.join(P, "results", "phase4", "fits")
LABEL = LABELS[0]
MODELS = {"gbdt": (FEATSETS["both+dens"], False), "gbdt_nbr": (FEATSETS["both+dens"] + G_NBR, False),
          "gbdt_res": (FEATSETS["both+dens"], True), "gbdt_nbr_res": (FEATSETS["both+dens"] + G_NBR, True)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True); ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--seeds", default="0,1,2")
    a = ap.parse_args()
    os.makedirs(FITS, exist_ok=True)
    df = add_nbr(load_nodes(pct=True))
    base = size_logit(df.est_vertices_pct.values)
    infos = []
    for fold, tr_d, te_d in protocol_folds(a.protocol):
        tr = df.design.isin(tr_d).values; te = df.design.isin(te_d).values
        y = df.loc[tr, LABEL].values; w = design_balanced_weights(df.loc[tr, "design"].values, y)
        od = f"{PRED}/{a.protocol}/{fold}"; os.makedirs(od, exist_ok=True)
        for model, (feats, res) in MODELS.items():
            for seed in map(int, a.seeds.split(",")):
                t = time.time()
                m = lgb.LGBMClassifier(**GBDT_PARAMS, n_jobs=a.threads, random_state=seed)
                m.fit(df.loc[tr, feats].values, y, sample_weight=w, init_score=base[tr] if res else None)
                s = m.predict(df.loc[te, feats].values, raw_score=True) + (base[te] if res else 0)
                df.loc[te, ["design", "netIdx", LABEL]].assign(score=s.astype(np.float32)).to_parquet(f"{od}/{model}_s{seed}.parquet", index=False)
                imp = dict(zip(feats, m.booster_.feature_importance("gain")))
                infos.append({"protocol": a.protocol, "fold": fold, "model": f"{model}_s{seed}", "fit_s": round(time.time() - t, 1),
                              "top_gain": sorted(imp, key=imp.get, reverse=True)[:6]})
                print(infos[-1], flush=True)
    pd.DataFrame(infos).to_csv(f"{FITS}/gbdt__{a.protocol}.csv", index=False)


if __name__ == "__main__":
    main()
