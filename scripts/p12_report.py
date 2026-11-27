#!/usr/bin/env python3
"""Phase 12 report (results/phase12/PLAN.md): model-LAST vs baseline, size-LAST and random-LAST on 20 designs.
Innovus: run/nn_p12_eval/<d>/<arm>/eval_eval.score.rpt (baseline: run/nn_p9_eval/<d>/baseline).
Router (deterministic): vertex-work = sum of estimatedNumOfVertices over all maze calls (census); unresolved = the
router's final check (arms: log "would-requeue count"; baseline: run/nn_p11/<d>/dump netvio.csv iter = -1, the same
check, byte-identical solution); priority nets per round from the "P8 RRR priority (last)" log lines; iteration 0
must equal the baseline's (LAST only acts in RRR rounds).
Outputs results/phase12/metrics.csv, REPORT.md. Works on partial results (missing arms are shown as missing)."""
import os, re
import numpy as np, pandas as pd
from scipy.stats import binomtest

R, R11, E, E9 = ("/home/hadi/drcu/run/nn_p12", "/home/hadi/drcu/run/nn_p11", "/home/hadi/drcu/run/nn_p12_eval",
                 "/home/hadi/drcu/run/nn_p9_eval")
OUT = "/home/hadi/drcu/nnproj/results/phase12"
DES = [f"ispd18_test{i}" for i in range(1, 11)] + [f"ispd19_test{i}" for i in range(1, 11)]
DEV = ["ispd19_test3", "ispd19_test4", "ispd19_test5"]
ARMS = ["last_model", "last_size", "last_rand1", "last_rand2"]
SPACING = ["#PRL violation", "#EOL Spacing violation", "#Cut Spacing violation", "#Adj. Cut Spacing violation",
           "#Corner Spacing violation"]


def innovus(p):
    f = f"{p}/eval_eval.score.rpt"
    if not os.path.exists(f):
        return {}
    t = open(f).read()
    cnt = lambda k: float(re.search(rf"\|\s*{re.escape(k)}\s*\|([^\n]*)", t).group(1).split("|")[0])
    r = {"score": float(re.search(r"Total Score \|\s*([0-9.]+)", t).group(1)), "valid": "Solution is valid" in t,
         "shorts": cnt("Number of metal/cut shorts"), "spacing": sum(cnt(k) for k in SPACING),
         "min_area": cnt("#min-area violations")}
    r["drc_total"] = r["shorts"] + r["spacing"] + r["min_area"]
    return r


def census(p, d):
    f = f"{p}/{d}.solution.def.census.csv"
    if not os.path.exists(f):
        return None
    return pd.read_csv(f, usecols=["iter", "netIdx", "estimatedNumOfVertices"])


def router(d, a):
    if a == "baseline":
        c = census(f"{R11}/{d}/dump", d)
        nv = pd.read_csv(f"{R11}/{d}/dump/netvio.csv", usecols=["iter"])
        return c, {"vertex_work": int(c.estimatedNumOfVertices.sum()), "unresolved": int((nv.iter == -1).sum())}
    p = f"{R}/{d}/{a}"; c = census(p, d)
    if c is None or not os.path.exists(f"{p}/{d}.log"):
        return None, {}
    log = open(f"{p}/{d}.log").read()
    if "total score" not in log:
        return None, {}
    m = re.search(r"would-requeue count\) = (\d+)", log)
    pr = re.findall(r"P8 RRR priority \(last\): iter (\d+), (\d+) priority nets after (\d+) others", log)
    return c, {"vertex_work": int(c.estimatedNumOfVertices.sum()), "unresolved": int(m.group(1)) if m else np.nan,
               "prio_per_round": " / ".join(f"{int(b):,}" for _, b, _ in pr), "split_rounds": len(pr)}


