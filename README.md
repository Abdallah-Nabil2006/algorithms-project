# How far from optimal? Christofides and local search on TSPLIB instances

Code, data and paper for the Algorithms course project (topic 10: TSP
approximation versus local search).

Everything in the paper is produced by the scripts here: the tables and figures
come from `results/*.csv`, and `results/*.csv` comes from runs of the binaries
built by the `Makefile`. No number in the paper is typed by hand — the macros in
`paper/tables/numbers.tex` are generated from the measured data.

## What is here

| path | contents |
|---|---|
| `src/tsplib.h` | TSPLIB parser and the five distance functions (EUC_2D, CEIL_2D, ATT, GEO, EXPLICIT) |
| `src/heur.h` | nearest neighbour, 2-opt, Or-opt, combined local search, Christofides (LEMON) |
| `src/tspbench.cpp` | benchmark driver: `run`, `cost`, `convert` modes |
| `src/lkh_solve.c` | wrapper that runs LKH-3 in-process and writes its tour |
| `scripts/fetch_deps.sh` | downloads TSPLIB, LEMON and LKH-3.0.8 at the pinned versions |
| `scripts/verify_optima.py` | correctness gate: reproduce the published optima |
| `scripts/run_experiments.py` | the experiment sweeps (main, ablation, tradeoff) |
| `scripts/analyze.py` | tables, figures, statistics and the paper's number macros |
| `data/tsplib/` | TSPLIB instances (from the mastqe/tsplib mirror of TSPLIB95) |
| `data/selected.json` | which instances, which tier, and the published optimum of each |
| `results/` | raw measurements, one CSV row per repetition |
| `paper/` | LIPIcs source, figures, generated tables, `paper.pdf` |
| `third_party/` | LEMON (headers) and LKH-3.0.8 (sources), fetched by `scripts/fetch_deps.sh`, not committed |

## Build

Requires g++ and gcc (tested with 11.4), GNU make, and network access once.

```sh
./scripts/fetch_deps.sh   # TSPLIB instances, LEMON headers, LKH-3.0.8 sources
make                      # builds bin/tspbench and bin/lkh_solve
```

Nothing third-party is committed: the fetch script clones the TSPLIB mirror,
LEMON and the LKH-3.0.8 sources at the versions this study used, and builds
LKH. The first build takes about a minute.

## Reproduce everything with one command

```sh
./run_all.sh
```

That builds the binaries, runs the correctness gate, the three experiment
sweeps, the analysis, and typesets the paper. It takes roughly half an hour on
one core. `./run_all.sh --quick` uses fewer repetitions for a faster smoke test.

or step by step:

```sh
python3 scripts/verify_optima.py --tier A          # correctness gate
python3 scripts/run_experiments.py --experiment main --tier A --reps 7 --starts 5
python3 scripts/run_experiments.py --experiment main --tier B --reps 7 --starts 5
python3 scripts/run_experiments.py --experiment main --tier C --reps 3 --starts 2 \
        --algos nn,2opt,2optoropt,lkh --max-trials 100
python3 scripts/run_experiments.py --experiment ablation --tier S --reps 5 --starts 5
python3 scripts/run_experiments.py --experiment tradeoff --tier T --reps 3 --starts 5
python3 scripts/analyze.py                          # tables, figures, numbers
cd paper && pdflatex paper && bibtex paper && pdflatex paper && pdflatex paper
```

The sweeps are resumable: rows already present in `results/<experiment>.csv` are
skipped, so an interrupted run can be restarted with the same command.

## Correctness before timing

`scripts/verify_optima.py` runs LKH-3 on every instance and re-scores its tour
with our own parser and distance functions. If a distance function were wrong,
the re-scored length of an optimal tour would not equal the published optimum.
On the instances where LKH finds the optimum within its budget the two agree
exactly; the exceptions (`d657`, one unit high, and `gr666`, 0.04% high) are
budget limits, not distance errors, and are recorded in `results/verify.csv`.

Every timed run also validates its own output: the tour must be a permutation of
the cities and its cost is recomputed independently of the code that produced it.

## Experimental protocol

* One core of an Intel Xeon Platinum 8375C, 1 GB RAM, Ubuntu 22.04, g++ 11.4.0,
  `-O3 -DNDEBUG`, no `-march=native`. LKH-3.0.8 built with the same compiler and
  flags.
* Medians over 5-7 repetitions (3 for `n > 1000`), with the number of
  repetitions recorded in each CSV row.
* Instances: 40 TSPLIB instances, `n` from 16 to 13,509, five weight families,
  each with its published optimal tour length (`data/selected.json`).
* Statistics: Wilcoxon signed-rank test over instances, paired by instance.

## Notes on the numbers

* Christofides is run only for `n <= 700`: LEMON's blossom matching is
  `O(n^3 log n)` and the `O(n^2)` distance queries dominate beyond that.
* LKH is given `RUNS=1`, `MAX_TRIALS=1000` in the main comparison and smaller
  budgets in the trade-off experiment; the budget is part of the reported
  configuration, not a hidden constant.
* `perf` and `valgrind` are unavailable in the container used for the
  experiments, so no hardware counters are reported; the paper says so in the
  threats-to-validity section.

## Licence and credits

* TSPLIB instances: Gerhard Reinelt, TSPLIB95 (public benchmark set).
* LKH-3.0.8: Keld Helsgaun (see `third_party/elkai/LICENSE`).
* LEMON: Egerváry Research Group (see `third_party/lemon/LICENSE`).
* Our own code: MIT (see `LICENSE`).
* The paper: CC-BY-4.0, as the LIPIcs class states.
