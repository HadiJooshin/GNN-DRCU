#!/usr/bin/env python3
"""Phase 10 neural models, tuned with the same nested protocol and trial budget as the GBDT (phase10_gbdt.py).

Models (--model):
  mlp      per-net MLP (pre-norm residual blocks, no neighbor term)
  sage     h += drop(act(Ws n(h) + Wn mean_j n(h_j)))
  sagew    same, overlap-area-weighted mean (exact A_w at inference; sampled neighbors weighted by area in training)
  gcn      symmetric-normalized GCN block with self loop
  gat      GATv2 with edge features (log overlap area, log overlap/own guide area), 4 heads, self loop
  hopf     hop-token graph transformer (NAGphormer-style): tokens [X, M X, M^2 X, .. , W X, W^2 X ..] with
           M = D^-1 A, W = area-normalized A, precomputed exactly once per fit; a transformer over the tokens of each
           net; optional SGFormer-style global linear attention over all nets OF THE SAME DESIGN.
Shared options (tuned): hidden, depth, dropout, LayerNorm, jumping knowledge (last|cat), lr, weight decay, steps,
fanout, residual-over-size, loss (BCE | BCE + per-design pairwise ranking), neighbor stats as inputs.
Inputs: both+dens + G-cell features (raw + per-design percentiles) [+ G_NBR], log1p + standardized on training rows.
Training: design-balanced seeds (design uniform, then pos/neg 1/2); checkpoint = best macro AP on 5% of training nets.
Inference is exact (full neighborhoods). Selection per outer fold on the training families only (Phase 4 inner split,
both directions, family-macro P@K), Optuna TPE + median pruning; best config retrained on all training families with
3 seeds. Usage: phase10_nn.py --protocol lofo19 --model sage --trials 24 [--gpu 0] [--folds F1,..]"""
import argparse, gc, json, math, os, time
import numpy as np, pandas as pd, optuna
import torch, torch.nn as nn, torch.nn.functional as Fn
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler
from p10lib import *

VAL_FRAC, BATCH, HEADS, N_EVAL = 0.05, 1024, 4, 6   # validate N_EVAL times per fit


# ---------------- graph ----------------
class Graph:
    def __init__(self, df, dev, need_area, need_ef, rows=None):
        """df = the FULL node table (graph caches are keyed on it); rows = (r0, r1) contiguous design block to keep.
        Designs are disconnected, so the induced subgraph of whole designs is exact."""
        rowptr, col = load_graph(df)
        r0, r1 = rows or (0, len(df))
        e0, e1 = int(rowptr[r0]), int(rowptr[r1])
        rowptr = rowptr[r0:r1 + 1] - e0; col = col[e0:e1] - r0
        assert col.min() >= 0 and col.max() < r1 - r0, "edges leave the design block"
        full_df, df = df, df.iloc[r0:r1]
        self.dev, self.n = dev, len(rowptr) - 1
        self.rp = torch.tensor(rowptr, device=dev); self.col = torch.tensor(col, device=dev)
        self.deg = self.rp[1:] - self.rp[:-1]; self.degf = self.deg.float()
        self.dinv = (self.degf + 1).rsqrt()
        # contiguous design blocks (rows of one design); designs share no edges
        dz = df.design.values
        cut = np.flatnonzero(dz[1:] != dz[:-1]) + 1
        self.blocks = list(zip(np.r_[0, cut].tolist(), np.r_[cut, len(dz)].tolist()))
        self.area = self.ef = None
        if need_area or need_ef:
            area = torch.tensor(np.asarray(load_graph_area(full_df)[e0:e1]), device=dev)
            self.area = area
        if need_ef:
            ga = torch.tensor(df.g_area.values, dtype=torch.float32, device=dev)
            row = torch.repeat_interleave(torch.arange(self.n, device=dev), self.deg)
            self.ef = torch.stack([torch.log1p(self.area), torch.log1p(self.area / ga[row].clamp(min=1))], 1).half()
            self.ef_mu = self.ef.float().mean(0); self.ef_sd = self.ef.float().std(0) + 1e-6
            del row
        torch.cuda.empty_cache()

    def sample(self, nodes, f, gen):
        d = self.deg[nodes]
        r = torch.rand(len(nodes), f, device=nodes.device, generator=gen)
        pos = self.rp[nodes].unsqueeze(1) + (r * d.unsqueeze(1)).long()
        valid = (d > 0).unsqueeze(1).expand(-1, f)
        pos = torch.where(valid, pos, torch.zeros_like(pos))
        nb = torch.where(valid, self.col[pos].long(), nodes.unsqueeze(1).expand(-1, f))
        return nb, valid, pos

    def efeat(self, pos):
        return (self.ef[pos].float() - self.ef_mu) / self.ef_sd

    def sub(self, a, b):
        """Exact view of the induced subgraph of rows [a, b) (whole designs)."""
        return SubGraph(self, a, b)

    def chunks(self, max_edges=6_000_000):
        rpc = self.rp.cpu().numpy(); r0 = 0
        while r0 < self.n:
            r1 = min(self.n, max(r0 + 1, int(np.searchsorted(rpc, rpc[r0] + max_edges, side="right")) - 1))
            yield r0, r1, int(rpc[r0]), int(rpc[r1])
            r0 = r1


