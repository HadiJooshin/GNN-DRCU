#!/usr/bin/env python3
"""Phase 11 C oracle stage: tables and the go/no-go of results/phase11/PLAN.md ("C, oracle stage").
Innovus: run/nn_p11_eval/<d>/<arm>/eval_eval.score.rpt (baseline: run/nn_p9_eval/<d>/baseline, same DEF as the dump run).
Router (deterministic): vertex-work = sum of estimatedNumOfVertices over all (re)routes (census), reroutes after iteration 0,
nets still violating at the end (netvio.csv iter = -1). Baseline router numbers from the dump run (byte-identical DEF).
Outputs results/phase11/C_oracle.csv, C_oracle.md"""
import os, re
import numpy as np, pandas as pd

R, E9, E = "/home/hadi/drcu/run/nn_p11", "/home/hadi/drcu/run/nn_p9_eval", "/home/hadi/drcu/run/nn_p11_eval"
OUT = "/home/hadi/drcu/nnproj/results/phase11"
DES = ["ispd18_test5", "ispd18_test10", "ispd19_test7", "ispd19_test4"]
ARMS = ["g2_drv", "g2_rs1", "g2_rs2", "g4_drv", "g4_rs1", "g4_rs2", "x2_all", "x2_drv", "x2_ru1", "x2_ru2"]
DRV = ["Number of metal/cut shorts", "Area of metal/cut shorts", "#min-area violations", "#PRL violation",
       "#EOL Spacing violation", "#Cut Spacing violation", "#Adj. Cut Spacing violation", "#Corner Spacing violation"]


def innovus(p):
    t = open(f"{p}/eval_eval.score.rpt").read()
    row = lambda k: [float(x) for x in re.search(rf"\|\s*{re.escape(k)}\s*\|([^\n]*)", t).group(1).split("|")[:4]]
    r = {"score": float(re.search(r"Total Score \|\s*([0-9.]+)", t).group(1)), "valid": "Solution is valid" in t,
         "open_nets": row("#open nets")[0], "wl_score": row("Total wire length")[3],
         "via_score": row("Total SCut via count")[3], "drv_score": sum(row(k)[3] for k in DRV),
         "shorts": row("Number of metal/cut shorts")[0]}
    r["n_drv"] = sum(row(k)[0] for k in DRV if not k.startswith("Area"))
    return r


def router(p, d):
    c = pd.read_csv(f"{p}/{d}.solution.def.census.csv", usecols=["iter", "estimatedNumOfVertices"])
    nv = pd.read_csv(f"{p}/netvio.csv", usecols=["iter"])
    return {"vertex_work": int(c.estimatedNumOfVertices.sum()), "reroutes": int((c.iter > 0).sum()),
            "unresolved": int((nv.iter == -1).sum())}


def main():
    rows = []
    for d in DES:
        rows.append({"design": d, "arm": "baseline", **innovus(f"{E9}/{d}/baseline"), **router(f"{R}/{d}/dump", d)})
        for a in ARMS:
            rows.append({"design": d, "arm": a, **innovus(f"{E}/{d}/{a}"), **router(f"{R}/{d}/{a}", d)})
    t = pd.DataFrame(rows)
    b = t[t.arm == "baseline"].set_index("design")
    for c in ("score", "drv_score", "vertex_work"):
        t[c + "_rel"] = t[c] / t.design.map(b[c]) - 1
    t.to_csv(f"{OUT}/C_oracle.csv", index=False)
    S = t.pivot(index="design", columns="arm", values="score").loc[DES]
    rel = lambda x, y: (S[x] / S[y] - 1)          # < 0: x better than y

    verdict = []
    for lev, o, r1, r2 in (("L1 k=2", "g2_drv", "g2_rs1", "g2_rs2"), ("L1 k=4", "g4_drv", "g4_rs1", "g4_rs2"),
                           ("L2 n=2", "x2_drv", "x2_ru1", "x2_ru2")):
        mr = (S[r1] + S[r2]) / 2
        gain = -(S[o] / mr - 1).mean(); spread = ((S[r1] - S[r2]).abs() / mr).mean()
        c1 = int((S[o] < S["baseline"]).sum()); c2 = int(((S[o] < S[r1]) & (S[o] < S[r2])).sum())
        ok = c1 >= 3 and c2 >= 3 and gain > spread
        v = {"lever": lev, "oracle < baseline": f"{c1}/4", "oracle < both random": f"{c2}/4",
             "mean gain vs random": f"{100 * gain:+.2f}%", "random spread": f"{100 * spread:.2f}%"}
        if lev.startswith("L2"):
            ga = -rel(o, "x2_all").mean(); ca = int((S[o] < S["x2_all"]).sum())
            vw = t[t.arm.isin([o, "x2_all"])].pivot(index="design", columns="arm", values="vertex_work").loc[DES]
            cheaper = bool((vw[o] < vw["x2_all"]).all())
            beats_all = ca >= 3 and ga > 0
            matches = abs(ga) <= spread and cheaper
            v.update({"oracle < x2_all": f"{ca}/4", "mean gain vs x2_all": f"{100 * ga:+.2f}%",
                      "vertex-work < x2_all (all 4)": cheaper})
            ok = ok and (beats_all or matches)
        v["valid"] = bool(t[t.arm.isin([o, r1, r2])].valid.all())
        v["verdict"] = "GO" if ok and v["valid"] else "NO-GO"
        verdict.append(v)

    fmt = lambda x: f"{100 * x:+.2f}%"
    tab = pd.DataFrame({a: [fmt(rel(a, "baseline")[d]) for d in DES] for a in ARMS}, index=DES)
    out = ["# Phase 11 C, oracle stage: results\n",
           "Official ISPD-19 Innovus score (lower is better), relative to the baseline (the dataset run). 4 dev designs, "
           "10 arms each, all solutions valid unless stated. Rule fixed in PLAN.md before the runs. Dr. CU is deterministic; "
           "the spread is between the two random sets.\n",
           "g{k}_*: listed nets get k extra pitches of guide expansion in iteration 0. x2_*: 2 extra RRR iterations after the "
           "normal 4, rerouting only listed nets still violating (x2_all: every violating net). drv = oracle (nets in the "
           "baseline's Innovus DRC report), rs = size-matched random, ru = random among the baseline's unresolved nets.\n",
           "## Verdict\n", pd.DataFrame(verdict).to_markdown(index=False),
           "\n## Innovus score vs baseline\n", tab.to_markdown(),
           "\n## Details per arm\n",
           t.assign(score_rel=t.score_rel.map(fmt), drv_score_rel=t.drv_score_rel.map(fmt),
                    vertex_work_rel=t.vertex_work_rel.map(fmt))[
               ["design", "arm", "valid", "score", "score_rel", "drv_score", "drv_score_rel", "n_drv", "wl_score", "via_score",
                "unresolved", "reroutes", "vertex_work_rel"]].to_markdown(index=False)]
    open(f"{OUT}/C_oracle.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out[:6]))


if __name__ == "__main__":
    main()
