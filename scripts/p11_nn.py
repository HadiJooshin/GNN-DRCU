#!/usr/bin/env python3
"""Phase 11 part B, online task, neural models: the Phase 10 architectures (phase10_nn.py, unchanged) on the
iteration-1 rip-up-set task of p11_gbdt.py.

Graph and message passing: the full guide-overlap graph of every ISPD-19 design (all nets, so a ripped-up net sees its
neighbours whether or not they were ripped up). Training seeds, early-stopping validation, tuning objective and test
scores: only nets in the rip-up set (r_in1 == 1). Label y_in2 (primary) or y_unres.
Inputs per net: Phase 4 base set + routing-time features (p11_routefeat.py; their within-set percentiles, 0 outside the
set) + r_in1 [+ G_NBR, tuned as in Phase 10]; log1p for heavy-tailed counts, standardized on the training set nodes.
Same nested protocol as Phase 10 (Optuna TPE, 24 completed/pruned trials, Phase 4 inner split, 3 seeds, retry on a
shared-GPU OOM). Usage: p11_nn.py --model gat --gpu 0 [--label y_in2] [--trials 24] [--folds F1,..] [--smoke]
Writes data/preds/phase11/<label>/<fold>/<model>T_route_s<seed>.parquet + tuning json."""
import argparse, gc, json, os, time
import numpy as np, pandas as pd, optuna, torch
import phase10_nn as N
from phase10_nn import Graph, fit, fit_retry, suggest
from p10lib import load, FEATS, inner_split
from nnlib import *
from p11_gbdt import R_RAW, R_SETPCT, PRED, fam_macro_pak

HEAVY = ["r_vio1", "r_nvio1", "r_wl0", "r_via0", "r_wl0_hpwl", "r_nb_in1_n", "r_nb_vio1_sum", "r_nb_vio1_max", "r_gc_vio_mean"]
LOG_FEATS.update(HEAVY)
R_IN = R_RAW + [c + "_spct" for c in R_SETPCT] + ["r_in1"]


class Ctx11:
    def __init__(self, full, model, dev, label):
        idx = np.flatnonzero(full.design.str.startswith("ispd19").values)
        r0, r1 = int(idx[0]), int(idx[-1]) + 1
        assert r1 - r0 == len(idx)
        df = full.iloc[r0:r1].reset_index(drop=True)
        parts = []
        for d, g in df.groupby("design", sort=False):
            r = pd.read_parquet(f"{DATA}/{d}/route11.parquet")
            assert (r.netIdx.values == g.netIdx.values).all()
            s = r.r_in1.values == 1
            for c in R_SETPCT:
                v = np.zeros(len(r), np.float32)
                v[s] = pd.Series(r[c].values[s]).rank(pct=True).values   # same as p11_gbdt (0 outside the set)
                r[c + "_spct"] = v
            parts.append(r.drop(columns="netIdx"))
        r = pd.concat(parts, ignore_index=True)
        for c in r.columns:
            df[c] = r[c].values
        self.df, self.model, self.dev = df, model, dev
        self.y = df[label].values.astype(np.int64); self.design = df.design.values; self.fam = df.family.values
        self.inset = df.r_in1.values == 1
        self.dcode = torch.tensor(pd.factorize(df.design)[0], device=dev)
        self.base = size_logit(df.est_vertices_pct.values)
        dz = df.design.values; cut = np.flatnonzero(dz[1:] != dz[:-1]) + 1
        self.blocks = list(zip(np.r_[0, cut].tolist(), np.r_[cut, len(dz)].tolist()))
        self.g = None if model == "mlp" else Graph(full, dev, need_area=model in ("sagew", "hopf"),
                                                   need_ef=model == "gat", rows=(r0, r1))
        base = FEATS["base"] + R_IN
        self.Xraw = {u: transform(df[base + (G_NBR if u else [])].values, base + (G_NBR if u else [])).astype(np.float32)
                     for u in (False, True)}
        for u in self.Xraw:
            np.nan_to_num(self.Xraw[u], copy=False, nan=0.0)


