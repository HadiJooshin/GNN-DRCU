#!/usr/bin/env python3
"""Checkpoint-2 tables from results/phase2/*.csv -> results/phase2/REPORT.md"""
import os, numpy as np, pandas as pd
from nnlib import P, MIN_POS_MACRO, LABELS

D = os.path.join(P, "results", "phase2")
ORDER = ["random", "size_sort", "best_single", "logreg", "gbdt", "logreg+dens", "gbdt+dens", "gbdt+design"]
COLS = ["P@K", "lift@K", "P@1%", "P@5%", "R@5%", "P@10%", "R@10%", "PR-AUC"]


def group_table(proto, label, models=ORDER):
    m = pd.read_csv(f"{D}/metrics_{proto}.csv"); pl = pd.read_csv(f"{D}/pooled_{proto}.csv")
    m = m[m.label == label]; pl = pl[pl.label == label]
    rows = []
    for grp, pref in (("ISPD-18", "ispd18"), ("ISPD-19", "ispd19"), ("all", "ispd")):
        S = m[m.design.str.startswith(pref) & (m.pos_p12 >= MIN_POS_MACRO)]
        for model in models:
            s = S[S.model == model]
            if len(s):
                rows.append({"group": grp, "model": model, "agg": f"macro/{s.design.nunique()}", **s[COLS].mean().round(3).to_dict()})
            p = pl[(pl.group == grp) & (pl.model == model)]
            if len(p):
                rows.append({"group": grp, "model": model, "agg": "pooled", **p[COLS].iloc[0].round(3).to_dict()})
    return pd.DataFrame(rows)


def per_design(proto, label, metric):
    m = pd.read_csv(f"{D}/metrics_{proto}.csv"); m = m[m.label == label]
    t = m.pivot_table(index=["design"], columns="model", values=metric)
    t = t[[c for c in ORDER if c in t.columns]]
    info = m.drop_duplicates("design").set_index("design")[["pos", "base", "pos_p12"]]
    t = info.join(t).sort_values("pos")
    t["family"] = [__import__("nnlib").FAMILY_OF[d] for d in t.index]
    return t.round(3)


def main():
    out = ["# Phase 2 results (Checkpoint 2)\n",
           f"Primary label y_persist12. Macro = mean over designs with >= {MIN_POS_MACRO} y_persist12 positives; "
           "pooled = all held-out nets ranked together. K = number of positives. Random = exact expectation.\n"]
    out.append("## 1. Leave-one-family-out (main), y_persist12\n")
    out.append(group_table("lofo", LABELS[0]).to_markdown(index=False))
    out.append("\n## 2. Per design, LOFO, y_persist12: P@K\n")
    out.append(per_design("lofo", LABELS[0], "P@K").to_markdown())
    out.append("\n## 3. Per design, LOFO, y_persist12: PR-AUC\n")
    out.append(per_design("lofo", LABELS[0], "PR-AUC").to_markdown())
    for lab in LABELS[1:]:
        out.append(f"\n## 4. Secondary label {lab}, LOFO (macro and pooled)\n")
        out.append(group_table("lofo", lab, ["random", "size_sort", "best_single", "logreg", "gbdt"]).to_markdown(index=False))
    for proto, title in (("x19to18", "Train ISPD-19 -> test ISPD-18"), ("x18to19", "Train ISPD-18 -> test ISPD-19")):
        if os.path.exists(f"{D}/metrics_{proto}.csv"):
            out.append(f"\n## 5. Cross-contest: {title} (training drops the test family), y_persist12\n")
            g = group_table(proto, LABELS[0]); out.append(g[g.group != "all"].to_markdown(index=False))
    if os.path.exists(f"{D}/metrics_within.csv"):
        out.append("\n## 6. Within-design random 70/30 split (SECONDARY, OPTIMISTIC: same designs and netlists in train and test)\n")
        out.append(group_table("within", LABELS[0]).to_markdown(index=False))
    f = pd.read_csv(f"{D}/fits_lofo.csv")
    bs = f[(f.model == "best_single")][["fold", "label", "feature", "sign", "train_macro_ap"]]
    out.append("\n## 7. Best single feature chosen on the training designs per fold\n")
    out.append(bs.to_markdown(index=False))
    g = f[(f.model == "gbdt") & (f.label == LABELS[0])][["fold", "top_gain", "fit_s"]]
    out.append("\n## 8. GBDT top-5 features by gain (y_persist12), per fold\n")
    out.append(g.to_markdown(index=False))
    open(f"{D}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
