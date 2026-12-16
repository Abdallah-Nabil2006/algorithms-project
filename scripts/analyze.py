#!/usr/bin/env python3
"""Analysis: turns results/*.csv into the LaTeX tables and PDF figures used in
the paper.  Nothing here is typed by hand: every number in the paper comes from
these files.

  python3 scripts/analyze.py            # writes paper/tables/*.tex, paper/figures/*.pdf,
                                        # results/summary.csv and results/stats.json
"""
import csv, json, os, sys
from collections import defaultdict

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
TAB = os.path.join(ROOT, "paper", "tables")
FIG = os.path.join(ROOT, "paper", "figures")
os.makedirs(TAB, exist_ok=True)
os.makedirs(FIG, exist_ok=True)

plt.rcParams.update({"font.size": 8, "axes.grid": True, "grid.alpha": 0.3,
                     "figure.dpi": 200, "savefig.bbox": "tight"})

METHOD_ORDER = ["nn", "christofides", "2opt", "oropt", "2optoropt", "lkh"]
METHOD_LABEL = {"nn": "Nearest neighbour", "christofides": "Christofides (LEMON)",
                "2opt": "2-opt", "oropt": "Or-opt", "2optoropt": "2-opt + Or-opt",
                "lkh": "LKH-3"}


def load(name):
    p = os.path.join(RES, name)
    if not os.path.exists(p):
        return []
    with open(p) as f:
        return list(csv.DictReader(f))


def per_instance(rows):
    """median gap and median time per (instance, algo, params)."""
    acc = defaultdict(lambda: {"gap": [], "time": [], "moves": [], "evals": [], "cost": [],
                               "n": None, "ewt": None, "opt": None})
    for r in rows:
        if r.get("valid") != "1":
            continue
        key = (r["instance"], r["algo"], r["params"])
        a = acc[key]
        a["gap"].append(float(r["gap_pct"]))
        a["time"].append(float(r["time_ms"]))
        a["moves"].append(float(r["moves"]))
        a["evals"].append(float(r["evals"]))
        a["cost"].append(int(r["cost"]))
        a["n"] = int(r["n"])
        a["ewt"] = r["ewt"]
        a["opt"] = int(r["opt"])
    out = {}
    for k, a in acc.items():
        out[k] = dict(n=a["n"], ewt=a["ewt"], opt=a["opt"],
                      gap=float(np.median(a["gap"])),
                      gap_iqr=float(np.percentile(a["gap"], 75) - np.percentile(a["gap"], 25)),
                      time=float(np.median(a["time"])),
                      time_min=float(np.min(a["time"])), time_max=float(np.max(a["time"])),
                      reps=len(a["gap"]),
                      moves=float(np.median(a["moves"])), evals=float(np.median(a["evals"])))
    return out


CANON = {"2opt": "starts=5", "oropt": "starts=5", "2optoropt": "k=10;starts=5;seg=3;dlb=1",
         "nn": "", "christofides": "", "lkh": ""}


def pick(pi, inst, algo):
    """Prefer the canonical configuration, fall back to any available one."""
    cands = [(p, v) for (i, a, p), v in pi.items() if i == inst and a == algo]
    if not cands:
        return None
    c = CANON.get(algo, "")
    if c:
        for p, v in cands:
            if c in p:
                return v
    return cands[0][1]


def main_table(pi, inst_order):
    """Table: one row per instance, gap% / time per method."""
    lines = []
    hdr = " & ".join(["instance", "n", "opt"] + [METHOD_LABEL[m] for m in METHOD_ORDER])
    lines.append("\\begin{tabular}{lr r " + "r r " * len(METHOD_ORDER) + "}")
    lines.append("\\toprule")
    head = "Instance & $n$ & opt. "
    for m in METHOD_ORDER:
        head += f"& \\multicolumn{{2}}{{c}}{{{METHOD_LABEL[m]}}} "
    lines.append(head + "\\\\")
    sub = []
    for m in METHOD_ORDER:
        sub += ["gap (\\%)", "t (ms)"]
    lines.append("\\cmidrule(lr){4-15}")
    lines.append(" & & & " + " & ".join(sub) + "\\\\")
    lines.append("\\midrule")
    for inst in inst_order:
        best = {}
        cells = []
        row_vals = []
        for m in METHOD_ORDER:
            v = pick(pi, inst, m)
            if v is None:
                row_vals.append(None)
                cells += ["--", "--"]
                continue
            row_vals.append(v)
            cells += [f"{v['gap']:.2f}", f"{v['time']:.1f}"]
        n = next((v["n"] for v in row_vals if v), "")
        opt = next((v["opt"] for v in row_vals if v), "")
        gaps = [(v["gap"], j) for j, v in enumerate(row_vals) if v]
        bg = min(gaps)[0] if gaps else 0
        bold = [j for g, j in gaps if abs(g - bg) < 1e-9]
        for j in bold:
            cells[2 * j] = "\\textbf{" + cells[2 * j] + "}"
        lines.append(f"{inst} & {n} & {opt} & " + " & ".join(cells) + "\\\\")
    lines.append("\\bottomrule")
    lines.append("\\end{tabular}")
    return "\n".join(lines)