def claim(od, name):
    os.makedirs(od, exist_ok=True)
    if os.path.exists(f"{od}/{name}.tuning.json"):
        return None
    lock = f"{od}/{name}.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
        return lock
    except FileExistsError:
        try:
            os.kill(int(open(lock).read() or 0), 0); return None
        except (ProcessLookupError, ValueError):
            os.remove(lock); return claim(od, name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--label", default="y_in2")
    ap.add_argument("--trials", type=int, default=24); ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--folds", default=""); ap.add_argument("--seeds", default="0,1,2"); ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    torch.set_num_threads(3)
    dev = torch.device(f"cuda:{a.gpu}")
    C = Ctx11(load(nbr=True, gc=False), a.model, dev, a.label); df = C.df
    name = f"{a.model}T_route"
    pos_by_fam = df[C.inset].groupby("family")[a.label].sum().to_dict()
    folds = protocol_folds("lofo19")
    if a.folds:
        folds = [f for f in folds if f[0] in a.folds.split(",")]
    S = lambda ds: np.flatnonzero(np.isin(C.design, ds) & C.inset)
    if a.smoke:
        fold, tr_d, te_d = folds[0]
        t = optuna.trial.FixedTrial({"lr": 1e-3, "wd": 1e-4, "dropout": 0.1, "steps": 2000, "res": False, "nbr": True,
                                     "loss": "bce", "hidden": 128, "layers": 2, "norm": True, "jk": "cat", "fanout": 10})
        cfg = suggest(t, a.model); cfg["steps"] = 500
        tr, te = S(tr_d), S(te_d)
        s, info = fit(C, cfg, tr, 0, eval_idx=te)
        print("smoke", a.model, fold, info, "test famP@K", round(fam_macro_pak(C.y, s, C.design, te), 4),
              "GPU GB", round(torch.cuda.max_memory_allocated(dev) / 2**30, 1), flush=True)
        return
    seeds = list(map(int, a.seeds.split(",")))
    for fold, tr_d, te_d in folds:
        od = f"{PRED}/{a.label}/{fold}"
        lock = claim(od, name)
        if lock is None:
            continue
        t0 = time.time()
        tr_idx, te_idx = S(tr_d), S(te_d)
        trf = sorted(set(C.fam[tr_idx]))
        A_f, B_f = inner_split(trf, pos_by_fam)
        halves = [(S([d for d in tr_d if FAMILY_OF[d] in p]), S([d for d in tr_d if FAMILY_OF[d] in q]))
                  for p, q in ((A_f, B_f), (B_f, A_f))]

        def objective(trial):
            gc.collect(); torch.cuda.empty_cache()
            cfg = suggest(trial, a.model); sc = []
            for k, (ti, vi) in enumerate(halves):
                s, info = fit_retry(C, cfg, ti, 0, vi, f"{fold} trial {trial.number}")
                sc.append(fam_macro_pak(C.y, s, C.design, vi))
                trial.set_user_attr(f"fit{k}", info)
                trial.report(float(np.mean(sc)), k)
                if k == 0 and trial.should_prune():
                    raise optuna.TrialPruned()
            print(f"[{a.label}/{name}] {fold} trial {trial.number} inner {np.mean(sc):.4f} {cfg}", flush=True)
            return float(np.mean(sc))

        study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=0),
                                    pruner=optuna.pruners.MedianPruner(n_startup_trials=8))
        study.optimize(objective, n_trials=2 * a.trials, catch=(torch.cuda.OutOfMemoryError,),
                       callbacks=[optuna.study.MaxTrialsCallback(a.trials, states=(optuna.trial.TrialState.COMPLETE,
                                                                                     optuna.trial.TrialState.PRUNED))])
        best = study.best_trial
        cfg = suggest(optuna.trial.FixedTrial(best.params), a.model)
        fits = []
        for sd in seeds:
            s, info = fit_retry(C, cfg, tr_idx, sd, te_idx, f"final fit {fold} seed {sd}", tries=30, wait=300)
            df.iloc[te_idx][["design", "netIdx", a.label]].assign(score=s[te_idx].astype(np.float32)).to_parquet(
                f"{od}/{name}_s{sd}.parquet", index=False)
            fits.append(info)
        trials = [{"n": t.number, "value": t.value, "state": str(t.state), **t.params, **t.user_attrs} for t in study.trials]
        json.dump({"inner_split": [A_f, B_f], "best": best.params, "cfg": cfg, "best_inner": study.best_value,
                   "final_fits": fits, "trials": trials}, open(f"{od}/{name}.tuning.json", "w"), indent=1, default=float)
        os.remove(lock)
        print(f"[{a.label}/{name}] {fold} SELECTED inner {study.best_value:.4f} {cfg} final {fits} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
