"""Shared data, split and metric definitions for Phases 2-5 (one source of truth for all models)."""
import glob, json, os
import numpy as np, pandas as pd
from sklearn.metrics import average_precision_score

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(P, "data")

# Netlist families (results/dataset/netlist_families.md): whole families are held out together.
FAMILIES = {
    "F1": ["ispd18_test1", "ispd19_test1"],
    "F2": ["ispd18_test2", "ispd18_test3"],
    "F3": ["ispd18_test4", "ispd18_test5", "ispd19_test2"],
    "F4": ["ispd18_test6"],
    "F5": ["ispd18_test7", "ispd18_test8", "ispd18_test9", "ispd18_test10",
           "ispd19_test6", "ispd19_test7", "ispd19_test8", "ispd19_test9", "ispd19_test10"],
    "F6": ["ispd19_test3"],
    "F7": ["ispd19_test4"],
    "F8": ["ispd19_test5"],
}
FAMILY_OF = {d: f for f, ds in FAMILIES.items() for d in ds}
DESIGNS = sorted(FAMILY_OF)
LABELS = ["y_persist12", "y_persist", "y_any"]  # primary first
MIN_POS_MACRO = 100  # macro averages only over designs with >= this many y_persist12 positives

G_EST = ["est_vertices"]
G_GEOM = ["g_nstrips", "g_area", "g_bbox_w", "g_bbox_h", "g_bbox_area", "g_aspect", "g_nlayers", "g_minlayer",
          "g_maxlayer", "g_fill"] + [f"g_area_L{l}" for l in range(9)]
G_PINS = ["p_count", "p_bbox_w", "p_bbox_h", "p_hpwl", "p_bbox_area", "p_spread", "p_minlayer", "p_maxlayer",
          "p_acc_mean", "p_acc_min", "p_frac_L0"]
G_DENS = ["dens_deg", "dens_ovl_area", "dens_ovl_ratio"]
G_DESIGN = ["d_nlayers", "d_m2pitch_um", "d_contest19"]  # optional, off by default
G_SCHED = ["sched_batch_frac"]  # off by default; ablation only
PERNET = G_EST + G_GEOM + G_PINS  # default per-net feature set


def PCT(cols):
    """Names of the per-design percentile versions of cols (added by load_nodes(pct=True))."""
    return [c + "_pct" for c in cols]


# Phase 3 feature sets (raw values, per-design percentiles, or both; "+dens" adds the density group)
FEATSETS = {
    "raw": PERNET, "pct": PCT(PERNET), "both": PERNET + PCT(PERNET), "raw+estpct": PERNET + ["est_vertices_pct"],
    "raw+dens": PERNET + G_DENS, "pct+dens": PCT(PERNET + G_DENS), "both+dens": PERNET + G_DENS + PCT(PERNET + G_DENS),
}
# heavy-tailed nonnegative features get log1p before standardization (linear models / NNs)
LOG_FEATS = set(G_EST + ["g_nstrips", "g_area", "g_bbox_w", "g_bbox_h", "g_bbox_area", "g_aspect"]
                + [f"g_area_L{l}" for l in range(9)]
                + ["p_count", "p_bbox_w", "p_bbox_h", "p_hpwl", "p_bbox_area", "p_spread", "p_acc_mean", "p_acc_min"]
                + G_DENS)


def size_logit(est_pct, eps=1e-4):
    """Fixed size-sort score for the residual formulation: logit of the est_vertices percentile."""
    p = np.clip(np.asarray(est_pct, dtype=np.float64), eps, 1 - eps)
    return np.log(p / (1 - p))


def add_nbr(df, d=0):
    """Attach precomputed neighborhood statistics (scripts/nbr_features.py) in df row order."""
    z = pd.read_parquet(f"{DATA}/nbr_d{d}.parquet")
    assert (z.netIdx.values == df.netIdx.values).all() and (z.design.values == df.design.values).all()
    for c in z.columns[2:]:
        df[c] = z[c].values
    return df