def summary_by_family(pi, inst_meta):
    fam = defaultdict(lambda: defaultdict(list))
    for inst in {k[0] for k in pi}:
        for algo in METHOD_ORDER:
            v = pick(pi, inst, algo)
            if v is not None:
                fam[inst_meta[inst]["family"]][algo].append(v["gap"])
    rows = []
    for f in sorted(fam):
        rows.append((f, {m: (float(np.median(v)), len(v)) for m, v in fam[f].items()}))
    return rows


def wilcoxon_tests(pi, insts):
    """Paired tests over instances between methods (median gap per instance)."""
    out = {}
    pairs = [("2opt", "2optoropt"), ("christofides", "2optoropt"),
             ("2optoropt", "lkh"), ("oropt", "2optoropt")]
    for a, b in pairs:
        xs, ys = [], []
        for inst in insts:
            va, vb = pick(pi, inst, a), pick(pi, inst, b)
            if va is not None and vb is not None:
                xs.append(va["gap"]); ys.append(vb["gap"])
        if len(xs) >= 5:
            stat, p = stats.wilcoxon(xs, ys, zero_method="wilcox")
            out[f"{a}_vs_{b}"] = dict(n=len(xs), statistic=float(stat), p=float(p),
                                      median_a=float(np.median(xs)), median_b=float(np.median(ys)))
    return out


def fig_gap_vs_n(pi, path):
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    for m in METHOD_ORDER:
        pts = sorted([(v["n"], v["gap"]) for v in
                      (pick(pi, inst, m) for inst in {k[0] for k in pi}) if v is not None])
        if not pts:
            continue
        x = [p[0] for p in pts]; y = [p[1] for p in pts]
        ax.plot(x, y, "o", ms=3.0, label=METHOD_LABEL[m])
    ax.set_xscale("log")
    ax.set_xlabel("instance size $n$"); ax.set_ylabel("gap to optimum (\\%)")
    ax.legend(fontsize=6, ncol=2)
    fig.savefig(path); plt.close(fig)


def fig_time_vs_n(pi, path):
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    slopes = {}
    for m in METHOD_ORDER:
        pts = sorted([(v["n"], v["time"]) for v in
                      (pick(pi, inst, m) for inst in {k[0] for k in pi}) if v is not None and v["time"] > 0])
        if len(pts) < 3:
            continue
        x = np.log10([p[0] for p in pts]); y = np.log10([p[1] for p in pts])
        sl, ic, r, pv, se = stats.linregress(x, y)
        slopes[m] = dict(slope=float(sl), r2=float(r * r))
        ax.plot(10 ** x, 10 ** y, "o", ms=2.5)
        xs = np.array([min(x), max(x)])
        ax.plot(10 ** xs, 10 ** (ic + sl * xs), "-", lw=0.8,
                label=f"{METHOD_LABEL[m]} ($\\propto n^{{{sl:.2f}}}$)")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("instance size $n$"); ax.set_ylabel("wall time (ms)")
    ax.legend(fontsize=6)
    fig.savefig(path); plt.close(fig)
    return slopes


