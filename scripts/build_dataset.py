#!/usr/bin/env python3
"""Build one design's node table (pre-route features + labels) and net graph.

Usage: build_dataset.py <design> --run <router out dir> [--pins <pins.csv>] [--d 0] [--out data/]

Leakage rule: features use only (a) iteration-0 guide strips (written by the scheduler before any
iteration-0 maze search), (b) the iteration-0 census `estimatedNumOfVertices` (computed in
preRoute), (c) pins from the parsed DB, (d) the LEF/DEF. Nothing from iteration >= 1, no maze
time and no routed geometry.  See DATASET.md.
"""
import argparse, glob, json, os, subprocess, time
import numpy as np, pandas as pd
import pyarrow.csv as pacsv, pyarrow.compute as pc

BENCH = "/home/hadi/drcu/DART/benchmarks/ispd"
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "guide_edges")
MAX_LAYERS = 9


def parse_tech(design):
    lef = f"{BENCH}/{design}/{design}.input.lef"
    layers, cur, typ, pitch = [], None, None, None
    for line in open(lef, errors="replace"):
        t = line.split()
        if not t:
            continue
        if t[0] == "LAYER" and len(t) == 2 and cur is None:
            cur, typ, pitch = t[1], None, None
        elif cur is not None and t[0] == "TYPE":
            typ = t[1]
        elif cur is not None and t[0] == "PITCH":
            pitch = float(t[1])
        elif cur is not None and t[0] == "END" and len(t) > 1 and t[1] == cur:
            if typ == "ROUTING":
                layers.append((cur, pitch))
            cur = None
    dbu = None
    for line in open(f"{BENCH}/{design}/{design}.input.def", errors="replace"):
        if line.startswith("UNITS DISTANCE MICRONS"):
            dbu = int(line.split()[3])
            break
    pitch_dbu = [int(round(p * dbu)) for _, p in layers]
    return dict(dbu_per_um=dbu, layers=[n for n, _ in layers], pitch_dbu=pitch_dbu, m2_pitch_dbu=pitch_dbu[1])


def read_csv(path, cols=None, filt_iter0=False):
    opts = pacsv.ConvertOptions(include_columns=cols) if cols else None
    t = pacsv.read_csv(path, convert_options=opts)
    if filt_iter0:
        t = t.filter(pc.equal(t["iter"], 0))
    return t.to_pandas()


def labels(census):
    R = int(census.iter.max())
    c0 = census[census.iter == 0].set_index("netIdx")
    rr = census[census.iter >= 1]
    g = rr.groupby("netIdx")
    df = pd.DataFrame(index=c0.index)
    df["est_vertices"] = c0.estimatedNumOfVertices
    df["sched_batch_frac"] = c0.batchId / max(1, c0.batchId.max())
    df["reroute_rounds"] = g.iter.nunique().reindex(df.index, fill_value=0).astype(np.int16)
    df["reroute_ms"] = g.t_maze_ms.sum().reindex(df.index, fill_value=0.0)
    df["reroute_vertices"] = g.estimatedNumOfVertices.sum().reindex(df.index, fill_value=0).astype(np.int64)
    in1 = set(rr[rr.iter == 1].netIdx); in2 = set(rr[rr.iter == 2].netIdx)
    df["y_any"] = (df.reroute_rounds >= 1).astype(np.int8)
    df["y_persist"] = (df.reroute_rounds == R).astype(np.int8)
    df["y_persist12"] = np.array([(i in in1) and (i in in2) for i in df.index], dtype=np.int8)
    df["status0"] = c0.status
    return df, R


def guide_features(g0, tech, nodes):
    p2 = tech["m2_pitch_dbu"]
    pitch = np.array(tech["pitch_dbu"], dtype=np.int64)[g0.layerIdx.values]
    w = (g0.xhi - g0.xlo).values; h = (g0.yhi - g0.ylo).values
    g0 = g0.assign(a=(w + pitch) * (h + pitch) / p2**2)
    g = g0.groupby("netIdx")
    f = pd.DataFrame(index=nodes)
    f["g_nstrips"] = g.size()
    f["g_area"] = g.a.sum()
    xlo, ylo, xhi, yhi = g.xlo.min(), g.ylo.min(), g.xhi.max(), g.yhi.max()
    f["g_bbox_w"] = (xhi - xlo) / p2 + 1
    f["g_bbox_h"] = (yhi - ylo) / p2 + 1
    f["g_bbox_area"] = f.g_bbox_w * f.g_bbox_h
    f["g_aspect"] = np.maximum(f.g_bbox_w, f.g_bbox_h) / np.minimum(f.g_bbox_w, f.g_bbox_h)
    f["g_nlayers"] = g.layerIdx.nunique()
    f["g_minlayer"] = g.layerIdx.min()
    f["g_maxlayer"] = g.layerIdx.max()
    f["g_fill"] = f.g_area / f.g_bbox_area
    pl = g0.pivot_table(index="netIdx", columns="layerIdx", values="a", aggfunc="sum", fill_value=0.0)
    for l in range(MAX_LAYERS):
        f[f"g_area_L{l}"] = pl[l].reindex(nodes, fill_value=0.0) if l in pl.columns else 0.0
    return f.fillna(0)