def add_labels_extra(df):
    """Attach y_resolved (scripts/labels_extra.py) in df row order."""
    z = pd.read_parquet(f"{DATA}/labels_extra.parquet")
    assert (z.netIdx.values == df.netIdx.values).all() and (z.design.values == df.design.values).all()
    df["y_resolved"] = z.y_resolved.values
    return df


def load_nodes(designs=DESIGNS, pct=False):
    """pct=True adds <feature>_pct = percentile rank of the feature within its own design (ties averaged)."""
    out = []
    for d in designs:
        df = pd.read_parquet(f"{DATA}/{d}/nodes.parquet")
        m = json.load(open(f"{DATA}/{d}/meta_d0.json"))
        df["d_nlayers"] = len(m["tech"]["layers"])
        df["d_m2pitch_um"] = m["tech"]["m2_pitch_dbu"] / m["tech"]["dbu_per_um"]
        df["d_contest19"] = int(d.startswith("ispd19"))
        df["family"] = FAMILY_OF[d]
        if pct:
            cols = PERNET + G_DENS
            df[PCT(cols)] = df[cols].rank(pct=True).astype(np.float32).values
        out.append(df)
    return pd.concat(out, ignore_index=True)


def transform(X, cols):
    X = X.astype(np.float64).copy()
    for i, c in enumerate(cols):
        if c in LOG_FEATS:
            X[:, i] = np.log1p(np.maximum(X[:, i], 0))
    return X


def design_balanced_weights(design, y):
    """Each training design contributes equal total weight, split equally between its positives and negatives."""
    w = np.zeros(len(y))
    for d in np.unique(design):
        m = design == d
        pos = y[m].sum(); neg = m.sum() - pos
        if pos == 0 or neg == 0:
            w[m] = 1.0 / m.sum(); continue
        w[m & (y == 1)] = 0.5 / pos
        w[m & (y == 0)] = 0.5 / neg
    return w / w.mean()


# ---------------- splits ----------------
def lofo_folds(designs=DESIGNS):
    """Leave-one-family-out: (name, train designs, test designs)."""
    for f, ds in FAMILIES.items():
        test = [d for d in ds if d in designs]
        if test:
            yield f, [d for d in designs if FAMILY_OF[d] != f], test


def cross_contest_folds(train_contest, test_contest):
    """Train on one contest, test on the other; training excludes any design sharing a family with the test designs."""
    for f, ds in FAMILIES.items():
        test = [d for d in ds if d.startswith(test_contest)]
        if test:
            yield f, [d for d in DESIGNS if d.startswith(train_contest) and FAMILY_OF[d] != f], test


def protocol_folds(name):
    """lofo: mixed-contest training; lofo19 / lofo18: train only on that contest's other families;
    x19to18 / x18to19: cross-contest. ("within" is a row mask, built by the caller.)"""
    return {"lofo": lambda: list(lofo_folds()),
            "lofo19": lambda: list(cross_contest_folds("ispd19", "ispd19")),
            "lofo18": lambda: list(cross_contest_folds("ispd18", "ispd18")),
            "x19to18": lambda: list(cross_contest_folds("ispd19", "ispd18")),
            "x18to19": lambda: list(cross_contest_folds("ispd18", "ispd19"))}[name]()


def within_mask(n):
    """Phase 2 within-design split (seeded 70/30 over all nets in DESIGNS order)."""
    return np.random.default_rng(0).random(n) < 0.7


# ---------------- metrics ----------------
def _order(score, seed=0):
    tb = np.random.default_rng(seed).random(len(score))  # random tie-break, fixed seed
    return np.lexsort((tb, -np.asarray(score, dtype=np.float64)))


def top_by(score, m):
    """Indices of the m highest scores (same random tie-break as the metrics)."""
    return _order(score)[:max(0, min(len(score), int(m)))]


