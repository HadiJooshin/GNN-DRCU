#!/usr/bin/env python3
"""Improved baselines (pre-Phase-3 requests): GBDT / LR on raw, per-design percentile and both feature sets,
est_vertices percentile, contest-only training, and a re-ranker trained on size sort's top-2K candidates.

Usage: phase3_base.py --protocol lofo|lofo19|lofo18 [--folds F1,F5] [--threads 7] [--gpu 0]
Writes held-out scores to data/preds/phase3/<protocol>/<fold>/<model>.parquet and fit info to
results/phase3/fits/<protocol>__<fold>.csv. Metrics are computed by phase3_eval.py.
"""
import argparse, os, time
import numpy as np, pandas as pd
import lightgbm as lgb
import torch
from sklearn.preprocessing import StandardScaler
from nnlib import *
from phase2 import GBDT_PARAMS

PRED = os.path.join(DATA, "preds", "phase3")
FITS = os.path.join(P, "results", "phase3", "fits")
LABEL = LABELS[0]

# model name -> (kind, feature set name)
MODELS = {
    "gbdt_raw": ("gbdt", "raw"), "gbdt_pct": ("gbdt", "pct"), "gbdt_both": ("gbdt", "both"),
    "gbdt_raw+estpct": ("gbdt", "raw+estpct"), "gbdt_pct+dens": ("gbdt", "pct+dens"), "gbdt_both+dens": ("gbdt", "both+dens"),
    "lr_raw": ("lr", "raw"), "lr_pct": ("lr", "pct"), "lr_both": ("lr", "both"),
    "lr_raw+estpct": ("lr", "raw+estpct"), "lr_both+dens": ("lr", "both+dens"),
    "gbdt_rr_both": ("gbdt_rr", "both"),  # trained only on each training design's size-sort top-2K candidates
}


def candidates(df, mask, mult=2):
    """Per design among rows in mask: size sort's top mult*K nets (K = #y_persist12 positives in that design)."""
    out = np.zeros(len(df), bool)
    idx = np.flatnonzero(mask)
    for d, rows in pd.Series(idx).groupby(df.design.values[idx]):
        rows = rows.values
        k = int(df[LABEL].values[rows].sum())
        top = rows[top_by(df.est_vertices.values[rows], mult * k)]
        out[top] = True
    return out


def lr_gpu(Xtr, y, w, Xte, dev, C=1.0):
    """Exact L2 logistic regression (sklearn objective 0.5|w|^2 + C*sum_i w_i*logloss_i, intercept unpenalized),
    full-batch L-BFGS in float64 on the GPU. Objective divided by n for conditioning (same optimum)."""
    X = torch.tensor(Xtr, dtype=torch.float64, device=dev)
    Y = torch.tensor(y, dtype=torch.float64, device=dev)
    W = torch.tensor(w, dtype=torch.float64, device=dev)
    n = len(y)
    coef = torch.zeros(X.shape[1], dtype=torch.float64, device=dev, requires_grad=True)
    b = torch.zeros(1, dtype=torch.float64, device=dev, requires_grad=True)
    opt = torch.optim.LBFGS([coef, b], lr=1, max_iter=1000, tolerance_grad=1e-10, tolerance_change=1e-14,
                            history_size=20, line_search_fn="strong_wolfe")

    def closure():
        opt.zero_grad()
        z = X @ coef + b
        loss = 0.5 * (coef @ coef) / n + C * (W * torch.nn.functional.binary_cross_entropy_with_logits(z, Y, reduction="none")).mean()
        loss.backward()
        return loss
    opt.step(closure)
    with torch.no_grad():
        Z = torch.tensor(Xte, dtype=torch.float64, device=dev) @ coef + b
    return torch.sigmoid(Z).cpu().numpy()


def fit_predict(kind, feats, df, tr, te, threads, dev):
    y = df.loc[tr, LABEL].values
    if kind == "gbdt_rr":
        tr = tr & candidates(df, tr)
        y = df.loc[tr, LABEL].values
    w = design_balanced_weights(df.loc[tr, "design"].values, y)
    if kind in ("gbdt", "gbdt_rr"):
        m = lgb.LGBMClassifier(**GBDT_PARAMS, n_jobs=threads, random_state=0)
        m.fit(df.loc[tr, feats].values, y, sample_weight=w)
        imp = dict(zip(feats, m.booster_.feature_importance("gain")))
        return m.predict_proba(df.loc[te, feats].values)[:, 1], {"top_gain": sorted(imp, key=imp.get, reverse=True)[:5], "n_train": int(tr.sum())}
    if kind == "lr":
        sc = StandardScaler().fit(transform(df.loc[tr, feats].values, feats))
        Xtr = sc.transform(transform(df.loc[tr, feats].values, feats))
        Xte = sc.transform(transform(df.loc[te, feats].values, feats))
        return lr_gpu(Xtr, y, w, Xte, dev), {"n_train": int(tr.sum())}
    raise ValueError(kind)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--folds", default="")
    ap.add_argument("--models", default=",".join(MODELS))
    ap.add_argument("--threads", type=int, default=7)
    ap.add_argument("--gpu", type=int, default=0)
    a = ap.parse_args()
    torch.set_num_threads(2)
    dev = torch.device(f"cuda:{a.gpu}")
    os.makedirs(FITS, exist_ok=True)
    df = load_nodes(pct=True)
    print("loaded", df.shape, flush=True)
    folds = protocol_folds(a.protocol)
    if a.folds:
        folds = [f for f in folds if f[0] in a.folds.split(",")]
    for fold, tr_d, te_d in folds:
        tr = df.design.isin(tr_d).values; te = df.design.isin(te_d).values
        od = f"{PRED}/{a.protocol}/{fold}"; os.makedirs(od, exist_ok=True)
        infos = []
        for model in a.models.split(","):
            kind, fs = MODELS[model]
            t = time.time()
            s, info = fit_predict(kind, FEATSETS[fs], df, tr, te, a.threads, dev)
            dt = time.time() - t
            df.loc[te, ["design", "netIdx", LABEL]].assign(score=s.astype(np.float32)).to_parquet(f"{od}/{model}.parquet", index=False)
            infos.append({"protocol": a.protocol, "fold": fold, "model": model, "fit_s": round(dt, 1), **info})
            print(f"[{a.protocol}] {fold} {model:16s} {dt:6.1f}s {info}", flush=True)
        pd.DataFrame(infos).to_csv(f"{FITS}/{a.protocol}__{fold}.csv", index=False)


if __name__ == "__main__":
    main()
