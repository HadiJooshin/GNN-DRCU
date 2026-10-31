#!/usr/bin/env python3
"""Checkpoint-4 evaluation with paired bootstrap intervals.

Models per protocol (lofo19 = ISPD-19 test, ISPD-19-only training; lofo18 likewise):
  size_sort; GBDT controls (3 seeds); every neural variant as <name>_sel (the config chosen on the inner split,
  3 seeds) and <name>_bestofsweep (per fold, the config with the best TEST family-macro P@K, seed 0: OPTIMISTIC).
Bootstrap: B Poisson(1) weight vectors per design (resampling nets within design), the SAME weights for every model,
so differences to size sort are paired. P@K / PR-AUC are computed on the fixed ranking with the weights
(PR-AUC tie-aware = sklearn average_precision when weights are 1). Seeds are averaged inside each replicate.
Family value = mean over that family's designs with >= MIN_POS_MACRO positives; "fam-macro" = mean over families.
Re-rank P@K: model re-orders size sort's top-2K (candidate set fixed at the point estimate).
Outputs: results/phase4/{per_design.csv, boot_family.csv, REPORT.md}
"""
import glob, json, os, re, sys, zlib
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from nnlib import *
from nnlib import _order

LABEL = LABELS[0]
OUT = os.path.join(P, "results", "phase4")
PRED = os.path.join(DATA, "preds", "phase4")
B = 200
NEURAL = ["mlp", "mlp_res", "sage", "sage_res", "gcn", "gcn_res", "gat", "gat_res"]
GBDTS = ["gbdt", "gbdt_nbr", "gbdt_res", "gbdt_nbr_res"]
REF = "gbdt"  # best GBDT of Checkpoint 3 (both+dens, contest-only training), 3 seeds


def model_files(proto):
    """model -> {fold: [files]} for the reported models."""
    out = {}
    for fd in sorted(glob.glob(f"{PRED}/{proto}/*")):
        fold = os.path.basename(fd)
        for m in GBDTS:
            fs = sorted(glob.glob(f"{fd}/{m}_s[0-9].parquet"))
            if fs:
                out.setdefault(m, {})[fold] = fs
        for m in NEURAL:
            sj = f"{fd}/{m}.selection.json"
            if not os.path.exists(sj):
                continue
            sel = json.load(open(sj))["selected"]
            fs = sorted(glob.glob(f"{fd}/{m}_c{sel}_s[0-9].parquet"))
            out.setdefault(m + "_sel", {})[fold] = fs
            out.setdefault(m + "_bestofsweep", {})[fold] = sorted(glob.glob(f"{fd}/{m}_c[0-9]_s0.parquet"))
    return out


def weighted_metrics(y, o, ends, w):
    """o: ranking (desc); ends: last index of each tie group in o (for AP). Returns (P@K, AP)."""
    wy = (w * y)[o]; ww = w[o]
    cw = np.cumsum(ww); cwy = np.cumsum(wy); K = cwy[-1]
    if K <= 0:
        return np.nan, np.nan
    i = min(np.searchsorted(cw, K, side="left"), len(cw) - 1)
    pak = cwy[i] / cw[i]
    ce, cye = cw[ends], cwy[ends]
    dpos = np.diff(np.concatenate([[0.0], cye]))
    ap = float((dpos * (cye / np.maximum(ce, 1e-12))).sum() / K)
    return pak, ap


def prep(score):
    o = _order(score)
    s = np.asarray(score, dtype=np.float64)[o]
    ends = np.flatnonzero(np.concatenate([s[1:] != s[:-1], [True]]))
    return o, ends


def eval_design(design, y, est, scores):
    """scores: {model: [arrays per seed]}. Returns point rows and bootstrap arrays {model: (B,3) [P@K, AP, RR]}."""
    rng = np.random.default_rng(zlib.crc32(design.encode()))
    W = [np.ones(len(y))] + [rng.poisson(1.0, len(y)).astype(np.float64) for _ in range(B)]
    k = int(y.sum())
    cand = top_by(est, 2 * k)
    allm = {"size_sort": [est]} | scores
    res = {}
    for m, arrs in allm.items():
        vals = np.zeros((len(W), 3))
        for a in arrs:
            o, ends = prep(a)
            oc = cand[_order(np.asarray(a)[cand])]
            for b, w in enumerate(W):
                pk, ap = weighted_metrics(y, o, ends, w)
                wc = w[oc] * y[oc]; cw = np.cumsum(w[oc]); kw = (w * y).sum()
                j = min(np.searchsorted(cw, kw, side="left"), len(cw) - 1)
                vals[b] += (pk, ap, np.cumsum(wc)[j] / cw[j])
        res[m] = vals / len(arrs)
    return design, k, res


