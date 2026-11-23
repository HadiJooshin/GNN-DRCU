#!/usr/bin/env python3
"""Score Phase 10 trials that FAILED (GPU memory taken by a concurrent job) on the same inner split, on a free GPU.
Writes results/phase10/rerun_failed/<protocol>_<fold>_<model>.json. Nothing in data/preds is touched.
Usage: phase10_rerun_failed.py --protocol lofo19 --model sagew --fold F8 [--gpu 0]"""
import argparse, json, os
import numpy as np, optuna, torch
from p10lib import *
from phase10_nn import Ctx, fit_retry, suggest

ap = argparse.ArgumentParser()
for k in ("--protocol", "--model", "--fold"):
    ap.add_argument(k, required=True)
ap.add_argument("--gpu", type=int, default=0); a = ap.parse_args()
torch.set_num_threads(4)
j = json.load(open(f"{PRED10}/{a.protocol}/{a.fold}/{a.model}T.tuning.json"))
failed = [t for t in j["trials"] if "FAIL" in t["state"]]
C = Ctx(load(), a.model, torch.device(f"cuda:{a.gpu}"), a.protocol)
_, tr_d, _ = [f for f in protocol_folds(a.protocol) if f[0] == a.fold][0]
tr = np.isin(C.design, tr_d)
A_f, B_f = j["inner_split"]
halves = [(np.flatnonzero(tr & np.isin(C.fam, p)), np.flatnonzero(tr & np.isin(C.fam, q))) for p, q in ((A_f, B_f), (B_f, A_f))]
out = []
for t in failed:
    params = {k: v for k, v in t.items() if k not in ("n", "value", "state") and not k.startswith("fit")}
    cfg = suggest(optuna.trial.FixedTrial(params), a.model)
    sc = []
    for ti, vi in halves:
        s, info = fit_retry(C, cfg, ti, 0, vi, f"rerun {a.fold} trial {t['n']}")
        sc.append(fam_macro_pak(C.y, s, C.design, vi))
    out.append({"trial": t["n"], "cfg": cfg, "inner": float(np.mean(sc)), "halves": sc})
    print(f"trial {t['n']} inner {np.mean(sc):.4f} (selected {j['best_inner']:.4f})", flush=True)
res = {"protocol": a.protocol, "fold": a.fold, "model": a.model, "selected_inner": j["best_inner"], "reruns": out,
       "beats_selected": any(r["inner"] > j["best_inner"] for r in out)}
json.dump(res, open(f"{OUT10}/rerun_failed/{a.protocol}_{a.fold}_{a.model}.json", "w"), indent=1, default=float)
print("beats selected:", res["beats_selected"])