def main():
    rows = []
    for d in DES:
        cb, rb = router(d, "baseline")
        it0 = cb[cb.iter == 0].sort_values("netIdx").estimatedNumOfVertices.values
        rows.append({"design": d, "arm": "baseline", **innovus(f"{E9}/{d}/baseline"), **rb})
        for a in ARMS:
            c, r = router(d, a)
            if c is not None:
                r["iter0_same"] = bool(np.array_equal(c[c.iter == 0].sort_values("netIdx").estimatedNumOfVertices.values, it0))
            rows.append({"design": d, "arm": a, **innovus(f"{E}/{d}/{a}"), **r})
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/metrics.csv", index=False)
    piv = lambda c: t.pivot(index="design", columns="arm", values=c).reindex(index=DES, columns=["baseline"] + ARMS)
    S, V, U = piv("score"), piv("vertex_work"), piv("unresolved")
    VAL = piv("valid")
    done = S.notna().all(axis=1) & (VAL.fillna(False) == True).all(axis=1)  # noqa: E712
    n_done = int(done.sum())

    def crit(arm, m):
        s = S[m]; rm = (s.last_rand1 + s.last_rand2) / 2
        valid = VAL[m][arm].astype(bool)
        c1 = int(((s[arm] < s.baseline) & valid).sum())
        c2 = int(((s[arm] < s.last_rand1) & (s[arm] < s.last_rand2) & valid).sum())
        gain = ((rm - s[arm]) / rm).mean(); spread = ((s.last_rand1 - s.last_rand2).abs() / rm).mean()
        rel = s[arm] / s.baseline - 1
        b, l = int((rel < 0).sum()), int((rel > 0).sum())
        return {"designs": int(m.sum()), "< baseline": c1, "< both random": c2,
                "mean gain vs random": f"{100 * gain:+.3f}%", "random spread": f"{100 * spread:.3f}%",
                "gain > spread": bool(gain > spread), "mean Δ vs baseline": f"{100 * rel.mean():+.3f}%",
                "sign test vs baseline p": f"{binomtest(b, b + l).pvalue:.2f}" if b + l else "n/a"}, c1, c2, gain > spread

    out = ["# Phase 12: route the model's critical nets LAST within each RRR round, 20 designs\n",
           "Criterion fixed in [PLAN.md](PLAN.md) before the runs. Official Innovus score (lower is better). Arms: "
           "baseline; LAST with the Phase 5 model's top-K list (K = y_persist12 positives); LAST with size top-K; LAST "
           "with a random fraction f of each round's violating nets (f = share of baseline round-1 violators covered "
           "by the model list), seeds 1 and 2. Binary build_p8b (`-rrrPriorityLast 1`).\n",
           f"Designs with all 5 arms scored and valid: **{n_done} / 20**.\n"]
    if n_done:
        m_all = done.values
        res, c1, c2, c3 = crit("last_model", m_all)
        ok = n_done == 20 and c1 >= 14 and c2 >= 12 and c3
        if n_done == 20:
            out.append(f"## Verdict: **{'real improvement' if ok else 'criterion not met'}**\n")
            out.append(f"- (1) model-LAST < baseline on {c1}/20 designs (needed ≥ 14): **{'met' if c1 >= 14 else 'not met'}**")
            out.append(f"- (2) model-LAST < both random-LAST on {c2}/20 (needed ≥ 12): **{'met' if c2 >= 12 else 'not met'}**")
            out.append(f"- (3) mean gain over random {res['mean gain vs random']} vs random spread {res['random spread']}: "
                       f"**{'met' if c3 else 'not met'}**\n")
        else:
            out.append("## Interim (not a verdict: the criterion is evaluated on all 20 designs only)\n")
        summ = []
        dev = np.array([d in DEV for d in DES])
        for arm in ("last_model", "last_size"):
            for name, m in (("all scored", m_all), ("3 Phase 8 dev designs", m_all & dev),
                            ("other 17", m_all & ~dev)):
                if m.sum():
                    summ.append({"arm": arm, "subset": name, **crit(arm, m)[0]})
        out += ["### Summary (size-LAST shown against the same rules, for reference)\n",
                pd.DataFrame(summ).to_markdown(index=False), ""]
    pct = lambda x, y: (x / y - 1).map(lambda v: "" if pd.isna(v) else f"{100 * v:+.3f}%")
    per = pd.DataFrame({"dev": [d in DEV for d in DES]}, index=DES)
    for a in ARMS:
        per[f"Δ score {a[5:]}"] = pct(S[a], S.baseline)
    for a in ARMS:
        per[f"Δ vw {a[5:]}"] = pct(V[a], V.baseline)
    out += ["## Per design: Innovus score and vertex-work vs baseline\n", per.to_markdown(), ""]
    D = {c: piv(c) for c in ("shorts", "spacing", "drc_total")}
    drc = pd.DataFrame(index=DES)
    for a in ["baseline"] + ARMS:
        nm = "base" if a == "baseline" else a[5:]
        drc[f"unres {nm}"] = U[a].map(lambda v: "" if pd.isna(v) else f"{int(v):,}")
        drc[f"DRC {nm} (short/spc/total)"] = [
            "" if pd.isna(D["drc_total"].loc[d, a]) else
            f"{int(D['shorts'].loc[d, a]):,} / {int(D['spacing'].loc[d, a]):,} / {int(D['drc_total'].loc[d, a]):,}"
            for d in DES]
    out += ["## Per design: unresolved nets (router) and Innovus DRC counts (shorts / spacing / total)\n",
            drc.to_markdown(), ""]
    chk = t[t.arm != "baseline"].pivot(index="design", columns="arm", values="prio_per_round").reindex(DES)
    out += ["## Mechanism check: priority (LAST) nets per RRR round, from the router log\n", chk.to_markdown(), "",
            f"Iteration 0 identical to the baseline in every finished run: {bool(t.iter0_same.dropna().all())}. "
            f"All scored solutions valid: {bool(t.valid.dropna().all())}.\n"]
    open(f"{OUT}/REPORT.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out[:12]))


if __name__ == "__main__":
    main()
