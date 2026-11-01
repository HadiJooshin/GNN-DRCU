#!/usr/bin/env python3
"""Figures for results/FINAL_SUMMARY.md (static PNG, light surface).
fig1: family-macro P@K with paired-bootstrap 95% intervals, ISPD-19 (19-only training) and ISPD-18 (18-only).
fig2: per-family delta vs size sort (point + paired 95% interval) for the best model of each class.
fig3: top GBDT gain importances (mean over folds x seeds; whiskers = min/max over folds).
Colors: reference categorical slots 1-3 (blue/orange/aqua; documented to pass all-pairs CVD checks in light mode),
one per model class, fixed across figures; size sort = muted neutral."""
import os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from nnlib import P

OUT = os.path.join(P, "results", "figures"); os.makedirs(OUT, exist_ok=True)
SURF, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9"
CLASS = {"GBDT": "#2a78d6", "MLP": "#eb6834", "GNN": "#1baf7a", "baseline": MUTED}
NAMES = {"size_sort": "size sort", "gbdt": "GBDT", "gbdt_res": "GBDT residual", "gbdt_nbr": "GBDT + nbr stats",
         "gbdt_nbr_res": "GBDT + nbr stats, residual", "mlp_sel": "MLP", "mlp_res_sel": "MLP residual",
         "sage_sel": "GraphSAGE", "sage_res_sel": "GraphSAGE residual", "gat_sel": "GAT", "gat_res_sel": "GAT residual",
         "gcn_sel": "GCN", "gcn_res_sel": "GCN residual"}


def cls(m):
    return "baseline" if m == "size_sort" else "GBDT" if m.startswith("gbdt") else "MLP" if m.startswith("mlp") else "GNN"


plt.rcParams.update({"figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF, "text.color": INK,
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK, "axes.edgecolor": GRID,
                     "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.spines.top": False,
                     "axes.spines.right": False, "axes.spines.left": False})
F4 = pd.read_csv(f"{P}/results/phase4/boot_family.csv")
M19 = ["size_sort", "gbdt", "gbdt_res", "gbdt_nbr_res", "mlp_sel", "mlp_res_sel", "sage_sel", "sage_res_sel", "gat_res_sel", "gcn_res_sel"]
M18 = ["size_sort", "gbdt", "gbdt_nbr_res", "mlp_sel", "mlp_res_sel", "sage_sel", "sage_res_sel", "gat_sel"]


def fig1():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={"wspace": 0.75})
    for ax, proto, models, title in ((axes[0], "lofo19", M19, "ISPD-19 (trained on ISPD-19 only)"),
                                     (axes[1], "lofo18", M18, "ISPD-18 (trained on ISPD-18 only)")):
        t = F4[(F4.protocol == proto) & (F4.metric == "P@K") & (F4.family == "fam-macro")].set_index("model")
        ys = np.arange(len(models))[::-1]
        ss = t.loc["size_sort"]
        ax.axvline(ss.point, color=MUTED, lw=1, ls="--", zorder=1)
        for y, m in zip(ys, models):
            r = t.loc[m]
            ax.hlines(y, r.lo, r.hi, color=CLASS[cls(m)], lw=2, zorder=2)
            ax.plot(r.point, y, "o", ms=7, color=CLASS[cls(m)], mec=SURF, mew=1.5, zorder=3)
        ax.set_yticks(ys, [NAMES[m] for m in models])
        ax.set_xlabel("family-average P@K, 95% interval")
        ax.set_title(title, loc="left")
        ax.grid(axis="x", color=GRID, lw=0.6); ax.tick_params(axis="y", length=0)
    hs = [plt.Line2D([], [], marker="o", ls="", ms=7, color=CLASS[k], label=k) for k in ("GBDT", "MLP", "GNN")]
    hs.append(plt.Line2D([], [], ls="--", color=MUTED, label="size sort (router's own order)"))
    fig.legend(handles=hs, loc="lower center", ncol=4, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.subplots_adjust(bottom=0.22, left=0.19, right=0.98, top=0.9)
    fig.savefig(f"{OUT}/fig1_family_pak.png", dpi=200); plt.close(fig)


def fig2():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={"wspace": 0.25})
    for ax, proto, models, title in ((axes[0], "lofo19", ["gbdt_nbr_res", "mlp_res_sel", "sage_res_sel"], "ISPD-19: P@K − size sort, per family"),
                                     (axes[1], "lofo18", ["gbdt", "mlp_sel", "sage_sel"], "ISPD-18: P@K − size sort, per family")):
        t = F4[(F4.protocol == proto) & (F4.metric == "P@K")]
        fams = sorted(f for f in t.family.unique() if f.startswith("F"))
        ys = np.arange(len(fams))[::-1].astype(float)
        ax.axvline(0, color=MUTED, lw=1, zorder=1)
        for k, m in enumerate(models):
            s = t[t.model == m].set_index("family")
            off = (1 - k) * 0.22
            for y, f in zip(ys, fams):
                r = s.loc[f]
                ax.hlines(y + off, r.d_lo, r.d_hi, color=CLASS[cls(m)], lw=2, zorder=2)
                ax.plot(r.delta, y + off, "o", ms=6, color=CLASS[cls(m)], mec=SURF, mew=1.2, zorder=3,
                        label=NAMES[m] if f == fams[0] else None)
        ax.set_yticks(ys, fams); ax.tick_params(axis="y", length=0)
        ax.set_xlabel("Δ P@K vs size sort (paired 95% interval)")
        ax.set_title(title, loc="left"); ax.grid(axis="x", color=GRID, lw=0.6)
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3, fontsize=8)
    fig.subplots_adjust(bottom=0.27, left=0.06, right=0.98)
    fig.savefig(f"{OUT}/fig2_family_delta.png", dpi=200); plt.close(fig)


def fig3(n=12):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), gridspec_kw={"wspace": 0.6})
    for ax, f, title in ((axes[0], "y_persist12__lofo19__gbdt_nbr_res.csv", "ISPD-19: GBDT + nbr stats, residual"),
                         (axes[1], "y_persist12__lofo18__gbdt.csv", "ISPD-18: GBDT")):
        z = pd.read_csv(f"{P}/results/phase5/importance/{f}")
        g = z.groupby(["fold", "feature"]).gain_frac.mean().unstack(0)
        t = pd.DataFrame({"m": g.mean(1), "lo": g.min(1), "hi": g.max(1)}).sort_values("m", ascending=False).head(n)
        ys = np.arange(len(t))[::-1]
        ax.barh(ys, t.m * 100, height=0.6, color=CLASS["GBDT"], zorder=2)
        ax.hlines(ys, t.lo * 100, t.hi * 100, color=INK2, lw=1, zorder=3)
        ax.set_yticks(ys, t.index); ax.tick_params(axis="y", length=0)
        ax.set_xlabel("% of total gain (line: min–max over folds)")
        ax.set_title(title, loc="left"); ax.grid(axis="x", color=GRID, lw=0.6)
    fig.subplots_adjust(bottom=0.14, left=0.15, right=0.98)
    fig.savefig(f"{OUT}/fig3_gbdt_importance.png", dpi=200); plt.close(fig)


if __name__ == "__main__":
    fig1(); fig2(); fig3()
    print(sorted(os.listdir(OUT)))
