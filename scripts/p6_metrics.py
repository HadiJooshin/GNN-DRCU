#!/usr/bin/env python3
"""Phase 6 metrics: deterministic routing outcomes per design and variant, deltas vs baseline, fraction of oracle.

Per run (from the census and the router log):
  vw_total   sum of estimatedNumOfVertices over every maze call (all iterations) = vertex-work
  vw_rrr     the same over RRR iterations (iter >= 1) only
  n_iter<i>  nets routed in RRR iteration i (reroutes per round)
  persist12  nets routed in both iteration 1 and 2;  persist_all  nets routed in every RRR iteration
  unresolved D8 would-requeue count after the loop
  score, wl, vias, short, space   Dr. CU's own estimated ISPD-19 score and its components (metric columns)
  wall_s     run_total wall clock (context only; shared machine, never used for conclusions)
Fraction of oracle recovered = (method - baseline) / (oracle - baseline), for vertex-work and score:
  D5 runs vs d5_a; D6 guide maps vs the same map type built from the true labels (d6_a_guide / d6_a_guide_r2);
  every D6 run is also given vs the final-history oracle (d6_a_oracle).
Outputs: results/phase6/{metrics.csv, REPORT.md}
"""
import glob, os, re
import numpy as np, pandas as pd

RUN = "/home/hadi/drcu/run/nn_p6"
OUT = "/home/hadi/drcu/nnproj/results/phase6"
ORDER = ["baseline", "d5_a", "d5_b", "d5_c", "d6_a_oracle", "d6_a_guide", "d6_b_guide", "d6_c_guide",
         "d6_a_guide_r2", "d6_b_guide_r2", "d6_c_guide_r2",
         "d6_a_guide_x0.1", "d6_a_guide_x0.01",
         "d5_r1", "d5_r2", "d5_r3", "d6_r1_guide", "d6_r2_guide", "d6_r3_guide"]
LABEL = {"baseline": "baseline", "d5_a": "D5 two-phase, oracle nets", "d5_b": "D5 two-phase, size-sort nets",
         "d5_c": "D5 two-phase, model nets", "d6_a_oracle": "D6 oracle final hist map",
         "d6_a_guide": "D6 guide map, oracle nets", "d6_b_guide": "D6 guide map, size-sort nets",
         "d6_c_guide": "D6 guide map, model nets", "d6_a_guide_r2": "D6 guide map ≥2 overlap, oracle nets",
         "d6_b_guide_r2": "D6 guide map ≥2 overlap, size-sort nets", "d6_c_guide_r2": "D6 guide map ≥2 overlap, model nets",
         "d6_a_guide_x0.1": "D6 guide map, oracle nets, 0.1x strength",
         "d6_a_guide_x0.01": "D6 guide map, oracle nets, 0.01x strength",
         **{f"d5_r{i}": f"reorder: D5 two-phase, random nets (seed {i})" for i in (1, 2, 3)},
         **{f"d6_r{i}_guide": f"reorder: D6 guide map, random nets (seed {i})" for i in (1, 2, 3)}}
REF = {"d5_b": "d5_a", "d5_c": "d5_a", "d6_b_guide": "d6_a_guide", "d6_c_guide": "d6_a_guide",
       "d6_b_guide_r2": "d6_a_guide_r2", "d6_c_guide_r2": "d6_a_guide_r2"}


def run_metrics(d, v):
    p = f"{RUN}/{d}/{v}"
    log = open(f"{p}/{d}.log").read()
    if "total score" not in log:
        return None
    c = pd.read_csv(f"{p}/{d}.solution.def.census.csv", usecols=["iter", "netIdx", "estimatedNumOfVertices"])
    r = {"design": d, "variant": v,
         "vw_total": int(c.estimatedNumOfVertices.sum()),
         "vw_rrr": int(c[c.iter >= 1].estimatedNumOfVertices.sum())}
    iters = sorted(i for i in c.iter.unique() if i >= 1)
    sets = {i: set(c.netIdx[c.iter == i]) for i in iters}
    for i in iters:
        r[f"n_iter{i}"] = len(sets[i])
    r["persist12"] = len(sets.get(1, set()) & sets.get(2, set()))
    r["persist_all"] = len(set.intersection(*sets.values())) if sets else 0
    m = re.search(r"final unresolved nets after RRR \(would-requeue count\) = (\d+)", log)
    r["unresolved"] = int(m.group(1)) if m else np.nan
    for key, name in (("wirelength", "wl"), ("# vias", "vias"), ("short", "short"), ("space", "space")):
        m = re.findall(rf"\] {re.escape(key)}\s*\|\s*([0-9.e+]+)\s*\|", log)
        r[name] = float(m[-1])
    r["score"] = float(re.findall(r"total score = ([0-9.e+]+)", log)[-1])
    t = glob.glob(f"{p}/*.timing.csv")
    if t:
        z = pd.read_csv(t[0], header=None, names=["b", "iter", "phase", "wall"])
        r["wall_s"] = float(z[z.phase == "run_total"].wall.iloc[-1])
    return r


def frac(m, b, o):
    if not np.isfinite(o - b) or (o - b) >= 0:  # oracle no better than baseline: undefined
        return np.nan
    return (m - b) / (o - b)


