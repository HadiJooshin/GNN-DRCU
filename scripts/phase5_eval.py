#!/usr/bin/env python3
"""Phase 5 evaluation (ISPD-19, lofo19 unless noted): aggregation variants, GBDT neighborhood ablations, other labels.
Reuses the paired Poisson bootstrap of phase4_eval (B=200, nets resampled within design, seeds averaged).
Adds the across-family spread: mean and SD over families of the per-family point delta vs size sort.
Outputs: results/phase5/{boot_family.csv, per_design.csv, importance_top.csv, REPORT.md}
"""
import glob, json, os, re, sys
import numpy as np, pandas as pd
from joblib import Parallel, delayed
import phase4_eval as E
from nnlib import *

OUT = os.path.join(P, "results", "phase5")
P4 = os.path.join(DATA, "preds", "phase4")
P5 = os.path.join(DATA, "preds", "phase5")


def discover(root, proto, include=None):
    """model -> {fold: [files]}; neural models via their selection.json (selected config only)."""
    out = {}
    for fd in sorted(glob.glob(f"{root}/{proto}/*")):
        fold = os.path.basename(fd)
        sel = {}
        for sj in glob.glob(f"{fd}/*.selection.json"):
            m = os.path.basename(sj)[:-len(".selection.json")]
            sel[m] = json.load(open(sj))["selected"]
        for f in sorted(glob.glob(f"{fd}/*_s[0-9].parquet")):
            b = os.path.basename(f)[:-8]
            mc = re.match(r"(.+)_c(\d+)_s\d$", b)
            if mc:
                m, c = mc.group(1), int(mc.group(2))
                if m not in sel or c != sel[m]:
                    continue
            else:
                m = re.sub(r"_s\d$", "", b)
            if include is None or m in include:
                out.setdefault(m, {}).setdefault(fold, []).append(f)
    return out


def evaluate(label, proto, sources, ref="gbdt"):
    """sources: list of (root, include-set or None). Later roots override earlier ones for the same model name."""
    files = {}
    for root, inc in sources:
        files.update(discover(root, proto, inc))
    nodes = load_nodes(pct=True)
    if label == "y_resolved":
        nodes = add_labels_extra(nodes)
    nodes = nodes[["design", "netIdx", label, "est_vertices"]]
    test = sorted({d for _, _, t in protocol_folds(proto) for d in t})
    sc = {}
    for m, byfold in files.items():
        for fold, fs in byfold.items():
            for f in fs:
                z = pd.read_parquet(f)
                for d, g in z.groupby("design"):
                    sc.setdefault(m, {}).setdefault(d, []).append(g.sort_values("netIdx").score.values)
    tasks = []
    for d in test:
        g = nodes[nodes.design == d].sort_values("netIdx")
        tasks.append((d, g[label].values.astype(int), g.est_vertices.values.astype(float), {m: v[d] for m, v in sc.items() if d in v}))
    res = Parallel(n_jobs=int(os.environ.get("JOBS", "8")))(delayed(E.eval_design)(*t) for t in tasks)
    E.REF = ref
    per, fam = E.summarize(proto, res)
    per["label"] = label; fam["label"] = label
    return per, fam


def spread(fam, model, metric="P@K"):
    t = fam[(fam.model == model) & (fam.metric == metric) & fam.family.str.match(r"F\d")]
    return t.delta.mean(), t.delta.std(ddof=1), int((t.delta > 0).sum()), len(t)


def table(fam, models, fams, metric="P@K"):
    t = fam[fam.metric == metric]
    rows = []
    for m in models:
        s = t[t.model == m].set_index("family")
        if s.empty:
            continue
        r = {"model": m}
        for f in fams:
            if f in s.index:
                x = s.loc[f]
                mark = "" if m == "size_sort" else ("+" if x.d_lo > 0 else "-" if x.d_hi < 0 else "")
                r[f] = f"{x.point:.3f}{mark}"
        x = s.loc["fam-macro"]
        r["fam-macro [95%]"] = f"{x.point:.3f} [{x.lo:.3f},{x.hi:.3f}]"
        r["design-macro"] = f"{s.loc['design-macro'].point:.3f}"
        if m != "size_sort":
            mu, sd, npos, nf = spread(t, m, metric)
            r["Δ vs size [95%]"] = f"{x.delta:+.3f} [{x.d_lo:+.3f},{x.d_hi:+.3f}]"
            r["family Δ mean ± SD"] = f"{mu:+.3f} ± {sd:.3f} ({npos}/{nf} > 0)"
            r["Δ vs gbdt [95%]"] = f"{x.dg:+.3f} [{x.dg_lo:+.3f},{x.dg_hi:+.3f}]" if m != "gbdt" else ""
        rows.append(r)
    return pd.DataFrame(rows).fillna("")


AGG_MODELS = ["size_sort", "gbdt", "gbdt_nbr_res", "sage_res"] + [f"sage_res_{a}_L{l}" for a in ("mean", "wmean", "max", "top32", "top64") for l in (1, 2)]
ABL_MODELS = ["size_sort", "gbdt", "gbdt_res", "gbdt_nb1_res", "gbdt_nbsize_res", "gbdt_nbarea_res", "gbdt_nbr_nodeg_res", "gbdt_nbr_res"]
LAB_MODELS = ["size_sort", "gbdt", "gbdt_nbr_res", "mlp_res", "sage_res"]


