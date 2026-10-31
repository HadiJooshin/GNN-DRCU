#!/usr/bin/env python3
"""Phase 3: per-net MLP (no graph), same protocols and labels as the baselines.

Usage: phase3_mlp.py --protocols lofo,lofo19 [--configs raw,pct,...] [--seeds 0,1,2] [--gpu 0]
Training: design-balanced sampling (each step draws a design uniformly, then a positive or a negative with
probability 1/2), BCE, AdamW + cosine decay, fixed step budget; the checkpoint with the best macro PR-AUC on a
5% random hold-out of the TRAINING nets is kept (test designs are never seen).
Writes data/preds/phase3/<protocol>/<fold>/mlp_<config>_s<seed>.parquet and results/phase3/fits/mlp__<protocol>.csv.
"""
import argparse, os, time
import numpy as np, pandas as pd
import torch, torch.nn as nn
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler
from nnlib import *

PRED = os.path.join(DATA, "preds", "phase3")
FITS = os.path.join(P, "results", "phase3", "fits")
LABEL = LABELS[0]
HP = dict(hidden=(256, 256, 128), dropout=0.1, lr=2e-3, wd=1e-4, steps=4000, batch=4096, eval_every=250, val_frac=0.05)


class MLP(nn.Module):
    def __init__(self, d_in, hidden, dropout):
        super().__init__()
        layers, d = [], d_in
        for h in hidden:
            layers += [nn.Linear(d, h), nn.GELU(), nn.Dropout(dropout)]
            d = h
        layers.append(nn.Linear(d, 1))
        self.net = nn.Sequential(*layers)

    def forward(self, x):
        return self.net(x).squeeze(-1)


def macro_ap(y, s, design):
    aps = [average_precision_score(y[m], s[m]) for d in np.unique(design) for m in [design == d] if y[m].sum() >= 20]
    return float(np.mean(aps)) if aps else float(average_precision_score(y, s))


def train_one(X, y, design, tr_idx, seed, dev):
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    val = rng.random(len(tr_idx)) < HP["val_frac"]
    fit_idx, val_idx = tr_idx[~val], tr_idx[val]
    # sampling groups: (design, label); a step picks a design uniformly, then a label with prob 1/2
    groups = [fit_idx[(design[fit_idx] == d) & (y[fit_idx] == c)] for d in np.unique(design[fit_idx]) for c in (0, 1)]
    groups = [g for g in groups if len(g)]
    flat = torch.tensor(np.concatenate(groups), device=dev)
    size = torch.tensor([len(g) for g in groups], device=dev)
    start = torch.cumsum(size, 0) - size
    Xg = torch.tensor(X, device=dev); Yg = torch.tensor(y, dtype=torch.float32, device=dev)
    model = MLP(X.shape[1], HP["hidden"], HP["dropout"]).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=HP["lr"], weight_decay=HP["wd"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, HP["steps"])
    gen = torch.Generator(device=dev); gen.manual_seed(seed)
    lossf = nn.BCEWithLogitsLoss()
    Xv = Xg[torch.tensor(val_idx, device=dev)]
    best = (-1, None, 0)
    for step in range(1, HP["steps"] + 1):
        model.train()
        g = torch.randint(len(groups), (HP["batch"],), device=dev, generator=gen)
        off = (torch.rand(HP["batch"], device=dev, generator=gen) * size[g]).long()
        b = flat[start[g] + off]
        loss = lossf(model(Xg[b]), Yg[b])
        opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step()
        if step % HP["eval_every"] == 0:
            model.eval()
            with torch.no_grad():
                sv = model(Xv).float().cpu().numpy()
            ap = macro_ap(y[val_idx], sv, design[val_idx])
            if ap > best[0]:
                best = (ap, {k: v.detach().clone() for k, v in model.state_dict().items()}, step)
    model.load_state_dict(best[1]); model.eval()
    return model, best[0], best[2]


def predict(model, X, idx, dev):
    out = []
    with torch.no_grad():
        for i in range(0, len(idx), 1 << 18):
            out.append(model(torch.tensor(X[idx[i:i + (1 << 18)]], device=dev)).float().cpu().numpy())
    return np.concatenate(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocols", default="lofo,lofo19,lofo18,x19to18,x18to19,within")
    ap.add_argument("--configs", default="raw,pct,both,raw+dens,pct+dens,both+dens")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--folds", default="")
    ap.add_argument("--gpu", type=int, default=0)
    a = ap.parse_args()
    torch.set_num_threads(2)
    dev = torch.device(f"cuda:{a.gpu}")
    os.makedirs(FITS, exist_ok=True)
    df = load_nodes(pct=True)
    y = df[LABEL].values.astype(np.int64); design = df.design.values
    for proto in a.protocols.split(","):
        folds = [("split70/30", within_mask(len(df)), None)] if proto == "within" else protocol_folds(proto)
        if a.folds:
            folds = [f for f in folds if f[0] in a.folds.split(",")]
        infos = []
        for fold, tr_d, te_d in folds:
            if proto == "within":
                tr, te = tr_d, ~tr_d
            else:
                tr, te = df.design.isin(tr_d).values, df.design.isin(te_d).values
            tr_idx, te_idx = np.flatnonzero(tr), np.flatnonzero(te)
            od = f"{PRED}/{proto}/{fold.replace('/', '_')}"; os.makedirs(od, exist_ok=True)
            for cfg in a.configs.split(","):
                feats = FEATSETS[cfg]
                Xall = transform(df[feats].values, feats)
                sc = StandardScaler().fit(Xall[tr_idx])
                X = sc.transform(Xall).astype(np.float32)
                for seed in map(int, a.seeds.split(",")):
                    t = time.time()
                    model, vap, vstep = train_one(X, y, design, tr_idx, seed, dev)
                    s = predict(model, X, te_idx, dev)
                    dt = time.time() - t
                    name = f"mlp_{cfg}_s{seed}"
                    df.iloc[te_idx][["design", "netIdx", LABEL]].assign(score=s).to_parquet(f"{od}/{name}.parquet", index=False)
                    infos.append({"protocol": proto, "fold": fold, "model": name, "fit_s": round(dt, 1),
                                  "val_macro_ap": round(vap, 4), "best_step": vstep, "n_train": len(tr_idx)})
                    print(f"[{proto}] {fold} {name:22s} {dt:6.1f}s val_ap={vap:.4f} step={vstep}", flush=True)
        pd.DataFrame(infos).to_csv(f"{FITS}/mlp__{proto}{'__' + a.folds.replace(',', '_') if a.folds else ''}.csv", index=False)


if __name__ == "__main__":
    main()
