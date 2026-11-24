#!/usr/bin/env python3
"""Phase 11 part B: routing-time features and online labels from the instrumented dump run (run/nn_p11/<d>/dump).
Everything here is known at the START of RRR iteration 1 (after iteration 0 routed every net), except the labels.

Per net, in nodes.parquet netIdx order -> data/<design>/route11.parquet:
 Own iteration-0 outcome
  r_in1          net is in the iteration-1 rip-up set (netvio.csv, iter = 1)
  r_vio1         its violation cost at that point (0 if not in the set)
  r_nvio1        number of its violating edges
  r_vio1_pct     percentile of r_vio1 within the design's rip-up set (0 outside)
  r_wl0          iteration-0 routed wirelength (dbu, non-degenerate segments of *.iter0.routedgeom.csv)
  r_via0         iteration-0 via-landing records (degenerate segments)
  r_wl0_hpwl     r_wl0 / pin HPWL (labels11.hpwl), NaN when hpwl = 0
  r_wl0_pct, r_via0_pct  within-design percentiles
 Guide-overlap neighbours (edges_d0, same-layer guide overlap)
  r_nb_in1_n     neighbours in the rip-up set; r_nb_in1_frac = / degree; r_nb_in1_area = overlap-area-weighted fraction
  r_nb_vio1_sum, r_nb_vio1_max   neighbours' violation cost
 G-cell maps rebuilt from iteration-0 ROUTED geometry (grid of 15 M2 pitches, as gcell_features.py)
  W_l(c) = routed segments on layer l covering cell c; util of others = (W_l - own) / cap_l, cap_l = G / pitch_l
  V(c)   = segments of rip-up-set nets covering c (all layers) = where iteration 0 left violations
  r_gc_util_mean, r_gc_hot90 (fraction of its cells above the layer p90 of occupied cells), r_gc_excess_mean
  r_gc_vio_mean  mean over its cells of V(c), own segments removed
 Labels (online task: restricted to r_in1 == 1)
  y_in2          still in the rip-up set at iteration 2 (= y_persist12 of the dump run)
  y_unres        still violating after the last iteration (netvio.csv, iter = -1)
Usage: p11_routefeat.py [design ...]   (default: every design whose dump finished)"""
import glob, json, os, re, sys, time
import numpy as np, pandas as pd
import pyarrow.csv as pacsv
from nnlib import DATA, DESIGNS
from gcell_features import sat, rect, GC

R = "/home/hadi/drcu/run/nn_p11"


def finished(d):
    """the router run exited cleanly (time -v footer of <d>.log) and wrote the dump"""
    lg = f"{R}/{d}/dump/{d}.log"
    return os.path.exists(lg) and "Exit status: 0" in open(lg, errors="replace").read()[-3000:] \
        and os.path.exists(f"{R}/{d}/dump/netvio.csv")


def read(path, cols):
    return pacsv.read_csv(path, convert_options=pacsv.ConvertOptions(include_columns=cols)).to_pandas()


