#!/usr/bin/env python3
"""Summarise an InkBench caller-context run (launch argument "gaps2": B3 on the A14 2026-11-22, B4 on the A17 Pro).

usage: callerctx.py <gaps2_*.csv> [--md] [--check]

Per workload x path x cell, over the logged calls (the 60 settle calls per cell are not in the CSV):
  wall median / p05 / p95, ratio to the b2b and to the sleep cell, thread and process CPU time medians,
  the measured wait before the call (wait_ms: from the top of the loop iteration to the call start; for
  queueIN it is the queue latency, for render60 it is the 2 ms of frame work), the measured period between
  call starts, and the block medians.
Then, per block (paired: each block holds every cell of a path):
  penalty = sleep - b2b, each cell's share of the penalty removed = (sleep - cell) / (sleep - b2b),
  dThread/dWall = (thread CPU sleep - b2b) / (wall sleep - b2b).
Settle check: median of the first vs the last third of each cell's logged calls.
Thermal: if any row is above nominal (0), the nominal-only table is printed beside the all-data one.
--check applies the frozen B4 rules (the frozen B4 predictions) to this file. The rules are evaluated on the
pooled medians and, separately, in every block; nothing in this script may change after B4 has run.
"""
import csv, sys, os, statistics as st, collections

def q(v, p):
    v = sorted(v); i = (len(v) - 1) * p; lo = int(i); hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (i - lo)

CELLS = ["b2b", "sleep", "spin", "sleep_qosUI", "sleep_qosUtility", "helper", "render60", "queueIN"]
ALTS = ["sleep_qosUI", "render60", "queueIN"]          # H3: tested alternatives (remove < 50 %)

def serious_blocks(rows):
    """code review B2: blocks with any row at thermal 'serious' (2) or worse, excluded from every table."""
    return sorted({r["block"] for r in rows if int(r["thermal"]) >= 2})

def load(path, nominal_only=False):
    rows = list(csv.DictReader(open(path)))
    bad = serious_blocks(rows)
    rows = [r for r in rows if r["block"] not in bad]
    if nominal_only: rows = [r for r in rows if r["thermal"] == "0"]
    d = collections.defaultdict(list)
    for r in rows:
        d[(r["workload"].split("_")[0], r["units"], r["cond"])].append(r)
    return rows, d

def med(rs, f): return st.median(float(r[f]) for r in rs) if rs else float("nan")

def div(a, b):
    """code review M1: a ratio over a zero or negative denominator is undefined (nan, verdict 'n/a')."""
    return a / b if b > 0 else float("nan")

def share(num, x):
    """A share of the penalty (sleep - b2b) exists only where there is a penalty: sleep >= 1.5 x b2b (R1 not
    contradicted). Elsewhere nan, verdict 'n/a (no penalty)' (code review M1)."""
    s, b = x["sleep"][0], x["b2b"][0]
    return num / (s - b) if s >= 1.5 * b else float("nan")

def periods(rs):
    """Call-start to call-start intervals within one block of one cell (consecutive logged calls)."""
    by = collections.defaultdict(list)
    for r in rs: by[r["block"]].append((int(r["i"]), float(r["t_start_ms"])))
    out = []
    for b in by.values():
        b.sort()
        out += [t2 - t1 for (i1, t1), (i2, t2) in zip(b, b[1:]) if i2 == i1 + 1]
    return out

def paths(d):
    return sorted({(w, u) for (w, u, c) in d}, key=lambda p: (p[1] != "ne", p[0] != "ink"))

def table(d, title):
    print(f"\n## {title}\n")
    print("| workload | path | cell | qos | n | wall median | p05 | p95 | x b2b | x sleep | thread CPU | process CPU "
          "| wait median | period median | block medians |")
    print("|---" * 15 + "|")
    for (w, u) in paths(d):
        b2b, slp = med(d.get((w, u, "b2b"), []), "ms"), med(d.get((w, u, "sleep"), []), "ms")   # CC M2: may be empty
        for c in CELLS:
            rs = d.get((w, u, c))
            if not rs: continue
            v = [float(r["ms"]) for r in rs]
            bl = collections.defaultdict(list)
            for r in rs: bl[r["block"]].append(float(r["ms"]))
            per = periods(rs)
            print(f"| {w} | {u} | {c} | {rs[0]['qos']} | {len(v)} | {st.median(v):.3f} | {q(v,.05):.3f} | {q(v,.95):.3f} "
                  f"| {div(st.median(v), b2b):.2f} | {div(st.median(v), slp):.2f} | {med(rs,'cpu_thread_ms'):.3f} | {med(rs,'cpu_proc_ms'):.3f} "
                  f"| {med(rs,'wait_ms'):.1f} | {st.median(per) if per else float('nan'):.2f} "
                  f"| {' / '.join(f'{st.median(x):.2f}' for _, x in sorted(bl.items()))} |")

