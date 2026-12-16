#!/bin/sh
# Reproduce every table and figure in the paper from a clean checkout.
# Usage: ./run_all.sh [--quick]
set -e
cd "$(dirname "$0")"

REPS=7
STARTS=5
if [ "$1" = "--quick" ]; then REPS=3; STARTS=3; fi

./scripts/fetch_deps.sh
make

echo "== correctness gate =="
python3 scripts/verify_optima.py --tier A

echo "== main sweep, tier A =="
python3 scripts/run_experiments.py --experiment main --tier A --reps "$REPS" --starts "$STARTS"
echo "== main sweep, tier B =="
python3 scripts/run_experiments.py --experiment main --tier B --reps "$REPS" --starts "$STARTS"
echo "== main sweep, tier C (largest instances) =="
python3 scripts/run_experiments.py --experiment main --tier C --reps 3 --starts 2 \
        --algos nn,2opt,2optoropt,lkh --max-trials 100

echo "== ablation =="
python3 scripts/run_experiments.py --experiment ablation --tier S --reps 5 --starts 5
echo "== quality/time trade-off =="
python3 scripts/run_experiments.py --experiment tradeoff --tier T --reps 3 --starts 5

echo "== analysis: tables, figures, paper numbers =="
python3 scripts/analyze.py

echo "== paper =="
cd paper
pdflatex -interaction=nonstopmode paper.tex >/dev/null
bibtex paper >/dev/null
pdflatex -interaction=nonstopmode paper.tex >/dev/null
pdflatex -interaction=nonstopmode paper.tex >/dev/null
echo "paper.pdf written"
