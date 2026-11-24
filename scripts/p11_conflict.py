#!/usr/bin/env python3
"""Phase 11 conflict graph: which nets each ripped-up net violates against at the start of RRR iteration 1.

Input: run/nn_p11/<d>/conflict/ (build_p11c, -dumpVioEdgesFile; output bit-identical to the baseline):
  vioedges.csv               every violating edge of every net in the rip-up set, with the violation split by type
  *.iter0.routedgeom.csv     every net's routed geometry after iteration 0 (= the state the violations refer to)
Partner matching (geometric; the router's checks count conflicts but do not record the other net):
  wire edge with shorts / same-track spacing (a, b > 0): other nets' geometry on the same layer touching the edge, extended
      along its direction by 2 pitches if it has a spacing violation
  wire edge with via conflicts (c > 0), wrong-way edge, via (lower layer l): other nets' geometry closer than 1 pitch to the edge (CG_TOL = 99 %; at exactly
      1 pitch the box also catches legal wires on the adjacent track: on ispd18_test5 symmetry drops from 0.99 to 0.68)
      on layer l (wires) or l and l + 1 (vias)
  poor wire / poor via (pin or obstacle): no net partner; kept as the obstacle share of the net's violation
Outputs data/<d>/conflict11.npz (u, v netIdx, w = number of violating edges of u matched to v, kinds) and
data/<d>/conflict11.parquet (per net, nodes.parquet order; 0 outside the rip-up set):
  cg_deg          distinct partner nets            cg_deg_in1   partners that are also in the rip-up set
  cg_edges        violating edges                  cg_edges_matched  edges with at least one partner
  cg_obs_frac     share of the net's violation cost on edges with poor wire/via and no partner
  cg_short, cg_space, cg_onvia, cg_poor   edge counts by type
  cg_wrong, cg_ext   wrong-way / extension-wire edges; cg_wrong_frac = share of violation cost on wrong-way edges
  cg_p_vio_sum, cg_p_vio_max   partners' violation cost   cg_p_deg_mean, cg_p_deg_max   partners' conflict degree
  cg_p_size_max, cg_p_size_mean  partners' est_vertices percentile   cg_bigger_frac  partners larger than the net
Usage: p11_conflict.py [design ...]"""
import glob, json, os, sys, time
import numpy as np, pandas as pd
import pyarrow.csv as pacsv
from nnlib import DATA, DESIGNS

R = "/home/hadi/drcu/run/nn_p11"
BIG = np.int64(1) << 32
TOL = int(os.environ.get("CG_TOL", "99"))   # via / wire-on-via search radius, % of the layer pitch (strictly < 1 pitch)


def read(path, cols=None):
    o = pacsv.ConvertOptions(include_columns=cols) if cols else None
    return pacsv.read_csv(path, convert_options=o).to_pandas()


class SegIndex:
    """Axis-aligned segments and points of one layer, for box queries. Horizontal index: line = y, interval = x;
    vertical index: line = x, interval = y. Points are in both."""
    def __init__(self, g):
        self.idx = {}
        for name, line, lo, hi, sel in (("H", g.ylo.values, g.xlo.values, g.xhi.values, g.ylo.values == g.yhi.values),
                                        ("V", g.xlo.values, g.ylo.values, g.yhi.values, g.xlo.values == g.xhi.values)):
            ln, l0, h0, net = line[sel], lo[sel], hi[sel], g.netIdx.values[sel]
            o = np.lexsort((l0, ln)); ln, l0, h0, net = ln[o], l0[o], h0[o], net[o]
            lines, gid = np.unique(ln, return_inverse=True)
            cm = pd.Series(h0).groupby(gid).cummax().values
            self.idx[name] = (lines, gid.astype(np.int64), l0.astype(np.int64), h0.astype(np.int64), cm.astype(np.int64), net)

    def query(self, q, x0, y0, x1, y1):
        """q: query ids. Returns (query id, partner net) pairs of segments intersecting the closed boxes."""
        out_q, out_n = [], []
        for name, (a0, a1, b0, b1) in (("H", (y0, y1, x0, x1)), ("V", (x0, x1, y0, y1))):
            lines, gid, lo, hi, cm, net = self.idx[name]
            if len(lines) == 0:
                continue
            s = np.searchsorted(lines, a0, "left"); e = np.searchsorted(lines, a1, "right")
            n = e - s
            qi = np.repeat(np.arange(len(q)), n)
            g = np.concatenate([np.arange(a, b) for a, b in zip(s, e)]) if n.sum() else np.zeros(0, np.int64)
            if len(g) == 0:
                continue
            ckey = gid * BIG + cm; lkey = gid * BIG + lo
            st = np.searchsorted(ckey, g * BIG + b0[qi], "left")      # first segment whose running max hi >= qlo
            en = np.searchsorted(lkey, g * BIG + b1[qi], "right")     # past the last segment with lo <= qhi
            m = np.maximum(en - st, 0)
            qq = np.repeat(qi, m)
            pos = np.repeat(st, m) + (np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m))
            ok = (hi[pos] >= b0[qq]) & (lo[pos] <= b1[qq])
            out_q.append(q[qq[ok]]); out_n.append(net[pos[ok]])
        if not out_q:
            return np.zeros(0, np.int64), np.zeros(0, np.int64)
        return np.concatenate(out_q), np.concatenate(out_n)