def compute(proto, jobs):
    nodes = load_nodes(pct=True)[["design", "netIdx", LABEL, "est_vertices"]]
    files = model_files(proto)
    test = sorted({d for _, _, t in protocol_folds(proto) for d in t})
    sc = {m: {} for m in files}
    for m, byfold in files.items():
        for fold, fs in byfold.items():
            if m.endswith("_bestofsweep"):
                continue
            for i, f in enumerate(fs):
                z = pd.read_parquet(f)
                for d, g in z.groupby("design"):
                    sc[m].setdefault(d, []).append(g.sort_values("netIdx").score.values)
    # best-of-sweep: per fold pick the config with the best test family-macro P@K (seed 0)
    for m, byfold in files.items():
        if not m.endswith("_bestofsweep"):
            continue
        for fold, fs in byfold.items():
            best, bv = None, -1
            for f in fs:
                z = pd.read_parquet(f)
                per = {d: (rank_metrics(g[LABEL].values, g.score.values).get("P@K", np.nan), g[LABEL].sum()) for d, g in z.groupby("design")}
                keep = {d: v for d, v in per.items() if v[1] >= MIN_POS_MACRO} or per
                v = pd.Series({d: x[0] for d, x in keep.items()}).groupby(lambda d: FAMILY_OF[d]).mean().mean()
                if v > bv:
                    best, bv = z, v
            for d, g in best.groupby("design"):
                sc[m].setdefault(d, []).append(g.sort_values("netIdx").score.values)
    tasks = []
    for d in test:
        g = nodes[nodes.design == d].sort_values("netIdx")
        tasks.append((d, g[LABEL].values.astype(int), g.est_vertices.values.astype(float),
                      {m: v[d] for m, v in sc.items() if d in v}))
    return Parallel(n_jobs=jobs)(delayed(eval_design)(*t) for t in tasks)


def summarize(proto, results):
    per_rows, fam_rows = [], []
    keep = [(d, k, r) for d, k, r in results if k >= MIN_POS_MACRO]
    models = sorted(set().union(*[r.keys() for _, _, r in keep]))
    for d, k, r in results:
        for m, v in r.items():
            per_rows.append({"protocol": proto, "design": d, "family": FAMILY_OF[d], "pos": k, "model": m,
                             "P@K": v[0, 0], "PR-AUC": v[0, 1], "RR@K": v[0, 2]})
    fams = sorted({FAMILY_OF[d] for d, _, _ in keep})
    for m in models:
        if not all(m in r for _, _, r in keep):
            continue
        famv = {f: np.mean([r[m] for d, _, r in keep if FAMILY_OF[d] == f], axis=0) for f in fams}       # (B+1,3)
        fams_ss = {f: np.mean([r["size_sort"] for d, _, r in keep if FAMILY_OF[d] == f], axis=0) for f in fams}
        famv["fam-macro"] = np.mean([famv[f] for f in fams], axis=0); fams_ss["fam-macro"] = np.mean([fams_ss[f] for f in fams], axis=0)
        famv["design-macro"] = np.mean([r[m] for _, _, r in keep], axis=0)
        fams_ss["design-macro"] = np.mean([r["size_sort"] for _, _, r in keep], axis=0)
        fams_gb = {f: np.mean([r[REF] for d, _, r in keep if FAMILY_OF[d] == f], axis=0) for f in fams}
        fams_gb["fam-macro"] = np.mean([fams_gb[f] for f in fams], axis=0)
        fams_gb["design-macro"] = np.mean([r[REF] for _, _, r in keep], axis=0)
        for f, v in famv.items():
            dlt = v - fams_ss[f]; dg = v - fams_gb[f]
            for j, met in enumerate(("P@K", "PR-AUC", "RR@K")):
                bs, db = v[1:, j], dlt[1:, j]
                fam_rows.append({"protocol": proto, "model": m, "family": f, "metric": met, "point": v[0, j],
                                 "lo": np.percentile(bs, 2.5), "hi": np.percentile(bs, 97.5),
                                 "delta": dlt[0, j], "d_lo": np.percentile(db, 2.5), "d_hi": np.percentile(db, 97.5),
                                 "dg": dg[0, j], "dg_lo": np.percentile(dg[1:, j], 2.5), "dg_hi": np.percentile(dg[1:, j], 97.5)})
    return pd.DataFrame(per_rows), pd.DataFrame(fam_rows)


