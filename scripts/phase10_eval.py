#!/usr/bin/env python3
"""Phase 10 evaluation (lofo19): tuned neural models vs tuned LightGBM, paired Poisson bootstrap of phase4_eval
(B=200, nets resampled within design, the same weights for every model, seeds averaged inside each replicate).

Two paired references:
  matched = gbdtT_base_nbr_gc (tuned GBDT on the neural models' full input set: base + G-cell + neighbor stats)
  best    = gbdtT_base_nbr    (best tuned GBDT overall)
Pre-registered success criterion (results/phase10/PLAN.md): a neural model beats the tuned GBDT on the same features with the
paired 95% interval of the family-macro P@K difference excluding 0 AND >= 4 of 6 families with a positive point difference.
Outputs: results/phase10/{per_design.csv, boot_family.csv, tuning_summary.csv, REPORT.md}
Usage: phase10_eval.py [--report-only]   (JOBS env = parallel designs, default 8)"""
import glob, json, os, sys
import numpy as np, pandas as pd
from joblib import Parallel, delayed
import phase4_eval as E
from phase5_eval import discover
from nnlib import *

OUT = os.path.join(P, "results", "phase10")
P4 = os.path.join(DATA, "preds", "phase4")
P10 = os.path.join(DATA, "preds", "phase10")
PROTO = "lofo19"
F19 = ["F1", "F3", "F5", "F6", "F7", "F8"]
NEURAL = ["mlpT", "sageT", "sagewT", "gcnT", "gatT", "hopfT"]
GBDT = ["gbdtT_base_nbr", "gbdtT_base_nbr_gc", "gbdtT_base_gc", "gbdt_base_nbr_res", "gbdt_base_nbr_gc_res", "gbdt_base_gc_res"]
REFS = {"matched": "gbdtT_base_nbr_gc", "best": "gbdtT_base_nbr"}
NAMES = {"size_sort": "size sort", "gbdt_nbr_res": "Phase 4 GBDT+nbr (bar)", "mlpT": "MLP", "sageT": "GraphSAGE (mean)",
         "sagewT": "GraphSAGE (area-weighted)", "gcnT": "GCN", "gatT": "GATv2 + edge features",
         "hopfT": "hop-token transformer", "gbdtT_base_nbr": "tuned GBDT base+nbr", "gbdtT_base_nbr_gc": "tuned GBDT base+nbr+gc",
         "gbdtT_base_gc": "tuned GBDT base+gc", "gbdt_base_nbr_res": "GBDT base+nbr (Phase 4 params)",
         "gbdt_base_nbr_gc_res": "GBDT base+nbr+gc (Phase 4 params)", "gbdt_base_gc_res": "GBDT base+gc (Phase 4 params)"}


def compute():
    files = discover(P4, PROTO, {"gbdt_nbr_res"})
    files.update(discover(P10, PROTO, set(NEURAL + GBDT)))
    for m, byfold in files.items():
        assert sorted(byfold) == F19 and all(len(v) == 3 for v in byfold.values()), (m, {k: len(v) for k, v in byfold.items()})
    nodes = load_nodes(pct=True)[["design", "netIdx", "y_persist12", "est_vertices"]]
    test = sorted({d for _, _, t in protocol_folds(PROTO) for d in t})
    sc = {}
    for m, byfold in files.items():
        for fs in byfold.values():
            for f in fs:
                for d, g in pd.read_parquet(f).groupby("design"):
                    sc.setdefault(m, {}).setdefault(d, []).append(g.sort_values("netIdx").score.values)
    tasks = []
    for d in test:
        g = nodes[nodes.design == d].sort_values("netIdx")
        tasks.append((d, g.y_persist12.values.astype(int), g.est_vertices.values.astype(float),
                      {m: v[d] for m, v in sc.items() if d in v}))
    res = Parallel(n_jobs=int(os.environ.get("JOBS", "8")))(delayed(E.eval_design)(*t) for t in tasks)
    fams = []
    for tag, ref in REFS.items():
        E.REF = ref
        per, fam = E.summarize(PROTO, res)
        fam["ref"] = tag; fams.append(fam)
    return per, pd.concat(fams)


