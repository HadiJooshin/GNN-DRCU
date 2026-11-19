#!/usr/bin/env python3
"""Phase 7 metrics: skip-reroute experiments (deterministic quantities only; same per-run parser as Phase 6).

Variants: cap1/cap2 = online rule, a net is no longer rerouted after 1/2 RRR reroutes (no prediction);
iters_m1 = one RRR iteration fewer (existing -rrrIters option; also changes the per-iteration cost ramp);
skip_<list>_f<R> = the listed nets keep their current route from RRR iteration R on.
Lists: a = oracle hopeless nets (rerouted in every RRR iteration of the baseline), b = size top-K,
c = model top-K, r1-r3 = K random nets; K = number of hopeless nets.
frac = (method - baseline) / (oracle - baseline), oracle = skip_a with the same start iteration.
Outputs: results/phase7/{metrics.csv, REPORT.md}
"""
import os, re
import numpy as np, pandas as pd
import p6_metrics

RUN = "/home/hadi/drcu/run/nn_p7"
OUT = "/home/hadi/drcu/nnproj/results/phase7"
p6_metrics.RUN = RUN
ORDER = ["baseline", "cap1", "cap2", "iters_m1",
         "skip_a_f1", "skip_b_f1", "skip_c_f1", "skip_r1_f1", "skip_r2_f1", "skip_r3_f1",
         "skip_a_f2", "skip_b_f2", "skip_c_f2", "skip_r1_f2"]
NAME = {"a": "oracle", "b": "size", "c": "model", "r1": "random 1", "r2": "random 2", "r3": "random 3"}


def label(v):
    if v == "baseline":
        return "baseline"
    if v.startswith("cap"):
        return f"online: max {v[3:]} RRR reroute(s) per net"
    if v == "iters_m1":
        return "one RRR iteration fewer (-rrrIters 3)"
    _, l, f = v.split("_")
    return f"skip {NAME[l]} list from RRR iter {f[1:]}"


def skipped(d, v):
    log = open(f"{RUN}/{d}/{v}/{d}.log").read()
    m = re.findall(r"P7 skip-reroute: iter \d+, violating \d+, skipped \(list\) (\d+), skipped \(cap\) (\d+)", log)
    return sum(int(a) + int(b) for a, b in m)


def frac(m, b, o):
    if not np.isfinite(o - b) or (o - b) >= 0:
        return np.nan
    return (m - b) / (o - b)


def f2(x, fmt):
    return "n/a" if not np.isfinite(x) else format(x, fmt)


def main():
    rows = []
    for d in sorted(os.listdir(RUN)):
        for v in ORDER:
            if os.path.exists(f"{RUN}/{d}/{v}/{d}.log"):
                r = p6_metrics.run_metrics(d, v)
                if r:
                    r["skipped_net_iters"] = skipped(d, v)
                    rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/metrics.csv", index=False)
    out = ["# Phase 7: skip rerouting nets predicted to stay unresolved\n",
           "Deterministic quantities only. vertex-work = Σ estimatedNumOfVertices over every maze call (runtime proxy). "
           "Score = Dr. CU's built-in ISPD-19 score estimate (lower is better). Δ% vs baseline. "
           "A skipped net keeps its current (violating) route. `frac` = (method − baseline)/(oracle − baseline), "
           "oracle = the oracle list with the same start iteration; n/a when the oracle is not better than baseline. "
           "**WORSE** (…) = worse than baseline on the listed quantities. Wall clock is context only.\n"]
    for d, g in df.groupby("design", sort=False):
        g = g.set_index("variant")
        b = g.loc["baseline"]
        iters = sorted(int(c[6:]) for c in g.columns if c.startswith("n_iter"))
        out.append(f"\n## {d}\n")
        tab = []
        for v in [x for x in ORDER if x in g.index]:
            r = g.loc[v]
            row = {"variant": label(v), "vertex-work": f"{r.vw_total:,.0f}",
                   "Δ vw %": "" if v == "baseline" else f"{100 * (r.vw_total / b.vw_total - 1):+.2f}",
                   "skipped (net·iters)": f"{int(r.skipped_net_iters):,}",
                   "rerouted/round": " / ".join(f"{int(r[f'n_iter{i}']):,}" for i in iters if pd.notna(r.get(f"n_iter{i}"))),
                   "unresolved": f"{int(r.unresolved):,}",
                   "score": f"{r.score:,.0f}",
                   "Δ score %": "" if v == "baseline" else f"{100 * (r.score / b.score - 1):+.3f}",
                   "WL": f"{r.wl:,.0f}", "vias": f"{r.vias:,.0f}", "short": f"{r.short:,.1f}", "space": f"{r.space:,.0f}"}
            if v.startswith("skip_") and not v.startswith("skip_a"):
                o = "skip_a_" + v.split("_")[2]
                if o in g.index:
                    row["frac vw"] = f2(frac(r.vw_total, b.vw_total, g.loc[o].vw_total), "+.2f")
                    row["frac score"] = f2(frac(r.score, b.score, g.loc[o].score), "+.2f")
            worse = [n for n, x, y in (("vw", r.vw_total, b.vw_total), ("score", r.score, b.score),
                                       ("unresolved", r.unresolved, b.unresolved)) if x > y]
            row["flag"] = f"**WORSE** ({', '.join(worse)})" if v != "baseline" and worse else ""
            row["wall s (context)"] = f"{r.wall_s:,.0f}" if pd.notna(r.get("wall_s")) else ""
            tab.append(row)
        out.append(pd.DataFrame(tab).fillna("").to_markdown(index=False))
        rs = [v for v in ("skip_r1_f1", "skip_r2_f1", "skip_r3_f1") if v in g.index]
        if rs and "skip_c_f1" in g.index:
            dv = 100 * (g.loc[rs].vw_total / b.vw_total - 1); ds = 100 * (g.loc[rs].score / b.score - 1)
            m = g.loc["skip_c_f1"]
            mv, ms = 100 * (m.vw_total / b.vw_total - 1), 100 * (m.score / b.score - 1)
            out.append(f"\nModel list vs {len(rs)} random lists of the same size (from iter 1): random Δ vw % "
                       f"[{dv.min():+.2f}, {dv.max():+.2f}], model {mv:+.2f}; random Δ score % "
                       f"[{ds.min():+.3f}, {ds.max():+.3f}], model {ms:+.3f}.")
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
