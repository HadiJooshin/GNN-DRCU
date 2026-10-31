#!/usr/bin/env python3
"""Precomputed neighborhood statistics (control for message passing), d=0 graph -> data/nbr_d0.parquet.
For x in {est_vertices_pct, g_area_pct}: 1-hop mean/max over neighbors; 2-hop mean = mean over neighbors of their
1-hop mean (2-step random-walk average); 2-hop max = max over neighbors of their 1-hop max (= max over all nodes
within 2 hops, self included when deg > 0). Neighbor guide area / own guide area (sum and mean). deg_pct = degree
percentile within design. Isolated nets get NaN for neighbor statistics."""
import numpy as np, pandas as pd, torch
from nnlib import *

df = load_nodes(pct=True)
rowptr, col = load_graph(df)
dev = "cuda:0"
N = len(df)
rp = torch.tensor(rowptr, device=dev); cl = torch.tensor(col, device=dev, dtype=torch.int64)
deg = (rp[1:] - rp[:-1]).float()
row = torch.repeat_interleave(torch.arange(N, device=dev), (rp[1:] - rp[:-1]))
A = torch.sparse_csr_tensor(rp, cl, torch.ones(len(cl), device=dev), size=(N, N))
iso = deg == 0


def nmean(x):
    return (A @ x.unsqueeze(1)).squeeze(1) / deg.clamp(min=1)


def nmax(x):
    return torch.full((N,), -np.inf, device=dev).scatter_reduce(0, row, x[cl], "amax")


out = {}
for name, c in (("est_pct", "est_vertices_pct"), ("area_pct", "g_area_pct")):
    x = torch.tensor(df[c].values, dtype=torch.float32, device=dev)
    m1, M1 = nmean(x), nmax(x)
    m1z, M1z = torch.where(iso, x, m1), torch.where(iso, x, M1)  # isolated: own value, so 2-hop stats stay defined
    out[f"nb1_mean_{name}"], out[f"nb1_max_{name}"] = m1, M1
    out[f"nb2_mean_{name}"], out[f"nb2_max_{name}"] = nmean(m1z), nmax(M1z)
area = torch.tensor(df.g_area.values, dtype=torch.float32, device=dev)
s = (A @ area.unsqueeze(1)).squeeze(1)
out["nb1_area_sum_ratio"] = s / area.clamp(min=1e-6)
out["nb1_area_mean_ratio"] = s / deg.clamp(min=1) / area.clamp(min=1e-6)
res = pd.DataFrame({k: torch.where(iso, torch.full_like(v, float("nan")), v).cpu().numpy() for k, v in out.items()})
res["deg_pct"] = df.dens_deg_pct.values
res.insert(0, "netIdx", df.netIdx.values); res.insert(0, "design", df.design.values)
res = res[["design", "netIdx"] + G_NBR]
res.to_parquet(f"{DATA}/nbr_d0.parquet", index=False)
print(res.describe().T[["mean", "min", "max"]].to_string())
print("isolated", int(iso.sum()), "of", N, "| nnz", len(col))
