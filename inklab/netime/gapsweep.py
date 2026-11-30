#!/usr/bin/env python3
"""Summarise an InkBench idle-gap sweep (launch argument "gaps", 2026-11-22).

usage: gapsweep.py <gaps_*.csv> [--old <September bench_*.csv>] [--md]

Protocol (inklab/ios/main.swift gaps()): fixed gap = usleep of the REQUESTED gap after every call (the spin cell
busy-waits instead); the timer holds only the Core ML / Metal call. Call start times were not logged, so the real
gap and period are unknown and every axis is "requested gap". 300 calls per cell, every call logged, 2 repeats,
cell order shuffled per repeat (one SplitMix64 stream, seed 0x5EED0B1, the same order on every phone).

Statistics (2026-11-28, study plan step 2 + design review):
- primary: the median of the two repeat medians ("rep med"); the pooled median of all 600 calls beside it;
- "last 200": the median of calls 100-299, pooled over repeats (drops the cell's transition);
- "first 30 / last 200": the cell's first 30 calls against its last 200, pooled (transition size);
- ratios per repeat (cell / gap-0 cell of the same repeat), min..max over repeats = paired effect;
- for ink NE also the ratio to the standard back-to-back cell (bench_*.csv, median of 3 repeat MEANS of 300 calls,
  same session; a mean, not a median, so it is slightly above a median when calls have a slow tail), because
  the gap-0 cell can be unsettled (A17 Pro repeat medians 1.325 / 0.766);
- share of the 33 ms penalty removed by spinning = (sleep33 - spin33) / (sleep33 - reference), per repeat;
- thermal: calls above nominal per cell; when a cell is mixed, its nominal-only median is printed too;
- "after": the cell that ran just before this one in each repeat ("start" = first cell of the path after the
  path's 20 unlogged calls).
"""
import csv, sys, statistics as st, collections, os, glob

def q(v, p):
    v = sorted(v); i = (len(v) - 1) * p; lo = int(i); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)

def label(g, wt): return f"{g:g}{' spin' if wt == 'spin' else ''}"

