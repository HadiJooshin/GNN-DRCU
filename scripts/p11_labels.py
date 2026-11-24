#!/usr/bin/env python3
"""Phase 11 part A: per-net labels that matter, from outputs of the baseline runs that already exist (no new router runs).

Per design, in nodes.parquet netIdx order -> data/<design>/labels11.parquet:
  drv_n          violations in the baseline's Innovus verify_drc report (eval_eval.geo.rpt) that name the net
                 ("... of Net <name>"); violations naming no net (cell pin vs cell blockage) cannot be attributed and are skipped
  drv_short_n    the same, metal/cut shorts only
  drv_area       summed bounding-box area of those violations (um^2)
  y_drv          drv_n > 0
  wl_routed      routed wirelength (dbu) from the solution's routed geometry (non-degenerate wire segments)
  n_vialand      number of via landing records (degenerate segments), a via-count proxy
  hpwl           half-perimeter of the bounding box of the net's pin access-box centers
  detour         wl_routed / hpwl
  detour_pct     percentile of detour within (design, pin-count bucket 2 | 3 | 4-5 | 6-10 | 11+), nets with hpwl > 0
  y_detour       detour_pct >= 0.9
Sources: Innovus report run/nn_p9_eval/<d>/baseline/ (evaluates run/nn_v1/<d>/<d>.solution.def; ispd19_test9: the
bit-identical run/nn_p6/ispd19_test9/baseline). Usage: p11_labels.py [design ...]"""
import glob, os, re, sys, time
import numpy as np, pandas as pd
import pyarrow.csv as pacsv
from nnlib import DATA, DESIGNS

R = "/home/hadi/drcu/run"
VIO = re.compile(r"^([A-Z_]+): \(")
NET = re.compile(r"of Net (\S+)")
BND = re.compile(r"Bounds : \( ([-\d.]+), ([-\d.]+) \) \( ([-\d.]+), ([-\d.]+) \)")


def run_dir(d):
    return f"{R}/nn_p6/{d}/baseline" if d == "ispd19_test9" else f"{R}/nn_v1/{d}"


def read(path, cols):
    return pacsv.read_csv(path, convert_options=pacsv.ConvertOptions(include_columns=cols)).to_pandas()


def drc(d, name2idx):
    rows, unmatched, nonet = [], 0, 0
    kind, nets = None, None
    for line in open(f"{R}/nn_p9_eval/{d}/baseline/eval_eval.geo.rpt", errors="replace"):
        m = VIO.match(line)
        if m:
            kind, nets = m.group(1), NET.findall(line)
            continue
        b = BND.match(line)
        if b and kind is not None:
            x0, y0, x1, y1 = map(float, b.groups())
            area = abs(x1 - x0) * abs(y1 - y0)
            if not nets:
                nonet += 1
            for n in set(nets):
                i = name2idx.get(n)
                if i is None:
                    unmatched += 1
                else:
                    rows.append((i, kind == "SHORT", area))
            kind = None
    v = pd.DataFrame(rows, columns=["netIdx", "short", "area"])
    g = v.groupby("netIdx").agg(drv_n=("area", "size"), drv_short_n=("short", "sum"), drv_area=("area", "sum"))
    return g, unmatched, nonet, len(rows)


def one(d):
    t0 = time.time()
    rd = run_dir(d)
    nodes = pd.read_parquet(f"{DATA}/{d}/nodes.parquet", columns=["netIdx"])
    pf = glob.glob(f"{R}/nn_v1/{d}/*.pins.csv")
    if not pf or os.path.getsize(pf[0]) < 1000:
        pf = glob.glob(f"{R}/nn_v1/{d}_pinsonly/*.pins.csv")
    pins = read(pf[0], ["netIdx", "pinIdx", "xlo", "ylo", "xhi", "yhi", "netName"])
    name2idx = dict(zip(pins.netName.values, pins.netIdx.values))
    g, unmatched, nonet, attributed = drc(d, name2idx)
    # routed wirelength and via landings
    geo = read(glob.glob(f"{rd}/*.routedgeom.csv")[0], ["netIdx", "xlo", "ylo", "xhi", "yhi"])
    ln = (geo.xhi - geo.xlo).abs() + (geo.yhi - geo.ylo).abs()
    pt = ln == 0
    wl = ln.groupby(geo.netIdx.values).sum()
    nv = pt.groupby(geo.netIdx.values).sum()
    del geo, ln, pt
    # HPWL over pin access-box centers (one center per access box; a pin with several boxes spans them all)
    cx = (pins.xlo + pins.xhi) / 2; cy = (pins.ylo + pins.yhi) / 2
    pb = pd.DataFrame({"netIdx": pins.netIdx, "cx": cx, "cy": cy}).groupby("netIdx").agg(
        x0=("cx", "min"), x1=("cx", "max"), y0=("cy", "min"), y1=("cy", "max"))
    npins = pins.groupby("netIdx").pinIdx.nunique()
    out = nodes.join(g, on="netIdx")
    out[["drv_n", "drv_short_n", "drv_area"]] = out[["drv_n", "drv_short_n", "drv_area"]].fillna(0)
    out["y_drv"] = (out.drv_n > 0).astype(np.int8)
    out["wl_routed"] = out.netIdx.map(wl).fillna(0).values
    out["n_vialand"] = out.netIdx.map(nv).fillna(0).values
    out["hpwl"] = out.netIdx.map((pb.x1 - pb.x0) + (pb.y1 - pb.y0)).fillna(0).values
    out["npins"] = out.netIdx.map(npins).fillna(0).values
    ok = (out.hpwl > 0) & (out.npins >= 2)
    out["detour"] = np.where(ok, out.wl_routed / out.hpwl.where(ok, 1), np.nan)
    bucket = pd.cut(out.npins, [1, 2, 3, 5, 10, np.inf], labels=False)
    out["detour_pct"] = out.detour.groupby(bucket.values).rank(pct=True)
    out["y_detour"] = (out.detour_pct >= 0.9).astype(np.int8)
    out = out.drop(columns="npins")
    out.astype({c: np.float32 for c in out.columns if c not in ("netIdx", "y_drv", "y_detour")}).to_parquet(
        f"{DATA}/{d}/labels11.parquet", index=False)
    print(f"{d}: nets {len(out):,} | DRV records attributed {attributed:,}, no net {nonet:,}, unmatched names {unmatched} | "
          f"y_drv {int(out.y_drv.sum()):,} | y_detour {int(out.y_detour.sum()):,} | routed WL 0 for "
          f"{int((out.wl_routed == 0).sum()):,} nets | {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    for d in (sys.argv[1:] or DESIGNS):
        one(d)
