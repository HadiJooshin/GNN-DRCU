#!/usr/bin/env python3
"""Phase 8 metrics: critical nets first within RRR rounds (deterministic quantities; Phase 6 per-run parser).

Variants: prio_<list> = violating nets in the list are routed as a first sub-phase in every RRR round;
prio_viocost = top f of violating nets by the router's violation cost; prio_history = violating nets that
were rerouted in an earlier RRR round; prio_rand<s> = random f of violating nets (control). f = f_model.
frac = (method - baseline) / (oracle - baseline), oracle = prio_oracle_static.
Mechanism check: in each RRR round, share of the round's first sub-phase batches that come before every
batch of the rest (1.0 = the split really happened), read from the census batch ids and the P8 log line.
Outputs: results/phase8/{metrics.csv, REPORT.md}
"""
import os, re
import numpy as np, pandas as pd
import p6_metrics

RUN = "/home/hadi/drcu/run/nn_p8"
OUT = "/home/hadi/drcu/nnproj/results/phase8"
p6_metrics.RUN = RUN
ORDER = ["baseline", "prio_oracle_static", "prio_oracle_round", "prio_model", "prio_size",
         "prio_viocost", "prio_history", "prio_rand1", "prio_rand2", "prio_rand3",
         "baseline_p8b", "prio_oracle_fixable", "last_oracle_fixable", "last_oracle_static", "last_model", "last_rand1"]
LABEL = {"baseline": "baseline", "prio_oracle_static": "oracle: nets remaining through all RRR rounds",
         "prio_oracle_round": "oracle: nets remaining after this round",
         "prio_model": "model top-K (Phase 5 GBDT)", "prio_size": "size top-K",
         "prio_viocost": "online: top-f by violation cost", "prio_history": "online: failed in an earlier RRR round",
         **{f"prio_rand{s}": f"control: random f of violating nets (seed {s})" for s in (1, 2, 3)},
         "baseline_p8b": "baseline (8b binary, flags off)",
         "prio_oracle_fixable": "oracle: fixable-late nets (≥2 RRR rounds, resolved before the last)",
         "last_oracle_fixable": "LAST: oracle fixable-late nets",
         "last_oracle_static": "LAST: oracle nets remaining through all RRR rounds",
         "last_model": "LAST: model top-K", "last_rand1": "LAST: control random f of violating nets (seed 1)"}


def prio_counts(d, v):
    log = open(f"{RUN}/{d}/{v}/{d}.log").read()
    m = re.findall(r"P8 RRR priority: iter (\d+), (\d+) priority nets first, then (\d+) others", log)
    if m:
        return [(int(i), int(a), int(b)) for i, a, b in m]
    # route-last runs: the rest is routed first, so the split check swaps the two counts
    m = re.findall(r"P8 RRR priority \(last\): iter (\d+), (\d+) priority nets after (\d+) others", log)
    return [(int(i), int(b), int(a), int(a)) for i, a, b in m]


def mechanism_ok(d, v, counts):
    """True if, in every round with a priority split, the first n_prio routed nets (by batch id) are exactly
    the first sub-phase, i.e. all priority batches precede all other batches."""
    if not counts:
        return ""
    c = pd.read_csv(f"{RUN}/{d}/{v}/{d}.solution.def.census.csv", usecols=["iter", "batchId", "netIdx"])
    ok = True
    for i, a, b, *_ in counts:
        x = c[c.iter == i].sort_values("batchId")
        if a == 0 or b == 0:
            continue
        # the batch ids of the first a routed nets must all be smaller than those of the remaining b
        ok &= x.batchId.iloc[:a].max() < x.batchId.iloc[a:].min()
    return "yes" if ok else "NO"


def frac(m, b, o):
    if not np.isfinite(o - b) or (o - b) >= 0:
        return np.nan
    return (m - b) / (o - b)


def f2(x):
    return "n/a" if not np.isfinite(x) else f"{x:+.2f}"


