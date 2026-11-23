#!/usr/bin/env python3
"""Phase 10 step 1: G-cell congestion features from iteration-0 guides and pins (leakage rule: pre-routing only).

Grid: uniform G x G dbu cells, G = 15 M2 pitches. Per routing layer l:
  D_l(c)  = number of iteration-0 guide strips on layer l covering cell c (a net's own strips included; strips of one
            net rarely overlap on a layer, so D ~ number of nets competing for the cell)
  cap_l   = G / pitch_l (tracks crossing a cell; blockages are ignored)
  util of OTHER nets seen by a net in cell c = (D_l(c) - 1) / cap_l
Pin map P(c) = pin access boxes whose center falls in c (all layers).
Per net, over every (strip, cell) it covers, cell-count weighted (summed-area tables, exact):
  gc_cells            number of strip-cells
  gc_util_mean        mean others' util over all its cells
  gc_util_L<l>        same restricted to layer l (0 if no strip there)
  gc_util_maxlayer    max over layers of gc_util_L<l>
  gc_frac_hot<q>      fraction of its cells with others' util above the layer's q-th percentile (q = 50, 90, 99;
                      percentiles over the layer's occupied cells; guide counts overstate track use, so absolute
                      utilisation thresholds are not meaningful)
  gc_excess_mean      mean of max(0, others' util / layer p90 - 1)
  gc_pin_mean         mean pin boxes per cell over its cells (2D)
  gc_pin_own          mean pin boxes per cell over the cells holding its own pins
Outputs: data/<design>/gcell.parquet (netIdx order of nodes.parquet), data/<design>/gcell_maps.npz (D per layer, P, G).
Usage: gcell_features.py <design> [...]"""
import glob, json, sys, time
import numpy as np, pandas as pd
import pyarrow.csv as pacsv, pyarrow.compute as pc
from nnlib import DATA

GC = 15
THR = (50, 90, 99)  # layer-relative: percentiles of others' util over that layer's occupied cells


def read(path, cols, iter0=False):
    t = pacsv.read_csv(path, convert_options=pacsv.ConvertOptions(include_columns=cols))
    if iter0:
        t = t.filter(pc.equal(t["iter"], 0))
    return t.to_pandas()


def sat(a):
    """Summed-area table with a zero row/col in front: S[i,j] = sum a[:i,:j]."""
    s = np.zeros((a.shape[0] + 1, a.shape[1] + 1), np.float64)
    s[1:, 1:] = a.cumsum(0).cumsum(1)
    return s


def rect(S, x0, y0, x1, y1):
    """Sums over inclusive cell rectangles [x0..x1] x [y0..y1] (arrays index [x, y])."""
    return S[x1 + 1, y1 + 1] - S[x0, y1 + 1] - S[x1 + 1, y0] + S[x0, y0]