def one(d):
    t0 = time.time()
    rd = f"{R}/{d}/dump"
    meta = json.load(open(f"{DATA}/{d}/meta_d0.json"))
    tech = meta["tech"]; G = GC * tech["m2_pitch_dbu"]; pitch = np.array(tech["pitch_dbu"], float); L = len(pitch)
    nodes = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx", "y_persist12"])
    hpwl = pd.read_parquet(f"{DATA}/{d}/labels11.parquet", columns=["netIdx", "hpwl"])
    assert (hpwl.netIdx.values == nodes.netIdx.values).all()
    N = len(nodes); nmax = int(nodes.netIdx.max()) + 1
    row = np.full(nmax, -1, np.int64); row[nodes.netIdx.values] = np.arange(N)
    out = pd.DataFrame({"netIdx": nodes.netIdx.values})

    nv = pd.read_csv(f"{rd}/netvio.csv")
    def iterset(i):
        s = nv[nv.iter == i]; s = s[s.netIdx < nmax]; r = row[s.netIdx.values]; ok = r >= 0
        return r[ok], s.vioCost.values[ok], s.nVioEdges.values[ok]
    r1, v1, e1 = iterset(1)
    out["r_in1"] = np.int8(0); out.loc[r1, "r_in1"] = 1
    out["r_vio1"] = 0.0; out.loc[r1, "r_vio1"] = v1
    out["r_nvio1"] = 0.0; out.loc[r1, "r_nvio1"] = e1
    out["r_vio1_pct"] = 0.0; out.loc[r1, "r_vio1_pct"] = pd.Series(v1).rank(pct=True).values
    out["y_in2"] = np.int8(0); out.loc[iterset(2)[0], "y_in2"] = 1
    out["y_unres"] = np.int8(0); out.loc[iterset(-1)[0], "y_unres"] = 1

    # iteration-0 routed geometry
    geo = read(glob.glob(f"{rd}/*.iter0.routedgeom.csv")[0], ["netIdx", "layerIdx", "xlo", "ylo", "xhi", "yhi"])
    geo = geo[(geo.netIdx < nmax)]
    gr = row[geo.netIdx.values]; geo = geo[gr >= 0]; gr = gr[gr >= 0]
    ln = ((geo.xhi - geo.xlo).abs() + (geo.yhi - geo.ylo).abs()).values
    pt = ln == 0
    out["r_wl0"] = np.bincount(gr, weights=ln, minlength=N)
    out["r_via0"] = np.bincount(gr, weights=pt, minlength=N)
    h = hpwl.hpwl.values
    out["r_wl0_hpwl"] = np.where(h > 0, out.r_wl0.values / np.where(h > 0, h, 1), np.nan)
    out["r_wl0_pct"] = out.r_wl0.rank(pct=True); out["r_via0_pct"] = out.r_via0.rank(pct=True)

    # neighbours on the guide-overlap graph
    e = np.load(f"{DATA}/{d}/edges_d0.npz")
    u, v, a = e["u"].astype(np.int64), e["v"].astype(np.int64), e["area"].astype(np.float64)
    ok = (u < nmax) & (v < nmax); u, v, a = row[u[ok]], row[v[ok]], a[ok]
    ok = (u >= 0) & (v >= 0); u, v, a = u[ok], v[ok], a[ok]
    U = np.concatenate([u, v]); V = np.concatenate([v, u]); A = np.concatenate([a, a])
    in1 = out.r_in1.values.astype(float); vio = out.r_vio1.values
    deg = np.bincount(U, minlength=N); asum = np.bincount(U, weights=A, minlength=N)
    out["r_nb_in1_n"] = np.bincount(U, weights=in1[V], minlength=N)
    out["r_nb_in1_frac"] = out.r_nb_in1_n.values / np.maximum(deg, 1)
    out["r_nb_in1_area"] = np.bincount(U, weights=A * in1[V], minlength=N) / np.maximum(asum, 1e-9)
    out["r_nb_vio1_sum"] = np.bincount(U, weights=vio[V], minlength=N)
    mx = np.zeros(N); np.maximum.at(mx, U, vio[V]); out["r_nb_vio1_max"] = mx
    del U, V, A, u, v, a, e

    # G-cell maps from routed iteration-0 wires (non-degenerate segments only)
    w = geo[~pt]; wr = gr[~pt]
    x0 = (w.xlo.values // G).astype(np.int64); x1 = (w.xhi.values // G).astype(np.int64)
    y0 = (w.ylo.values // G).astype(np.int64); y1 = (w.yhi.values // G).astype(np.int64)
    lay = w.layerIdx.values.astype(np.int64)
    NX, NY = int(x1.max()) + 1, int(y1.max()) + 1
    def dmap(sel, layers):
        M = np.zeros((layers, NX + 1, NY + 1))
        ll = lay[sel] if layers > 1 else np.zeros(sel.sum(), np.int64)
        for aa, bb, ww in ((x0[sel], y0[sel], 1), (x1[sel] + 1, y0[sel], -1), (x0[sel], y1[sel] + 1, -1), (x1[sel] + 1, y1[sel] + 1, 1)):
            np.add.at(M, (ll, aa, bb), ww)
        return M.cumsum(1).cumsum(2)[:, :NX, :NY]
    W = dmap(np.ones(len(w), bool), L)
    cap = G / pitch
    ncell = (x1 - x0 + 1) * (y1 - y0 + 1)
    s_u = np.zeros(len(w)); s_h = np.zeros(len(w)); s_x = np.zeros(len(w))
    for l in range(L):
        m = lay == l
        if not m.any():
            continue
        Ul = np.maximum(W[l] - 1, 0) / cap[l]   # others' util (one track for the segment itself)
        occ = Ul[W[l] > 0]; q90 = max(np.percentile(occ, 90), 1e-9)
        s_u[m] = rect(sat(Ul), x0[m], y0[m], x1[m], y1[m])
        s_h[m] = rect(sat((Ul > q90).astype(float)), x0[m], y0[m], x1[m], y1[m])
        s_x[m] = rect(sat(np.maximum(Ul / q90 - 1, 0)), x0[m], y0[m], x1[m], y1[m])
    vsel = in1[wr] > 0
    Vm = dmap(vsel, 1)[0]
    s_v = rect(sat(Vm), x0, y0, x1, y1) - np.where(vsel, ncell, 0)   # own segment's contribution removed
    n_c = np.bincount(wr, weights=ncell, minlength=N)
    den = np.maximum(n_c, 1)
    out["r_gc_util_mean"] = np.bincount(wr, weights=s_u, minlength=N) / den
    out["r_gc_hot90"] = np.bincount(wr, weights=s_h, minlength=N) / den
    out["r_gc_excess_mean"] = np.bincount(wr, weights=s_x, minlength=N) / den
    out["r_gc_vio_mean"] = np.bincount(wr, weights=s_v, minlength=N) / den
    out.loc[n_c == 0, ["r_gc_util_mean", "r_gc_hot90", "r_gc_excess_mean", "r_gc_vio_mean"]] = np.nan

    agree = float((out.y_in2.values[r1] == nodes.y_persist12.values[r1]).mean()) if len(r1) else float("nan")
    out.astype({c: np.float32 for c in out.columns if c not in ("netIdx", "r_in1", "y_in2", "y_unres")}).to_parquet(
        f"{DATA}/{d}/route11.parquet", index=False)
    s = out[out.r_in1 == 1]
    print(f"{d}: nets {N:,} | rip-up set {len(s):,} | y_in2 {int(s.y_in2.sum()):,} ({s.y_in2.mean():.3f}) | "
          f"y_unres {int(s.y_unres.sum()):,} (all nets {int(out.y_unres.sum()):,}) | y_in2 == y_persist12 on set: {agree:.4f} | "
          f"grid {NX}x{NY} | {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    ds = sys.argv[1:] or [d for d in DESIGNS if finished(d)]
    for d in ds:
        one(d)