ORDER = ["size_sort"] + GBDTS + [n + s for n in NEURAL for s in ("_sel",)] + [n + "_bestofsweep" for n in NEURAL]


def fmt(r):
    return f"{r.point:.3f} [{r.lo:.3f},{r.hi:.3f}]"


def table(fam, proto, metric):
    t = fam[(fam.protocol == proto) & (fam.metric == metric)]
    fams = [f for f in sorted(t.family.unique()) if f.startswith("F")] + ["fam-macro", "design-macro"]
    rows = []
    for m in [m for m in ORDER if m in set(t.model)]:
        s = t[t.model == m].set_index("family")
        r = {"model": m}
        for f in fams:
            if f in s.index:
                x = s.loc[f]
                star = "" if m == "size_sort" else ("+" if x.d_lo > 0 else "-" if x.d_hi < 0 else "")
                r[f] = fmt(x) + star
        x = s.loc["fam-macro"]
        r["Δ fam-macro vs size [95%]"] = f"{x.delta:+.3f} [{x.d_lo:+.3f},{x.d_hi:+.3f}]"
        r["fam sig. better/worse vs size"] = (f"{sum(s.loc[f].d_lo > 0 for f in fams if f.startswith('F') and f in s.index)}/"
                                             f"{sum(s.loc[f].d_hi < 0 for f in fams if f.startswith('F') and f in s.index)}") if m != "size_sort" else ""
        r["Δ fam-macro vs gbdt [95%]"] = f"{x.dg:+.3f} [{x.dg_lo:+.3f},{x.dg_hi:+.3f}]" if m not in ("size_sort", REF) else ""
        r["fam sig. better/worse vs gbdt"] = (f"{sum(s.loc[f].dg_lo > 0 for f in fams if f.startswith('F') and f in s.index)}/"
                                             f"{sum(s.loc[f].dg_hi < 0 for f in fams if f.startswith('F') and f in s.index)}") if m not in ("size_sort", REF) else ""
        rows.append(r)
    return pd.DataFrame(rows)


def report(per, fam):
    out = ["# Phase 4: GNNs vs MLP vs GBDT controls (Checkpoint 4)\n",
           f"Label {LABEL}. Cells: point [bootstrap 95%], B={B} paired Poisson resamples of nets within each design; "
           "MLP/GNN/GBDT values are averaged over 3 seeds inside each replicate. `+`/`-`: the paired 95% interval of "
           "(model - size sort) excludes 0. Family = mean over its designs with >= 100 positives; fam-macro = mean over "
           "families; design-macro = mean over designs (comparable to the 0.396 / 0.408 numbers of Checkpoint 3). "
           "`_sel` = configuration chosen on the inner split of the training families (the reported number); "
           "`_bestofsweep` = best configuration picked on the test fold (OPTIMISTIC, seed 0 only). "
           "Bootstrap intervals cover net sampling only, not variation across families or seeds.\n"]
    for proto, title in (("lofo19", "ISPD-19 (ISPD-19-only training)"), ("lofo18", "ISPD-18 (ISPD-18-only training)")):
        if not (fam.protocol == proto).any():
            continue
        for metric in ("P@K", "PR-AUC", "RR@K"):
            extra = ""
            if metric == "RR@K":
                c = per[(per.protocol == proto) & (per.model == "size_sort") & (per.pos >= MIN_POS_MACRO)]
                extra = " (size sort's re-rank ceiling, design-macro: see per_design.csv)"
            out.append(f"\n## {title}: {metric}{extra}\n")
            out.append(table(fam, proto, metric).to_markdown(index=False))
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    jobs = int(os.environ.get("JOBS", "8"))
    if "--report-only" in sys.argv:
        report(pd.read_csv(f"{OUT}/per_design.csv"), pd.read_csv(f"{OUT}/boot_family.csv"))
        sys.exit()
    pers, fams = [], []
    for proto in ("lofo19", "lofo18"):
        p, f = summarize(proto, compute(proto, jobs))
        pers.append(p); fams.append(f)
    per, fam = pd.concat(pers), pd.concat(fams)
    per.to_csv(f"{OUT}/per_design.csv", index=False); fam.to_csv(f"{OUT}/boot_family.csv", index=False)
    report(per, fam)