def block_stats(d, w, u):
    """Per block: dict cell -> (wall median, thread CPU median)."""
    out = collections.defaultdict(dict)
    for c in CELLS:
        by = collections.defaultdict(list)
        for r in d.get((w, u, c), []): by[r["block"]].append(r)
        for b, rs in by.items(): out[b][c] = (med(rs, "ms"), med(rs, "cpu_thread_ms"))
    return dict(sorted(out.items()))

def paired(d):
    print("\n## Paired block effects (each block holds every cell of a path)\n")
    print("| workload | path | quantity | pooled | per block | min..max |")
    print("|---|---|---|---|---|---|")
    for (w, u) in paths(d):
        pool = {c: (med(d[(w, u, c)], "ms"), med(d[(w, u, c)], "cpu_thread_ms")) for c in CELLS if (w, u, c) in d}
        bs = block_stats(d, w, u)
        def line(name, f):
            pv = f(pool); bv = [f(x) for x in bs.values()]; ok = [x for x in bv if x == x]
            rng = f"{min(ok):.3f}..{max(ok):.3f}" if ok else "nan"
            print(f"| {w} | {u} | {name} | {pv:.3f} | {' / '.join(f'{x:.3f}' for x in bv)} | {rng} |")
        line("penalty sleep - b2b (ms)", lambda x: x["sleep"][0] - x["b2b"][0])
        line("sleep / b2b", lambda x: x["sleep"][0] / x["b2b"][0])
        for c in ["spin", "helper"] + ALTS + ["sleep_qosUtility"]:
            if c in pool: line(f"share removed by {c}", lambda x, c=c: share(x["sleep"][0] - x[c][0], x))
        for c in ["spin", "helper"]:
            if c in pool: line(f"{c} - b2b (ms)", lambda x, c=c: x[c][0] - x["b2b"][0])
        line("dThread / dWall (sleep vs b2b)", lambda x: share(x["sleep"][1] - x["b2b"][1], x))

