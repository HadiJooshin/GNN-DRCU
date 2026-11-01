#!/usr/bin/env python3
"""Phase 4: GNNs (GraphSAGE mean, GCN sym-normalized, GAT) and the matching MLP, plain or residual-over-size.

Architecture (identical for all kinds): encoder Linear(d_in,H)+GELU -> L layers -> head Linear(H,H/2)+GELU+Linear(H/2,1).
  mlp : h' = GELU(W_s h)                                   (no neighbor term; same depth and width as the GNN)
  sage: h' = GELU(W_s h + W_n mean_{j in N(i)} h_j)
  gcn : h' = GELU(W (h_i/d~_i + sum_j h_j / sqrt(d~_i d~_j)))      d~ = deg + 1 (self loop)
  gat : h' = GELU(concat_k sum_{j in N(i)+i} a^k_ij W^k h_j),  4 heads
Residual variant: logit = head(h) + size_logit(est_vertices_pct) (fixed, not learned) -> the model learns a correction.
Inputs: both+dens features (raw + per-design percentiles, incl. est_vertices_pct), log1p + standardized on training rows.
Training: design-balanced seed sampling (design uniform, then positive/negative 1/2), neighbor sampling with replacement
(fanout F per layer), BCE, AdamW + cosine; checkpoint = best macro AP on a 5% random hold-out of the training nets.
Inference: exact full-neighborhood aggregation (sparse matmul), no sampling.
Selection (per outer fold): the training families are split into two halves (greedy, balanced by positives); each sweep
config is trained on one half and scored on the other (family-macro P@K), both ways; the best mean is the SELECTED
config, trained on all training families with 3 seeds. Every config is also trained once (seed 0) on all training
families so a best-of-sweep (optimistic, picked on the test fold) number can be reported.
Usage: phase4_nn.py --protocol lofo19 --kind sage [--residual] [--gpu 0] [--folds F1,...]
"""
import argparse, itertools, json, os, time
import numpy as np, pandas as pd
import torch, torch.nn as nn, torch.nn.functional as Fn
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler
from nnlib import *

PRED = os.path.join(DATA, "preds", "phase4")
FITS = os.path.join(P, "results", "phase4", "fits")
LABEL = LABELS[0]
FEATS = FEATSETS["both+dens"]
FIXED = dict(hidden=128, dropout=0.1, wd=1e-4, steps=3000, batch=1024, fanout=10, eval_every=250, val_frac=0.05, heads=4)
SWEEP = [dict(layers=l, lr=lr) for l, lr in itertools.product((1, 2), (1e-3, 3e-3))]
# Phase 5 options for kind=sage (set from the command line): neighbor aggregation and how training samples neighbors.
#   agg: mean (Phase 4) | wmean (overlap-area-weighted mean) | max (elementwise max over neighbors)
#   sample: uniform (Phase 4) | weighted (prob. proportional to overlap area; unbiased for wmean) | all (top-k graphs)
OPT = dict(agg="mean", sample="uniform")


