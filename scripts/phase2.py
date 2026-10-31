#!/usr/bin/env python3
"""Phase 2: non-neural baselines under leave-one-family-out (main), cross-contest and within-design split.

Usage: phase2.py [--protocols lofo,x19to18,x18to19,within] [--threads 16]
Outputs: results/phase2/metrics_<protocol>.csv (per design x model x label),
         data/preds/phase2/<protocol>/<model>__<label>.parquet (held-out scores).
"""
import argparse, json, os, time
import numpy as np, pandas as pd
import lightgbm as lgb
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from nnlib import *

OUT = os.path.join(P, "results", "phase2")
PRED = os.path.join(DATA, "preds", "phase2")

# model name -> (kind, feature list); "main" models run for all labels, others for the primary label only
MODELS = {
    "random": ("random", []),
    "size_sort": ("feature", ["est_vertices"]),
    "best_single": ("best_single", PERNET),
    "logreg": ("lr", PERNET),
    "gbdt": ("gbdt", PERNET),
    "logreg+dens": ("lr", PERNET + G_DENS),
    "gbdt+dens": ("gbdt", PERNET + G_DENS),
    "gbdt+design": ("gbdt", PERNET + G_DESIGN),
}
ALL_LABEL_MODELS = {"random", "size_sort", "best_single", "logreg", "gbdt"}
GBDT_PARAMS = dict(objective="binary", learning_rate=0.05, num_leaves=63, min_child_samples=200,
                   colsample_bytree=0.8, subsample=0.8, subsample_freq=1, reg_lambda=1.0, n_estimators=400, verbose=-1)


def choose_single(trdf, label, feats):
    """Pick feature + sign maximizing mean PR-AUC over the training rows' designs (>= MIN_POS_MACRO y_persist12
    positives in the training rows). trdf must contain training rows only."""
    best = (-1, None, 1)
    groups = [g for _, g in trdf.groupby("design")]
    keep = [g for g in groups if g.y_persist12.sum() >= MIN_POS_MACRO] or groups
    for f in feats:
        for sgn in (1, -1):
            aps = [average_precision_score(g[label].values, sgn * g[f].values) for g in keep if g[label].sum() > 0]
            if np.mean(aps) > best[0]:
                best = (np.mean(aps), f, sgn)
    return best


def fit_predict(kind, feats, df, tr, te, label, threads, seed=0):
    """tr/te: boolean masks. Returns (scores on te, info dict)."""
    y = df.loc[tr, label].values
    if kind == "feature":
        return df.loc[te, feats[0]].values.astype(float), {}
    if kind == "best_single":
        cols = list(dict.fromkeys(["design", "y_persist12", label] + feats))
        ap, f, sgn = choose_single(df.loc[tr, cols], label, feats)
        return sgn * df.loc[te, f].values.astype(float), {"feature": f, "sign": sgn, "train_macro_ap": round(ap, 4)}
    w = design_balanced_weights(df.loc[tr, "design"].values, y)
    if kind == "lr":
        sc = StandardScaler().fit(transform(df.loc[tr, feats].values, feats))
        Xtr = sc.transform(transform(df.loc[tr, feats].values, feats))
        m = LogisticRegression(C=1.0, max_iter=1000).fit(Xtr, y, sample_weight=w)
        return m.predict_proba(sc.transform(transform(df.loc[te, feats].values, feats)))[:, 1], {}
    if kind == "gbdt":
        m = lgb.LGBMClassifier(**GBDT_PARAMS, n_jobs=threads, random_state=seed)
        m.fit(df.loc[tr, feats].values, y, sample_weight=w)
        imp = dict(zip(feats, m.booster_.feature_importance("gain")))
        top = sorted(imp, key=imp.get, reverse=True)[:5]
        return m.predict_proba(df.loc[te, feats].values)[:, 1], {"top_gain": top}
    raise ValueError(kind)


def run_protocol(name, folds, df, threads, label_set):
    os.makedirs(f"{PRED}/{name}", exist_ok=True)
    rows, infos = [], []
    preds = {}
    pos12 = df.groupby("design").y_persist12.sum()
    for fold, tr_d, te_d in folds:
        tr = df.design.isin(tr_d).values if not isinstance(tr_d, np.ndarray) else tr_d
        te = df.design.isin(te_d).values if not isinstance(te_d, np.ndarray) else te_d
        for model, (kind, feats) in MODELS.items():
            for label in label_set:
                if label != LABELS[0] and model not in ALL_LABEL_MODELS:
                    continue
                t = time.time()
                if kind == "random":
                    s, info = np.zeros(te.sum()), {}
                else:
                    s, info = fit_predict(kind, feats, df, tr, te, label, threads)
                dt = time.time() - t
                sub = df.loc[te, ["design", "netIdx", label]].assign(score=s)
                preds.setdefault((model, label), []).append(sub)
                for d, g in sub.groupby("design"):
                    r = random_metrics(g[label]) if kind == "random" else rank_metrics(g[label], g.score)
                    rows.append({"protocol": name, "fold": fold, "design": d, "model": model, "label": label,
                                 "pos_p12": int(pos12[d]), **r})
                infos.append({"protocol": name, "fold": fold, "model": model, "label": label, "fit_s": round(dt, 1), **info})
                print(f"[{name}] {fold} {model:12s} {label:12s} {dt:6.1f}s {info}", flush=True)
    pooled = []
    for (model, label), parts in preds.items():
        allp = pd.concat(parts)
        allp.to_parquet(f"{PRED}/{name}/{model}__{label}.parquet", index=False)
        for grp, pref in (("ISPD-18", "ispd18"), ("ISPD-19", "ispd19"), ("all", "ispd")):
            g = allp[allp.design.str.startswith(pref)]
            if len(g) == 0:
                continue
            r = random_metrics(g[label]) if model == "random" else rank_metrics(g[label], g.score)
            pooled.append({"protocol": name, "model": model, "label": label, "group": grp, **r})
    pd.DataFrame(rows).to_csv(f"{OUT}/metrics_{name}.csv", index=False)
    pd.DataFrame(pooled).to_csv(f"{OUT}/pooled_{name}.csv", index=False)
    pd.DataFrame(infos).to_csv(f"{OUT}/fits_{name}.csv", index=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocols", default="lofo,x19to18,x18to19,within")
    ap.add_argument("--threads", type=int, default=16)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    df = load_nodes()
    print("loaded", df.shape, flush=True)
    for name in a.protocols.split(","):
        if name == "lofo":
            run_protocol(name, list(lofo_folds()), df, a.threads, LABELS)
        elif name == "x19to18":
            run_protocol(name, list(cross_contest_folds("ispd19", "ispd18")), df, a.threads, LABELS[:1])
        elif name == "x18to19":
            run_protocol(name, list(cross_contest_folds("ispd18", "ispd19")), df, a.threads, LABELS[:1])
        elif name == "within":  # secondary, optimistic: random 70/30 split of nets inside every design
            rng = np.random.default_rng(0)
            is_tr = rng.random(len(df)) < 0.7
            run_protocol(name, [("split70/30", is_tr, ~is_tr)], df, a.threads, LABELS[:1])


if __name__ == "__main__":
    main()