def tuning_summary():
    rows = []
    for m in NEURAL + [g for g in GBDT if g.startswith("gbdtT")]:
        for f in F19:
            p = f"{P10}/{PROTO}/{f}/{m}.tuning.json"
            if not os.path.exists(p):
                continue
            j = json.load(open(p)); st = pd.Series([t["state"].split(".")[-1] for t in j["trials"]]).value_counts()
            mb = max((x.get("microbatches", 1) for x in j.get("final_fits", [])), default=1)
            rows.append({"model": m, "fold": f, "inner": j["best_inner"], "complete": int(st.get("COMPLETE", 0)),
                         "pruned": int(st.get("PRUNED", 0)), "failed": int(st.get("FAIL", 0)), "final_microbatches": mb})
    return pd.DataFrame(rows)


def row(fam, m, metric="P@K"):
    t = fam[(fam.model == m) & (fam.metric == metric)]
    a = t[t.ref == "matched"].set_index("family"); b = t[t.ref == "best"].set_index("family")
    r = {"model": NAMES.get(m, m)}
    for f in F19:
        r[f] = f"{a.loc[f].point:.3f}"
    x = a.loc["fam-macro"]
    r["fam-macro [95%]"] = f"{x.point:.3f} [{x.lo:.3f}, {x.hi:.3f}]"
    r["design-macro"] = f"{a.loc['design-macro'].point:.3f}"
    if m != "size_sort":
        r["Δ size [95%]"] = f"{x.delta:+.3f} [{x.d_lo:+.3f}, {x.d_hi:+.3f}]"
    for tag, s in (("matched", a), ("best", b)):
        if m == REFS[tag] or m == "size_sort":
            r[f"Δ {tag} [95%]"] = ""; r[f"fams>0 ({tag})"] = ""
            continue
        y = s.loc["fam-macro"]
        r[f"Δ {tag} [95%]"] = f"{y.dg:+.3f} [{y.dg_lo:+.3f}, {y.dg_hi:+.3f}]"
        r[f"fams>0 ({tag})"] = f"{int((s.loc[F19].dg > 0).sum())}/6"
    return r


def verdict(fam):
    out = []
    t = fam[(fam.metric == "P@K") & (fam.ref == "matched")]
    for m in NEURAL:
        s = t[t.model == m].set_index("family")
        if s.empty:
            continue
        y = s.loc["fam-macro"]; npos = int((s.loc[F19].dg > 0).sum())
        ok = y.dg_lo > 0 and npos >= 4
        out.append({"model": NAMES[m], "Δ vs matched tuned GBDT": f"{y.dg:+.3f} [{y.dg_lo:+.3f}, {y.dg_hi:+.3f}]",
                    "families > 0": f"{npos}/6", "interval excludes 0 (above)": "yes" if y.dg_lo > 0 else "no",
                    "significantly worse": "yes" if y.dg_hi < 0 else "no", "success": "YES" if ok else "no"})
    return pd.DataFrame(out)