class SubGraph:
    """Rows [a, b) of a Graph (one or more whole designs) with local node ids; same interface as Graph for inference."""
    def __init__(self, g, a, b):
        e0, e1 = int(g.rp[a]), int(g.rp[b])
        self.n = b - a; self.dev = g.dev
        self.rp = g.rp[a:b + 1] - e0; self.col = g.col[e0:e1] - a
        self.deg = g.deg[a:b]; self.degf = g.degf[a:b]; self.dinv = g.dinv[a:b]
        self.A = torch.sparse_csr_tensor(self.rp.int(), self.col, torch.ones(e1 - e0, device=g.dev), size=(self.n, self.n))
        self.area = None if g.area is None else g.area[e0:e1]
        if self.area is not None:
            self.A_w = torch.sparse_csr_tensor(self.rp.int(), self.col, self.area, size=(self.n, self.n))
            self.wsum = (self.A_w @ torch.ones(self.n, 1, device=g.dev)).squeeze(1).clamp(min=1e-6)
        self.ef = None if g.ef is None else g.ef[e0:e1]
        if self.ef is not None:
            self.ef_mu, self.ef_sd = g.ef_mu, g.ef_sd

    efeat = Graph.efeat
    chunks = Graph.chunks

    def mean(self, h):
        return (self.A @ h) / self.degf.clamp(min=1).unsqueeze(1)

    def wmean(self, h):
        return (self.A_w @ h) / self.wsum.unsqueeze(1)