def settle(d):
    print("\n## Settle check: median of the last third / first third of the logged calls, per cell (pooled blocks)\n")
    print("| workload | path | cell | first third | last third | last/first |")
    print("|---|---|---|---|---|---|")
    worst = 0.0
    for (w, u) in paths(d):
        for c in CELLS:
            rs = d.get((w, u, c))
            if not rs: continue
            n = max(int(r["i"]) for r in rs) + 1
            a = [float(r["ms"]) for r in rs if int(r["i"]) < n // 3]
            z = [float(r["ms"]) for r in rs if int(r["i"]) >= n - n // 3]
            ratio = st.median(z) / st.median(a); worst = max(worst, abs(ratio - 1))
            print(f"| {w} | {u} | {c} | {st.median(a):.3f} | {st.median(z):.3f} | {ratio:.3f} |")
    print(f"\nLargest |last/first - 1|: {worst:.3f}")

def last_third(rs):
    n = max(int(r["i"]) for r in rs) + 1
    return [r for r in rs if int(r["i"]) >= n - n // 3]

def check(d):
    """The frozen B4 rules (the frozen B4 predictions). Pooled verdict first; 'all blocks' says whether
    the same verdict holds in every block. Every rule that uses b2b is evaluated twice: baseline 'pooled'
    = all logged b2b calls, 'settled' = the last third of the b2b cell's logged calls."""
    print("\n## Frozen rules (B4_PREDICTIONS.md)\n")
    print("| rule | workload | path | baseline | value (pooled) | per block | verdict | all blocks |")
    print("|---|---|---|---|---|---|---|---|")
    for (w, u) in paths(d):
        pool = {c: (med(d[(w, u, c)], "ms"), med(d[(w, u, c)], "cpu_thread_ms")) for c in CELLS if (w, u, c) in d}
        bs = list(block_stats(d, w, u).values())
        lt = last_third(d[(w, u, "b2b")])
        pool_s = dict(pool, b2b=(med(lt, "ms"), med(lt, "cpu_thread_ms")))
        bs_s = []
        for b, x in zip(sorted({r["block"] for r in d[(w, u, "b2b")]}), bs):
            rb = last_third([r for r in d[(w, u, "b2b")] if r["block"] == b])
            bs_s.append(dict(x, b2b=(med(rb, "ms"), med(rb, "cpu_thread_ms"))))
        def rule(name, f, verdict, uses_b2b=True):
            for base, P, B in (("pooled", pool, bs), ("settled", pool_s, bs_s)) if uses_b2b else (("-", pool, bs),):
                na = lambda r: "n/a (no penalty)" if r != r else verdict(r)
                pv = f(P); bv = [f(x) for x in B]; v = na(pv); vb = [na(x) for x in bv]
                print(f"| {name} | {w} | {u} | {base} | {pv:.3f} | {' / '.join(f'{x:.3f}' for x in bv)} | {v} "
                      f"| {'yes' if all(x == v for x in vb) else 'no'} |")
        rule("R1 sleep/b2b", lambda x: div(x["sleep"][0], x["b2b"][0]),
             lambda r: "supported" if r >= 2 else ("contradicted" if r < 1.5 else "inconclusive"))
        rule("R2 spin - b2b ms", lambda x: x["spin"][0] - x["b2b"][0], lambda r: "met" if r <= 0.35 else "not met")
        rule("R3 helper - b2b ms", lambda x: x["helper"][0] - x["b2b"][0], lambda r: "met" if r <= 0.35 else "not met")
        for c in ALTS:
            rule(f"R4 share removed by {c}", lambda x, c=c: share(x["sleep"][0] - x[c][0], x),
                 lambda r: "met" if r < 0.5 else "not met")
        rule("R5 dThread/dWall", lambda x: share(x["sleep"][1] - x["b2b"][1], x),
             lambda r: "met" if r >= 0.8 else "not met")
        rule("R6 abs(helper - spin) ms", lambda x: abs(x["helper"][0] - x["spin"][0]),
             lambda r: "met" if r <= 0.15 else "not met", uses_b2b=False)

def main():
    a = sys.argv[1:]
    path = [x for x in a if x.endswith(".csv")][0]
    rows, d = load(path)
    th = collections.Counter(r["thermal"] for r in rows); bat = [int(r["battery"]) for r in rows]
    start = os.path.join(os.path.dirname(path), "start.txt")
    print(f"# Caller-context cells, {rows[0]['device']}, {os.path.basename(path)}")
    if os.path.exists(start): print(open(start).read().strip())
    print(f"rows {len(rows)}, thermal {dict(th)}, battery {min(bat)}-{max(bat)} %")
    bad = serious_blocks(list(csv.DictReader(open(path))))   # from the unfiltered file
    print(f"blocks excluded (a row at thermal serious or worse): {', '.join(bad) if bad else 'none'}")
    # code review M4: every (path, cell, block) must hold its logged calls (200; 20 in a quick run).
    cnt = collections.Counter((r["workload"], r["units"], r["cond"], r["block"]) for r in rows)
    n = max(cnt.values()); short = {k: v for k, v in cnt.items() if v != n}
    cells = {(w, u, c) for (w, u, c, b) in cnt}; blocks = {b for (*_, b) in cnt}
    missing = [(w, u, c, b) for (w, u, c) in cells for b in blocks if (w, u, c, b) not in cnt]
    print(f"complete: {'yes' if not short and not missing else 'NO'} ({len(cnt)} path x cell x block groups of {n} calls"
          + (f"; short: {short}" if short else "") + (f"; missing: {missing}" if missing else "") + ")")
    table(d, "All logged calls")
    if any(k != "0" for k in th):
        _, dn = load(path, nominal_only=True); table(dn, "Nominal thermal state only")
    paired(d); settle(d)
    if "--check" in a: check(d)

if __name__ == "__main__":
    main()