# ---------------- graph on GPU ----------------
class Graph:
    def __init__(self, rowptr, col, dev, area=None):
        self.rp = torch.tensor(rowptr, device=dev)
        self.col = torch.tensor(col, device=dev)  # int32
        self.deg = (self.rp[1:] - self.rp[:-1])
        self.degf = self.deg.float()
        self.dinv = (self.degf + 1).rsqrt()
        n = len(rowptr) - 1
        self.A = torch.sparse_csr_tensor(self.rp.int(), self.col, torch.ones(len(col), device=dev), size=(n, n))
        self.n = n
        if area is not None:
            a = torch.tensor(np.asarray(area), device=dev)
            self.A_w = torch.sparse_csr_tensor(self.rp.int(), self.col, a, size=(n, n))
            self.wsum = (self.A_w @ torch.ones(n, 1, device=dev)).squeeze(1)
            self.cum = torch.cumsum(a.double(), 0); del a

    def sample(self, nodes, f, gen):
        d = self.deg[nodes]
        if OPT["sample"] == "all":  # every neighbor (graphs with deg <= f)
            j = torch.arange(f, device=nodes.device).unsqueeze(0)
            valid = j < d.unsqueeze(1)
            pos = torch.where(valid, self.rp[nodes].unsqueeze(1) + j, torch.zeros_like(j))
            nb = self.col[pos].long()
            return torch.where(valid, nb, nodes.unsqueeze(1).expand(-1, f)), valid
        r = torch.rand(len(nodes), f, device=nodes.device, generator=gen)
        if OPT["sample"] == "weighted":
            lo_i = self.rp[nodes]; hi_i = self.rp[nodes + 1]
            lo = torch.where(lo_i > 0, self.cum[(lo_i - 1).clamp(min=0)], torch.zeros_like(lo_i, dtype=torch.float64))
            hi = torch.where(hi_i > 0, self.cum[(hi_i - 1).clamp(min=0)], torch.zeros_like(hi_i, dtype=torch.float64))
            u = lo.unsqueeze(1) + r.double() * (hi - lo).unsqueeze(1)
            pos = torch.searchsorted(self.cum, u.reshape(-1), right=True).view(len(nodes), f)
            pos = torch.minimum(torch.maximum(pos, lo_i.unsqueeze(1)), (hi_i - 1).clamp(min=0).unsqueeze(1))
        else:
            pos = self.rp[nodes].unsqueeze(1) + (r * d.unsqueeze(1)).long()
        valid = (d > 0).unsqueeze(1).expand(-1, f)
        pos = torch.where(valid, pos, torch.zeros_like(pos))
        nb = self.col[pos].long()
        return torch.where(valid, nb, nodes.unsqueeze(1).expand(-1, f)), valid

    def spmm(self, h):
        return self.A @ h

    @torch.no_grad()
    def segmax(self, h, max_edges=4_000_000):
        """out_i = max_{j in N(i)} h_j (0 for isolated nodes), chunked over rows."""
        N, H = h.shape; out = torch.zeros(N, H, device=h.device)
        rpc = self.rp.cpu().numpy(); r0 = 0
        while r0 < N:
            r1 = min(N, max(r0 + 1, int(np.searchsorted(rpc, rpc[r0] + max_edges, side="right")) - 1))
            e0, e1 = int(rpc[r0]), int(rpc[r1])
            if e1 > e0:
                rows = torch.repeat_interleave(torch.arange(r1 - r0, device=h.device), self.deg[r0:r1])
                m = torch.full((r1 - r0, H), float("-inf"), device=h.device)
                m = m.scatter_reduce(0, rows.unsqueeze(1).expand(-1, H), h[self.col[e0:e1].long()], "amax")
                out[r0:r1] = torch.where(torch.isinf(m), torch.zeros_like(m), m)
            r0 = r1
        return out


