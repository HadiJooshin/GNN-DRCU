#!/usr/bin/env python3
"""Phase 6 inputs for one design: top-K net lists and guide-based hist-cost warm-start maps.

Predictors (K = number of y_persist12 positives in the design):
  a = oracle (true y_persist12), b = size sort (top-K by est_vertices), c = model (GBDT + nbr stats, residual,
  lofo19 held-out predictions, mean of the 3 seeds' raw scores).
Net weights for the guide maps: a = 1; b = est_vertices percentile within the design; c = model-score percentile.
Map (-histWarmStartFile format, wires only): usage(point) = UNIT * sum of the weights of the top-K nets whose
iteration-0 guides cover the point (each net counted once per point). UNIT = 0.01 = the hist usage one recorded
violation carries during RRR (addHistCost adds 1.0, fadeHistCost then scales by rrrFadeCoeff = 0.01).
'_r2' variant: the same map restricted to points covered by at least two top-K nets.
Guide boxes come from the baseline run's -dumpGuideGridFile (grid coordinates, same rangeSearch as D7).
Outputs: /home/hadi/drcu/run/nn_p6/<design>/inputs/{prio_X.txt, map_X_guide.csv, map_X_guide_r2.csv, summary.json}
"""
import glob, json, os, sys
import numpy as np, pandas as pd
from nnlib import DATA, load_nodes

UNIT = 0.01
WSCALE = 1_000_000  # integer weights for exact sweeps


def model_scores(design):
    fs = [f for f in glob.glob(f"{DATA}/preds/phase5/y_persist12/lofo19/*/gbdt_nbr_res_s[0-9].parquet")]
    parts = [pd.read_parquet(f) for f in fs]
    z = pd.concat([p[p.design == design] for p in parts])
    assert z.groupby("netIdx").size().eq(3).all(), "expected 3 seeds"
    return z.groupby("netIdx").score.mean()


def topk(score, k):
    # deterministic: score descending, then netIdx ascending
    o = score.reset_index().sort_values([score.name, "netIdx"], ascending=[False, True], kind="mergesort")
    return o.netIdx.values[:k]


def per_net_union(g):
    """g: (net, layer, track, lo, hi) rows -> union of intervals per (net, layer, track)."""
    g = g.sort_values(["net", "layer", "track", "lo"], kind="mergesort")
    grp = (g[["net", "layer", "track"]].diff().abs().sum(axis=1) != 0).cumsum().values.astype(np.int64)
    span = int(max(g.hi.max(), 0)) + 2
    lo = grp * span + g.lo.values
    hi = grp * span + g.hi.values
    prevmax = np.concatenate([[-1], np.maximum.accumulate(hi)[:-1]])
    start = lo > prevmax
    sid = np.cumsum(start) - 1
    out = pd.DataFrame({"net": g.net.values[start], "layer": g.layer.values[start], "track": g.track.values[start],
                        "lo": g.lo.values[start]})
    out["hi"] = pd.Series(g.hi.values).groupby(sid).max().values
    return out


def sweep(iv, w):
    """iv: unioned (net, layer, track, lo, hi); w: int weight per row. Returns segments with weight sum and count."""
    n = len(iv)
    layer = np.concatenate([iv.layer.values, iv.layer.values])
    track = np.concatenate([iv.track.values, iv.track.values])
    pos = np.concatenate([iv.lo.values, iv.hi.values + 1])
    dw = np.concatenate([w, -w])
    dc = np.concatenate([np.ones(n, np.int64), -np.ones(n, np.int64)])
    o = np.lexsort((pos, track, layer))
    layer, track, pos, dw, dc = layer[o], track[o], pos[o], dw[o], dc[o]
    # collapse equal (layer, track, pos)
    newkey = np.ones(len(pos), bool)
    newkey[1:] = (layer[1:] != layer[:-1]) | (track[1:] != track[:-1]) | (pos[1:] != pos[:-1])
    kid = np.cumsum(newkey) - 1
    L, T, Pp = layer[newkey], track[newkey], pos[newkey]
    W = np.zeros(kid[-1] + 1, np.int64); np.add.at(W, kid, dw)
    C = np.zeros(kid[-1] + 1, np.int64); np.add.at(C, kid, dc)
    W, C = np.cumsum(W), np.cumsum(C)  # every (layer, track) group sums to 0, so a global cumsum is exact
    same = np.zeros(len(Pp), bool)
    same[:-1] = (L[1:] == L[:-1]) & (T[1:] == T[:-1])
    keep = same & (C > 0)
    idx = np.nonzero(keep)[0]
    return pd.DataFrame({"layer": L[idx], "track": T[idx], "lo": Pp[idx], "hi": Pp[idx + 1] - 1, "w": W[idx], "c": C[idx]})