# ---------------- message-passing blocks ----------------
class Block(nn.Module):
    def __init__(self, kind, H, dropout, norm):
        super().__init__()
        self.kind = kind
        self.n = nn.LayerNorm(H) if norm else nn.Identity()
        self.ws = nn.Linear(H, H)
        if kind in ("sage", "sagew", "gat"):
            self.wn = nn.Linear(H, H, bias=False)
        if kind == "gat":
            self.we = nn.Linear(2, H, bias=False)
            self.att = nn.Parameter(torch.randn(HEADS, H // HEADS) * 0.1)
        self.drop = nn.Dropout(dropout)

    def msg_sampled(self, hs, hn, valid, i_self, i_nb, pos, g):
        """hs (n,H) normalized self; hn (n,f,H) normalized neighbors."""
        k = self.kind
        if k == "mlp":
            return self.ws(hs)
        v = valid.unsqueeze(-1).float()
        if k == "sage":
            return self.ws(hs) + self.wn((hn * v).sum(1) / v.sum(1).clamp(min=1))
        if k == "sagew":
            w = g.area[pos] * valid
            return self.ws(hs) + self.wn((hn * w.unsqueeze(-1)).sum(1) / w.sum(1, keepdim=True).clamp(min=1e-6))
        if k == "gcn":
            dt = g.dinv[i_self]
            m = (hn * g.dinv[i_nb].unsqueeze(-1) * v).sum(1) / v.sum(1).clamp(min=1)
            return self.ws(hs * (dt ** 2).unsqueeze(-1) + m * (g.degf[i_self] * dt).unsqueeze(-1))
        if k == "gat":
            n, f, H = hn.shape; dh = H // HEADS
            zs, zn = self.ws(hs), self.wn(hn)                                   # (n,H), (n,f,H)
            ze = self.we(g.efeat(pos))                                          # (n,f,H)
            e_nb = (Fn.leaky_relu(zs.unsqueeze(1) + zn + ze, 0.2).view(n, f, HEADS, dh) * self.att).sum(-1)
            e_self = (Fn.leaky_relu(zs + self.wn(hs), 0.2).view(n, HEADS, dh) * self.att).sum(-1)
            e_nb = e_nb.masked_fill(~valid.unsqueeze(-1), float("-inf"))
            a = torch.softmax(torch.cat([e_self.unsqueeze(1), e_nb], 1), 1)    # (n,f+1,HEADS)
            vals = torch.cat([self.wn(hs).unsqueeze(1), zn], 1).view(n, f + 1, HEADS, dh)
            return (a.unsqueeze(-1) * vals).sum(1).reshape(n, H)
        raise ValueError(k)

    @torch.no_grad()
    def msg_full(self, hs, g):
        k = self.kind
        if k == "mlp":
            return self.ws(hs)
        if k == "sage":
            return self.ws(hs) + self.wn(g.mean(hs))
        if k == "sagew":
            return self.ws(hs) + self.wn(g.wmean(hs))
        if k == "gcn":
            di = g.dinv.unsqueeze(1)
            return self.ws(hs * di ** 2 + di * (g.A @ (hs * di)))
        if k == "gat":
            N, H = hs.shape; dh = H // HEADS
            zs, zn = self.ws(hs), self.wn(hs)
            out = torch.empty(N, H, device=hs.device)
            for r0, r1, e0, e1 in g.chunks(max_edges=max(500_000, 6_000_000 * 128 // H)):
                cols = g.col[e0:e1].long()
                rows = torch.repeat_interleave(torch.arange(r1 - r0, device=hs.device), g.deg[r0:r1])
                ze = self.we(g.efeat(torch.arange(e0, e1, device=hs.device)))
                e_nb = (Fn.leaky_relu(zs[r0:r1][rows] + zn[cols] + ze, 0.2).view(-1, HEADS, dh) * self.att).sum(-1)
                e_self = (Fn.leaky_relu(zs[r0:r1] + zn[r0:r1], 0.2).view(-1, HEADS, dh) * self.att).sum(-1)
                mx = e_self.clone().scatter_reduce(0, rows.unsqueeze(1).expand(-1, HEADS), e_nb, "amax")
                w_s = torch.exp(e_self - mx); w_n = torch.exp(e_nb - mx[rows])
                den = w_s.clone().index_add_(0, rows, w_n)
                num = (w_s.unsqueeze(-1) * zn[r0:r1].view(-1, HEADS, dh)).index_add_(
                    0, rows, w_n.unsqueeze(-1) * zn[cols].view(-1, HEADS, dh))
                out[r0:r1] = (num / den.unsqueeze(-1)).reshape(-1, H)
            return out


class GNN(nn.Module):
    def __init__(self, kind, d_in, cfg):
        super().__init__()
        H = cfg["hidden"]; self.L = cfg["layers"]; self.kind = kind; self.jk = cfg["jk"]
        self.enc = nn.Sequential(nn.Linear(d_in, H), nn.GELU())
        self.blocks = nn.ModuleList([Block(kind, H, cfg["dropout"], cfg["norm"]) for _ in range(self.L)])
        hin = H * (self.L + 1) if self.jk == "cat" else H
        self.head = nn.Sequential(nn.LayerNorm(hin) if cfg["norm"] else nn.Identity(), nn.Linear(hin, H // 2), nn.GELU(),
                                  nn.Linear(H // 2, 1))

    def forward_sampled(self, X, seeds, g, fanout, gen):
        mp = self.kind != "mlp"
        ids, valids, poss = [seeds], [], []
        for _ in range(self.L if mp else 0):
            nb, v, p = g.sample(ids[-1], fanout, gen)
            ids.append(nb.reshape(-1)); valids.append(v); poss.append(p)
        hs = [self.enc(X[i]) for i in ids]
        outs = [hs[0]]
        for blk in self.blocks:
            new = []
            for k in range(len(hs) - 1 if mp else 1):
                h = hs[k]; hn = blk.n(h)
                if mp:
                    n = len(ids[k]); nbr = blk.n(hs[k + 1]).view(n, fanout, -1)
                    m = blk.msg_sampled(hn, nbr, valids[k], ids[k], ids[k + 1].view(n, fanout), poss[k], g)
                else:
                    m = blk.msg_sampled(hn, None, None, None, None, None, g)
                new.append(h + blk.drop(Fn.gelu(m)))
            hs = new
            outs.append(hs[0])
        z = torch.cat(outs, 1) if self.jk == "cat" else hs[0]
        return self.head(z).squeeze(-1)

    @torch.no_grad()
    def forward_full(self, X, g, idx=None):
        """Exact full-graph inference with O(N*H) memory: residual updates in place, and for jk=cat the head's first
        Linear (and its LayerNorm over the concatenation) is accumulated block by block instead of materializing
        the (N, (L+1)H) concatenation. Mathematically identical to head(cat(outs))."""
        h = self.enc(X)
        if self.jk != "cat":
            for blk in self.blocks:
                m = Fn.gelu(blk.msg_full(blk.n(h), g)); h += m; del m
            return self.head(h).squeeze(-1)
        ln, lin = self.head[0], self.head[1]; H = h.shape[1]; hin = lin.in_features
        has_ln = isinstance(ln, nn.LayerNorm)
        acc = torch.zeros(len(h), lin.out_features, device=h.device); s1 = torch.zeros(len(h), device=h.device)
        s2 = torch.zeros(len(h), device=h.device)

        def add(o, l):
            nonlocal acc
            W = lin.weight[:, l * H:(l + 1) * H]
            if has_ln:
                W = W * ln.weight[l * H:(l + 1) * H]
                s1.add_(o.sum(1)); s2.add_((o * o).sum(1))
            acc.addmm_(o, W.T)

        add(h, 0)
        for l, blk in enumerate(self.blocks, 1):
            m = Fn.gelu(blk.msg_full(blk.n(h), g)); h += m; del m
            add(h, l)
        if has_ln:
            mu = s1 / hin; rstd = (s2 / hin - mu * mu).clamp(min=0).add_(ln.eps).rsqrt()
            c = lin.weight @ ln.weight                     # sum_k W_jk gamma_k
            z = (acc - mu.unsqueeze(1) * c) * rstd.unsqueeze(1) + (lin.weight @ ln.bias + lin.bias)
        else:
            z = acc + lin.bias
        return self.head[3](self.head[2](z)).squeeze(-1)


# ---------------- hop-token transformer ----------------
def hop_tokens(X, g, hops, area):
    """(N, T, d) fp16 tokens: X, M X, .., M^hops X [, W X, .., W^hops X], computed one design at a time."""
    T = torch.empty(len(X), 1 + hops * (2 if area else 1), X.shape[1], dtype=torch.float16, device=X.device)
    for a, b in g.blocks:
        sg = g.sub(a, b); x = X[a:b]; T[a:b, 0] = x.half(); h = x; k = 1
        for _ in range(hops):
            h = sg.mean(h); T[a:b, k] = h.half(); k += 1
        if area:
            h = x
            for _ in range(hops):
                h = sg.wmean(h); T[a:b, k] = h.half(); k += 1
        del sg
    return T


class HopFormer(nn.Module):
    def __init__(self, d_in, ntok, cfg):
        super().__init__()
        H = cfg["hidden"]; self.glob = cfg["global"]
        self.proj = nn.Linear(d_in, H)
        self.pos = nn.Parameter(torch.zeros(1, ntok, H))
        layer = nn.TransformerEncoderLayer(H, HEADS, 2 * H, cfg["dropout"], activation="gelu", batch_first=True, norm_first=True)
        self.tf = nn.TransformerEncoder(layer, cfg["layers"], enable_nested_tensor=False)
        self.ro = nn.Linear(2 * H, 1)   # NAGphormer readout: attention of hop tokens w.r.t. the node token
        if self.glob:
            self.q = nn.Linear(H, H); self.k = nn.Linear(d_in, H); self.v = nn.Linear(d_in, H)
        hin = 3 * H if self.glob else 2 * H
        self.head = nn.Sequential(nn.LayerNorm(hin), nn.Linear(hin, H // 2), nn.GELU(), nn.Linear(H // 2, 1))

    def node_repr(self, T):
        z = self.tf(self.proj(T.float()) + self.pos)
        node, hop = z[:, :1], z[:, 1:]
        a = torch.softmax(self.ro(torch.cat([node.expand_as(hop), hop], -1)), 1)
        return torch.cat([node.squeeze(1), (a * hop).sum(1)], -1), node.squeeze(1)

    @staticmethod
    def phi(x):
        return Fn.elu(x) + 1

    def kv(self, Xd):
        """Linear-attention summary of a set of nets of one design: (H x H) and (H)."""
        if len(Xd) <= 65536:
            k = self.phi(self.k(Xd)); v = self.v(Xd)
            return k.T @ v / len(Xd), k.mean(0)
        M, ks = 0, 0   # whole design (exact inference): same sums, accumulated in chunks to bound memory
        for c in Xd.split(65536):
            k = self.phi(self.k(c)); M = M + k.T @ self.v(c); ks = ks + k.sum(0)
        return M / len(Xd), ks / len(Xd)

    def forward(self, T, dsg_of, KV):
        r, node = self.node_repr(T)
        if not self.glob:
            return self.head(r).squeeze(-1)
        q = self.phi(self.q(node))
        out = torch.empty_like(node)
        for d in torch.unique(dsg_of).tolist():
            m = dsg_of == d; M, ks = KV[d]
            out[m] = (q[m] @ M) / (q[m] @ ks).clamp(min=1e-6).unsqueeze(-1)
        return self.head(torch.cat([r, out], -1)).squeeze(-1)


# ---------------- training ----------------
def macro_ap(y, s, design):
    aps = [average_precision_score(y[m], s[m]) for d in np.unique(design) for m in [design == d] if y[m].sum() >= 20]
    return float(np.mean(aps)) if aps else float(average_precision_score(y, s))


def rank_loss(logit, yb, db):
    """Mean softplus(-(s_pos - s_neg)) over all pos/neg pairs of the same design in the batch."""
    tot, n = 0.0, 0
    for d in torch.unique(db):
        m = db == d; sp = logit[m & (yb > 0.5)]; sn = logit[m & (yb < 0.5)]
        if len(sp) and len(sn):
            tot = tot + Fn.softplus(-(sp.unsqueeze(1) - sn.unsqueeze(0))).sum(); n += len(sp) * len(sn)
    return tot / max(n, 1)


class Ctx:
    """Everything shared by the fits of one process."""
    def __init__(self, full, model, dev, protocol):
        ds = sorted({d for _, tr, te in protocol_folds(protocol) for d in tr + te})
        idx = np.flatnonzero(full.design.isin(ds).values)
        r0, r1 = int(idx[0]), int(idx[-1]) + 1
        assert r1 - r0 == len(idx), "protocol designs are not one contiguous block"
        df = full.iloc[r0:r1].reset_index(drop=True)
        self.df, self.model, self.dev = df, model, dev
        self.y = df[LABEL].values.astype(np.int64); self.design = df.design.values; self.fam = df.family.values
        self.dcode = torch.tensor(pd.factorize(df.design)[0], device=dev)
        self.base = size_logit(df.est_vertices_pct.values)
        dz = df.design.values; cut = np.flatnonzero(dz[1:] != dz[:-1]) + 1
        self.blocks = list(zip(np.r_[0, cut].tolist(), np.r_[cut, len(dz)].tolist()))
        self.g = None if model == "mlp" else Graph(full, dev, need_area=model in ("sagew", "hopf"),
                                                        need_ef=model == "gat", rows=(r0, r1))
        self.Xraw = {u: transform(df[FEATS["base+gc"] + (G_NBR if u else [])].values,
                                  FEATS["base+gc"] + (G_NBR if u else [])).astype(np.float32) for u in (False, True)}
        for u in self.Xraw:   # isolated nets (60) have no neighbor stats (NaN): 0 for the neural models
            np.nan_to_num(self.Xraw[u], copy=False, nan=0.0)


def fit(C, cfg, tr_idx, seed, eval_idx=None):
    """Train on tr_idx; returns scores for eval_idx (default: all nodes)."""
    t0 = time.time(); dev = C.dev; y, design = C.y, C.design
    rng = np.random.default_rng(seed); torch.manual_seed(seed)
    Xr = C.Xraw[cfg["nbr"]]
    sc = StandardScaler().fit(Xr[tr_idx])
    X = torch.tensor(sc.transform(Xr).astype(np.float32), device=dev)
    B = torch.tensor(C.base, dtype=torch.float32, device=dev) if cfg["res"] else torch.zeros(len(y), device=dev)
    val = rng.random(len(tr_idx)) < VAL_FRAC
    fit_idx, val_idx = tr_idx[~val], tr_idx[val]
    groups = [fit_idx[(design[fit_idx] == d) & (y[fit_idx] == c)] for d in np.unique(design[fit_idx]) for c in (0, 1)]
    groups = [x for x in groups if len(x)]
    flat = torch.tensor(np.concatenate(groups), device=dev)
    size = torch.tensor([len(x) for x in groups], device=dev); start = torch.cumsum(size, 0) - size
    Y = torch.tensor(y, dtype=torch.float32, device=dev)
    gen = torch.Generator(device=dev); gen.manual_seed(seed)
    if C.model == "hopf":
        T = hop_tokens(X, C.g, cfg["hops"], cfg["area_tok"])
        net = HopFormer(X.shape[1], T.shape[1], cfg).to(dev)
        dlist = torch.unique(C.dcode).tolist()
        dnodes = {d: torch.nonzero(C.dcode == d).squeeze(1) for d in dlist}

        def kv_all(sample):
            if not cfg["global"]:
                return None
            out = {}
            for d, ids in dnodes.items():
                if sample and len(ids) > 8192:
                    ids = ids[torch.randint(len(ids), (8192,), device=dev, generator=gen)]
                out[d] = net.kv(X[ids])
            return out

        def score(idx):
            net.eval(); out = []
            with torch.no_grad():
                KV = kv_all(False)
                for s in range(0, len(idx), 65536):
                    b = idx[s:s + 65536]
                    out.append(net(T[b], C.dcode[b], KV) + B[b])
            return torch.cat(out).cpu().numpy()

        def step_logit(seeds):
            return net(T[seeds], C.dcode[seeds], kv_all(True))
    else:
        net = GNN(C.model, X.shape[1], cfg).to(dev)

        def score(idx):
            """Exact full-neighborhood inference, one design block at a time, only for blocks that contain idx."""
            net.eval(); out = torch.zeros(len(y), device=dev)
            need = torch.zeros(len(y), dtype=torch.bool, device=dev); need[idx] = True
            for a, b in C.blocks:
                if need[a:b].any():
                    sg = C.g.sub(a, b) if C.g is not None else None
                    out[a:b] = net.forward_full(X[a:b], sg) + B[a:b]
                    del sg
            return out[idx].cpu().numpy()

        def step_logit(seeds):
            return net.forward_sampled(X, seeds, C.g, cfg.get("fanout", 1), gen)
    opt = torch.optim.AdamW(net.parameters(), lr=cfg["lr"], weight_decay=cfg["wd"])
    steps = cfg["steps"]; warm = min(200, steps // 10)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / warm) * 0.5 * (1 + math.cos(math.pi * s / steps)))
    vt = torch.tensor(val_idx, device=dev)
    best = (-1, None, 0); diverged = 0
    mb = 1   # micro-batches per step: doubled on OOM (gradient accumulation), so big configs train instead of failing
    for step in range(1, steps + 1):
        net.train()
        gi = torch.randint(len(groups), (BATCH,), device=dev, generator=gen)
        seeds = flat[start[gi] + (torch.rand(BATCH, device=dev, generator=gen) * size[gi]).long()]
        while True:
            try:
                opt.zero_grad(set_to_none=True); bad = False
                for part in seeds.chunk(mb):
                    logit = step_logit(part) + B[part]
                    loss = Fn.binary_cross_entropy_with_logits(logit, Y[part])
                    if cfg["loss"] == "rank":   # pairs are formed within a micro-batch
                        loss = loss + cfg["rank_w"] * rank_loss(logit, Y[part], C.dcode[part])
                    if not torch.isfinite(loss):
                        bad = True; break
                    (loss * (len(part) / len(seeds))).backward()
                break
            except torch.cuda.OutOfMemoryError:
                logit = loss = None; opt.zero_grad(set_to_none=True); gc.collect(); torch.cuda.empty_cache()
                if mb >= 64:
                    raise
                mb *= 2
        if bad:   # diverged: keep the best checkpoint so far
            diverged = step; break
        torch.nn.utils.clip_grad_norm_(net.parameters(), 5.0); opt.step(); sched.step()
        if step % (steps // N_EVAL) == 0 or step == steps:
            s = score(vt)
            ap = macro_ap(y[val_idx], s, design[val_idx]) if np.isfinite(s).all() else -1
            if ap < 0:
                diverged = step; break
            if ap > best[0]:
                best = (ap, {k: v.detach().clone() for k, v in net.state_dict().items()}, step)
    if best[1] is None:   # diverged before the first validation: score = constant (worst)
        del X, net, opt; torch.cuda.empty_cache()
        return np.full(len(y), -1e9, np.float32), {"val_ap": -1, "best_step": 0, "diverged": diverged,
                                                    "fit_s": round(time.time() - t0, 1)}
    net.load_state_dict(best[1])
    idx = torch.arange(len(y), device=dev) if eval_idx is None else torch.tensor(eval_idx, device=dev)
    s_out = np.zeros(len(y), np.float32); s_out[idx.cpu().numpy()] = score(idx)
    del X, net, opt
    if C.model == "hopf":
        del T
    torch.cuda.empty_cache()
    s_out = np.nan_to_num(s_out, nan=-1e9, posinf=-1e9, neginf=-1e9)
    return s_out, {"val_ap": round(best[0], 4), "best_step": best[2], "diverged": diverged, "microbatches": mb,
                   "fit_s": round(time.time() - t0, 1)}


def suggest(trial, model):
    c = dict(lr=trial.suggest_float("lr", 3e-4, 1e-2, log=True), wd=trial.suggest_float("wd", 1e-6, 1e-2, log=True),
             dropout=trial.suggest_float("dropout", 0.0, 0.5), steps=trial.suggest_categorical("steps", [1000, 2000, 4000, 6000]),
             res=trial.suggest_categorical("res", [True, False]), nbr=trial.suggest_categorical("nbr", [False, True]),
             loss=trial.suggest_categorical("loss", ["bce", "rank"]))
    c["rank_w"] = trial.suggest_float("rank_w", 0.1, 2.0, log=True) if c["loss"] == "rank" else 0.0
    if model == "hopf":
        c.update(hidden=trial.suggest_categorical("hidden", [64, 128, 256, 512]), layers=trial.suggest_int("layers", 1, 4),
                 hops=trial.suggest_int("hops", 2, 4), area_tok=trial.suggest_categorical("area_tok", [True, False]),
                 **{"global": trial.suggest_categorical("global", [False, True])})
    else:
        c.update(hidden=trial.suggest_categorical("hidden", [64, 128, 256, 512]),
                 layers=trial.suggest_int("layers", 1, 4), norm=trial.suggest_categorical("norm", [True, False]),
                 jk=trial.suggest_categorical("jk", ["last", "cat"]))
        if model != "mlp":
            c["fanout"] = trial.suggest_categorical("fanout", [5, 10, 15]) if c["layers"] < 3 else \
                trial.suggest_categorical("fanout3", [5, 8])
    return c


def claim(protocol, fold, name):
    """Atomically claim (protocol, fold, model). None if finished (tuning json exists) or held by a live process."""
    od = f"{PRED10}/{protocol}/{fold}"; os.makedirs(od, exist_ok=True)
    if os.path.exists(f"{od}/{name}.tuning.json"):
        return None
    lock = f"{od}/{name}.lock"
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode()); os.close(fd)
            return lock
        except FileExistsError:
            try:
                pid = int(open(lock).read() or 0)
                os.kill(pid, 0)          # holder alive
                return None
            except (ProcessLookupError, ValueError):
                os.remove(lock)          # stale lock from a dead process: take over
    return None


def fit_retry(C, cfg, idx, seed, eval_idx, what, tries=10, wait=120):
    """fit() on a shared GPU: another process (ours or another user's) can hold memory for a while. An OOM here is
    contention, not a property of the config, so wait and retry the same config instead of failing the trial."""
    for attempt in range(tries):
        try:
            return fit(C, cfg, idx, seed, eval_idx=eval_idx)
        except torch.cuda.OutOfMemoryError:
            gc.collect(); torch.cuda.empty_cache()
            print(f"OOM {what} attempt {attempt + 1}/{tries}, wait {wait}s", flush=True)
            if attempt == tries - 1:
                raise
            time.sleep(wait)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True); ap.add_argument("--model", required=True)
    ap.add_argument("--trials", type=int, default=24); ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--folds", default=""); ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--smoke", action="store_true", help="one tiny fit to check the code path")
    a = ap.parse_args()
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    torch.set_num_threads(4)
    dev = torch.device(f"cuda:{a.gpu}")
    C = Ctx(load(), a.model, dev, a.protocol); df = C.df
    name = f"{a.model}T"
    pos_by_fam = df.groupby("family")[LABEL].sum().to_dict()
    folds = protocol_folds(a.protocol)
    if a.folds:
        folds = [f for f in folds if f[0] in a.folds.split(",")]
    if a.smoke:
        fold, tr_d, te_d = folds[0]
        t = optuna.trial.FixedTrial({"lr": 1e-3, "wd": 1e-4, "dropout": 0.1, "steps": 2000, "res": True, "nbr": True,
                                     "loss": "rank", "rank_w": 0.5, "hidden": 128, "layers": 2, "norm": True, "jk": "cat",
                                     "fanout": 10, "hops": 3, "area_tok": True, "global": True})
        cfg = suggest(t, a.model); cfg["steps"] = 500
        tr = np.flatnonzero(np.isin(C.design, tr_d)); te = np.flatnonzero(np.isin(C.design, te_d))
        s, info = fit(C, cfg, tr, 0)
        print("smoke", a.model, fold, info, "test famP@K", round(fam_macro_pak(C.y, s, C.design, te), 4),
              "GPU GB", round(torch.cuda.max_memory_allocated(dev) / 2**30, 1), flush=True)
        return
    seeds = list(map(int, a.seeds.split(",")))
    for fold, tr_d, te_d in folds:
        lock = claim(a.protocol, fold, name)   # several workers share a model's folds; skip done or claimed folds
        if lock is None:
            continue
        t0 = time.time()
        tr = np.isin(C.design, tr_d); tr_idx = np.flatnonzero(tr); te_idx = np.flatnonzero(np.isin(C.design, te_d))
        A_f, B_f = inner_split(sorted(set(C.fam[tr])), pos_by_fam)
        halves = [(np.flatnonzero(tr & np.isin(C.fam, p)), np.flatnonzero(tr & np.isin(C.fam, q))) for p, q in ((A_f, B_f), (B_f, A_f))]

        def objective(trial):
            gc.collect(); torch.cuda.empty_cache()   # release tensors held by a previous failed (OOM) trial
            cfg = suggest(trial, a.model); sc = []
            for k, (ti, vi) in enumerate(halves):
                s, info = fit_retry(C, cfg, ti, 0, vi, f"{fold} trial {trial.number}")
                sc.append(fam_macro_pak(C.y, s, C.design, vi))
                trial.set_user_attr(f"fit{k}", info)
                trial.report(float(np.mean(sc)), k)
                if k == 0 and trial.should_prune():
                    raise optuna.TrialPruned()
            print(f"[{a.protocol}/{name}] {fold} trial {trial.number} inner {np.mean(sc):.4f} {cfg}", flush=True)
            return float(np.mean(sc))

        study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=0),
                                    pruner=optuna.pruners.MedianPruner(n_startup_trials=8))
        # budget = a.trials COMPLETE/PRUNED trials; a trial that still runs out of memory after fit_retry's waits counts
        # as FAIL and does not use the budget (hard cap 2x so a config space that never fits cannot loop forever)
        study.optimize(objective, n_trials=2 * a.trials, catch=(torch.cuda.OutOfMemoryError,),
                       callbacks=[optuna.study.MaxTrialsCallback(a.trials, states=(optuna.trial.TrialState.COMPLETE,
                                                                                     optuna.trial.TrialState.PRUNED))])
        best = study.best_trial
        cfg = suggest(optuna.trial.FixedTrial(best.params), a.model)
        fits = []
        for sd in seeds:
            s, info = fit_retry(C, cfg, tr_idx, sd, te_idx, f"final fit {fold} seed {sd}", tries=30, wait=300)
            save_pred(df, te_idx, s, a.protocol, fold, name, sd); fits.append(info)
        trials = [{"n": t.number, "value": t.value, "state": str(t.state), **t.params, **t.user_attrs} for t in study.trials]
        save_selection(a.protocol, fold, name, {"inner_split": [A_f, B_f], "best": best.params, "cfg": cfg,
                       "best_inner": study.best_value, "final_fits": fits, "trials": trials})
        os.remove(lock)
        print(f"[{a.protocol}/{name}] {fold} SELECTED inner {study.best_value:.4f} {cfg} final {fits} {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