def fig_tradeoff(trade, path):
    fig, ax = plt.subplots(figsize=(5.2, 3.0))
    for algo, lab, mk, col in (("2optoropt", "2-opt + Or-opt (multi-start)", "o", "C0"),
                               ("lkh", "LKH-3", "s", "C3")):
        pts = defaultdict(list)
        for r in trade:
            if r["algo"] != algo or r.get("valid") != "1":
                continue
            key = r["params"]
            pts[key].append((float(r["time_ms"]), float(r["gap_pct"])))
        for key, v in pts.items():
            t = np.median([p[0] for p in v]); g = np.median([p[1] for p in v])
            ax.plot(t, g, mk, ms=4, color=col)
            short = key.replace("runs=1;max_trials=", "trials ").replace("k=10;", "").replace(";dlb=1", "")
            short = short.replace("starts=", "starts ").replace(";seg=3", "")
            ax.annotate(short, (t, g), fontsize=5, xytext=(3, 3), textcoords="offset points")
    ax.set_xscale("log")
    ax.set_xlabel("wall time (ms, median over instances)"); ax.set_ylabel("gap to optimum (\\%)")
    ax.plot([], [], "o", color="C0", label="2-opt + Or-opt, varying starts")
    ax.plot([], [], "s", color="C3", label="LKH-3, varying MAX\\_TRIALS")
    ax.legend(fontsize=6)
    fig.savefig(path); plt.close(fig)


def fig_ablation(abl, path):
    groups = defaultdict(lambda: defaultdict(list))
    for r in abl:
        if r.get("valid") != "1":
            continue
        groups[r["params"]][r["instance"]].append(float(r["gap_pct"]))
    labels, meds, errs = [], [], []
    for k in sorted(groups, key=lambda s: (len(s), s)):
        vals = [np.median(v) for v in groups[k].values()]
        labels.append(k.replace("k=", "k=").replace(";", "\n"))
        meds.append(np.median(vals))
        errs.append(np.percentile(vals, 75) - np.percentile(vals, 25))
    fig, ax = plt.subplots(figsize=(5.2, 2.6))
    idx = np.arange(len(labels))
    ax.bar(idx, meds, yerr=errs, capsize=2)
    ax.set_xticks(idx); ax.set_xticklabels(labels, fontsize=5, rotation=45, ha="right")
    ax.set_ylabel("median gap (\\%)")
    fig.savefig(path); plt.close(fig)


