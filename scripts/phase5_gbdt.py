#!/usr/bin/env python3
"""Phase 5 GBDT runs: neighborhood-statistic ablations (residual over size), other labels, full gain importances.
Usage: phase5_gbdt.py --label y_persist12 --protocol lofo19 --models gbdt_nb1_res,... [--threads 6]
Preds: data/preds/phase5/<label>/<protocol>/<fold>/<model>_s<seed>.parquet
Importances: results/phase5/importance/<label>__<protocol>__<model>.csv (fold, seed, feature, gain_frac)."""
import argparse, os, time
import numpy as np, pandas as pd, lightgbm as lgb
from nnlib import *
from phase2 import GBDT_PARAMS

BASE = FEATSETS["both+dens"]
DENS_ALL = G_DENS + PCT(G_DENS)
NB1 = [c for c in G_NBR if c.startswith("nb1_")] + ["deg_pct"]
NB_EST = [c for c in G_NBR if c.endswith("_est_pct")]
NB_AREA = [c for c in G_NBR if c.endswith("_area_pct")] + ["nb1_area_sum_ratio", "nb1_area_mean_ratio"]
MODELS = {  # name -> (features, residual)
    "gbdt": (BASE, False), "gbdt_res": (BASE, True), "gbdt_nbr_res": (BASE + G_NBR, True),
    "gbdt_nb1_res": (BASE + NB1, True),                         # 1-hop statistics only
    "gbdt_nbsize_res": (BASE + NB_EST, True),                   # size-based (est_vertices_pct) 1+2-hop only
    "gbdt_nbarea_res": (BASE + NB_AREA, True),                  # area-based 1+2-hop + area ratios only
    "gbdt_nbr_nodeg_res": ([c for c in BASE if c not in DENS_ALL] + [c for c in G_NBR if c != "deg_pct"], True),  # no degree/density
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default=LABELS[0]); ap.add_argument("--protocol", default="lofo19")
    ap.add_argument("--models", required=True); ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--seeds", default="0,1,2")
    a = ap.parse_args()
    pred = f"{DATA}/preds/phase5/{a.label}/{a.protocol}"; impd = f"{P}/results/phase5/importance"
    os.makedirs(impd, exist_ok=True)
    df = add_nbr(load_nodes(pct=True))
    if a.label == "y_resolved":
        df = add_labels_extra(df)
    base = size_logit(df.est_vertices_pct.values)
    for model in a.models.split(","):
        feats, res = MODELS[model]
        imps = []
        for fold, tr_d, te_d in protocol_folds(a.protocol):
            tr = df.design.isin(tr_d).values; te = df.design.isin(te_d).values
            y = df.loc[tr, a.label].values; w = design_balanced_weights(df.loc[tr, "design"].values, y)
            od = f"{pred}/{fold}"; os.makedirs(od, exist_ok=True)
            for seed in map(int, a.seeds.split(",")):
                t = time.time()
                m = lgb.LGBMClassifier(**GBDT_PARAMS, n_jobs=a.threads, random_state=seed)
                m.fit(df.loc[tr, feats].values, y, sample_weight=w, init_score=base[tr] if res else None)
                s = m.predict(df.loc[te, feats].values, raw_score=True) + (base[te] if res else 0)
                df.loc[te, ["design", "netIdx", a.label]].assign(score=s.astype(np.float32)).to_parquet(f"{od}/{model}_s{seed}.parquet", index=False)
                gain = m.booster_.feature_importance("gain"); gain = gain / gain.sum()
                imps += [{"fold": fold, "seed": seed, "feature": f, "gain_frac": g} for f, g in zip(feats, gain)]
                print(f"[{a.label}/{a.protocol}] {fold} {model}_s{seed} {time.time() - t:.0f}s", flush=True)
        pd.DataFrame(imps).to_csv(f"{impd}/{a.label}__{a.protocol}__{model}.csv", index=False)


if __name__ == "__main__":
    main()