# ---------------- layers ----------------
class Layer(nn.Module):
    def __init__(self, kind, H, heads):
        super().__init__()
        self.kind, self.H, self.heads = kind, H, heads
        self.ws = nn.Linear(H, H)
        if kind == "sage":
            self.wn = nn.Linear(H, H, bias=False)
        if kind == "gat":
            self.att_s = nn.Parameter(torch.randn(heads, H // heads) * 0.1)
            self.att_n = nn.Parameter(torch.randn(heads, H // heads) * 0.1)

    # h_self (n,H); h_nb (n,f,H); valid (n,f); i_self (n,) node ids; i_nb (n,f)
    def sampled(self, h_self, h_nb, valid, i_self, i_nb, g):
        if self.kind == "mlp":
            return self.ws(h_self)
        v = valid.unsqueeze(-1).float()
        if self.kind == "sage":
            if OPT["agg"] == "max":
                agg = h_nb.masked_fill(~valid.unsqueeze(-1), float("-inf")).max(1).values
                agg = torch.where(torch.isinf(agg), torch.zeros_like(agg), agg)
            else:  # mean; for wmean the neighbors were drawn proportionally to overlap area
                agg = (h_nb * v).sum(1) / v.sum(1).clamp(min=1)
            return self.ws(h_self) + self.wn(agg)
        if self.kind == "gcn":
            dt_i = g.dinv[i_self]
            m = (h_nb * g.dinv[i_nb].unsqueeze(-1) * v).sum(1) / v.sum(1).clamp(min=1)  # mean_s h_j/sqrt(d~_j)
            agg = h_self * (dt_i ** 2).unsqueeze(-1) + m * (g.degf[i_self] * dt_i).unsqueeze(-1)
            return self.ws(agg)
        if self.kind == "gat":
            n, f, H = h_nb.shape; k, dh = self.heads, H // self.heads
            zs = self.ws(h_self).view(n, k, dh); zn = self.ws(h_nb).view(n, f, k, dh)
            es = (zs * self.att_s).sum(-1)                                   # (n,k)
            e_self = Fn.leaky_relu(es + (zs * self.att_n).sum(-1), 0.2)      # (n,k)
            e_nb = Fn.leaky_relu(es.unsqueeze(1) + (zn * self.att_n).sum(-1), 0.2)  # (n,f,k)
            e_nb = e_nb.masked_fill(~valid.unsqueeze(-1), float("-inf"))
            a = torch.softmax(torch.cat([e_self.unsqueeze(1), e_nb], 1), 1)  # (n,f+1,k)
            out = (a[:, :1].unsqueeze(-1) * zs.unsqueeze(1)).sum(1) + (a[:, 1:].unsqueeze(-1) * zn).sum(1)
            return out.reshape(n, H)
        raise ValueError(self.kind)

    @torch.no_grad()
    def full(self, h, g):
        if self.kind == "mlp":
            return self.ws(h)
        if self.kind == "sage":
            if OPT["agg"] == "wmean":
                return self.ws(h) + self.wn((g.A_w @ h) / g.wsum.clamp(min=1e-6).unsqueeze(1))
            if OPT["agg"] == "max":
                return self.ws(h) + self.wn(g.segmax(h))
            return self.ws(h) + self.wn(g.spmm(h) / g.degf.clamp(min=1).unsqueeze(1))
        if self.kind == "gcn":
            di = g.dinv.unsqueeze(1)
            return self.ws(h * di ** 2 + di * g.spmm(h * di))
        if self.kind == "gat":
            return self._gat_full(h, g)

    @torch.no_grad()
    def _gat_full(self, h, g, max_edges=8_000_000):
        N, H = h.shape; k, dh = self.heads, H // self.heads
        z = self.ws(h).view(N, k, dh)
        es = (z * self.att_s).sum(-1); en = (z * self.att_n).sum(-1)       # (N,k)
        out = torch.empty(N, k, dh, device=h.device)
        rp = g.rp; r0 = 0
        rpc = rp.cpu().numpy()
        while r0 < N:
            r1 = int(np.searchsorted(rpc, rpc[r0] + max_edges, side="right")) - 1
            r1 = max(r1, r0 + 1); r1 = min(r1, N)
            e0, e1 = int(rpc[r0]), int(rpc[r1])
            cols = g.col[e0:e1].long()
            rows = torch.repeat_interleave(torch.arange(r0, r1, device=h.device), g.deg[r0:r1]) - r0
            nr = r1 - r0
            e_self = Fn.leaky_relu(es[r0:r1] + en[r0:r1], 0.2)                   # (nr,k)
            e_nb = Fn.leaky_relu(es[r0:r1][rows] + en[cols], 0.2)               # (E,k)
            mx = e_self.clone().scatter_reduce(0, rows.unsqueeze(1).expand(-1, k), e_nb, "amax")
            w_self = torch.exp(e_self - mx); w_nb = torch.exp(e_nb - mx[rows])
            den = w_self.clone().index_add_(0, rows, w_nb)
            num = (w_self.unsqueeze(-1) * z[r0:r1]).index_add_(0, rows, w_nb.unsqueeze(-1) * z[cols])
            out[r0:r1] = num / den.unsqueeze(-1)
            r0 = r1
        return out.reshape(N, H)


class Net(nn.Module):
    def __init__(self, kind, d_in, layers, H, dropout, heads):
        super().__init__()
        self.kind, self.L = kind, layers
        self.enc = nn.Sequential(nn.Linear(d_in, H), nn.GELU())
        self.layers = nn.ModuleList([Layer(kind, H, heads) for _ in range(layers)])
        self.drop = nn.Dropout(dropout)
        self.head = nn.Sequential(nn.Linear(H, H // 2), nn.GELU(), nn.Linear(H // 2, 1))

    def forward_sampled(self, X, seeds, g, fanout, gen):
        depth = 0 if self.kind == "mlp" else self.L
        ids, valids = [seeds], []
        for _ in range(depth):
            nb, v = g.sample(ids[-1], fanout, gen)
            ids.append(nb.reshape(-1)); valids.append(v)
        hs = [self.enc(X[i]) for i in ids]
        for l, layer in enumerate(self.layers):
            new = []
            for k in range(len(hs) - 1 if depth else 1):
                if depth:
                    n = len(ids[k]); f = fanout
                    h = layer.sampled(hs[k], hs[k + 1].view(n, f, -1), valids[k], ids[k], ids[k + 1].view(n, f), g)
                else:
                    h = layer.sampled(hs[k], None, None, None, None, g)
                new.append(self.drop(Fn.gelu(h)))
            hs = new
        return self.head(hs[0]).squeeze(-1)

    @torch.no_grad()
    def forward_full(self, X, g):
        h = self.enc(X)
        for layer in self.layers:
            h = Fn.gelu(layer.full(h, g))
        return self.head(h).squeeze(-1)


# ---------------- training ----------------
def macro_ap(y, s, design):
    aps = [average_precision_score(y[m], s[m]) for d in np.unique(design) for m in [design == d] if y[m].sum() >= 20]
    return float(np.mean(aps)) if aps else float(average_precision_score(y, s))


def fam_macro_pak(y, s, design, idx):
    """Family-macro P@K over designs (>= MIN_POS_MACRO positives, else all) among rows idx."""
    r = pd.DataFrame({"d": design[idx], "y": y[idx], "s": s[idx]})
    per = {d: (rank_metrics(g.y.values, g.s.values).get("P@K", np.nan), g.y.sum()) for d, g in r.groupby("d")}
    keep = {d: v for d, v in per.items() if v[1] >= MIN_POS_MACRO} or per
    fam = pd.Series({d: v[0] for d, v in keep.items()}).groupby(lambda d: FAMILY_OF[d]).mean()
    return float(fam.mean())


def fit(kind, residual, cfg, Xraw, y, design, base, tr_idx, g, dev, seed):
    """Returns (scores for all nodes, info)."""
    t = time.time()
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    sc = StandardScaler().fit(Xraw[tr_idx])
    X = torch.tensor(sc.transform(Xraw).astype(np.float32), device=dev)
    B = torch.tensor(base, dtype=torch.float32, device=dev) if residual else torch.zeros(len(y), device=dev)
    val = rng.random(len(tr_idx)) < FIXED["val_frac"]
    fit_idx, val_idx = tr_idx[~val], tr_idx[val]
    groups = [fit_idx[(design[fit_idx] == d) & (y[fit_idx] == c)] for d in np.unique(design[fit_idx]) for c in (0, 1)]
    groups = [x for x in groups if len(x)]
    flat = torch.tensor(np.concatenate(groups), device=dev)
    size = torch.tensor([len(x) for x in groups], device=dev); start = torch.cumsum(size, 0) - size
    Y = torch.tensor(y, dtype=torch.float32, device=dev)
    model = Net(kind, X.shape[1], cfg["layers"], FIXED["hidden"], FIXED["dropout"], FIXED["heads"]).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=FIXED["wd"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, FIXED["steps"])
    gen = torch.Generator(device=dev); gen.manual_seed(seed)
    best = (-1, None, 0)
    for step in range(1, FIXED["steps"] + 1):
        model.train()
        gi = torch.randint(len(groups), (FIXED["batch"],), device=dev, generator=gen)
        seeds = flat[start[gi] + (torch.rand(FIXED["batch"], device=dev, generator=gen) * size[gi]).long()]
        logit = model.forward_sampled(X, seeds, g, FIXED["fanout"], gen) + B[seeds]
        loss = Fn.binary_cross_entropy_with_logits(logit, Y[seeds])
        opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step()
        if step % FIXED["eval_every"] == 0:
            model.eval()
            s = (model.forward_full(X, g) + B).cpu().numpy()
            ap = macro_ap(y[val_idx], s[val_idx], design[val_idx])
            if ap > best[0]:
                best = (ap, {k: v.detach().clone() for k, v in model.state_dict().items()}, step)
    model.load_state_dict(best[1]); model.eval()
    s = (model.forward_full(X, g) + B).cpu().numpy()
    del X; torch.cuda.empty_cache()
    return s, {"val_ap": round(best[0], 4), "best_step": best[2], "fit_s": round(time.time() - t, 1)}


def inner_split(families, pos_by_fam):
    """Two halves of the training families, greedy by positives (largest first to the lighter half)."""
    a, b, pa, pb = [], [], 0, 0
    for f in sorted(families, key=lambda f: -pos_by_fam[f]):
        if pa <= pb:
            a.append(f); pa += pos_by_fam[f]
        else:
            b.append(f); pb += pos_by_fam[f]
    return a, b


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True); ap.add_argument("--kind", required=True)
    ap.add_argument("--residual", action="store_true"); ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--folds", default=""); ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--steps", type=int, default=0)
    ap.add_argument("--agg", default="mean", choices=["mean", "wmean", "max"])
    ap.add_argument("--topk", type=int, default=0, help="use the directed top-k-by-overlap-area graph (all k neighbors)")
    ap.add_argument("--layers", type=int, default=0, help="fix depth; then only lr is swept")
    ap.add_argument("--label", default=LABELS[0])
    ap.add_argument("--pred-root", default=PRED)
    ap.add_argument("--name", default="")
    ap.add_argument("--use-selection", default="", help="pred root whose <name>.selection.json gives the config (no inner sweep)")
    a = ap.parse_args()
    global LABEL, SWEEP, FITS
    LABEL = a.label
    if a.pred_root != PRED:
        FITS = os.path.join(P, "results", "phase5", "fits")
    if a.steps:
        FIXED["steps"] = a.steps
    if a.layers:
        SWEEP = [dict(layers=a.layers, lr=lr) for lr in (1e-3, 3e-3)]
    OPT["agg"] = a.agg
    OPT["sample"] = "all" if a.topk else ("weighted" if a.agg == "wmean" else "uniform")
    if a.topk:
        FIXED["fanout"] = a.topk
    torch.set_num_threads(2)
    dev = torch.device(f"cuda:{a.gpu}")
    name = a.name or a.kind + ("_res" if a.residual else "")
    base_name = a.kind + ("_res" if a.residual else "")
    os.makedirs(FITS, exist_ok=True)
    df = load_nodes(pct=True)
    if LABEL == "y_resolved":
        df = add_labels_extra(df)
    if a.topk:
        rowptr, col = load_graph_topk(df, a.topk); g = Graph(rowptr, col, dev)
    else:
        rowptr, col = load_graph(df)
        g = Graph(rowptr, col, dev, area=load_graph_area(df) if a.agg == "wmean" else None)
    Xraw = transform(df[FEATS].values, FEATS)
    y = df[LABEL].values.astype(np.int64); design = df.design.values; fam = df.family.values
    base = size_logit(df.est_vertices_pct.values)
    pos_by_fam = df.groupby("family")[LABEL].sum().to_dict()
    folds = protocol_folds(a.protocol)
    if a.folds:
        folds = [f for f in folds if f[0] in a.folds.split(",")]
    seeds = list(map(int, a.seeds.split(",")))
    log = []
    for fold, tr_d, te_d in folds:
        tr = np.isin(design, tr_d); te = np.isin(design, te_d)
        od = f"{a.pred_root}/{a.protocol}/{fold}"; os.makedirs(od, exist_ok=True)
        if a.use_selection:  # reuse the config chosen (on training families only) in an earlier run
            prev = json.load(open(f"{a.use_selection}/{a.protocol}/{fold}/{base_name}.selection.json"))
            cfg = prev["sweep"][prev["selected"]]
            for sd in seeds:
                s, info = fit(a.kind, a.residual, cfg, Xraw, y, design, base, np.flatnonzero(tr), g, dev, seed=sd)
                te_idx = np.flatnonzero(te)
                df.iloc[te_idx][["design", "netIdx", LABEL]].assign(score=s[te_idx]).to_parquet(f"{od}/{name}_c0_s{sd}.parquet", index=False)
                log.append({"protocol": a.protocol, "fold": fold, "model": name, "cfg": 0, "seed": sd, **cfg, **info, "selected": True})
                print(f"[{a.protocol}/{name}/{LABEL}] {fold} reused cfg {cfg} seed{sd} {info}", flush=True)
            with open(f"{od}/{name}.selection.json", "w") as fh:
                json.dump({"reused_from": a.use_selection, "selected": 0, "sweep": [cfg], "fixed": FIXED, "opt": OPT}, fh)
            pd.DataFrame(log).to_csv(f"{FITS}/{name}__{a.protocol}__{LABEL}.csv", index=False)
            continue
        tr_f = sorted(set(fam[tr]))
        A_f, B_f = inner_split(tr_f, pos_by_fam)
        inner = []
        for ci, cfg in enumerate(SWEEP):
            scores = []
            for trf, vaf in ((A_f, B_f), (B_f, A_f)):
                ti = np.flatnonzero(tr & np.isin(fam, trf)); vi = np.flatnonzero(tr & np.isin(fam, vaf))
                s, info = fit(a.kind, a.residual, cfg, Xraw, y, design, base, ti, g, dev, seed=0)
                scores.append(fam_macro_pak(y, s, design, vi))
                print(f"[{a.protocol}/{name}] {fold} inner cfg{ci} {cfg} train {trf} val {vaf}: famP@K {scores[-1]:.4f} {info}", flush=True)
            inner.append(float(np.mean(scores)))
        sel = int(np.argmax(inner))
        te_idx = np.flatnonzero(te)
        runs = [(ci, 0) for ci in range(len(SWEEP))] + [(sel, sd) for sd in seeds if sd != 0]
        for ci, sd in runs:
            s, info = fit(a.kind, a.residual, SWEEP[ci], Xraw, y, design, base, np.flatnonzero(tr), g, dev, seed=sd)
            df.iloc[te_idx][["design", "netIdx", LABEL]].assign(score=s[te_idx]).to_parquet(f"{od}/{name}_c{ci}_s{sd}.parquet", index=False)
            log.append({"protocol": a.protocol, "fold": fold, "model": name, "cfg": ci, "seed": sd, **SWEEP[ci], **info,
                        "selected": ci == sel, "inner_score": round(inner[ci], 4)})
            print(f"[{a.protocol}/{name}] {fold} outer cfg{ci} seed{sd} {info}", flush=True)
        with open(f"{od}/{name}.selection.json", "w") as fh:
            json.dump({"inner_split": [A_f, B_f], "inner_scores": inner, "selected": sel, "sweep": SWEEP, "fixed": FIXED, "opt": OPT}, fh)
        pd.DataFrame(log).to_csv(f"{FITS}/{name}__{a.protocol}{'__' + LABEL if LABEL != LABELS[0] else ''}{'__' + a.folds.replace(',', '_') if a.folds else ''}.csv", index=False)


if __name__ == "__main__":
    main()
