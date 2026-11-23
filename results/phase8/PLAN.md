# Phase 8 plan: find the critical nets and route them first (Dr. CU), with a critique of Phase 6

## Research findings

1. **How Dr. CU orders nets** (`multi_net/Scheduler.cpp`):
   - Nets are sorted largest-first, and batches of non-conflicting nets are built greedily from that list.
   - The batch order is then **reversed** (`multiNetScheduleReverse`, on by default). So the largest nets are routed **last**, and the small leftover nets that conflicted with many others are routed first.
2. **RRR rounds have no priority mechanism at all.**
   - Every violating net is ripped up, then all of them are scheduled with the same size rule.
   - The router computes each violating net's violation cost (`_netsCost`, from `getNetVioCost`), but never uses it.
3. **Phase 6 D5 changed only iteration 0.**
   - The old single-phase D5 hook moved priority nets to the front of the list. After the reversal, that routes them **last**, which is inverted. Phase 6 used the two-phase mode, which really does route them first, so its numbers stand.
4. **Data:** whether a net is rerouted again correlates with its position in the round. But position is confounded with local density: early batches hold the nets that conflicted with many others. Observation cannot separate the two; only an intervention can.
5. **Literature:**
   - Learned net ordering (RL; IJCAI 2025, TCAD vs Dr. CU 2.0, XRoute) targets violations and cost, not runtime.
   - Negotiated-congestion routing, which Dr. CU's history cost is a form of, is designed to make results insensitive to order. This is a reason to expect modest effects.

## Critique of my Phase 6 approach

- **Wrong place in the flow.** The idea is to route the nets that *remain* through the RRR rounds first, *within* each RRR round. Phase 6 only reordered iteration 0, where nothing has been learned yet and the hard nets are not yet known to be hard. The RRR-round version was never tested.
- **Wrong target.** y_persist12 ("rerouted in rounds 1 and 2") is a proxy. The target that matters for ordering is "still violating after this round". At round r the router already has strong online signals: the net's violation cost, and whether it failed before. A fair test must compare the predictor against those signals, not only against size.
- **Weak controls.** Phase 6's random lists were mostly nets that never violate, so they barely changed anything. The right control is a random subset of the *violating* nets of each round, of the same size.
- **Mechanism not verified.** I never checked in the census that the priority nets were actually routed earlier. This run must check it.
- **Oracle staleness.** A per-round oracle taken from the baseline goes out of date once the order changes, because routing diverges from the baseline path. The static set of nets rerouted in every round is more robust, so both are included.

## Improved design

Source copy src_p8 (= src_p7 + new flags, all off by default). In each RRR round from `-rrrPriorityFromIter` (default 1), the violating nets are split into a priority set and the rest:

1. Rip up all violating nets (unchanged).
2. Route the priority set as its own sub-phase.
3. Route the rest.

Flags that choose the priority set:

| flag | priority set in round r |
|---|---|
| `-rrrPriorityNetsFile F` | violating nets in F. A line is `netIdx` (every round) or `iter netIdx` (that round only) |
| `-rrrPriorityByVioCost f` | top f of violating nets by the router's own violation cost (online, no ML) |
| `-rrrPriorityByHistory 1` | violating nets that were also rerouted in an earlier RRR round (online, no ML) |
| `-rrrPriorityRandomFrac f -rrrPriorityRandomSeed s` | a random f of violating nets (control) |

Lists:

| name | contents |
|---|---|
| oracle_static | nets rerouted in every RRR round of the baseline ("remaining through RRR") |
| oracle_round | in round r, the baseline nets that are rerouted again in round r+1 |
| model | top-K by the Phase 5 model (K = size of oracle_static) |
| size | top-K by est_vertices |

The online and random variants use f = the share of round-1 violators that the model list covers in the baseline, so all compared sets are about the same size.

## Checks before believing anything

- With the flags off, the census and score are identical to the baseline.
- In the census, priority nets get earlier batch ids within their round.
- Metrics: deterministic only (vertex-work, reroutes per round, unresolved nets, score and its components). Δ vs baseline, plus model vs random-violating and model vs online.
- **Kill criterion:** if the oracle_static priority does not lower vertex-work *and* keep the score within noise on most designs, routing critical nets first does not help Dr. CU, whatever the predictor.
