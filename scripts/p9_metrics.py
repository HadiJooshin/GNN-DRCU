#!/usr/bin/env python3
"""Phase 9 metrics: route the true critical nets first (D5 two-phase, iteration 0) on every ISPD-18/19 design.
Baseline = dataset run (run/nn_v1; ispd19_test9: run/nn_p6 baseline), the run the labels come from.
Oracle = y_persist12 nets routed first; random = K random nets routed first (control).
Sources: run/nn_p9/<d>/{d5_oracle,d5_rand1}; for ispd19_test3/4/5/9 the Phase 6 runs d5_a / d5_r1.
persist12 = nets rerouted in RRR iterations 1 and 2 (the label). Score = Dr. CU's built-in ISPD-19 estimate.
Outputs: results/phase9/{metrics.csv, REPORT.md}"""
import re
import numpy as np, pandas as pd

R = "/home/hadi/drcu/run"
OUT = "/home/hadi/drcu/nnproj/results/phase9"
DESIGNS = [f"ispd18_test{i}" for i in range(1, 11)] + [f"ispd19_test{i}" for i in range(1, 11)]
P6 = {"ispd19_test3", "ispd19_test4", "ispd19_test5", "ispd19_test9"}


def paths(d):
    base = f"{R}/nn_p6/{d}/baseline" if d == "ispd19_test9" else f"{R}/nn_v1/{d}"
    if d in P6:
        # Phase 6 had no random control on ispd19_test9 (would be nn_p9/ispd19_test9/d5_rand1)
        rnd = f"{R}/nn_p9/{d}/d5_rand1" if d == "ispd19_test9" else f"{R}/nn_p6/{d}/d5_r1"
        return {"baseline": base, "oracle": f"{R}/nn_p6/{d}/d5_a", "random": rnd}
    return {"baseline": base, "oracle": f"{R}/nn_p9/{d}/d5_oracle", "random": f"{R}/nn_p9/{d}/d5_rand1"}


def one(d, p):
    log = open(f"{p}/{d}.log").read()
    c = pd.read_csv(f"{p}/{d}.solution.def.census.csv", usecols=["iter", "netIdx", "estimatedNumOfVertices"])
    s1, s2 = set(c.netIdx[c.iter == 1]), set(c.netIdx[c.iter == 2])
    r = {"persist12": len(s1 & s2), "vw": int(c.estimatedNumOfVertices.sum()),
         "rerouted_r1": len(s1), "score": float(re.findall(r"total score = ([0-9.e+]+)", log)[-1])}
    for key, name in (("wirelength", "wl"), ("# vias", "vias"), ("short", "short"), ("space", "space")):
        m = re.findall(rf"\] {re.escape(key)}\s*\|\s*([0-9.e+]+)\s*\|", log)
        r[name] = float(m[-1]) if m else 0.0
    t = re.search(r"Elapsed \(wall clock\) time \(h:mm:ss or m:ss\): (\S+)", log)
    if t:
        parts = [float(x) for x in t.group(1).split(":")]
        r["wall_s"] = sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
    return r


def innovus(d, arm):
    """Official ISPD-19 evaluator (Innovus 21.1) on this arm's DEF: run/nn_p9_eval/<d>/<arm>/eval_eval.score.rpt."""
    try:
        t = open(f"{R}/nn_p9_eval/{d}/{arm}/eval_eval.score.rpt").read()
    except FileNotFoundError:
        return {}
    m = re.search(r"Total Score \|\s*([0-9.]+)", t)
    o = re.search(r"#open nets \|\s*([0-9]+)", t)
    return {"official": float(m.group(1)) if m else np.nan, "open_nets": int(o.group(1)) if o else np.nan,
            "valid": "PASS : Solution is valid" in t}


def main():
    rows = []
    for d in DESIGNS:
        for arm, p in paths(d).items():
            try:
                rows.append({"design": d, "arm": arm, **one(d, p), **innovus(d, arm)})
            except (FileNotFoundError, IndexError):
                rows.append({"design": d, "arm": arm, **innovus(d, arm)})  # run missing or unfinished
    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/metrics.csv", index=False)
    pct = lambda a, b: 100 * (a / b - 1)
    fmt = lambda v, f: "not run" if not np.isfinite(v) else format(v, f) + "%"
    tab = []
    for d, g in df.groupby("design", sort=False):
        g = g.set_index("arm"); b, o, x = g.loc["baseline"], g.loc["oracle"], g.loc["random"]
        tab.append({"design": d, "K (critical)": f"{int(b.persist12):,}",
                    "Δ persistent: oracle": f"{pct(o.persist12, b.persist12):+.1f}%",
                    "Δ persistent: random": fmt(pct(x.persist12, b.persist12), "+.1f"),
                    "Δ score: oracle": f"{pct(o.score, b.score):+.2f}%", "Δ score: random": fmt(pct(x.score, b.score), "+.2f"),
                    "Δ official: oracle": fmt(pct(o.get("official", np.nan), b.get("official", np.nan)), "+.2f"),
                    "Δ official: random": fmt(pct(x.get("official", np.nan), b.get("official", np.nan)), "+.2f"),
                    "valid (b/o/r)": "/".join("-" if pd.isna(r.get("valid")) else ("yes" if r.get("valid") else "NO") for r in (b, o, x)),
                    "Δ vertex-work: oracle": f"{pct(o.vw, b.vw):+.2f}%", "Δ vertex-work: random": fmt(pct(x.vw, b.vw), "+.2f"),
                    "Δ wall (context): oracle / random": f"{pct(o.wall_s, b.wall_s):+.0f}% / " + fmt(pct(x.wall_s, b.wall_s), "+.0f")})
    t = pd.DataFrame(tab)
    out = ["# Phase 9: route the true critical nets first, every ISPD-18/19 benchmark (Dr. CU)\n",
           "Oracle = the design's y_persist12 nets (rerouted in RRR rounds 1 and 2 of the baseline) routed first in "
           "iteration 0 (D5 two-phase); random = the same number of random nets routed first (control). Δ vs the baseline "
           "run the labels come from. Persistent = nets rerouted in rounds 1 and 2. Score = Dr. CU's built-in ISPD score "
           "estimate (lower is better). Vertex-work = Σ estimatedNumOfVertices over all maze calls (deterministic runtime "
           "proxy). Wall clock is context only (shared machine; parallel vs sequential runs).\n", t.to_markdown(index=False)]
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print(t.to_string(index=False))


if __name__ == "__main__":
    main()
