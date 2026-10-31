#!/usr/bin/env python3
"""Pairwise netlist comparison of all 20 designs from the input DEFs.
Net/instance names are anonymized (netN/instN), so names alone are not evidence. Two signatures:
  exact  = (net name, sorted (instance, pin) list); share = |A & B| / min(|A|, |B|)
  struct = name-free multiset of per-net sorted (cell master | PIN, pin) lists; overlap = sum min / min(nA, nB)
Output: results/dataset/netlist_families.md"""
import collections, hashlib, itertools, pickle, os, re
import pandas as pd
B = "/home/hadi/drcu/DART/benchmarks/ispd"
DES = [f"ispd18_test{i}" for i in range(1, 11)] + [f"ispd19_test{i}" for i in range(1, 11)]
CACHE = "/home/hadi/drcu/nnproj/data/netlist_sigs.pkl"

def h(x):
    return hashlib.blake2b(repr(x).encode(), digest_size=8).digest()

def parse(d):
    macro, exact, struct = {}, set(), collections.Counter()
    sec, cur, conns = None, None, []
    for line in open(f"{B}/{d}/{d}.input.def", errors="replace"):
        t = line.split()
        if not t: continue
        if t[0] == "COMPONENTS": sec = "C"; continue
        if t[0] == "NETS": sec = "N"; continue
        if t[0] == "END": sec = None; continue
        if sec == "C" and t[0] == "-": macro[t[1]] = t[2]
        elif sec == "N":
            if t[0] == "-": cur, conns = t[1], []; t = t[2:]
            # connections "( inst pin )" stop at the first "+" attribute
            s = " ".join(t).split("+")[0]
            conns += re.findall(r"\(\s*(\S+)\s+(\S+)\s*\)", s)
            if ";" in t and cur is not None:
                c = sorted(conns)
                exact.add(h((cur, tuple(c))))
                struct[h(tuple(sorted(("PIN" if i == "PIN" else macro.get(i, "?"), p) for i, p in c)))] += 1
                cur = None
    return exact, struct

sigs = pickle.load(open(CACHE, "rb")) if os.path.exists(CACHE) else {}
for d in DES:
    if d not in sigs: sigs[d] = parse(d)
pickle.dump(sigs, open(CACHE, "wb"))
rows = []
for a, b in itertools.combinations(DES, 2):
    (ea, sa), (eb, sb) = sigs[a], sigs[b]
    n = min(len(ea), len(eb))
    ex = len(ea & eb) / n
    st = sum((sa & sb).values()) / min(sum(sa.values()), sum(sb.values()))
    rows.append(dict(a=a, b=b, nets_a=len(ea), nets_b=len(eb), exact_share=round(ex, 4), struct_overlap=round(st, 4)))
t = pd.DataFrame(rows)
print("Pairs with exact_share >= 0.05 (fraction of the smaller design's nets with identical name AND identical instance/pin list):\n")
print(t[t.exact_share >= 0.05].sort_values("exact_share", ascending=False).to_markdown(index=False))
print("\nBackground (pairs with exact_share < 0.05): struct_overlap median %.3f, max %.3f" %
      (t[t.exact_share < 0.05].struct_overlap.median(), t[t.exact_share < 0.05].struct_overlap.max()))
