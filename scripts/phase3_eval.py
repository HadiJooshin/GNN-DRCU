#!/usr/bin/env python3
"""Checkpoint-3 evaluation: every table is computed from saved held-out scores.

Sources: data/preds/phase3/<protocol>/<fold>/<model>.parquet (improved baselines, MLP seeds) and
data/preds/phase2/<protocol>/<model>__y_persist12.parquet (Phase 2 models, prefixed p2_).
Per design: P@K, PR-AUC, and re-rank P@K (the model only re-orders size sort's top-2K nets; K = #positives).
Groups are reported separately for ISPD-18 and ISPD-19; "F5" = macro over that contest's F5 designs.
Outputs: results/phase3/per_design.csv, pooled.csv, REPORT.md.
"""
import glob, os, re, sys
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from nnlib import *

LABEL = LABELS[0]
OUT = os.path.join(P, "results", "phase3")
PROTOS = ["lofo", "lofo19", "lofo18", "x19to18", "x18to19", "within"]
P2MAP = {"lofo": "lofo", "x19to18": "x19to18", "x18to19": "x18to19", "within": "within"}
P2MODELS = ["logreg", "gbdt", "logreg+dens", "gbdt+dens", "gbdt+design"]


def sources(proto):
    """model name -> list of parquet files (one per fold)."""
    src = {}
    for f in sorted(glob.glob(f"{DATA}/preds/phase3/{proto}/*/*.parquet")):
        src.setdefault(os.path.basename(f)[:-8], []).append(f)
    if proto in P2MAP:
        for m in P2MODELS:
            f = f"{DATA}/preds/phase2/{P2MAP[proto]}/{m}__{LABEL}.parquet"
            if os.path.exists(f):
                src["p2_" + m] = [f]
    return src


def load(files, est):
    s = pd.concat([pd.read_parquet(f) for f in files]).merge(est, on=["design", "netIdx"])
    return s.sort_values(["design", "netIdx"], kind="stable").reset_index(drop=True)


def eval_model(proto, model, files, est):
    s = load(files, est)
    rows, pooled = [], []
    for d, g in s.groupby("design"):
        y = g[LABEL].values
        r = rank_metrics(y, g.score.values)
        rr, ceil = rerank_pak(y, g.est_vertices.values, g.score.values)
        rows.append({"protocol": proto, "model": model, "design": d, "pos": int(y.sum()), "P@K": r.get("P@K"),
                     "PR-AUC": r.get("PR-AUC"), "RR@K": rr, "RRceil": ceil})
    for grp, pref in (("ISPD-18", "ispd18"), ("ISPD-19", "ispd19")):
        g = s[s.design.str.startswith(pref)]
        if len(g):
            r = rank_metrics(g[LABEL].values, g.score.values)
            pooled.append({"protocol": proto, "model": model, "group": grp, "P@K": r["P@K"], "PR-AUC": r["PR-AUC"]})
    return rows, pooled


def compute(jobs=8):
    nodes = load_nodes()
    est = nodes[["design", "netIdx", "est_vertices"]]
    tasks = []
    for proto in PROTOS:
        src = sources(proto)
        if not src:
            continue
        # size sort on every held-out row of the protocol
        te = ~within_mask(len(nodes)) if proto == "within" else nodes.design.isin([d for _, _, t in protocol_folds(proto) for d in t]).values
        tmp = f"{OUT}/.tmp_{proto}_size.parquet"
        nodes.loc[te, ["design", "netIdx", LABEL]].assign(score=nodes.est_vertices[te].astype(float)).to_parquet(tmp, index=False)
        tasks.append((proto, "size_sort", [tmp]))
        tasks += [(proto, m, f) for m, f in src.items()]

    def run(proto, model, files):
        return eval_model(proto, model, files, est)
    res = Parallel(n_jobs=jobs)(delayed(run)(*t) for t in tasks)
    for f in glob.glob(f"{OUT}/.tmp_*_size.parquet"):
        os.remove(f)
    per = pd.DataFrame([r for a, _ in res for r in a]); pool = pd.DataFrame([r for _, b in res for r in b])
    per.to_csv(f"{OUT}/per_design.csv", index=False); pool.to_csv(f"{OUT}/pooled.csv", index=False)
    return per, pool


# ---------------- tables ----------------
def base_name(m):
    return re.sub(r"_s\d+$", "", m)


