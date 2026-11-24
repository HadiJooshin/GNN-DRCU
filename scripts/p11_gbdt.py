#!/usr/bin/env python3
"""Phase 11 part B, online task: among the nets in the iteration-1 rip-up set, rank those that will still violate at
iteration 2 (y_in2, primary) or after the last iteration (y_unres, secondary). Population = nets with r_in1 == 1.

Same nested protocol as phase10_gbdt.py (lofo19; Optuna TPE, 24 trials, objective = family-macro P@K on the Phase 4
inner split of the training families, both directions; best trial retrained on all training families with 3 seeds).
Feature sets:
  pre        Phase 10's best pre-routing set (base + 1-hop neighbour statistics), retrained on this task = the reference
  route      pre + routing-time features (scripts/p11_routefeat.py) + their percentiles within the design's rip-up set
  routeonly  routing-time features only (+ percentiles)
  routecg    route + conflict-graph features (scripts/p11_conflict.py: who the net conflicts with, by edge type)
  routeonlycg  routeonly + conflict-graph features
Residual-over-size is not used here (the size prior of Phase 10 is for the all-nets task).
Usage: p11_gbdt.py --label y_in2 --feats route [--trials 24] [--threads 8] [--folds F1,..]
Writes data/preds/phase11/<label>/<fold>/gbdtT_<feats>_s<seed>.parquet + tuning json."""
import argparse, json, os, time
import numpy as np, pandas as pd, lightgbm as lgb, optuna
from p10lib import load, FEATS, inner_split
from nnlib import *

PRED = os.path.join(DATA, "preds", "phase11")
R_RAW = ["r_vio1", "r_nvio1", "r_vio1_pct", "r_wl0", "r_via0", "r_wl0_hpwl", "r_wl0_pct", "r_via0_pct", "r_nb_in1_n",
         "r_nb_in1_frac", "r_nb_in1_area", "r_nb_vio1_sum", "r_nb_vio1_max", "r_gc_util_mean", "r_gc_hot90",
         "r_gc_excess_mean", "r_gc_vio_mean"]
R_SETPCT = ["r_nvio1", "r_wl0", "r_via0", "r_wl0_hpwl", "r_nb_in1_n", "r_nb_in1_frac", "r_nb_in1_area", "r_nb_vio1_sum",
            "r_nb_vio1_max", "r_gc_util_mean", "r_gc_hot90", "r_gc_excess_mean", "r_gc_vio_mean"]
R_FEATS = R_RAW + [c + "_spct" for c in R_SETPCT] + ["r_set_frac"]
F19 = [f for f, _, _ in protocol_folds("lofo19")]
CG_RAW = ["cg_edges", "cg_edges_matched", "cg_short", "cg_space", "cg_onvia", "cg_poor", "cg_obs_frac", "cg_deg",
          "cg_deg_in1", "cg_p_vio_sum", "cg_p_vio_max", "cg_p_deg_mean", "cg_p_deg_max", "cg_p_size_max", "cg_p_size_mean",
          "cg_bigger_frac", "cg_wrong", "cg_ext", "cg_wrong_frac"]
CG_SETPCT = ["cg_edges", "cg_deg", "cg_p_vio_sum", "cg_p_vio_max"]
CG_FEATS = CG_RAW + [c + "_spct" for c in CG_SETPCT]


def load_task():
    """All ISPD-19 nets in the iteration-1 rip-up set with pre-routing and routing-time features (cached)."""
    cache = f"{PRED}/task.parquet"
    if os.path.exists(cache):
        return pd.read_parquet(cache)
    df = load(nbr=True, gc=False)
    df = df[df.design.str.startswith("ispd19")]
    parts = []
    for d, g in df.groupby("design", sort=False):
        r = pd.read_parquet(f"{DATA}/{d}/route11.parquet")
        assert (r.netIdx.values == g.netIdx.values).all()
        z = pd.concat([g.reset_index(drop=True), r.drop(columns="netIdx")], axis=1)
        z = z[z.r_in1 == 1].copy()
        z["r_set_frac"] = len(z) / len(g)
        for c in R_SETPCT:
            z[c + "_spct"] = z[c].rank(pct=True).astype(np.float32)
        parts.append(z)
    t = pd.concat(parts, ignore_index=True)
    os.makedirs(PRED, exist_ok=True)
    t.to_parquet(cache, index=False)
    return t


def add_cg(t):
    """conflict-graph features (scripts/p11_conflict.py) merged onto the task rows, + within-set percentiles"""
    parts = []
    for d, g in t.groupby("design", sort=False):
        c = pd.read_parquet(f"{DATA}/{d}/conflict11.parquet")
        z = g.merge(c, on="netIdx", how="left", validate="one_to_one")
        assert len(z) == len(g) and z.cg_edges.notna().all(), d
        for k in CG_SETPCT:
            z[k + "_spct"] = z[k].rank(pct=True).astype(np.float32)
        parts.append(z)
    return pd.concat(parts, ignore_index=True)