def report(per, fam, tun):
    order = ["size_sort", "gbdt_nbr_res"] + GBDT + NEURAL
    order = [m for m in order if m in set(fam.model)]
    rr = os.path.join(OUT, "rerun_failed")
    reruns = [json.load(open(f)) for f in sorted(glob.glob(f"{rr}/*.json"))]
    v = verdict(fam)
    out = ["# Phase 10: tuned GNNs / graph transformer vs tuned GBDT (ISPD-19, leave-one-family-out)\n",
           "Label `y_persist12`; metric P@K per design (K = number of positives), averaged over designs (>= 100 positives) "
           "within a family, then over the 6 families (fam-macro). Every model is tuned with the same protocol: Optuna TPE, "
           "24 completed/pruned trials, scored on the inner split of the training families only (both directions); the "
           "selected configuration is retrained with 3 seeds and tested on the held-out family. Intervals: paired Poisson "
           "bootstrap (B = 200, nets resampled within design, the same weights for every model). Δ matched = difference to "
           f"the tuned GBDT on the neural models' input set (`{REFS['matched']}`); Δ best = difference to the best tuned GBDT "
           f"(`{REFS['best']}`). Architectures: `ARCHITECTURES.md`; selected configurations: `SELECTED_CONFIGS.md`.\n",
           "## Verdict (criterion fixed in PLAN.md before the runs)\n",
           "Success = a neural model beats the matched tuned GBDT with the paired 95% interval excluding 0 and >= 4 of 6 "
           "families positive.\n", v.to_markdown(index=False), "",
           f"**{'At least one neural model meets the criterion.' if (v.success == 'YES').any() else 'No neural model meets the criterion: the kill outcome applies (negative result).'}**\n",
           "## What it means\n",
           "- **Every tuned neural model is significantly worse than the matched tuned GBDT** (all six intervals lie below 0; "
           "GATv2 is closest at -0.019, area-weighted GraphSAGE furthest at -0.052). None is ahead on more than 2 of 6 families.",
           "- **The best predictor is a tuned GBDT on size + 1-hop neighbour statistics (0.463)**, statistically tied with "
           "the Phase 4 bar (0.461) and with the untuned Phase 4 hyperparameters (0.462): tuning the GBDT adds nothing "
           "measurable, so the limit is the information in the inputs rather than the learner.",
           "- **Graph learning does not recover more than the hand-built neighbour statistics.** The MLP (no graph) and the "
           "best GNN differ by 0.003; deeper / attention / multi-hop / global-attention models do not help.",
           "- **The neural models generalise worse to unseen families**, most visibly on F8 (GBDT 0.461, neural 0.31-0.38) "
           "and F7 for the GraphSAGE variants.",
           "- **The G-cell congestion features hurt** (tuned GBDT 0.463 -> 0.450 when added, significant): the guide-based "
           "congestion proxy does not transfer across families.",
           "- Size sort alone reaches 0.416; the best model adds +0.047 [+0.040, +0.055].\n",
           "## Deviations from PLAN.md\n",
           "- GINE was not implemented; GATv2 with edge features is the edge-aware model.",
           "- Shared GPUs (another user held 52-58 GB per card): trials that ran out of memory were first recorded as "
           "failures, which biased the search toward small models. Runs were stopped and restarted with (a) wait-and-retry "
           "of the same configuration, (b) a budget counting only completed/pruned trials, (c) gradient accumulation when a "
           "training step does not fit, (d) chunked exact global attention. The first MLP F3 result (19 of 24 trials "
           "failed) is kept on disk as `*_INVALID_19of24oom` and excluded; aborted logs are in `logs/aborted_*`.",
           "- MLP F1/F5 come from the first launch (no failed trials, so unaffected).\n",
           "## P@K\n", pd.DataFrame([row(fam, m) for m in order]).to_markdown(index=False),
           "\n## PR-AUC\n", pd.DataFrame([row(fam, m, "PR-AUC") for m in order]).to_markdown(index=False),
           "\n## Tuning records\n",
           "Per model and held-out family: best inner-split score, trial states (budget = 24 completed + pruned; a FAIL is a "
           "trial that still ran out of GPU memory after the retries, which does not use the budget), and the micro-batches "
           "the final fits needed.\n", tun.round(4).to_markdown(index=False)]
    if reruns:
        out.append("\n### Failed trials re-scored on a free GPU\n")
        for r in reruns:
            for x in r["reruns"]:
                out.append(f"- {r['model']} {r['fold']} trial {x['trial']}: inner {x['inner']:.4f} "
                           f"(selected configuration: {r['selected_inner']:.4f})")
            out.append(f"- beats the selected configuration: {'yes' if r['beats_selected'] else 'no'}"
                       f"{'' if r['beats_selected'] else ' (the selection is unchanged)'}")
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    if "--report-only" in sys.argv:
        per, fam = pd.read_csv(f"{OUT}/per_design.csv"), pd.read_csv(f"{OUT}/boot_family.csv")
    else:
        per, fam = compute()
        per.to_csv(f"{OUT}/per_design.csv", index=False); fam.to_csv(f"{OUT}/boot_family.csv", index=False)
    tun = tuning_summary(); tun.to_csv(f"{OUT}/tuning_summary.csv", index=False)
    report(per, fam, tun)