def importance_top(n=15):
    rows = []
    for lab, proto, model in (("y_persist12", "lofo19", "gbdt_nbr_res"), ("y_persist12", "lofo18", "gbdt")):
        f = f"{OUT}/importance/{lab}__{proto}__{model}.csv"
        if not os.path.exists(f):
            continue
        z = pd.read_csv(f)
        g = z.groupby(["fold", "feature"]).gain_frac.mean().unstack(0)  # mean over seeds, per fold
        t = pd.DataFrame({"mean": g.mean(1), "min_fold": g.min(1), "max_fold": g.max(1)}).sort_values("mean", ascending=False).head(n)
        t.insert(0, "model", f"{model} ({proto})")
        rows.append(t.reset_index())
    return pd.concat(rows) if rows else pd.DataFrame()


def main():
    pers, fams = [], []
    # 1+2: aggregation variants and GBDT ablations (y_persist12)
    p, f = evaluate("y_persist12", "lofo19", [(P4, {"gbdt", "gbdt_res", "sage_res", "mlp_res"}), (f"{P5}/y_persist12", None)])
    pers.append(p); fams.append(f)
    # 3: other labels
    for lab in ("y_resolved", "y_any"):
        if os.path.isdir(f"{P5}/{lab}"):
            p, f = evaluate(lab, "lofo19", [(f"{P5}/{lab}", None)])
            pers.append(p); fams.append(f)
    per, fam = pd.concat(pers), pd.concat(fams)
    per.to_csv(f"{OUT}/per_design.csv", index=False); fam.to_csv(f"{OUT}/boot_family.csv", index=False)
    report(per, fam)


def report(per, fam):
    F19 = ["F1", "F3", "F5", "F6", "F7", "F8"]
    out = ["# Phase 5: focused ablations (ISPD-19, ISPD-19-only training, leave-one-family-out)\n",
           "Cells: P@K (seed-averaged). `+`/`-`: paired bootstrap 95% interval of (model - size sort) excludes 0. "
           "`fam-macro [95%]`: within-design bootstrap interval (nets resampled within design). "
           "`family Δ mean ± SD`: mean and SD over the 6 families of the per-family point delta vs size sort "
           "(the across-netlist spread the bootstrap does not cover). Δ vs gbdt: paired difference to the reference GBDT "
           "(both+dens, not residual). Neural models: residual over logit(est_vertices_pct), configuration (lr) selected "
           "on the inner split of the training families, 3 seeds.\n"]
    f1 = fam[fam.label == "y_persist12"]
    out.append("\n## 1. GraphSAGE aggregation over large neighborhoods (y_persist12)\n")
    out.append("`sage_res` = Phase 4 selection (depth chosen by the inner split). mean = uniform mean (fanout-10 sampling); "
               "wmean = overlap-area-weighted mean (area-proportional sampling in training, exact weighted mean at inference); "
               "max = elementwise max; topK = mean over the K neighbors with the largest overlap area (same graph in "
               "training and inference). L1/L2 = depth.\n")
    out.append(table(f1, AGG_MODELS, F19).to_markdown(index=False))
    out.append("\n## 2. Which neighborhood information matters (GBDT, residual over size, y_persist12)\n")
    out.append("nb1 = 1-hop statistics only; nbsize = est_vertices-percentile statistics (1+2-hop) only; nbarea = "
               "g_area-percentile statistics (1+2-hop) + neighbor/own area ratios only; nbr = all; nbr_nodeg = all "
               "neighbor statistics but without any degree/density feature (dens_* and their percentiles, deg_pct). "
               "Note: degree is already in the base feature set (dens_deg), so 'degree stats' is tested by removal.\n")
    out.append(table(f1, ABL_MODELS, F19).to_markdown(index=False))
    imp = importance_top()
    if len(imp):
        out.append("\n### Gain importance (fraction of total gain; mean over folds x 3 seeds, with the min/max over folds)\n")
        out.append(imp.rename(columns={"index": "feature"}).round(4).to_markdown(index=False))
    out.append("\n## 3. Labels (best models, ISPD-19)\n")
    out.append("y_resolved = rerouted in some RRR round but last rerouted before the final round (it gets fixed); "
               "y_any = rerouted at least once. `sage_res`/`mlp_res` reuse the Phase-4 configuration selected for "
               "y_persist12 on the training families (no new sweep).\n")
    for lab in ("y_persist12", "y_resolved", "y_any"):
        t = fam[fam.label == lab]
        if t.empty:
            continue
        base = per[(per.label == lab) & (per.model == "size_sort")]
        out.append(f"\n### {lab}: P@K\n")
        out.append(table(t, LAB_MODELS, F19).to_markdown(index=False))
        out.append(f"\n### {lab}: PR-AUC\n")
        out.append(table(t, LAB_MODELS, F19, "PR-AUC").to_markdown(index=False))
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    if "--report-only" in sys.argv:
        report(pd.read_csv(f"{OUT}/per_design.csv"), pd.read_csv(f"{OUT}/boot_family.csv"))
    else:
        main()
