#!/usr/bin/env python3
"""Phase 11 part B evaluation, online task (population: nets in the iteration-1 rip-up set, ISPD-19, lofo19).
Paired Poisson bootstrap of phase4_eval (B = 200, nets resampled within design, same weights for every model, seeds
averaged inside each replicate). Family-macro P@K, K = positives in the design's rip-up set.
Models: gbdtT_pre (reference: pre-routing features, tuned and trained on this task), gbdtT_route (pre + routing-time),
gbdtT_routeonly, p10_gbdt (Phase 10's best all-nets model, gbdtT_base_nbr, scores restricted to the set),
vio_only (r_vio1), nbvio_only (r_nb_vio1_sum); size_sort (est_vertices) is added by eval_design.
Pre-registered success (PLAN.md): gbdtT_route beats the pre-routing GBDT with the paired 95% interval of the
family-macro P@K difference excluding 0 and >= 4 of 6 families positive.
Usage: p11_eval.py [--label y_in2|y_unres]   -> results/phase11/B_<label>_{per_design,boot_family}.csv, B_<label>.md"""
import argparse, glob, os
import numpy as np, pandas as pd
from joblib import Parallel, delayed
import phase4_eval as E
from nnlib import *
from p11_gbdt import load_task, PRED, F19

OUT = os.path.join(P, "results", "phase11")
REF = "gbdtT_pre"
NAMES = {"size_sort": "size alone", "vio_only": "own violation cost alone", "nbvio_only": "neighbours' violation cost alone",
         "p10_gbdt": "Phase 10 GBDT (all-nets model, as is)", "gbdtT_pre": "GBDT pre-routing (reference)",
         "gbdtT_route": "GBDT pre-routing + routing-time", "gbdtT_routeonly": "GBDT routing-time only",
         "gbdtT_routecg": "GBDT pre + routing-time + conflict graph", "gbdtT_routeonlycg": "GBDT routing-time + conflict graph",
         "gatT_route": "GATv2, routing-time inputs", "sageT_route": "GraphSAGE, routing-time inputs",
         "gcnT_route": "GCN, routing-time inputs", "mlpT_route": "MLP, routing-time inputs"}
CORE = ["gbdtT_pre", "gbdtT_route", "gbdtT_routeonly"]
ORDER = list(NAMES)


def compute(label):
    t = load_task()[["design", "netIdx", label, "est_vertices", "r_vio1", "r_nb_vio1_sum"]]
    sc = {}
    present = [m for m in ORDER if m.endswith(("T_pre", "T_route", "T_routeonly", "cg"))
               and all(len(glob.glob(f"{PRED}/{label}/{f}/{m}_s*.parquet")) == 3 for f in F19)]
    assert set(CORE) <= set(present), present
    for m in present:
        for f in F19:
            fs = sorted(glob.glob(f"{PRED}/{label}/{f}/{m}_s*.parquet"))
            assert len(fs) == 3, (m, f, fs)
            for fn in fs:
                for d, g in pd.read_parquet(fn).groupby("design"):
                    sc.setdefault(m, {}).setdefault(d, []).append(g.sort_values("netIdx").score.values)
    for f in F19:
        for fn in sorted(glob.glob(f"{DATA}/preds/phase10/lofo19/{f}/gbdtT_base_nbr_s*.parquet")):
            z = pd.read_parquet(fn)
            for d, g in z.groupby("design"):
                keep = t[t.design == d].netIdx.values
                g = g[g.netIdx.isin(keep)].sort_values("netIdx")
                sc.setdefault("p10_gbdt", {}).setdefault(d, []).append(g.score.values)
    tasks = []
    for d, g in t.groupby("design"):
        g = g.sort_values("netIdx")
        s = {m: v[d] for m, v in sc.items()}
        assert all(len(a) == len(g) for v in s.values() for a in v)
        s["vio_only"] = [g.r_vio1.values.astype(float)]; s["nbvio_only"] = [g.r_nb_vio1_sum.values.astype(float)]
        tasks.append((d, g[label].values.astype(int), g.est_vertices.values.astype(float), s))
    res = Parallel(n_jobs=int(os.environ.get("JOBS", "8")))(delayed(E.eval_design)(*x) for x in tasks)
    E.REF = "gbdtT_route"
    fam2 = E.summarize("lofo19", res)[1]          # same replicates, differences against the routing-time GBDT
    E.REF = REF
    return E.summarize("lofo19", res), present, fam2