def group_rows(per, pool, proto, contest):
    pref = "ispd18" if contest == "ISPD-18" else "ispd19"
    S = per[(per.protocol == proto) & per.design.str.startswith(pref) & (per.pos >= MIN_POS_MACRO)].copy()
    if S.empty:
        return pd.DataFrame()
    S["base"] = S.model.map(base_name)
    size = S[S.model == "size_sort"].set_index("design")["P@K"]
    S["win"] = S["P@K"].values > S.design.map(size).values
    S["F5"] = S.design.map(FAMILY_OF) == "F5"
    pl = pool[(pool.protocol == proto) & (pool.group == contest)].copy(); pl["base"] = pl.model.map(base_name)
    rows = []
    for b, g in S.groupby("base"):
        seeds = g.model.unique()
        per_seed = g.groupby("model")
        mac = per_seed["P@K"].mean()
        r = {"model": b, "seeds": len(seeds), "designs": g.design.nunique(),
             "P@K": mac.mean(), "P@K sd": mac.std(ddof=1) if len(seeds) > 1 else np.nan,
             "PR-AUC": per_seed["PR-AUC"].mean().mean(),
             "pooled P@K": pl[pl.base == b]["P@K"].mean(),
             "F5 P@K": g[g.F5].groupby("model")["P@K"].mean().mean() if g.F5.any() else np.nan,
             "rerank P@K": per_seed["RR@K"].mean().mean(),
             "wins vs size": f"{g.groupby('model').win.sum().mean():.1f}/{g.design.nunique()}"}
        rows.append(r)
    t = pd.DataFrame(rows)
    order = lambda m: (0 if m == "size_sort" else 1 if m.startswith("p2_") else 2 if m.startswith(("gbdt", "lr")) else 3, m)
    return t.iloc[sorted(range(len(t)), key=lambda i: order(t.model.iloc[i]))].round(3)


def report(per, pool):
    ceil = per[per.model == "size_sort"]
    out = ["# Phase 3 + improved baselines (Checkpoint 3)\n",
           f"Label {LABEL}. P@K, PR-AUC, F5 and rerank are macro means over designs with >= {MIN_POS_MACRO} positives "
           "(MLP: mean over 3 seeds; `P@K sd` = std of the macro P@K across seeds). `pooled P@K` ranks all held-out nets "
           "of that contest together. `F5 P@K` = macro over the contest's F5 designs (the F5-holdout fold). `rerank P@K`: the "
           "model only re-orders size sort's top-2K nets. `wins vs size` = designs where P@K beats size sort.\n",
           "Protocols: lofo = leave-one-family-out, training on both contests; lofo19 / lofo18 = leave-one-family-out, "
           "training only on the same contest; x18to19 / x19to18 = cross-contest; within = 70/30 split of nets (optimistic).\n"]
    for contest, protos in (("ISPD-19", ["lofo", "lofo19", "x18to19", "within"]), ("ISPD-18", ["lofo", "lofo18", "x19to18", "within"])):
        c = ceil[(ceil.protocol == "lofo") & ceil.design.str.startswith(contest.lower().replace("-", "")) & (ceil.pos >= MIN_POS_MACRO)]
        out.append(f"\n# {contest}\n\nRe-rank ceiling (positives in size sort's top-2K / K, macro): {c.RRceil.mean():.3f}\n")
        for proto in protos:
            t = group_rows(per, pool, proto, contest)
            if len(t):
                out.append(f"\n## {contest}, {proto}\n")
                out.append(t.to_markdown(index=False))
    # per-design ISPD-19 under 19-only training
    for proto in ("lofo19", "lofo"):
        S = per[(per.protocol == proto) & per.design.str.startswith("ispd19")].copy()
        if S.empty:
            continue
        S["base"] = S.model.map(base_name)
        t = S.groupby(["design", "base"])["P@K"].mean().unstack()
        keep = [c for c in ["size_sort", "gbdt_raw", "gbdt_pct", "gbdt_both+dens", "lr_raw", "lr_both+dens", "gbdt_rr_both",
                            "mlp_raw", "mlp_pct", "mlp_both+dens"] if c in t.columns]
        t = t[keep]; t.insert(0, "pos", S.groupby("design").pos.first()); t.insert(1, "family", [FAMILY_OF[d] for d in t.index])
        out.append(f"\n## Per design ISPD-19 P@K, {proto}\n")
        out.append(t.sort_values("pos").round(3).to_markdown())
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    if "--report-only" in sys.argv:
        report(pd.read_csv(f"{OUT}/per_design.csv"), pd.read_csv(f"{OUT}/pooled.csv"))
    else:
        report(*compute())