def fam_macro_pak(y, s, design, idx):
    r = pd.DataFrame({"d": design[idx], "y": y[idx], "s": s[idx]})
    per = {d: (rank_metrics(g.y.values, g.s.values).get("P@K", np.nan), g.y.sum()) for d, g in r.groupby("d")}
    keep = {d: v for d, v in per.items() if v[1] >= MIN_POS_MACRO} or per
    return float(pd.Series({d: v[0] for d, v in keep.items()}).groupby(lambda d: FAMILY_OF[d]).mean().mean())


def fit_score(X, y, w, tr, te, params, seed, threads):
    m = lgb.LGBMClassifier(**{**params, "verbose": -1}, n_jobs=threads, random_state=seed)
    m.fit(X[tr], y[tr], sample_weight=w)
    return m.predict(X[te], raw_score=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", default="y_in2"); ap.add_argument("--feats", required=True)
    ap.add_argument("--trials", type=int, default=24); ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--folds", default=""); ap.add_argument("--seeds", default="0,1,2")
    a = ap.parse_args()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    df = load_task()
    if "cg" in a.feats:
        df = add_cg(df)
    feats = {"pre": FEATS["base+nbr"], "route": FEATS["base+nbr"] + R_FEATS, "routeonly": R_FEATS,
             "routecg": FEATS["base+nbr"] + R_FEATS + CG_FEATS, "routeonlycg": R_FEATS + CG_FEATS}[a.feats]
    X = df[feats].values.astype(np.float32); y = df[a.label].values.astype(int)
    design = df.design.values; fam = df.family.values
    pos_by_fam = df.groupby("family")[a.label].sum().to_dict()
    seeds = list(map(int, a.seeds.split(",")))
    name = f"gbdtT_{a.feats}"
    for fold, tr_d, te_d in protocol_folds("lofo19"):
        if a.folds and fold not in a.folds.split(","):
            continue
        t0 = time.time()
        tr = np.isin(design, tr_d); tr_idx = np.flatnonzero(tr); te_idx = np.flatnonzero(np.isin(design, te_d))
        A_f, B_f = inner_split(sorted(set(fam[tr])), pos_by_fam)
        halves = [(np.flatnonzero(tr & np.isin(fam, p)), np.flatnonzero(tr & np.isin(fam, q))) for p, q in ((A_f, B_f), (B_f, A_f))]
        wts = [design_balanced_weights(design[ti], y[ti]) for ti, _ in halves]

        def objective(trial):
            p = dict(objective="binary", learning_rate=trial.suggest_float("learning_rate", 0.01, 0.2, log=True),
                     num_leaves=trial.suggest_int("num_leaves", 7, 255, log=True),
                     min_child_samples=trial.suggest_int("min_child_samples", 20, 3000, log=True),
                     colsample_bytree=trial.suggest_float("colsample_bytree", 0.3, 1.0),
                     subsample=trial.suggest_float("subsample", 0.5, 1.0), subsample_freq=1,
                     reg_lambda=trial.suggest_float("reg_lambda", 1e-3, 100, log=True),
                     n_estimators=trial.suggest_int("n_estimators", 50, 1200, log=True))
            sc = []
            for k, ((ti, vi), w) in enumerate(zip(halves, wts)):
                s = np.zeros(len(y)); s[vi] = fit_score(X, y, w, ti, vi, p, 0, a.threads)
                sc.append(fam_macro_pak(y, s, design, vi))
                trial.report(float(np.mean(sc)), k)
                if k == 0 and trial.should_prune():
                    raise optuna.TrialPruned()
            return float(np.mean(sc))

        study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=0),
                                    pruner=optuna.pruners.MedianPruner(n_startup_trials=8))
        study.optimize(objective, n_trials=a.trials)
        params = dict(objective="binary", subsample_freq=1, **study.best_params)
        w_all = design_balanced_weights(design[tr_idx], y[tr_idx])
        od = f"{PRED}/{a.label}/{fold}"; os.makedirs(od, exist_ok=True)
        imp = None
        for sd in seeds:
            m = lgb.LGBMClassifier(**{**params, "verbose": -1}, n_jobs=a.threads, random_state=sd)
            m.fit(X[tr_idx], y[tr_idx], sample_weight=w_all)
            s = m.predict(X[te_idx], raw_score=True)
            g = m.booster_.feature_importance("gain"); imp = g if imp is None else imp + g
            df.iloc[te_idx][["design", "netIdx", a.label]].assign(score=s.astype(np.float32)).to_parquet(
                f"{od}/{name}_s{sd}.parquet", index=False)
        trials = [{"n": t.number, "value": t.value, "state": str(t.state), **t.params} for t in study.trials]
        top = sorted(zip(feats, (imp / imp.sum()).tolist()), key=lambda x: -x[1])[:15]
        json.dump({"inner_split": [A_f, B_f], "best": study.best_params, "best_inner": study.best_value,
                   "trials": trials, "gain_top15": top}, open(f"{od}/{name}.tuning.json", "w"), indent=1, default=float)
        print(f"[{a.label}/{name}] {fold} best inner {study.best_value:.4f} {study.best_params} "
              f"top {[t[0] for t in top[:5]]} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