def main():
    main_rows = load("main.csv")
    abl_rows = load("ablation.csv")
    trade_rows = load("tradeoff.csv")
    if not main_rows:
        sys.exit("no results/main.csv yet")

    sel = json.load(open(os.path.join(ROOT, "data", "selected.json")))
    meta = {}
    for i in sel["instances"]:
        meta.setdefault(i["name"], i)
    pi = per_instance(main_rows)

    # instance order: by n
    insts = sorted({k[0] for k in pi}, key=lambda s: (meta[s]["n"]))
    inst_order = sorted(insts, key=lambda s: (meta[s]["tier"], meta[s]["n"]))

    open(os.path.join(TAB, "main_table.tex"), "w").write(main_table(pi, inst_order))

    stats_out = {}
    stats_out["wilcoxon"] = wilcoxon_tests(pi, insts)

    # per-method summary
    summ = {}
    for m in METHOD_ORDER:
        vs = [pick(pi, inst, m) for inst in {k[0] for k in pi}]
        vs = [v for v in vs if v is not None]
        g = [v["gap"] for v in vs]
        t = [v["time"] for v in vs]
        if g:
            summ[m] = dict(n=len(g), median_gap=float(np.median(g)),
                           mean_gap=float(np.mean(g)), max_gap=float(np.max(g)),
                           min_gap=float(np.min(g)), median_time_ms=float(np.median(t)))
    stats_out["summary"] = summ

    # family table
    fam_rows = summary_by_family(pi, meta)
    with open(os.path.join(TAB, "family_table.tex"), "w") as f:
        f.write("\\begin{tabular}{l" + "rr" * len(METHOD_ORDER) + "}\n\\toprule\n")
        f.write("family & " + " & ".join(METHOD_LABEL[m] for m in METHOD_ORDER) + "\\\\\n\\midrule\n")
        for fam, d in fam_rows:
            cells = []
            for m in METHOD_ORDER:
                if m in d:
                    cells.append(f"{d[m][0]:.2f} ({d[m][1]})")
                else:
                    cells.append("--")
            f.write(f"{fam} & " + " & ".join(cells) + "\\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")

    # ---- ablation table
    if abl_rows:
        groups = defaultdict(lambda: defaultdict(list))
        tgroups = defaultdict(lambda: defaultdict(list))
        for r in abl_rows:
            if r.get("valid") != "1":
                continue
            groups[r["params"]][r["instance"]].append(float(r["gap_pct"]))
            tgroups[r["params"]][r["instance"]].append(float(r["time_ms"]))
        L = [r"\begin{tabular}{lrrr}", r"\toprule",
             r"configuration & median gap (\%) & median time (ms) & instances\\", r"\midrule"]
        LBL = [("k=10;starts=5;seg=0;dlb=1", "2-opt only"),
               ("k=10;starts=5;seg=1;dlb=1", "2-opt + Or-opt, segments $\\le 1$"),
               ("k=10;starts=5;seg=2;dlb=1", "2-opt + Or-opt, segments $\\le 2$"),
               ("k=10;starts=5;seg=3;dlb=1", "2-opt + Or-opt, segments $\\le 3$ (default)"),
               ("k=10;starts=5;seg=3;dlb=0", "no don't-look bits"),
               ("k=5;starts=5;seg=3;dlb=1", "$k=5$ neighbours"),
               ("k=20;starts=5;seg=3;dlb=1", "$k=20$ neighbours"),
               ("k=40;starts=5;seg=3;dlb=1", "$k=40$ neighbours")]
        name = dict(LBL)
        order = [k for k, _ in LBL if k in groups] + [k for k in groups if k not in name]
        for k in order:
            g = [np.median(v) for v in groups[k].values()]
            t = [np.median(v) for v in tgroups[k].values()]
            L.append(f"{name.get(k, k)} & {np.median(g):.2f} & {np.median(t):.2f} & {len(g)}\\\\")
        L += [r"\bottomrule", r"\end{tabular}"]
        open(os.path.join(TAB, "ablation_table.tex"), "w").write("\n".join(L) + "\n")

    # ---- significance table
    L = [r"\begin{tabular}{lrrrr}", r"\toprule",
         r"comparison & $n$ & median A (\%) & median B (\%) & $p$ (Wilcoxon)\\", r"\midrule"]
    for k, v in stats_out["wilcoxon"].items():
        a, b = k.split("_vs_")
        L.append(f"{METHOD_LABEL.get(a,a)} vs.\ {METHOD_LABEL.get(b,b)} & {v['n']} & "
                 f"{v['median_a']:.2f} & {v['median_b']:.2f} & {v['p']:.2e}\\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, "stats_table.tex"), "w").write("\n".join(L) + "\n")

    # ---- summary table (per method)
    L = [r"\begin{tabular}{lrrrr}", r"\toprule",
         r"method & median gap (\%) & mean gap (\%) & worst gap (\%) & median time (ms)\\", r"\midrule"]
    for m in METHOD_ORDER:
        if m in summ:
            d = summ[m]
            L.append(f"{METHOD_LABEL[m]} & {d['median_gap']:.2f} & {d['mean_gap']:.2f} & "
                     f"{d['max_gap']:.2f} & {d['median_time_ms']:.2f}\\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    open(os.path.join(TAB, "summary_table.tex"), "w").write("\n".join(L) + "\n")

    slopes = fig_time_vs_n(pi, os.path.join(FIG, "time_vs_n.pdf"))
    stats_out["time_slopes"] = slopes
    fig_gap_vs_n(pi, os.path.join(FIG, "gap_vs_n.pdf"))
    if trade_rows:
        fig_tradeoff(trade_rows, os.path.join(FIG, "tradeoff.pdf"))
    if abl_rows:
        fig_ablation(abl_rows, os.path.join(FIG, "ablation.pdf"))

    # ---- numeric macros so that no number in the paper is typed by hand
    mac = {}

    def M(name, val, fmt="{:.2f}"):
        mac[name] = fmt.format(val)

    insts_all = {k[0] for k in pi}
    M("nInstances", len(insts_all), "{:d}")
    TOK = {"nn": "NN", "christofides": "Chr", "2opt": "TwoOpt", "oropt": "OrOpt",
           "2optoropt": "TwoOr", "lkh": "LKH"}
    for m in METHOD_ORDER:
        if m in summ:
            M("gap" + TOK[m] + "Med", summ[m]["median_gap"])
            M("gap" + TOK[m] + "Mean", summ[m]["mean_gap"])
            M("gap" + TOK[m] + "Worst", summ[m]["max_gap"])
            M("time" + TOK[m], summ[m]["median_time_ms"], "{:.2f}")
    chr_gaps = [pick(pi, i, "christofides")["gap"] for i in insts_all if pick(pi, i, "christofides")]
    M("gapChrMin", min(chr_gaps))
    M("nChristofides", len(chr_gaps), "{:d}")
    M("nLKH", sum(1 for i in insts_all if pick(pi, i, "lkh")), "{:d}")
    for k, v in stats_out["wilcoxon"].items():
        a, b = k.split("_vs_")
        mac["p" + TOK[a] + TOK[b]] = f"{v['p']:.1e}"
        mac["n" + TOK[a] + TOK[b]] = f"{v['n']:d}"
    for m, d in slopes.items():
        M("slope" + TOK[m], d["slope"])
        M("rTwo" + TOK[m], d["r2"])

    # win counts
    def wins(a, b):
        aw = bw = 0
        for i in insts_all:
            va, vb = pick(pi, i, a), pick(pi, i, b)
            if va is None or vb is None:
                continue
            if va["gap"] < vb["gap"] - 1e-9: aw += 1
            elif vb["gap"] < va["gap"] - 1e-9: bw += 1
        return aw, bw
    for a, b in (("2opt", "christofides"), ("2optoropt", "2opt"), ("oropt", "2opt"), ("lkh", "2optoropt")):
        aw, bw = wins(a, b)
        mac["win" + TOK[a] + "vs" + TOK[b]] = f"{aw}--{bw}"

    # ablation numbers
    if abl_rows:
        ag = defaultdict(lambda: defaultdict(list))
        at = defaultdict(lambda: defaultdict(list))
        for r in abl_rows:
            if r.get("valid") != "1":
                continue
            ag[r["params"]][r["instance"]].append(float(r["gap_pct"]))
            at[r["params"]][r["instance"]].append(float(r["time_ms"]))
        for key, name in (("k=10;starts=5;seg=0;dlb=1", "ablSegZero"),
                          ("k=10;starts=5;seg=1;dlb=1", "ablSegOne"),
                          ("k=10;starts=5;seg=2;dlb=1", "ablSegTwo"),
                          ("k=10;starts=5;seg=3;dlb=1", "ablSegThree"),
                          ("k=10;starts=5;seg=3;dlb=0", "ablNoDlb"),
                          ("k=5;starts=5;seg=3;dlb=1", "ablKfive"),
                          ("k=20;starts=5;seg=3;dlb=1", "ablKtwenty"),
                          ("k=40;starts=5;seg=3;dlb=1", "ablKforty")):
            if key in ag:
                M(name, np.median([np.median(v) for v in ag[key].values()]))
                M(name + "Time", np.median([np.median(v) for v in at[key].values()]), "{:.2f}")
        M("ablInstances", len(ag.get("k=10;starts=5;seg=3;dlb=1", {})), "{:d}")

    # trade-off numbers
    if trade_rows:
        tg = defaultdict(list)
        tt = defaultdict(list)
        for r in trade_rows:
            if r.get("valid") != "1":
                continue
            tg[r["params"]].append(float(r["gap_pct"]))
            tt[r["params"]].append(float(r["time_ms"]))
        for key, name in (("k=10;starts=1;seg=3;dlb=1", "trStartsOne"),
                          ("k=10;starts=5;seg=3;dlb=1", "trStartsFive"),
                          ("k=10;starts=20;seg=3;dlb=1", "trStartsTwenty"),
                          ("k=10;starts=50;seg=3;dlb=1", "trStartsFifty"),
                          ("runs=1;max_trials=10", "trLkhTen"),
                          ("runs=1;max_trials=100", "trLkhHundred"),
                          ("runs=1;max_trials=1000", "trLkhThousand"),
                          ("runs=1;max_trials=10000", "trLkhTenThousand")):
            if key in tg:
                M(name, np.median(tg[key]))
                M(name + "Time", np.median(tt[key]), "{:.1f}")
        mac["trInstances"] = f"{len({r['instance'] for r in trade_rows}):d}"

    L = ["% generated by scripts/analyze.py -- do not edit"]
    for k, v in mac.items():
        L.append("\\newcommand{\\" + k + "}{" + v + "}")
    open(os.path.join(TAB, "numbers.tex"), "w").write("\n".join(L) + "\n")

    with open(os.path.join(RES, "stats.json"), "w") as f:
        json.dump(stats_out, f, indent=1)
    with open(os.path.join(RES, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["instance", "n", "ewt", "algo", "params", "median_gap", "median_time_ms", "reps"])
        for (i, a, p), v in sorted(pi.items(), key=lambda kv: (meta[kv[0][0]]["n"], kv[0][1])):
            w.writerow([i, v["n"], v["ewt"], a, p, f"{v['gap']:.4f}", f"{v['time']:.3f}", v["reps"]])
    print(json.dumps(stats_out["summary"], indent=1))
    print("wilcoxon:", json.dumps(stats_out["wilcoxon"], indent=1))


if __name__ == "__main__":
    main()