def one(d):
    t0 = time.time()
    meta = json.load(open(f"{DATA}/{d}/meta_d0.json"))
    tech = meta["tech"]; p2 = tech["m2_pitch_dbu"]; G = GC * p2
    pitch = np.array(tech["pitch_dbu"], float); L = len(pitch)
    run = meta["run_dir"]
    nodes = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx"])
    g = read(glob.glob(f"{run}/*.guides.csv")[0], ["iter", "netIdx", "layerIdx", "xlo", "ylo", "xhi", "yhi"], iter0=True)
    pf = glob.glob(f"{run}/*.pins.csv") or glob.glob(f"/home/hadi/drcu/run/nn_v1/{d}_pinsonly/*.pins.csv")
    pins = read(pf[0], ["netIdx", "xlo", "ylo", "xhi", "yhi"])
    x0 = (g.xlo.values // G).astype(np.int64); x1 = (g.xhi.values // G).astype(np.int64)
    y0 = (g.ylo.values // G).astype(np.int64); y1 = (g.yhi.values // G).astype(np.int64)
    NX = int(max(x1.max(), (pins.xhi.max() // G))) + 1; NY = int(max(y1.max(), (pins.yhi.max() // G))) + 1
    lay = g.layerIdx.values.astype(np.int64); net = g.netIdx.values.astype(np.int64)
    ncell = (x1 - x0 + 1) * (y1 - y0 + 1)
    # demand maps via 2D difference arrays
    D = np.zeros((L, NX + 1, NY + 1), np.float64)
    for a, b, w in ((x0, y0, 1), (x1 + 1, y0, -1), (x0, y1 + 1, -1), (x1 + 1, y1 + 1, 1)):
        np.add.at(D, (lay, a, b), w)
    D = D.cumsum(1).cumsum(2)[:, :NX, :NY]
    cap = G / pitch
    U = (np.maximum(D - 1, 0)) / cap[:, None, None]       # others' util where the net itself is present
    pcx = (((pins.xlo + pins.xhi) // 2) // G).clip(0, NX - 1).values.astype(np.int64)
    pcy = (((pins.ylo + pins.yhi) // 2) // G).clip(0, NY - 1).values.astype(np.int64)
    P = np.zeros((NX, NY)); np.add.at(P, (pcx, pcy), 1)
    SP = sat(P)
    # per-strip sums, layer by layer
    s_util = np.zeros(len(g)); s_exc = np.zeros(len(g)); s_thr = np.zeros((len(THR), len(g))); s_pin = np.zeros(len(g))
    for l in range(L):
        m = lay == l
        if not m.any():
            continue
        a, b, c, e = x0[m], y0[m], x1[m], y1[m]
        s_util[m] = rect(sat(U[l]), a, b, c, e)
        occ = U[l][D[l] > 0]
        q = np.percentile(occ, THR) if len(occ) else np.zeros(len(THR))
        s_exc[m] = rect(sat(np.maximum(U[l] / max(q[1], 1e-9) - 1, 0)), a, b, c, e)
        for k in range(len(THR)):
            s_thr[k, m] = rect(sat((U[l] > q[k]).astype(np.float64)), a, b, c, e)
    s_pin = rect(SP, x0, y0, x1, y1)
    df = pd.DataFrame({"netIdx": net, "lay": lay, "n": ncell, "u": s_util, "ex": s_exc, "pin": s_pin,
                       **{f"t{k}": s_thr[k] for k in range(len(THR))}})
    tot = df.groupby("netIdx")[["n", "u", "ex", "pin"] + [f"t{k}" for k in range(len(THR))]].sum()
    f = pd.DataFrame(index=tot.index)
    f["gc_cells"] = tot.n
    f["gc_util_mean"] = tot.u / tot.n
    for k, t in enumerate(THR):
        f[f"gc_frac_hot{t}"] = tot[f"t{k}"] / tot.n
    f["gc_excess_mean"] = tot.ex / tot.n
    f["gc_pin_mean"] = tot.pin / tot.n
    bl = df.groupby(["netIdx", "lay"])[["n", "u"]].sum()
    ul = (bl.u / bl.n).unstack("lay")
    for l in range(9):
        f[f"gc_util_L{l}"] = ul[l] if l in ul.columns else np.nan
    f[[f"gc_util_L{l}" for l in range(9)]] = f[[f"gc_util_L{l}" for l in range(9)]].fillna(0.0)
    f["gc_util_maxlayer"] = f[[f"gc_util_L{l}" for l in range(9)]].max(1)
    # pin density at the net's own pin cells
    pp = pd.DataFrame({"netIdx": pins.netIdx.values, "v": P[pcx, pcy]}).groupby("netIdx").v.mean()
    f["gc_pin_own"] = pp
    out = nodes.join(f, on="netIdx")
    assert out.gc_cells.notna().all(), "net without iteration-0 strips"
    out = out.fillna({"gc_pin_own": 0.0})
    out.astype({c: np.float32 for c in out.columns if c != "netIdx"}).to_parquet(f"{DATA}/{d}/gcell.parquet", index=False)
    np.savez_compressed(f"{DATA}/{d}/gcell_maps.npz", D=D.astype(np.float32), P=P.astype(np.float32), G=G, cap=cap)
    print(f"{d}: {len(g):,} strips, grid {NX}x{NY}x{L}, mean util {f.gc_util_mean.mean():.3f}, "
          f"{time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    for d in sys.argv[1:]:
        one(d)
