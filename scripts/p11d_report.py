#!/usr/bin/env python3
"""Phase 11 D (PLAN.md section D): frozen extra-iteration set (x2_frz) vs plain extra iterations (x2_all) on 20 designs.
Innovus scores (run/nn_p11_eval; baseline run/nn_p9_eval), router vertex-work and unresolved nets (deterministic).
Outputs results/phase11/D_freeze.csv, D_freeze.md"""
import re
import numpy as np, pandas as pd
from scipy.stats import binomtest
from p11c_report import innovus, router, R, E9, E, OUT

DES = [f"ispd18_test{i}" for i in range(1, 11)] + [f"ispd19_test{i}" for i in range(1, 11)]
DEV = {"ispd18_test5", "ispd18_test10", "ispd19_test7", "ispd19_test4"}


def main():
    rows = []
    for d in DES:
        rows.append({"design": d, "arm": "baseline", **innovus(f"{E9}/{d}/baseline"), **router(f"{R}/{d}/dump", d)})
        for a in ("x2_all", "x2_frz"):
            rows.append({"design": d, "arm": a, **innovus(f"{E}/{d}/{a}"), **router(f"{R}/{d}/{a}", d)})
    t = pd.DataFrame(rows); t.to_csv(f"{OUT}/D_freeze.csv", index=False)
    p = lambda c: t.pivot(index="design", columns="arm", values=c).loc[DES]
    S, V, U = p("score"), p("vertex_work"), p("unresolved")
    w = pd.DataFrame({"dev": [d in DEV for d in DES],
                      "x2_all vs base": S.x2_all / S.baseline - 1, "x2_frz vs base": S.x2_frz / S.baseline - 1,
                      "frz vs all": S.x2_frz / S.x2_all - 1,
                      "vertex-work frz vs all": V.x2_frz / V.x2_all - 1,
                      "unresolved base": U.baseline, "unresolved all": U.x2_all, "unresolved frz": U.x2_frz}, index=DES)

    def summ(m, name):
        x = w[m]["frz vs all"]; b, l, e = int((x < 0).sum()), int((x > 0).sum()), int((x == 0).sum())
        pv = binomtest(b, b + l).pvalue if b + l else float("nan")
        return {"designs": name, "n": int(m.sum()), "frz better": b, "frz worse": l, "identical": e,
                "mean frz vs all": f"{100 * x.mean():+.3f}%", "median": f"{100 * x.median():+.3f}%",
                "sign test p (ties dropped)": f"{pv:.2f}"}
    allm = np.ones(len(w), bool)
    s = [summ(allm, "all 20"), summ(~w.dev.values, "16 not used to find the effect"), summ(w.dev.values, "4 dev designs")]
    ok = s[0]["frz better"] >= 14 and w["frz vs all"].mean() < 0 and t.valid.all()
    f = w.copy()
    for c in ("x2_all vs base", "x2_frz vs base", "frz vs all", "vertex-work frz vs all"):
        f[c] = f[c].map(lambda v: f"{100 * v:+.3f}%")
    out = ["# Phase 11 D: frozen extra-iteration set vs plain extra iterations (20 designs)\n",
           "x2_all = 2 extra RRR iterations on every violating net; x2_frz = the same, limited to the nets violating when the "
           "normal 4 iterations end (`-extraRrrFreeze 1`, router-only, no prediction). Official Innovus score, lower is "
           f"better; all 60 solutions valid: {bool(t.valid.all())}. Criterion fixed in PLAN.md section D: x2_frz better "
           "than x2_all on >= 14 of 20 designs and mean relative change < 0.\n",
           f"## Verdict: **{'success' if ok else 'criterion not met'}**\n",
           pd.DataFrame(s).to_markdown(index=False), "\n## Per design\n", f.to_markdown()]
    open(f"{OUT}/D_freeze.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