def main():
    rows = []
    for d in sorted(os.listdir(RUN)):
        for v in ORDER:
            if os.path.exists(f"{RUN}/{d}/{v}/{d}.log"):
                r = p6_metrics.run_metrics(d, v)
                if r:
                    cnt = prio_counts(d, v)
                    r["prio_per_round"] = " / ".join(f"{(t[3] if len(t) > 3 else t[1]):,}" for t in cnt)
                    r["split_ok"] = mechanism_ok(d, v, cnt)
                    rows.append(r)
    df = pd.DataFrame(rows)
    df.to_csv(f"{OUT}/metrics.csv", index=False)
    out = ["# Phase 8: route critical nets first within RRR rounds\n",
           "Deterministic quantities only. vertex-work = Σ estimatedNumOfVertices over every maze call (runtime proxy). "
           "Score = Dr. CU's built-in ISPD-19 score estimate (lower is better). Δ% vs baseline. "
           "`priority/round` = nets routed in the first sub-phase per RRR round; `split ok` = census confirms all "
           "priority batches were routed before the rest. `frac` = (method − baseline)/(oracle − baseline), oracle = "
           "nets remaining through all RRR rounds; n/a when the oracle is not better than baseline. "
           "**WORSE** (…) = worse than baseline on the listed quantities. Wall clock is context only.\n"]
    for d, g in df.groupby("design", sort=False):
        g = g.set_index("variant")
        b = g.loc["baseline"]
        iters = sorted(int(c[6:]) for c in g.columns if c.startswith("n_iter"))
        o = g.loc["prio_oracle_static"] if "prio_oracle_static" in g.index else None
        out.append(f"\n## {d}\n")
        tab = []
        for v in [x for x in ORDER if x in g.index]:
            r = g.loc[v]
            row = {"variant": LABEL[v], "vertex-work": f"{r.vw_total:,.0f}",
                   "Δ vw %": "" if v == "baseline" else f"{100 * (r.vw_total / b.vw_total - 1):+.2f}",
                   "priority/round": r.prio_per_round, "split ok": r.split_ok,
                   "rerouted/round": " / ".join(f"{int(r[f'n_iter{i}']):,}" for i in iters if pd.notna(r.get(f"n_iter{i}"))),
                   "unresolved": f"{int(r.unresolved):,}", "score": f"{r.score:,.0f}",
                   "Δ score %": "" if v == "baseline" else f"{100 * (r.score / b.score - 1):+.3f}",
                   "short": f"{r.short:,.1f}", "space": f"{r.space:,.0f}"}
            if o is not None and v not in ("baseline", "prio_oracle_static"):
                row["frac vw"] = f2(frac(r.vw_total, b.vw_total, o.vw_total))
                row["frac score"] = f2(frac(r.score, b.score, o.score))
            worse = [n for n, x, y in (("vw", r.vw_total, b.vw_total), ("score", r.score, b.score),
                                       ("unresolved", r.unresolved, b.unresolved)) if x > y]
            row["flag"] = f"**WORSE** ({', '.join(worse)})" if v != "baseline" and worse else ""
            row["wall s (context)"] = f"{r.wall_s:,.0f}" if pd.notna(r.get("wall_s")) else ""
            tab.append(row)
        out.append(pd.DataFrame(tab).fillna("").to_markdown(index=False))
        rs = [v for v in ("prio_rand1", "prio_rand2", "prio_rand3") if v in g.index]
        if rs:
            dv = 100 * (g.loc[rs].vw_total / b.vw_total - 1); ds = 100 * (g.loc[rs].score / b.score - 1)
            line = (f"\nRandom violating subsets of the same size ({len(rs)} seeds): Δ vw % [{dv.min():+.2f}, {dv.max():+.2f}], "
                    f"Δ score % [{ds.min():+.3f}, {ds.max():+.3f}].")
            for v in ("prio_model", "prio_size", "prio_viocost", "prio_history", "prio_oracle_static", "prio_oracle_round"):
                if v in g.index:
                    mv = 100 * (g.loc[v].vw_total / b.vw_total - 1); ms = 100 * (g.loc[v].score / b.score - 1)
                    pos = lambda m, r: "below all" if m < r.min() else ("above all" if m > r.max() else "inside")
                    line += f" {LABEL[v]}: vw {mv:+.2f} ({pos(mv, dv)}), score {ms:+.3f} ({pos(ms, ds)})."
            out.append(line)
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
