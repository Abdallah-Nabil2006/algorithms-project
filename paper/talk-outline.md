# 10-minute talk: outline and numbers

Every number here is a macro in `paper/tables/numbers.tex`, regenerated from
`results/*.csv` by `scripts/analyze.py`. Re-run the analysis before the talk so
the slides match the paper.

| slide | content | source |
|---|---|---|
| 1 | Title. Question on the slide: *how far from optimal are Christofides, 2-opt, Or-opt and Lin–Kernighan on instances where we know the optimum, and how does that compare with their guarantees?* | — |
| 2 | Why it matters: Christofides guarantees 1.5x, 2-opt guarantees nothing (PLS-complete, Ω(log n/log log n) worst case). Do practitioners get the guarantee, or the worst case? | related work |
| 3 | What we built: TSPLIB parser with exact distance functions, 2-opt and Or-opt from scratch (candidate lists, don't-look bits, multi-start), Christofides from LEMON, LKH-3 as the strong baseline. Same compiler, same flags, same cost function for all. | `src/` |
| 4 | How we know it is right: LKH re-solves each instance, we re-score its tour with our own distance code. 30 of 32 instances hit the published optimum exactly; the two misses are 1 unit and 0.04% (budget, not arithmetic). | `results/verify.csv` |
| 5 | Instances: 40 TSPLIB instances, n = 16…13,509, five weight families, published optima as ground truth. | `data/selected.json` |
| 6 | Main result table (Table 1): gap to optimum and time for every instance and method. | `paper/tables/main_table.tex` |
| 7 | The three findings: Christofides median 13.18% (never near 50%); 2-opt beats it on 29/29 with no guarantee; 2-opt+Or-opt median 2.44%, LKH median 0.00%. Significance: p = 1.1e-7, 3.7e-9, 3.7e-7. | Table 2, Table 3 |
| 8 | Scaling figure: measured exponents n^1.18 (2-opt+Or-opt) to n^1.97 (Christofides), and where the theory–practice gap comes from. | Figure 1 |
| 9 | Ablation: Or-opt is what buys accuracy (5.25% → 2.57%); k saturates at 20; don't-look bits change nothing at this size. | Table 5 |
| 10 | Trade-off: 50 starts cannot beat 2.67%; LKH reaches 0.00% with ten trials in 341 ms. Honest conclusion: the guarantee is irrelevant at this scale, and the neighbourhood, not the constant, is what separates the methods. | Figure 3 |
| 11 | Limitations and what we would do next: one machine, no perf counters, TSPLIB bias, our implementations are simple, Christofides only to n = 700. | Section 8 |

## Numbers to have on the tip of your tongue

- Christofides: median 13.18%, range 2.48–16.74%, 29 instances, guarantee 50%.
- 2-opt: median 4.93%, worst 10.92%; beats Christofides 29–0.
- Or-opt alone: median 11.57%; never beats 2-opt (0–30).
- 2-opt + Or-opt: median 2.44%, mean 2.99%, worst 10.13% (fl1577), 4.79 ms.
- LKH-3: median 0.00%, mean 0.06%, worst 2.08%, 1885.7 ms.
- Ablation: segments ≤1/2/3 → 3.22/2.80/2.57%; k=5/10/20/40 → 2.91/2.57/2.44/2.44%.
- Trade-off: starts 1/5/20/50 → 3.98/2.83/2.72/2.67%; LKH 10/100/1000 trials → 0.00% at 341/757/3172 ms.

## Questions to expect

- *Why not Concorde?* We do not need to solve instances; we need a reference,
  and the published optima are the reference. Concorde would give tours, not
  better ground truth.
- *Is your 2-opt implementation competitive?* Its gaps match the published
  behaviour of 2-opt on TSPLIB (about 5%); LKH is two decades of engineering
  ahead, which is why it is the baseline and not the competitor.
- *Why is Christofides so far from 1.5?* Both terms of the bound are worst-case;
  on real instances the MST is well below OPT and the odd-vertex matching is
  small.
- *Why does 2-opt beat a provable algorithm?* Because it optimises the objective
  directly on the instance, while the guarantee is a statement about an
  adversary that these instances are not.