def row(fam, m, metric="P@K"):
    s = fam[(fam.model == m) & (fam.metric == metric)].set_index("family")
    r = {"model": NAMES[m]}
    for f in F19:
        r[f] = f"{s.loc[f].point:.3f}"
    x = s.loc["fam-macro"]
    r["fam-macro [95%]"] = f"{x.point:.3f} [{x.lo:.3f}, {x.hi:.3f}]"
    r["Δ size [95%]"] = "" if m == "size_sort" else f"{x.delta:+.3f} [{x.d_lo:+.3f}, {x.d_hi:+.3f}]"
    r["Δ pre-routing GBDT [95%]"] = "" if m == REF else f"{x.dg:+.3f} [{x.dg_lo:+.3f}, {x.dg_hi:+.3f}]"
    r["fams > ref"] = "" if m == REF else f"{int((s.loc[F19].dg > 0).sum())}/6"
    return r


def vs_route(fam2, m):
    s = fam2[(fam2.model == m) & (fam2.metric == "P@K")].set_index("family"); x = s.loc["fam-macro"]
    return {"Δ fam-macro P@K vs gbdtT_route [95%]": f"{x.dg:+.3f} [{x.dg_lo:+.3f}, {x.dg_hi:+.3f}]",
            "fams > gbdtT_route": f"{int((s.loc[F19].dg > 0).sum())}/6",
            "verdict": "better" if x.dg_lo > 0 and (s.loc[F19].dg > 0).sum() >= 4 else ("worse" if x.dg_hi < 0 else "no clear difference")}


def report(label, per, fam, present, fam2):
    s = fam[(fam.model == "gbdtT_route") & (fam.metric == "P@K")].set_index("family")
    x = s.loc["fam-macro"]; npos = int((s.loc[F19].dg > 0).sum()); ok = x.dg_lo > 0 and npos >= 4
    pos = per[per.model == "size_sort"][["design", "family", "pos"]]
    t = load_task()
    pos = pos.assign(set=pos.design.map(t.groupby("design").size()))
    pos["rate"] = (pos.pos / pos.set).round(3)
    out = [f"# Phase 11 B: online prediction among the iteration-1 rip-up set, label `{label}`\n",
           f"Population: the nets Dr. CU rips up at the start of RRR iteration 1 (ISPD-19 designs). Label `{label}` = "
           + ("still in the rip-up set at iteration 2 (= y_persist12 restricted to the set)." if label == "y_in2" else
              "still violating after the last RRR iteration (router's own check).")
           + " Metric P@K per design (K = positives in the set), averaged within family, then over the 6 families. "
           "Leave-one-family-out, nested tuning (24 Optuna trials on the inner split of the training families), "
           "3 seeds; paired Poisson bootstrap (B = 200). Reference = GBDT on the pre-routing features (Phase 10's best set), "
           "tuned and trained on this same task.\n",
           "## Verdict (criterion fixed in PLAN.md)\n",
           f"GBDT pre-routing + routing-time vs pre-routing GBDT: Δ fam-macro P@K = {x.dg:+.3f} "
           f"[{x.dg_lo:+.3f}, {x.dg_hi:+.3f}], families positive {npos}/6 -> "
           f"**{'success' if ok else 'criterion not met'}**.\n",
           "### Against the routing-time GBDT (gbdtT_route), same bootstrap replicates\n",
           pd.DataFrame([{"model": NAMES[m], **{k: v for k, v in vs_route(fam2, m).items()}}
                         for m in present if m not in CORE]).to_markdown(index=False) if set(present) - set(CORE) else "(none yet)",
           "\n## P@K\n", pd.DataFrame([row(fam, m) for m in ORDER if m in present + ["size_sort", "vio_only", "nbvio_only", "p10_gbdt"]]).to_markdown(index=False),
           "\n## PR-AUC\n", pd.DataFrame([row(fam, m, "PR-AUC") for m in ORDER if m in present + ["size_sort", "vio_only", "nbvio_only", "p10_gbdt"]]).to_markdown(index=False),
           "\n## Rip-up set per design\n", pos.to_markdown(index=False)]
    open(f"{OUT}/B_{label}.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--label", default="y_in2"); a = ap.parse_args()
    (per, fam), present, fam2 = compute(a.label)
    fam2.to_csv(f"{OUT}/B_{a.label}_boot_family_vs_route.csv", index=False)
    per.to_csv(f"{OUT}/B_{a.label}_per_design.csv", index=False); fam.to_csv(f"{OUT}/B_{a.label}_boot_family.csv", index=False)
    report(a.label, per, fam, present, fam2)
