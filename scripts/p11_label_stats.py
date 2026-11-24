#!/usr/bin/env python3
"""Phase 11 part A: how the new labels relate to y_persist12 and to net size, per design.
Reads data/<d>/labels11.parquet (p11_labels.py) and nodes.parquet. Writes results/phase11/LABELS.md and label_stats.csv.
Columns per design and label: positives, base rate, overlap with y_persist12 (fraction of the label's positives that are
y_persist12 / y_any, Jaccard), and how well size alone ranks the label (PR-AUC and P@K of est_vertices; random PR-AUC =
base rate)."""
import numpy as np, pandas as pd
from sklearn.metrics import average_precision_score
from nnlib import DATA, DESIGNS, P, FAMILY_OF, rank_metrics

OUT = f"{P}/results/phase11"
LABS = ["y_persist12", "y_any", "y_drv", "y_detour"]


def main():
    rows = []
    for d in DESIGNS:
        n = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx", "y_persist12", "y_any", "est_vertices"])
        l = pd.read_parquet(f"{DATA}/{d}/labels11.parquet")
        assert (n.netIdx.values == l.netIdx.values).all()
        z = pd.concat([n, l.drop(columns="netIdx")], axis=1)
        for lab in LABS:
            y = z[lab].values.astype(int); k = int(y.sum())
            r = {"design": d, "family": FAMILY_OF[d], "label": lab, "pos": k, "rate": k / len(y)}
            if k > 0:
                r["frac_persist12"] = float(z.y_persist12.values[y == 1].mean())
                r["frac_any"] = float(z.y_any.values[y == 1].mean())
                both = int(((y == 1) & (z.y_persist12.values == 1)).sum())
                r["jaccard_persist12"] = both / max(int(((y == 1) | (z.y_persist12.values == 1)).sum()), 1)
                r["size_prauc"] = float(average_precision_score(y, z.est_vertices.values))
                r["size_pak"] = rank_metrics(y, z.est_vertices.values)["P@K"]
            rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/label_stats.csv", index=False)
    out = ["# Phase 11 part A: labels\n",
           "Per design: positives, overlap with y_persist12, and how well net size alone (est_vertices) ranks each label. "
           "`frac p12` / `frac any` = fraction of the label's positives that are y_persist12 / y_any (rerouted at least "
           "once). `size P@K` = precision of the size ranking at K = positives (random = base rate). Built by "
           "scripts/p11_labels.py (labels) and scripts/p11_label_stats.py.\n",
           "- `y_drv`: net named in a violation of the baseline's Innovus verify_drc report. Violations that name no net (cell "
           "pin vs cell blockage inside a cell) cannot be attributed and are excluded; power nets (VDD/VSS) named in a short "
           "are not signal nets (the 'unmatched names' in labels_build.log), and the signal net of such a short is counted. "
           "ispd18_test1/2 have only cell-internal violations and ispd19_test1/3 have none, so y_drv has no positives there.",
           "- `y_detour`: top 10% of routed wirelength / pin HPWL within the design and pin-count bucket.\n"]
    for lab in ["y_drv", "y_detour"]:
        s = t[t.label == lab].copy()
        p = t[t.label == "y_persist12"].set_index("design")
        s["p12 pos"] = s.design.map(p.pos); s["p12 size P@K"] = s.design.map(p.size_pak)
        cols = ["design", "pos", "rate", "frac_persist12", "frac_any", "jaccard_persist12", "size_pak", "p12 pos", "p12 size P@K"]
        out += [f"## {lab}\n", s[cols].rename(columns={"frac_persist12": "frac p12", "frac_any": "frac any",
                "jaccard_persist12": "Jaccard p12", "size_pak": "size P@K"}).round(3).to_markdown(index=False), ""]
        u = s[s.pos >= 100]
        out.append(f"Designs with >= 100 positives: {len(u)}. Mean over them: frac p12 {u.frac_persist12.mean():.3f}, "
                   f"frac any {u.frac_any.mean():.3f}, size P@K {u.size_pak.mean():.3f} "
                   f"(y_persist12 on the same designs: {u['p12 size P@K'].mean():.3f}).\n")
    open(f"{OUT}/LABELS.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
