#!/usr/bin/env python3
"""Experiment driver for the TSP study.

Runs the heuristics (tspbench) and LKH (lkh_solve) on TSPLIB instances and
appends one CSV row per repetition to results/<experiment>.csv.

Usage:
  python3 scripts/run_experiments.py --experiment main --tier A --reps 7
  python3 scripts/run_experiments.py --experiment ablation --tier S --reps 5
  python3 scripts/run_experiments.py --experiment tradeoff --tier T --reps 5
"""
import argparse, csv, json, os, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BENCH = os.path.join(ROOT, "bin", "tspbench")
LKH = os.path.join(ROOT, "bin", "lkh_solve")
TSPLIB = os.path.join(ROOT, "data", "tsplib")
CONV = "/tmp/tsp_converted"
os.makedirs(CONV, exist_ok=True)

CHRISTOFIDES_MAX_N = 700      # LEMON's O(n^3 log n) matching

FIELDS = ["experiment", "tier", "instance", "n", "ewt", "algo", "params", "rep",
          "cost", "opt", "gap_pct", "time_ms", "moves", "evals", "rounds", "valid"]


def bench(inst_file, algo, **kw):
    cmd = [BENCH, "run", "--instance", inst_file, "--algo", algo]
    for k, v in kw.items():
        cmd += ["--" + k, str(v)]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"{cmd} failed: {out.stderr}")
    rows = []
    for line in out.stdout.strip().splitlines():
        f = line.split(",")
        rows.append(dict(instance=f[0], n=int(f[1]), ewt=f[2], algo=f[3], params=f[4],
                         rep=int(f[5]), cost=int(f[6]), time_ms=float(f[7]),
                         moves=int(f[8]), evals=int(f[9]), rounds=int(f[10]), valid=int(f[11])))
    return rows


def lkh_file(inst_file, ewt):
    """LKH only reads FULL_MATRIX for explicit instances; convert those once."""
    if ewt != "EXPLICIT":
        return inst_file
    base = os.path.basename(inst_file).replace(".tsp", ".full.tsp")
    outp = os.path.join(CONV, base)
    if not os.path.exists(outp):
        subprocess.run([BENCH, "convert", "--instance", inst_file, "--out", outp], check=True)
    return outp


def run_lkh(inst_file, ewt, name, runs=1, max_trials=1000, time_limit=1e9, seed=1, opt=None):
    """Run LKH and return (cost, solve_ms, wall_ms).  Retries because LKH-3.0.8
    segfaults intermittently (rc=-11) on this box; every result is re-validated
    against the tour file, so a retry cannot smuggle in a bad number."""
    prob = lkh_file(inst_file, ewt)
    tour = "/tmp/lkh_tour.txt"
    last = None
    for attempt in range(4):
        if os.path.exists(tour):
            os.remove(tour)
        t0 = time.perf_counter()
        cmd = " ".join([LKH, prob, str(runs), str(max_trials), str(time_limit),
                        str(seed + 7919 * attempt), tour])
        out = subprocess.run(["/bin/sh", "-c", "ulimit -s 65536 2>/dev/null; exec " + cmd],
                             capture_output=True, text=True)
        wall_ms = (time.perf_counter() - t0) * 1000.0
        if out.returncode != 0 or not os.path.exists(tour):
            last = f"rc={out.returncode} err={out.stderr[-200:]!r}"
            continue
        secs = None
        for line in out.stderr.splitlines():
            if line.startswith("lkh_seconds"):
                secs = float(line.split()[1])
        c = subprocess.run([BENCH, "cost", "--instance", inst_file, "--tour", tour],
                           capture_output=True, text=True)
        if c.returncode != 0:
            last = f"cost failed: {c.stderr[-200:]!r}"
            continue
        cost = int(c.stdout.strip())
        if opt is not None and cost < opt:
            last = f"cost {cost} below optimum {opt}"
            continue
        return cost, (secs or 0.0) * 1000.0, wall_ms
    raise RuntimeError(f"lkh failed on {name} after retries: {last} cmd={cmd} cwd={os.getcwd()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--experiment", default="main")
    ap.add_argument("--tier", default="A")
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--starts", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--only", default="", help="comma separated instance names")
    ap.add_argument("--algos", default="nn,christofides,2opt,oropt,2optoropt,lkh")
    ap.add_argument("--max-trials", type=int, default=1000)
    args = ap.parse_args()

    sel = json.load(open(os.path.join(ROOT, "data", "selected.json")))
    if args.experiment in ("ablation", "tradeoff"):
        insts = sel.get(args.experiment, [])
    else:
        insts = [x for x in sel["instances"] if x["tier"] == args.tier]
    if args.only:
        keep = set(args.only.split(","))
        insts = [x for x in insts if x["name"] in keep]
    if not insts:
        sys.exit(f"no instances in tier {args.tier}")

    out_path = os.path.join(ROOT, "results", f"{args.experiment}.csv")
    new = not os.path.exists(out_path)
    fh = open(out_path, "a", newline="")
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    if new:
        w.writeheader()

    def emit(inst, rows, opt):
        for r in rows:
            if (inst["name"], r["algo"], r["params"]) in done:
                continue
            gap = 100.0 * (r["cost"] - opt) / opt
            w.writerow(dict(experiment=args.experiment, tier=args.tier, instance=inst["name"],
                            n=inst["n"], ewt=inst["ewt"], algo=r["algo"], params=r["params"],
                            rep=r["rep"], cost=r["cost"], opt=opt, gap_pct=f"{gap:.4f}",
                            time_ms=f"{r['time_ms']:.4f}", moves=r.get("moves", 0),
                            evals=r.get("evals", 0), rounds=r.get("rounds", 0), valid=r["valid"]))
        fh.flush()

    done = set()
    if not new:
        with open(out_path) as fh0:
            for r in csv.DictReader(fh0):
                done.add((r["instance"], r["algo"], r["params"]))
    failures = os.path.join(ROOT, "results", "failures.log")
    for inst in insts:
        f = os.path.join(TSPLIB, inst["file"])
        opt = inst["opt"]
        t0 = time.time()
        try:
            run_instance(inst, f, opt, args, w, emit, bench, run_lkh)
        except Exception as e:                                   # keep sweeping
            with open(failures, "a") as fh2:
                fh2.write(f"{inst['name']} {args.experiment} {args.tier}: {e}\n")
            print(f"{inst['name']}: FAILED {e}", flush=True)
            continue
        print(f"{inst['name']:12s} n={inst['n']:6d} done in {time.time()-t0:6.1f}s", flush=True)

    fh.close()


