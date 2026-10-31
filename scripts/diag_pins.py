#!/usr/bin/env python3
"""Item-4 diagnostic: are ISPD-18 persistent nets congestion-critical or pin-access problems?

Per net: I/O port (DEF net connects to a PIN), touches a macro (LEF CLASS BLOCK), pin-layer profile,
off-track pins (largest access box contains no preferred-direction track of its layer), and final-solution
DRC from Innovus verify_drc (eval_eval.geo.rpt, ISPD-18 only). Output: results/diag/pin_access.md + per-design csv.
"""
import collections, glob, os, re, sys
import numpy as np, pandas as pd

B = "/home/hadi/drcu/DART/benchmarks/ispd"
R = "/home/hadi/drcu/run/nn_v1"
P = "/home/hadi/drcu/nnproj"
LABEL = "y_persist12"


def lef_info(d):
    blocks, dirs, cur, curlayer, typ = set(), [], None, None, None
    for line in open(f"{B}/{d}/{d}.input.lef", errors="replace"):
        t = line.split()
        if not t: continue
        if t[0] == "MACRO": cur = t[1]
        elif t[0] == "CLASS" and cur and t[1] == "BLOCK": blocks.add(cur)
        elif t[0] == "END" and len(t) > 1 and t[1] == cur: cur = None
        elif t[0] == "LAYER" and len(t) == 2 and cur is None and curlayer is None: curlayer, typ, dr = t[1], None, None
        elif curlayer and t[0] == "TYPE": typ = t[1]
        elif curlayer and t[0] == "DIRECTION": dr = t[1]
        elif curlayer and t[0] == "END" and len(t) > 1 and t[1] == curlayer:
            if typ == "ROUTING": dirs.append((curlayer, dr))
            curlayer = None
    return blocks, dirs


def def_info(d, blocks):
    macro, io, mac, tracks, sec, cur = {}, set(), set(), {}, None, None
    for line in open(f"{B}/{d}/{d}.input.def", errors="replace"):
        t = line.split()
        if not t: continue
        if t[0] == "TRACKS":  # TRACKS X start DO n STEP s LAYER L
            tracks[(t[-2], t[1])] = (int(t[2]), int(t[4]), int(t[6]))
        if t[0] == "COMPONENTS": sec = "C"; continue
        if t[0] == "NETS": sec = "N"; continue
        if t[0] == "END": sec = None; continue
        if sec == "C" and t[0] == "-": macro[t[1]] = t[2]
        elif sec == "N":
            if t[0] == "-": cur = t[1]; t = t[2:]
            for i, p in re.findall(r"\(\s*(\S+)\s+(\S+)\s*\)", " ".join(t).split("+")[0]):
                if i == "PIN": io.add(cur)
                elif macro.get(i) in blocks: mac.add(cur)
    return io, mac, tracks


def on_track(lo, hi, start, n, step):
    k_lo = np.ceil((lo - start) / step); k_hi = np.floor((hi - start) / step)
    return (np.minimum(k_hi, n - 1) >= np.maximum(k_lo, 0))


def drc_nets(d):
    f = f"{R}/{d}/innovus/eval_eval.geo.rpt"
    if not os.path.exists(f): return None
    anyv, pinv, oodv = collections.Counter(), set(), set()
    for line in open(f, errors="replace"):
        if ":" not in line or "of Net" not in line: continue
        nets = re.findall(r"of Net (\S+)", line)
        for n in nets:
            anyv[n] += 1
            if "Pin of" in line: pinv.add(n)
            if "Out Of Die" in line: oodv.add(n)
    return anyv, pinv, oodv


def one(d):
    blocks, dirs = lef_info(d)
    io, mac, tracks = def_info(d, blocks)
    pf = glob.glob(f"{R}/{d}/{d}.pins.csv") or glob.glob(f"{R}/{d}_pinsonly/{d}.pins.csv")
    pins = pd.read_csv(pf[0])
    off = np.zeros(len(pins), bool)
    for li, (lname, dr) in enumerate(dirs):
        s = pins.layerIdx.values == li
        if not s.any(): continue
        # preferred-direction tracks: HORIZONTAL layer -> Y tracks, VERTICAL -> X tracks
        key = (lname, "Y" if dr == "HORIZONTAL" else "X")
        if key not in tracks: continue
        st, n, step = tracks[key]
        lo, hi = (pins.ylo.values[s], pins.yhi.values[s]) if key[1] == "Y" else (pins.xlo.values[s], pins.xhi.values[s])
        off[s] = ~on_track(lo, hi, st, n, step)
    pins["off"] = off
    g = pins.groupby("netIdx")
    names = g.netName.first()
    df = pd.read_parquet(f"{P}/data/{d}/nodes.parquet").set_index("netIdx")
    nm = names.reindex(df.index)
    out = pd.DataFrame(index=df.index)
    out["io"] = nm.isin(io).values
    out["macro"] = nm.isin(mac).values
    out["any_pin_noM1"] = (g.minLayerIdx.max() >= 1).reindex(df.index).values
    out["all_pins_noM1"] = (g.minLayerIdx.min() >= 1).reindex(df.index).values
    out["any_offtrack"] = g.off.any().reindex(df.index).values
    dn = drc_nets(d)
    if dn:
        anyv, pinv, oodv = dn
        out["drc_final"] = nm.isin(set(anyv)).values
        out["drc_pin"] = nm.isin(pinv).values
        out["drc_outofdie"] = nm.isin(oodv).values
    for c in ("y_persist12", "y_persist", "y_any"): out[c] = df[c].values
    out["design"] = d
    return out


def main():
    des = sys.argv[1:] or [f"ispd18_test{i}" for i in range(1, 11)] + [f"ispd19_test{i}" for i in range(1, 11)]
    os.makedirs(f"{P}/results/diag", exist_ok=True)
    allr = []
    for d in des:
        o = one(d); allr.append(o)
        print(d, "done", file=sys.stderr)
    A = pd.concat(allr)
    A.to_parquet(f"{P}/data/diag_pins.parquet")
    cols = ["io", "macro", "any_pin_noM1", "all_pins_noM1", "any_offtrack", "drc_final", "drc_pin", "drc_outofdie"]
    rows = []
    for contest in ("ispd18", "ispd19"):
        S = A[A.design.str.startswith(contest)]
        for name, m in ((f"{LABEL}=1", S[LABEL] == 1), ("y_any=1, y_persist12=0", (S.y_any == 1) & (S[LABEL] == 0)), ("all nets", S[LABEL] > -1)):
            r = {"contest": contest.upper(), "group": name, "nets": int(m.sum())}
            for c in cols:
                r[c] = f"{100 * S.loc[m, c].mean():.1f}" if c in S and S[c].notna().any() and S.loc[m, c].notna().all() else "n/a"
            rows.append(r)
    t = pd.DataFrame(rows)
    per = A[A.design.str.startswith("ispd18")].groupby("design").apply(
        lambda S: pd.Series({"pos": int(S[LABEL].sum()), **{c: round(100 * S.loc[S[LABEL] == 1, c].mean(), 1) for c in cols if c in S}}))
    with open(f"{P}/results/diag/pin_access.md", "w") as fh:
        fh.write("Percent of nets in each group with the property (pooled over designs). DRC columns from Innovus verify_drc on the final solution (ISPD-18 only).\n\n")
        fh.write(t.to_markdown(index=False) + "\n\nISPD-18 per design, among y_persist12=1 nets (%):\n\n" + per.to_markdown() + "\n")
    print(open(f"{P}/results/diag/pin_access.md").read())


if __name__ == "__main__":
    main()
