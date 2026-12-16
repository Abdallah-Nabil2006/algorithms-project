#!/usr/bin/env python3
"""Correctness gate: reproduce the published optimal tour length of every TSPLIB
instance with LKH, using our own TSPLIB parser and distance functions.

If a distance function (EUC_2D, CEIL_2D, ATT, GEO, EXPLICIT) were wrong, the
tour cost computed here would not equal the published optimum.  This is the
reference check required before any timing.

Usage: python3 scripts/verify_optima.py [--tier A|B|C|all]
"""
import argparse, csv, json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from run_experiments import run_lkh, TSPLIB  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", default="all")
    args = ap.parse_args()
    sel = json.load(open(os.path.join(ROOT, "data", "selected.json")))
    seen, insts = set(), []
    for x in sel["instances"]:
        if x["name"] in seen:
            continue
        if args.tier != "all" and x["tier"] != args.tier:
            continue
        seen.add(x["name"])
        insts.append(x)

    out = os.path.join(ROOT, "results", "verify.csv")
    new = not os.path.exists(out)
    fh = open(out, "a", newline="")
    w = csv.writer(fh)
    if new:
        w.writerow(["instance", "n", "ewt", "opt", "lkh_cost", "gap_pct", "exact", "seconds"])

    exact = 0
    for inst in insts:
        f = os.path.join(TSPLIB, inst["file"])
        mt = 1000 if inst["n"] <= 2000 else 100
        cost, ms, _ = run_lkh(f, inst["ewt"], inst["name"], runs=1, max_trials=mt, seed=1, opt=inst["opt"])
        gap = 100.0 * (cost - inst["opt"]) / inst["opt"]
        ok = (cost == inst["opt"])
        exact += ok
        w.writerow([inst["name"], inst["n"], inst["ewt"], inst["opt"], cost,
                    f"{gap:.4f}", int(ok), f"{ms/1000:.3f}"])
        fh.flush()
        print(f"{inst['name']:12s} n={inst['n']:6d} opt={inst['opt']:>10d} lkh={cost:>10d} "
              f"gap={gap:7.4f}% exact={ok}", flush=True)
    fh.close()
    print(f"\n{exact}/{len(insts)} instances solved to the published optimum")


if __name__ == "__main__":
    main()