def rerank_pak(y, size_score, model_score, mult=2):
    """P@K when the model only re-orders size sort's top mult*K nets (K = #positives).
    Returns (P@K, ceiling = positives among the candidates / K, capped at 1)."""
    y = np.asarray(y).astype(int); k = int(y.sum())
    if k == 0:
        return np.nan, np.nan
    c = top_by(size_score, mult * k)
    ys = y[c][_order(np.asarray(model_score)[c])]
    return ys[:k].mean(), min(1.0, ys.sum() / k)


def rank_metrics(y, score):
    y = np.asarray(y).astype(int); n = len(y); npos = int(y.sum())
    r = {"n": n, "pos": npos, "base": npos / n if n else np.nan}
    if npos == 0:
        return r
    ys = y[_order(score)]
    cum = np.cumsum(ys)
    def at(k):
        k = max(1, min(n, int(round(k))))
        return cum[k - 1] / k, cum[k - 1] / npos
    r["P@K"], r["R@K"] = at(npos)
    r["lift@K"] = r["P@K"] / r["base"]
    for pct in (1, 5, 10):
        r[f"P@{pct}%"], r[f"R@{pct}%"] = at(n * pct / 100)
    r["PR-AUC"] = average_precision_score(y, score)
    return r


def random_metrics(y):
    """Expected metrics of a uniformly random ranking (exact expectations; PR-AUC ~ base rate)."""
    y = np.asarray(y).astype(int); n = len(y); npos = int(y.sum()); b = npos / n
    r = {"n": n, "pos": npos, "base": b}
    if npos == 0:
        return r
    r.update({"P@K": b, "R@K": b, "lift@K": 1.0, "PR-AUC": b})
    for pct in (1, 5, 10):
        r[f"P@{pct}%"] = b; r[f"R@{pct}%"] = pct / 100
    return r


METRIC_COLS = ["P@K", "R@K", "lift@K", "P@1%", "R@1%", "P@5%", "R@5%", "P@10%", "R@10%", "PR-AUC"]


def summarize(per_design, pooled_by_group):
    """per_design: DataFrame (design, label, model, metrics, pos_p12). Returns macro rows per group."""
    rows = []
    for grp, pref in (("ISPD-18", "ispd18"), ("ISPD-19", "ispd19"), ("all", "ispd")):
        S = per_design[per_design.design.str.startswith(pref) & (per_design.pos_p12 >= MIN_POS_MACRO)]
        if len(S):
            rows.append({"group": grp, "kind": f"macro ({S.design.nunique()} designs)", **S[METRIC_COLS].mean().to_dict()})
        if grp in pooled_by_group:
            rows.append({"group": grp, "kind": "pooled", **{k: pooled_by_group[grp].get(k, np.nan) for k in METRIC_COLS}})
    return pd.DataFrame(rows)


# ---------------- graph ----------------
def load_graph(df, d=0):
    """Global block-diagonal CSR (rows in df order) of the undirected same-layer overlap graph, both directions.
    Cached in data/graph_d<d>_csr.npz. Returns (rowptr int64 [N+1], col int32 [nnz])."""
    cache = f"{DATA}/graph_d{d}_csr.npz"
    key = np.array([len(df), int(df.netIdx.sum())])
    if os.path.exists(cache):
        z = np.load(cache)
        if (z["key"] == key).all():
            return z["rowptr"], z["col"]
    rows, cols = [], []
    for des, g in df.groupby("design", sort=False):
        off = g.index.values  # global row ids (df has a RangeIndex)
        lut = np.full(int(g.netIdx.max()) + 1, -1, np.int64); lut[g.netIdx.values] = off
        e = np.load(f"{DATA}/{des}/edges_d{d}.npz")
        u, v = e["u"].astype(np.int64), e["v"].astype(np.int64)
        ok = (u < len(lut)) & (v < len(lut))
        u, v = lut[u[ok]], lut[v[ok]]
        ok = (u >= 0) & (v >= 0)
        rows += [u[ok], v[ok]]; cols += [v[ok], u[ok]]
    r = np.concatenate(rows); c = np.concatenate(cols)
    o = np.argsort(r, kind="stable"); c = c[o].astype(np.int32)
    rowptr = np.zeros(len(df) + 1, np.int64)
    np.add.at(rowptr, r + 1, 1); rowptr = np.cumsum(rowptr)
    np.savez(cache, rowptr=rowptr, col=c, key=key)
    return rowptr, c