def pin_features(pins, tech, nodes):
    p2 = tech["m2_pitch_dbu"]
    pins = pins.assign(cx=(pins.xlo + pins.xhi) / 2 / p2, cy=(pins.ylo + pins.yhi) / 2 / p2)
    g = pins.groupby("netIdx")
    f = pd.DataFrame(index=nodes)
    f["p_count"] = g.size()
    f["p_bbox_w"] = g.cx.max() - g.cx.min()
    f["p_bbox_h"] = g.cy.max() - g.cy.min()
    f["p_hpwl"] = f.p_bbox_w + f.p_bbox_h
    f["p_bbox_area"] = (f.p_bbox_w + 1) * (f.p_bbox_h + 1)
    mx, my = g.cx.transform("mean"), g.cy.transform("mean")
    pins = pins.assign(r=np.hypot(pins.cx - mx, pins.cy - my))
    f["p_spread"] = pins.groupby("netIdx").r.mean()
    f["p_minlayer"] = g.minLayerIdx.min()
    f["p_maxlayer"] = g.maxLayerIdx.max()
    f["p_acc_mean"] = g.numAccessBoxes.mean()
    f["p_acc_min"] = g.numAccessBoxes.min()
    f["p_frac_L0"] = (pins.layerIdx == 0).groupby(pins.netIdx).mean()
    return f


def build_edges(g0, tech, d_pitch, workdir, threads):
    s = g0[["netIdx", "layerIdx", "xlo", "ylo", "xhi", "yhi"]].sort_values("netIdx", kind="stable")
    arr = s.values.astype(np.int32)
    sb, eb = f"{workdir}/strips0.bin", f"{workdir}/edges_d{d_pitch}.bin"
    with open(sb, "wb") as fh:
        np.int64(len(arr)).tofile(fh); arr.tofile(fh)
    dd = int(round(d_pitch * tech["m2_pitch_dbu"]))
    t = time.time()
    subprocess.run([TOOL, sb, eb, str(dd)] + [str(p) for p in tech["pitch_dbu"]], check=True,
                   env={**os.environ, "OMP_NUM_THREADS": str(threads)})
    with open(eb, "rb") as fh:
        m = int(np.fromfile(fh, np.int64, 1)[0])
        e = np.fromfile(fh, dtype=[("u", "<u4"), ("v", "<u4"), ("area", "<f4"), ("mask", "<u4"), ("pairs", "<u4")], count=m)
    os.remove(sb); os.remove(eb)
    nshared = np.zeros(m, np.int8)
    for l in range(MAX_LAYERS + 1):
        nshared += ((e["mask"] >> l) & 1).astype(np.int8)
    return dict(u=e["u"], v=e["v"], area=(e["area"] / tech["m2_pitch_dbu"] ** 2).astype(np.float32),
                nshared=nshared), time.time() - t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("design"); ap.add_argument("--run", required=True); ap.add_argument("--pins")
    ap.add_argument("--d", type=float, default=0.0, help="edge distance in M2 pitches")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data"))
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()
    D = a.design
    out = os.path.join(a.out, D); os.makedirs(out, exist_ok=True)
    t0 = time.time()
    tech = parse_tech(D)
    census = read_csv(glob.glob(f"{a.run}/*.census.csv")[0])
    lab, R = labels(census)
    nodes = lab.index.values  # nets routed in iteration 0
    g0 = read_csv(glob.glob(f"{a.run}/*.guides.csv")[0], filt_iter0=True)
    g0 = g0[g0.netIdx.isin(nodes)]
    pins = read_csv(a.pins or glob.glob(f"{a.run}/*.pins.csv")[0],
                    cols=["netIdx", "pinIdx", "numAccessBoxes", "minLayerIdx", "maxLayerIdx", "layerIdx", "xlo", "ylo", "xhi", "yhi"])
    feats = pd.concat([guide_features(g0, tech, nodes), pin_features(pins, tech, nodes)], axis=1)
    e, t_edges = build_edges(g0, tech, a.d, out, a.threads)
    # density group from the uncapped d graph
    n_all = int(max(nodes.max(), pins.netIdx.max())) + 1
    deg = np.bincount(e["u"], minlength=n_all) + np.bincount(e["v"], minlength=n_all)
    ova = np.bincount(e["u"], e["area"], n_all) + np.bincount(e["v"], e["area"], n_all)
    feats["dens_deg"] = deg[nodes]
    feats["dens_ovl_area"] = ova[nodes]
    feats["dens_ovl_ratio"] = feats.dens_ovl_area / feats.g_area
    df = pd.concat([lab, feats], axis=1)
    df.index.name = "netIdx"
    df = df.reset_index()
    df.insert(0, "design", D)
    df.to_parquet(f"{out}/nodes.parquet", index=False)
    np.savez_compressed(f"{out}/edges_d{a.d:g}.npz", **e)
    degs = deg[nodes]
    meta = dict(design=D, rrr_rounds=R, n_nodes=int(len(nodes)), n_db_nets_with_pins=int(pins.netIdx.nunique()),
                n_strips_iter0=int(len(g0)), d_pitch=a.d, n_edges=int(len(e["u"])),
                deg_pct={str(q): float(np.percentile(degs, q)) for q in (0, 25, 50, 75, 90, 99, 99.9, 100)},
                deg_mean=float(degs.mean()), isolated=int((degs == 0).sum()),
                base_rate={k: float(df[k].mean()) for k in ("y_persist", "y_any", "y_persist12")},
                pos={k: int(df[k].sum()) for k in ("y_persist", "y_any", "y_persist12")},
                tech=tech, t_edges_s=round(t_edges, 1), t_total_s=round(time.time() - t0, 1), run_dir=os.path.abspath(a.run))
    json.dump(meta, open(f"{out}/meta_d{a.d:g}.json", "w"), indent=1)
    print(json.dumps({k: meta[k] for k in ("design", "rrr_rounds", "n_nodes", "n_edges", "deg_mean", "pos", "t_edges_s", "t_total_s")}))


if __name__ == "__main__":
    main()