def main():
    rows = []
    for d in sorted(os.listdir(RUN)):
        for v in ORDER:
            if os.path.exists(f"{RUN}/{d}/{v}/{d}.log"):
                r = run_metrics(d, v)
                if r:
                    rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/metrics.csv", index=False)
    out = ["# Phase 6: does the predictor help routing?\n",
           "Deterministic quantities only. vertex-work = Σ estimatedNumOfVertices over every maze call (the router's "
           "own search-size estimate, all iterations). Score = Dr. CU's built-in estimate of the ISPD-19 score "
           "(0.5·WL + 2·vias + 500·short area + 500·#spacing; Innovus is not available, so not the official "
           "evaluator). Lower is better for both. Δ% vs baseline. `frac` = fraction of the oracle's change recovered "
           "= (method − baseline)/(oracle − baseline); the oracle for D5 is the oracle-net list, for D6 guide maps "
           "the same map built from the true labels; `frac vs final-hist` uses the oracle final history map. "
           "'n/a' = the oracle itself is not better than baseline, so the fraction is undefined. "
           "**WORSE** (…) = worse than baseline on the listed quantities (vertex-work, score, unresolved nets). Wall clock is context only (shared machine).\n"]
    for d, g in df.groupby("design", sort=False):
        g = g.set_index("variant")
        b = g.loc["baseline"]
        iters = sorted(int(c[6:]) for c in g.columns if c.startswith("n_iter"))
        out.append(f"\n## {d}\n")
        tab = []
        for v in [x for x in ORDER if x in g.index]:
            r = g.loc[v]
            row = {"variant": LABEL[v], "vertex-work": f"{r.vw_total:,.0f}",
                   "Δ vw %": "" if v == "baseline" else f"{100 * (r.vw_total / b.vw_total - 1):+.2f}",
                   "RRR vw": f"{r.vw_rrr:,.0f}",
                   "reroutes/round": " / ".join(f"{int(r[f'n_iter{i}']):,}" for i in iters if pd.notna(r.get(f"n_iter{i}"))),
                   "persist12": f"{int(r.persist12):,}", "unresolved": f"{int(r.unresolved):,}",
                   "score": f"{r.score:,.0f}",
                   "Δ score %": "" if v == "baseline" else f"{100 * (r.score / b.score - 1):+.3f}",
                   "WL": f"{r.wl:,.0f}", "vias": f"{r.vias:,.0f}", "short": f"{r.short:,.1f}", "space": f"{r.space:,.0f}"}
            if v in REF and REF[v] in g.index:
                o = g.loc[REF[v]]
                fv, fs = frac(r.vw_total, b.vw_total, o.vw_total), frac(r.score, b.score, o.score)
                row["frac vw"] = "n/a" if np.isnan(fv) else f"{fv:+.2f}"
                row["frac score"] = "n/a" if np.isnan(fs) else f"{fs:+.2f}"
            if v.startswith("d6") and v != "d6_a_oracle" and "d6_a_oracle" in g.index:
                o = g.loc["d6_a_oracle"]
                fv, fs = frac(r.vw_total, b.vw_total, o.vw_total), frac(r.score, b.score, o.score)
                row["frac vs final-hist (vw / score)"] = ("n/a" if np.isnan(fv) else f"{fv:+.2f}") + " / " + ("n/a" if np.isnan(fs) else f"{fs:+.2f}")
            worse = [n for n, x, y in (("vw", r.vw_total, b.vw_total), ("score", r.score, b.score), ("unresolved", r.unresolved, b.unresolved)) if x > y]
            row["flag"] = f"**WORSE** ({', '.join(worse)})" if v != "baseline" and worse else ""
            row["wall s (context)"] = f"{r.wall_s:,.0f}" if pd.notna(r.get("wall_s")) else ""
            tab.append(row)
        out.append(pd.DataFrame(tab).fillna("").to_markdown(index=False))
        # Dr. CU is deterministic (baseline reruns are identical), so the random lists measure the effect of
        # reordering / warm-starting an arbitrary net set of the same size K, not run-to-run noise.
        cmp = []
        for kind, model, vs in (("D5 two-phase", "d5_c", ["d5_r1", "d5_r2", "d5_r3"]),
                                ("D6 guide map", "d6_c_guide", ["d6_r1_guide", "d6_r2_guide", "d6_r3_guide"])):
            vs = [v for v in vs if v in g.index]
            if not vs or model not in g.index:
                continue
            dv = 100 * (g.loc[vs].vw_total / b.vw_total - 1); ds = 100 * (g.loc[vs].score / b.score - 1)
            mv = 100 * (g.loc[model].vw_total / b.vw_total - 1); ms = 100 * (g.loc[model].score / b.score - 1)
            pos = lambda m, r: "below all" if m < r.min() else ("above all" if m > r.max() else "inside range")
            cmp.append({"intervention": kind, "random lists": len(vs),
                        "random Δ vw % (min…max)": f"{dv.min():+.2f} … {dv.max():+.2f}",
                        "model Δ vw %": f"{mv:+.2f}", "model − random mean (vw pp)": f"{mv - dv.mean():+.2f}",
                        "model vs random (vw)": pos(mv, dv),
                        "random Δ score % (min…max)": f"{ds.min():+.3f} … {ds.max():+.3f}",
                        "model Δ score %": f"{ms:+.3f}", "model − random mean (score pp)": f"{ms - ds.mean():+.3f}",
                        "model vs random (score)": pos(ms, ds)})
        if cmp:
            out.append("\nModel vs random K-net lists (effect of reordering / warm-starting an arbitrary net set of the "
                       "same size; Dr. CU is deterministic, so this is not run-to-run noise):\n")
            out.append(pd.DataFrame(cmp).to_markdown(index=False))
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
