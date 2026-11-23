"""Phase 10 shared pieces: feature sets with G-cell features, inner split, selection objective, prediction I/O.
Same splits/metrics as Phases 2-5 (nnlib)."""
import ctypes, json, os
# The shared machine runs THP "always" with fragmented memory: page faults stall on compaction (a 24 MB copy took 18 s).
# Opt this process out of transparent huge pages (prctl PR_SET_THP_DISABLE); no system change.
ctypes.CDLL("libc.so.6").prctl(41, 1, 0, 0, 0)
import numpy as np, pandas as pd
from nnlib import *

PRED10 = os.path.join(DATA, "preds", "phase10")
OUT10 = os.path.join(P, "results", "phase10")
LABEL = "y_persist12"

G_GC = (["gc_cells", "gc_util_mean", "gc_frac_hot50", "gc_frac_hot90", "gc_frac_hot99", "gc_excess_mean",
         "gc_pin_mean", "gc_pin_own", "gc_util_maxlayer"] + [f"gc_util_L{l}" for l in range(9)])
LOG_FEATS.update(["gc_cells", "gc_pin_mean", "gc_pin_own"])
BASE = FEATSETS["both+dens"]                        # Phase 4 input set
GC_BOTH = G_GC + PCT(G_GC)
FEATS = {"base": BASE, "base+gc": BASE + GC_BOTH, "base+nbr": BASE + G_NBR, "base+nbr+gc": BASE + G_NBR + GC_BOTH}


def load(nbr=True, gc=True):
    df = load_nodes(pct=True)
    if nbr:
        df = add_nbr(df)
    if gc:
        parts = []
        for d in DESIGNS:
            z = pd.read_parquet(f"{DATA}/{d}/gcell.parquet")
            z[PCT(G_GC)] = z[G_GC].rank(pct=True).astype(np.float32).values
            parts.append(z.drop(columns="netIdx"))
        z = pd.concat(parts, ignore_index=True)
        assert len(z) == len(df)
        for c in z.columns:
            df[c] = z[c].values
    return df


def inner_split(families, pos_by_fam):
    """Phase 4 inner split: two halves of the training families, greedy by positives."""
    a, b, pa, pb = [], [], 0, 0
    for f in sorted(families, key=lambda f: -pos_by_fam[f]):
        if pa <= pb:
            a.append(f); pa += pos_by_fam[f]
        else:
            b.append(f); pb += pos_by_fam[f]
    return a, b


def fam_macro_pak(y, s, design, idx):
    """Family-macro P@K over the designs among rows idx (designs with >= MIN_POS_MACRO positives, else all)."""
    r = pd.DataFrame({"d": design[idx], "y": y[idx], "s": s[idx]})
    per = {d: (rank_metrics(g.y.values, g.s.values).get("P@K", np.nan), g.y.sum()) for d, g in r.groupby("d")}
    keep = {d: v for d, v in per.items() if v[1] >= MIN_POS_MACRO} or per
    fam = pd.Series({d: v[0] for d, v in keep.items()}).groupby(lambda d: FAMILY_OF[d]).mean()
    return float(fam.mean())


def save_pred(df, idx, score, protocol, fold, name, seed):
    od = f"{PRED10}/{protocol}/{fold}"; os.makedirs(od, exist_ok=True)
    df.iloc[idx][["design", "netIdx", LABEL]].assign(score=np.asarray(score)[idx].astype(np.float32)).to_parquet(
        f"{od}/{name}_s{seed}.parquet", index=False)


def save_selection(protocol, fold, name, obj):
    od = f"{PRED10}/{protocol}/{fold}"; os.makedirs(od, exist_ok=True)
    with open(f"{od}/{name}.tuning.json", "w") as fh:
        json.dump(obj, fh, indent=1, default=float)