def run_instance(inst, f, opt, args, w, emit, bench, run_lkh):
    algos = set(args.algos.split(","))
    if True:
        if args.experiment == "main":
            if "nn" in algos:
                emit(inst, bench(f, "nn", starts=1, reps=args.reps, seed=args.seed), opt)
            if "christofides" in algos and inst["n"] <= CHRISTOFIDES_MAX_N:
                emit(inst, bench(f, "christofides", reps=max(3, args.reps // 2)), opt)
            if "2opt" in algos:
                emit(inst, bench(f, "2opt", starts=args.starts, k=10, reps=args.reps, seed=args.seed), opt)
            if "oropt" in algos:
                emit(inst, bench(f, "oropt", starts=args.starts, seg=3, reps=args.reps, seed=args.seed), opt)
            if "2optoropt" in algos:
                emit(inst, bench(f, "2optoropt", starts=args.starts, seg=3, k=10, reps=args.reps, seed=args.seed), opt)
            if "lkh" in algos:
                rows = []
                for rep in range(args.reps):
                    cost, ms, _ = run_lkh(f, inst["ewt"], inst["name"], runs=1,
                                          max_trials=args.max_trials, opt=opt, seed=args.seed + rep)
                    rows.append(dict(algo="lkh", params=f"runs=1;max_trials={args.max_trials}", rep=rep,
                                     cost=cost, time_ms=ms, moves=0, evals=0, rounds=0, valid=1))
                emit(inst, rows, opt)

        elif args.experiment == "ablation":
            for k in (5, 10, 20, 40):
                emit(inst, bench(f, "2optoropt", starts=args.starts, seg=3, k=k, reps=args.reps,
                                 seed=args.seed), opt)
            emit(inst, bench(f, "2optoropt", starts=args.starts, seg=3, k=10, nodlb=1,
                             reps=args.reps, seed=args.seed), opt)
            for seg in (0, 1, 2, 3):
                algo = "2opt" if seg == 0 else "2optoropt"
                emit(inst, bench(f, algo, starts=args.starts, seg=seg, k=10, reps=args.reps,
                                 seed=args.seed), opt)

        elif args.experiment == "tradeoff":
            for st in (1, 5, 20, 50):
                emit(inst, bench(f, "2optoropt", starts=st, seg=3, k=10, reps=args.reps,
                                 seed=args.seed), opt)
            rows = []
            for mt in (10, 100, 1000):
                for rep in range(args.reps):
                    cost, ms, _ = run_lkh(f, inst["ewt"], inst["name"], runs=1, max_trials=mt, opt=opt,
                                          seed=args.seed + rep)
                    rows.append(dict(algo="lkh", params=f"runs=1;max_trials={mt}", rep=rep,
                                     cost=cost, time_ms=ms, moves=0, evals=0, rounds=0, valid=1))
            emit(inst, rows, opt)
        else:
            sys.exit("unknown experiment")


if __name__ == "__main__":
    main()