def one(d):
    t0 = time.time()
    rd = f"{R}/{d}/conflict"
    tech = json.load(open(f"{DATA}/{d}/meta_d0.json"))["tech"]; pitch = np.array(tech["pitch_dbu"], np.int64)
    nodes = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx", "est_vertices"])
    rt = pd.read_parquet(f"{DATA}/{d}/route11.parquet", columns=["netIdx", "r_in1", "r_vio1"])
    N = len(nodes); nmax = int(nodes.netIdx.max()) + 1
    row = np.full(nmax, -1, np.int64); row[nodes.netIdx.values] = np.arange(N)
    E = read(f"{rd}/vioedges.csv"); E = E[E.iter == 1].reset_index(drop=True)
    geo = read(glob.glob(f"{rd}/*.iter0.routedgeom.csv")[0], ["netIdx", "layerIdx", "xlo", "ylo", "xhi", "yhi"])
    x0 = np.minimum(geo.xlo.values, geo.xhi.values); x1 = np.maximum(geo.xlo.values, geo.xhi.values)
    y0 = np.minimum(geo.ylo.values, geo.yhi.values); y1 = np.maximum(geo.ylo.values, geo.yhi.values)
    geo = pd.DataFrame({"netIdx": geo.netIdx.values, "layerIdx": geo.layerIdx.values, "xlo": x0, "ylo": y0, "xhi": x1, "yhi": y1})
    L = len(pitch)
    idx = {l: SegIndex(g) for l, g in geo.groupby("layerIdx")}
    del geo
    k, lay = E.kind.values, E.layerIdx.values
    ex0, ey0, ex1, ey1 = (E[c].values.astype(np.int64) for c in ("xlo", "ylo", "xhi", "yhi"))
    p = pitch[np.minimum(lay, L - 1)] * TOL // 100
    horiz = (ey0 == ey1) & (ex0 < ex1)
    wire = (k == 1) | (k == 3)
    qs, ns = [], []
    def run(sel, layer_off, bx0, by0, bx1, by1):
        for l in np.unique(lay[sel]):
            ll = l + layer_off
            if ll not in idx:
                continue
            m = sel & (lay == l)
            q = np.flatnonzero(m)
            a, b = idx[ll].query(q, bx0[m], by0[m], bx1[m], by1[m])
            qs.append(a); ns.append(b)
    # 1. shorts / same-track spacing: same layer, on the edge's line, extended along it by 2 pitches if spacing
    s1 = wire & ((E.a.values > 0) | (E.b.values > 0))
    ext = np.where(E.b.values > 0, 2 * p, 0)
    run(s1, 0, ex0 - np.where(horiz, ext, 0), ey0 - np.where(horiz, 0, ext), ex1 + np.where(horiz, ext, 0), ey1 + np.where(horiz, 0, ext))
    # 2. wire-on-via, wrong-way: same layer within 1 pitch
    s2 = (wire & (E.c.values > 0)) | (k == 2)
    run(s2, 0, ex0 - p, ey0 - p, ex1 + p, ey1 + p)
    # 3. vias: layers l and l + 1 within 1 pitch
    s3 = (k == 0) & ((E.a.values > 0) | (E.b.values > 0))
    for off in (0, 1):
        run(s3, off, ex0 - p, ey0 - p, ex1 + p, ey1 + p)
    q = np.concatenate(qs) if qs else np.zeros(0, np.int64); nb = np.concatenate(ns) if ns else np.zeros(0, np.int64)
    me = E.netIdx.values[q]
    ok = nb != me
    pairs = pd.DataFrame({"e": q[ok], "u": me[ok], "v": nb[ok]}).drop_duplicates()
    matched = np.zeros(len(E), bool); matched[pairs.e.values] = True
    poor_edge = ((wire & (E.d.values > 0)) | ((k == 0) & (E.c.values > 0)))
    ew = pairs.groupby(["u", "v"]).size().rename("w").reset_index()
    ew = ew[(ew.u < nmax) & (ew.v < nmax)]
    ew = ew[(row[ew.u.values] >= 0) & (row[ew.v.values] >= 0)]
    np.savez_compressed(f"{DATA}/{d}/conflict11.npz", u=ew.u.values.astype(np.int32), v=ew.v.values.astype(np.int32),
                        w=ew.w.values.astype(np.int32))
    # per-net features
    out = pd.DataFrame({"netIdx": nodes.netIdx.values})
    er = row[np.clip(E.netIdx.values, 0, nmax - 1)]; okr = (E.netIdx.values < nmax) & (er >= 0)
    def per(vals):
        return np.bincount(er[okr], weights=np.asarray(vals, float)[okr], minlength=N)
    out["cg_edges"] = per(np.ones(len(E))); out["cg_edges_matched"] = per(matched)
    out["cg_short"] = per(wire & (E.a.values > 0)); out["cg_space"] = per(wire & (E.b.values > 0))
    out["cg_onvia"] = per((wire & (E.c.values > 0)) | ((k == 0) & ((E.a.values > 0) | (E.b.values > 0))))
    out["cg_poor"] = per(poor_edge)
    obs_cost = per(np.where(poor_edge & ~matched, E.vioCost.values, 0)); tot = per(E.vioCost.values)
    out["cg_obs_frac"] = np.where(tot > 0, obs_cost / np.maximum(tot, 1e-9), 0)
    out["cg_wrong"] = per(k == 2); out["cg_ext"] = per(k == 3)   # wrong-way / extension-wire edges (no partner by nature)
    out["cg_wrong_frac"] = np.where(tot > 0, per(np.where(k == 2, E.vioCost.values, 0)) / np.maximum(tot, 1e-9), 0)
    u, v = row[ew.u.values], row[ew.v.values]
    deg = np.bincount(u, minlength=N).astype(float)
    in1 = rt.r_in1.values.astype(float); vio = rt.r_vio1.values.astype(float)
    size = nodes.est_vertices.rank(pct=True).values
    out["cg_deg"] = deg; out["cg_deg_in1"] = np.bincount(u, weights=in1[v], minlength=N)
    out["cg_p_vio_sum"] = np.bincount(u, weights=vio[v], minlength=N)
    mx = np.zeros(N); np.maximum.at(mx, u, vio[v]); out["cg_p_vio_max"] = mx
    out["cg_p_deg_mean"] = np.bincount(u, weights=deg[v], minlength=N) / np.maximum(deg, 1)
    mx = np.zeros(N); np.maximum.at(mx, u, deg[v]); out["cg_p_deg_max"] = mx
    mx = np.zeros(N); np.maximum.at(mx, u, size[v]); out["cg_p_size_max"] = mx
    out["cg_p_size_mean"] = np.bincount(u, weights=size[v], minlength=N) / np.maximum(deg, 1)
    out["cg_bigger_frac"] = np.bincount(u, weights=(size[v] > size[u]).astype(float), minlength=N) / np.maximum(deg, 1)
    out.astype({c: np.float32 for c in out.columns if c != "netIdx"}).to_parquet(f"{DATA}/{d}/conflict11.parquet", index=False)
    s = in1 == 1
    print(f"{d}: vio edges {len(E):,} | matched {matched.mean():.3f} | poor (pin/obs) {poor_edge.mean():.3f} | "
          f"neither {(~matched & ~poor_edge).mean():.3f} | conflict pairs {len(ew):,} | symmetric "
          f"{len(ew.merge(ew, left_on=['u', 'v'], right_on=['v', 'u'])) / max(len(ew), 1):.3f} | "
          f"set nets with a partner {(out.cg_deg.values[s] > 0).mean():.3f} | partners in set "
          f"{out.cg_deg_in1.values[s].sum() / max(out.cg_deg.values[s].sum(), 1):.3f} | {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    for d in (sys.argv[1:] or DESIGNS):
        one(d)