def write_map(seg, path):
    u = seg.w.values / WSCALE * UNIT
    with open(path, "w") as f:
        for l, t, lo, hi, x in zip(seg.layer.values, seg.track.values, seg.lo.values, seg.hi.values, u):
            f.write(f"W,{l},{t},{lo},{hi},{x:.9g}\n")
    return {"segments": len(seg), "points": int((seg.hi - seg.lo + 1).sum()),
            "mass": float(((seg.hi - seg.lo + 1) * u).sum())}


def main(design):
    root = f"/home/hadi/drcu/run/nn_p6/{design}"
    out = f"{root}/inputs"
    if os.path.exists(out):
        sys.exit(f"refusing: {out} exists")
    os.makedirs(out)
    nodes = load_nodes([design], pct=True).set_index("netIdx")
    y = nodes.y_persist12.astype(int)
    k = int(y.sum())
    sc = model_scores(design).reindex(nodes.index)
    assert sc.notna().all()
    est = nodes.est_vertices.astype(float).rename("s")
    sets = {"a": y.index.values[y.values == 1],
            "b": topk(est, k),
            "c": topk(sc.rename("s"), k)}
    wts = {"a": pd.Series(1.0, index=sets["a"]),
           "b": nodes.est_vertices_pct.loc[sets["b"]],
           "c": sc.rank(pct=True).loc[sets["c"]]}
    summ = {"design": design, "K": k, "n_nets": len(nodes), "unit": UNIT}
    pos = set(sets["a"])
    for p in "abc":
        s = sets[p]
        np.savetxt(f"{out}/prio_{p}.txt", np.sort(s), fmt="%d")
        summ[f"{p}_hits"] = int(len(pos & set(s)))
        summ[f"{p}_precision"] = len(pos & set(s)) / k
    summ["b_c_overlap"] = len(set(sets["b"]) & set(sets["c"])) / k
    g = pd.read_csv(f"{root}/baseline/guidegrid.csv")
    g.columns = ["net", "layer", "tlo", "thi", "lo", "hi"]
    for p in "abc":
        gs = g[g.net.isin(set(sets[p]))]
        reps = (gs.thi - gs.tlo + 1).values
        ex = pd.DataFrame({"net": np.repeat(gs.net.values, reps), "layer": np.repeat(gs.layer.values, reps),
                           "track": np.repeat(gs.tlo.values, reps) + (np.arange(reps.sum()) - np.repeat(np.cumsum(reps) - reps, reps)),
                           "lo": np.repeat(gs.lo.values, reps), "hi": np.repeat(gs.hi.values, reps)})
        iv = per_net_union(ex)
        w = np.rint(wts[p].reindex(iv.net.values).values * WSCALE).astype(np.int64)
        seg = sweep(iv, w)
        summ[f"map_{p}_guide"] = write_map(seg, f"{out}/map_{p}_guide.csv")
        summ[f"map_{p}_guide_r2"] = write_map(seg[seg.c >= 2], f"{out}/map_{p}_guide_r2.csv")
    json.dump(summ, open(f"{out}/summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
