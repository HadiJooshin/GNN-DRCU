# Phase 10 plan: stronger neural models (tuned GNNs, edge-aware GNNs, graph transformers, net–G-cell graphs) for critical-net prediction

Task, label, splits and metrics are unchanged from Phases 2–5, so results are directly comparable:
- label `y_persist12`; leave-one-family-out within contest (lofo19 primary, lofo18 secondary);
- P@K and PR-AUC, family-macro, with the paired Poisson bootstrap (B = 200) and the per-family spread.

## The bar to beat

The bar is the Phase 4/5 result, not size sort.

| Model (lofo19) | P@K family-macro | P@K design-macro |
|---|---|---|
| size sort | 0.416 | 0.396 |
| GBDT + nbr stats, residual (best so far) | 0.461 | 0.424 |
| GraphSAGE residual (best GNN) | 0.451 | 0.409 |
| re-rank ceiling (size top-2K) | — | 0.504 |

## Critique of the Phase 4/5 neural models

1. **Under-tuned.** The neural models had fixed width 128, a 2 depth × 2 learning-rate sweep, 3,000 steps, no normalization, no residual connections between layers, and fixed dropout. Luo et al. (NeurIPS 2024, "Classic GNNs are strong baselines") show that GCN, SAGE and GAT tuned with residual connections, normalization, dropout and depth match graph transformers on 17 of 18 benchmarks. Our GNN vs GBDT comparison therefore compared an untuned GNN against a GBDT with hand-built features. The GBDT was not tuned either.
2. **The graph throws away information.**
   - Edges carry overlap area and shared-layer count, but the models ignored them, apart from the area-weighted mean.
   - More importantly, routing failure is driven by **resource contention in space** (demand vs capacity per G-cell and layer). A net–net overlap graph only approximates this. The standard representation in routability work is a net–G-cell (lattice) hypergraph (LHNN, DAC 2022) or a heterogeneous cell–G-cell graph (CircuitGNN, NeurIPS 2022). The iteration-0 guides (allowed by the leakage rule) give per-layer G-cell demand directly, but no feature used it.
3. **Loss vs metric.** The models were trained with design-balanced BCE but are scored by top-K precision within each design. A per-design ranking loss is a cheap option to test.
4. **Selection noise.** There are only 6 ISPD-19 families. Phase 4's best-of-sweep (0.476) vs selected (0.451) gap shows that the inner split is noisy. Larger searches will make this worse unless every model gets the **same trial budget** and selection uses training families only.
5. **No transformer was tried.** Full attention over up to 900k nets per design is infeasible. The scalable designs are hop-token transformers (NAGphormer), linear global attention (SGFormer, Polynormer), or attention over a bounded neighbor set.

## Design

### Step 1. G-cell features, shared by all models for fairness
- Grid: uniform 15 × 15 M2-pitch G-cells per design.
- Per layer, demand = number of distinct nets whose iteration-0 guide strips cover the G-cell. Capacity ≈ tracks crossing the G-cell on that layer. Pin density = pin access boxes per G-cell.
- **Per-net features**, over the G-cells its guides cover (per layer and pooled): mean, max and p90 of demand/capacity; the fraction of its G-cells above 1.0 and above 0.8; pin density mean and max.
- The GBDT gets these features too. A gain from the new graph models must not be just a gain from new information.

### Step 2. Tuned classic GNNs (the Luo et al. recipe)
- Models: SAGE, GCN, GAT/GATv2, GINE with edge features (log overlap area, shared layers), and an MLP.
- Every model gets: residual connections, LayerNorm, dropout, width 64–512, depth 1–4, jumping knowledge, learning rate, weight decay, steps, fanout, residual-over-size on or off, and loss (BCE vs BCE + per-design pairwise ranking).

### Step 3. Transformers
- **Hop-token transformer (NAGphormer-style):** tokens [X, ÂX, Â²X, Â³X], plus area-weighted variants, precomputed once. A small transformer runs over the 4–7 tokens of each net. Cheap and exact, with no sampling.
- **Neighbor-set transformer:** each net attends over its top-32 overlap neighbors (with edge features). Attention over the nets it actually competes with for tracks.
- **SGFormer-style:** linear global attention within a design, plus a GCN branch.

### Step 4. Net–G-cell heterogeneous GNN (LHNN-style)
- Nodes are nets and G-cells. Net→G-cell edges come from guide coverage (per-layer edge feature). G-cell↔G-cell edges join 4-neighbors.
- Message passing net → G-cell → net lets each net see its competitors through shared space, and lets G-cells see congestion that individual nets cannot.

### Step 5. Tuning protocol (identical for every model, including the GBDT)
- Optuna TPE, same budget per model (about 30 trials).
- Objective: family-macro P@K on the inner split of the **training families only** (Phase 4 inner_split), averaged both ways.
- The selected config is retrained on all training families with 3 seeds.
- The test folds are never seen during selection. Best-of-search on the test fold is reported only as a labelled upper bound.
- A GBDT ensemble of the best GBDT and the best neural model is reported as an extra row.

## Success and kill criteria (fixed before running)

- **Success:** a neural model beats the tuned GBDT (same features) on lofo19 family-macro P@K, with the paired 95 % interval excluding 0 and a positive per-family delta on at least 4 of 6 families.
- **Kill:** if no model meets this, report that neural models do not beat a tuned GBDT for this task, along with how much the G-cell features alone add.

## Constraints

- One training job at a time (shared machine). GPU memory ≤ 40 GB, ≤ 4 CPU threads.
- Outputs go to new directories (data/preds/phase10, results/phase10). Nothing earlier is overwritten.
- Wall clock is reported only as cost context.