def main():
    args = sys.argv[1:]
    old = args[args.index("--old") + 1] if "--old" in args else None
    path = [a for a in args if a.endswith(".csv") and a != old][0]
    rows = list(csv.DictReader(open(path)))
    dev = rows[0]["device"]
    calls = collections.defaultdict(lambda: collections.defaultdict(list))   # key -> rep -> [(i, ms, thermal)]
    seq = collections.defaultdict(list)                                     # (w, u, rep) -> [cell, ...] in run order
    therm = collections.Counter(); batt = [int(r["battery"]) for r in rows]
    for r in rows:
        w, u, g, wt = r["workload"].split("_")[0], r["units"], float(r["gap_ms"]), r["wait"]
        calls[(w, u, g, wt)][r["rep"]].append((int(r["i"]), float(r["ms"]), int(r["thermal"])))
        s = seq[(w, u, r["rep"])]
        if not s or s[-1] != (g, wt): s.append((g, wt))
        therm[r["thermal"]] += 1
    print(f"# Idle-gap sweep, {dev}, {os.path.basename(path)}")
    start = os.path.join(os.path.dirname(path), "start.txt")
    if os.path.exists(start): print(open(start).read().strip())
    print(f"rows {len(rows)}; thermal states {dict(therm)}; battery {min(batt)}..{max(batt)} %")
    print("Axis = requested gap (start times not logged). Primary statistic = median of the repeat medians.\n")

    # Standard back-to-back reference for ink NE (bench_*.csv in the same folder, K = 1).
    bench = glob.glob(os.path.join(os.path.dirname(path), "bench_*.csv"))
    std_b2b = None
    if bench:
        v = [float(r["ms_per_submission"]) for r in csv.DictReader(open(bench[0]))
             if r["workload"].startswith("ink") and r["units"] == "ne" and r["K"] == "1" and r["mode"] == "b2b"]
        std_b2b = st.median(v) if v else None

    def repmed(key): return {rep: st.median(m for _, m, _ in c) for rep, c in calls[key].items()}
    def after(key):
        w, u, g, wt = key; out = []
        for rep in sorted(calls[key]):
            s = seq[(w, u, rep)]; j = s.index((g, wt))
            out.append("start" if j == 0 else label(*s[j - 1]))
        return " / ".join(out)

    print("| workload | path | gap ms | wait | rep med | rep medians | pooled | last 200 | first 30 / last 200 | p05 | p95 | p99 "
          "| x gap 0 (per rep) | x std b2b | therm>0 | nominal med | after |")
    print("|---" * 17 + "|")
    for key in sorted(calls, key=lambda k: (k[0], k[1], k[3] == "spin", k[2])):
        w, u, g, wt = key
        allv = [m for c in calls[key].values() for _, m, _ in c]
        rm = repmed(key); base = repmed((w, u, 0.0, "sleep"))
        last = [m for c in calls[key].values() for i, m, _ in c if i >= 100]
        first = [m for c in calls[key].values() for i, m, _ in c if i < 30]
        hot = sum(1 for c in calls[key].values() for _, _, t in c if t > 0)
        nom = [m for c in calls[key].values() for _, m, t in c if t == 0]
        ratios = [rm[r] / base[r] for r in sorted(rm)]
        xs = f"{st.median(rm.values()) / std_b2b:.2f}" if (std_b2b and w == "ink" and u == "ne") else ""
        print(f"| {w} | {u} | {g:g} | {wt} | {st.median(rm.values()):.3f} | {' / '.join(f'{rm[r]:.3f}' for r in sorted(rm))} "
              f"| {st.median(allv):.3f} | {st.median(last):.3f} | {st.median(first) / st.median(last):.2f} "
              f"| {q(allv,.05):.3f} | {q(allv,.95):.3f} | {q(allv,.99):.3f} "
              f"| {' / '.join(f'{x:.2f}' for x in ratios)} | {xs} | {hot} "
              f"| {(f'{st.median(nom):.3f}' if hot and nom else '')} | {after(key)} |")

    print("\n## Share of the 33 ms penalty removed by spinning, per repeat\n")
    print("| workload | path | reference | sleep33 - ref (ms) | spin33 - ref (ms) | share removed |")
    print("|---|---|---|---|---|---|")
    for (w, u) in sorted({(k[0], k[1]) for k in calls}):
        if u in ("metal", "metal-exec") or (w, u, 33.0, "spin") not in calls: continue   # no penalty to share
        s, p, b = repmed((w, u, 33.0, "sleep")), repmed((w, u, 33.0, "spin")), repmed((w, u, 0.0, "sleep"))
        refs = [("gap 0, same repeat", b)]
        if std_b2b and w == "ink" and u == "ne": refs.append(("standard b2b", {r: std_b2b for r in s}))
        for name, ref in refs:
            reps = sorted(s)
            print(f"| {w} | {u} | {name} | {' / '.join(f'{s[r]-ref[r]:.3f}' for r in reps)} "
                  f"| {' / '.join(f'{p[r]-ref[r]:.3f}' for r in reps)} "
                  f"| {' / '.join(f'{(s[r]-p[r])/(s[r]-ref[r]):.2f}' for r in reps)} |")

    if bench:
        def load(p):
            d = collections.defaultdict(list)
            for r in csv.DictReader(open(p)):
                if r["workload"].startswith("ink") and r["units"] == "ne":
                    d[(int(r["K"]), r["mode"])].append(float(r["ms_per_submission"]))
            return d
        new = load(bench[0]); od = load(old) if old else {}
        print("\n## Standard ink NE cells, ms per step (median of repeats)")
        print("Statistic: median of the repeat MEANS (each repeat row is one mean). Back to back = 3 repeats of 300 calls,\n"
              "wall time of the loop / 300. Paced = 2 repeats of 10 s, one call every K/30 s on a fixed deadline grid\n"
              "(t0 + i x period: a late call is followed at once by the next, i.e. catch-up), busy time / calls.\n"
              "Not the same rule as the gap cells (fixed gap) or B3 (deadline that moves on a late call).\n")
        print("| K | b2b now | paced now | paced/b2b now |" + (" b2b Sept | paced Sept |" if od else ""))
        print("|---|---|---|---|" + ("---|---|" if od else ""))
        for k in (1, 2, 4, 8):
            b, p = st.median(new[(k, "b2b")]) / k, st.median(new[(k, "paced")]) / k
            line = f"| {k} | {b:.3f} | {p:.3f} | {p/b:.2f} |"
            if od: line += f" {st.median(od[(k,'b2b')])/k:.3f} | {st.median(od[(k,'paced')])/k:.3f} |"
            print(line)

if __name__ == "__main__":
    main()
