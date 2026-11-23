#!/usr/bin/env python3
"""Phase 10: tuned GBDT controls (LightGBM), same nested protocol and trial budget as the neural models.

Per outer fold: Optuna TPE over the training families only. Objective = family-macro P@K on the Phase 4 inner split
(train on half A, score half B, and the reverse; mean). The best trial is retrained on all training families with
3 seeds and scored on the held-out family. Residual-over-size (init_score = size_logit) is a tuned choice.
Also writes the untuned Phase 4 GBDT on the new feature sets (attribution of the G-cell features).
Usage: phase10_gbdt.py --protocol lofo19 --feats base+nbr+gc --trials 24 [--threads 8] [--folds F1,..]
Writes data/preds/phase10/<protocol>/<fold>/{gbdtT_<feats>,gbdt_<feats>_res}_s<seed>.parquet + tuning json."""
import argparse, time
import numpy as np, pandas as pd, lightgbm as lgb, optuna
from p10lib import *
from phase2 import GBDT_PARAMS


def fit_score(X, y, w, base, tr, te, params, res, seed, threads):
    m = lgb.LGBMClassifier(**{**params, "verbose": -1}, n_jobs=threads, random_state=seed)
    m.fit(X[tr], y[tr], sample_weight=w, init_score=base[tr] if res else None)
    return m.predict(X[te], raw_score=True) + (base[te] if res else 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True); ap.add_argument("--feats", default="base+nbr+gc")
    ap.add_argument("--trials", type=int, default=24); ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--folds", default=""); ap.add_argument("--seeds", default="0,1,2")
    a = ap.parse_args()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    df = load(); feats = FEATS[a.feats]; tag = a.feats.replace("+", "_")
    X = df[feats].values.astype(np.float32); y = df[LABEL].values; design = df.design.values; fam = df.family.values
    base = size_logit(df.est_vertices_pct.values)
    pos_by_fam = df.groupby("family")[LABEL].sum().to_dict()
    folds = protocol_folds(a.protocol)
    if a.folds:
        folds = [f for f in folds if f[0] in a.folds.split(",")]
    seeds = list(map(int, a.seeds.split(",")))
    for fold, tr_d, te_d in folds:
        t0 = time.time()
        tr = np.isin(design, tr_d); te_idx = np.flatnonzero(np.isin(design, te_d)); tr_idx = np.flatnonzero(tr)
        # untuned reference on the same features (Phase 4 hyperparameters, residual)
        w_all = design_balanced_weights(design[tr_idx], y[tr_idx])
        for sd in seeds:
            s = np.zeros(len(y)); s[te_idx] = fit_score(X, y, w_all, base, tr_idx, te_idx, GBDT_PARAMS, True, sd, a.threads)
            save_pred(df, te_idx, s, a.protocol, fold, f"gbdt_{tag}_res", sd)
        A_f, B_f = inner_split(sorted(set(fam[tr])), pos_by_fam)
        halves = [(np.flatnonzero(tr & np.isin(fam, p)), np.flatnonzero(tr & np.isin(fam, q))) for p, q in ((A_f, B_f), (B_f, A_f))]
        wts = [design_balanced_weights(design[ti], y[ti]) for ti, _ in halves]

        def objective(trial):
            p = dict(objective="binary", learning_rate=trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
                     num_leaves=trial.suggest_int("num_leaves", 15, 255, log=True),
                     min_child_samples=trial.suggest_int("min_child_samples", 20, 3000, log=True),
                     colsample_bytree=trial.suggest_float("colsample_bytree", 0.3, 1.0),
                     subsample=trial.suggest_float("subsample", 0.5, 1.0), subsample_freq=1,
                     reg_lambda=trial.suggest_float("reg_lambda", 1e-3, 100, log=True),
                     n_estimators=trial.suggest_int("n_estimators", 100, 1200, log=True))
            res = trial.suggest_categorical("residual", [True, False])
            sc = []
            for k, ((ti, vi), w) in enumerate(zip(halves, wts)):
                s = np.zeros(len(y)); s[vi] = fit_score(X, y, w, base, ti, vi, p, res, 0, a.threads)
                sc.append(fam_macro_pak(y, s, design, vi))
                trial.report(float(np.mean(sc)), k)
                if k == 0 and trial.should_prune():
                    raise optuna.TrialPruned()
            return float(np.mean(sc))

        study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=0),
                                    pruner=optuna.pruners.MedianPruner(n_startup_trials=8))
        # trial 0 = the Phase 4 configuration, so tuning can only add
        study.enqueue_trial({k: GBDT_PARAMS[k] for k in ("learning_rate", "num_leaves", "min_child_samples",
                             "colsample_bytree", "subsample", "reg_lambda", "n_estimators")} | {"residual": True})
        study.optimize(objective, n_trials=a.trials)
        bp = dict(study.best_params); res = bp.pop("residual")
        params = dict(objective="binary", subsample_freq=1, **bp)
        for sd in seeds:
            s = np.zeros(len(y)); s[te_idx] = fit_score(X, y, w_all, base, tr_idx, te_idx, params, res, sd, a.threads)
            save_pred(df, te_idx, s, a.protocol, fold, f"gbdtT_{tag}", sd)
        trials = [{"n": t.number, "value": t.value, "state": str(t.state), **t.params} for t in study.trials]
        save_selection(a.protocol, fold, f"gbdtT_{tag}", {"inner_split": [A_f, B_f], "best": study.best_params,
                       "best_inner": study.best_value, "phase4_cfg_inner": study.trials[0].value, "trials": trials})
        print(f"[{a.protocol}/gbdtT_{tag}] {fold} best inner {study.best_value:.4f} (phase4 cfg {study.trials[0].value:.4f}) "
              f"{study.best_params} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