G_NBR = [f"nb{h}_{s}_{x}" for x in ("est_pct", "area_pct") for h in (1, 2) for s in ("mean", "max")] + \
        ["nb1_area_sum_ratio", "nb1_area_mean_ratio", "deg_pct"]


def load_graph_area(df, d=0):
    """Per-edge overlap area aligned with load_graph's col array (pitch^2). Cached in data/graph_d<d>_area.npy."""
    cache = f"{DATA}/graph_d{d}_area.npy"
    if os.path.exists(cache):
        return np.load(cache, mmap_mode="r")
    rowptr, col = load_graph(df, d)
    rows, cols, areas = [], [], []
    for des, g in df.groupby("design", sort=False):
        lut = np.full(int(g.netIdx.max()) + 1, -1, np.int64); lut[g.netIdx.values] = g.index.values
        e = np.load(f"{DATA}/{des}/edges_d{d}.npz")
        u, v, a = e["u"].astype(np.int64), e["v"].astype(np.int64), e["area"]
        ok = (u < len(lut)) & (v < len(lut)); u, v, a = lut[u[ok]], lut[v[ok]], a[ok]
        ok = (u >= 0) & (v >= 0)
        rows += [u[ok], v[ok]]; cols += [v[ok], u[ok]]; areas += [a[ok], a[ok]]
    r = np.concatenate(rows); o = np.argsort(r, kind="stable")
    assert (np.concatenate(cols)[o] == col).all(), "edge order mismatch"
    a = np.concatenate(areas)[o].astype(np.float32)
    np.save(cache, a)
    return a


def load_graph_topk(df, k, d=0):
    """Directed top-k graph: each row keeps its k neighbors with the largest overlap area. Returns (rowptr, col)."""
    cache = f"{DATA}/graph_d{d}_top{k}_csr.npz"
    if os.path.exists(cache):
        z = np.load(cache); return z["rowptr"], z["col"]
    import torch
    rowptr, col = load_graph(df, d); area = np.asarray(load_graph_area(df, d))
    deg = np.diff(rowptr)
    row = np.repeat(np.arange(len(deg)), deg)
    keep = np.zeros(len(col), bool)
    dev = "cuda:0"
    step = 100_000_000
    # per-row rank by descending area: sort chunks of whole rows on GPU by (row, -area)
    s = 0
    while s < len(col):
        e = min(len(col), s + step); e = int(rowptr[np.searchsorted(rowptr, e, side="right") - 1]) if e < len(col) else e
        if e <= s: e = int(rowptr[np.searchsorted(rowptr, s, side="right")])
        rr = torch.tensor(row[s:e], device=dev); aa = torch.tensor(area[s:e], device=dev)
        o = torch.argsort(-aa, stable=True); o = o[torch.argsort(rr[o], stable=True)]
        rank = torch.arange(e - s, device=dev) - (torch.tensor(rowptr[row[s:e]], device=dev)[o] - s)
        kk = torch.zeros(e - s, dtype=torch.bool, device=dev); kk[o[rank < k]] = True
        keep[s:e] = kk.cpu().numpy(); s = e
    nr = np.zeros(len(deg) + 1, np.int64); nr[1:] = np.cumsum(np.minimum(deg, k))
    nc = col[keep]
    assert len(nc) == nr[-1]
    np.savez(cache, rowptr=nr, col=nc)
    return nr, nc
