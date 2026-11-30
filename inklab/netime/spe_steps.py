#!/usr/bin/env python3
"""SPE re-analysis, study plan steps 3, 4, 5+8 and 7 (with the design review changes), from the raw CSVs.

usage (from inklab/):  python3 netime/spe_steps.py [3|3c|4|5|7|all]
writes results/2026-11-28_spe_reanalysis/step<N>_*.md and *.csv. No device, no new data; every number comes from
the files listed in SOURCES. Protocol names as in netime/manifest.py and the study design (never pooled):
  b2b         back to back; September/standard cells: one repeat = loop wall / calls (a MEAN)
  paced-grid  September "paced": fixed deadlines t0 + i*K/30 s with catch-up; one repeat = busy time / calls (MEAN)
  fixed-gap   11-22 gap sweep: usleep(requested gap) BEFORE every call (idle() precedes the call); per call
  deadline    B3/B4 gaps2: 33.3 ms deadline that moves on a late call; per call
Cell statistic for repeat-mean protocols: median of the repeat values, with min..max and n. For per-call
protocols: median of the per-repeat (per-block) medians. Ratios of two cells use those statistics; the "range"
of a ratio is the most conservative pairing of repeat values (min paced / max b2b .. max paced / min b2b).
"""
import csv, os, sys, glob, statistics as st, collections, math

HERE = os.path.dirname(os.path.abspath(__file__)); INK = os.path.dirname(HERE); R = os.path.join(INK, "results")
OUT = os.path.join(R, "2026-11-28_spe_reanalysis"); os.makedirs(OUT, exist_ok=True)
BUDGET = 1000 / 30

# chip -> (short name, session label, bench csv, placement csv, note). Six Apple chips (M5 archived).
SEPT = {
 "A12X":    ("ipadpro", "09-19", "2026-09-19_ipadpro_A12X/bench_iPad8,5_1789820501.csv",
             "2026-09-19_ipadpro_A12X/placement_iPad8,5_1791048508.csv", "NE-selected rows = CPU execution (plan: CPU)"),
 "A14":     ("ip12", "09-21", "2026-09-21_iphone12_A14/bench_iPhone13,2_1789959256.csv",
             "2026-09-21_iphone12_A14/placement_iPhone13,2_1789959256.csv", ""),
 "A15":     ("ipadmini", "09-19", "2026-09-19_ipad_mini_A15/bench_iPad14,1_1789818259.csv",
             "2026-09-19_ipad_mini_A15/placement_iPad14,1_1790251570.csv", ""),
 "A19 Pro": ("ip17pm", "09-19", "2026-09-19_iphone17pro_A19/bench_iPhone18,2_1789893940.csv",
             "2026-09-19_iphone17pro_A19/placement_iPhone18,2_1789893940.csv", "thermal fair on every row"),
 "M5":      ("M5 Air", "09-19", "2026-09-19_generality/sweep_battery.csv",
             "2026-09-19_placement/placement_M5.csv", "archived Mac (old platform), battery, LPM off"),
}
NOV = {  # standard ink NE cells, same build as the gap sweep
 "A14":     ("ip12", "11-22", "2026-11-22_gapsweep_A14_A17Pro/iPhone13,2_A14/bench_iPhone13,2_1795281128.csv",
             "2026-11-22_gapsweep_A14_A17Pro/iPhone13,2_A14/placement_iPhone13,2_1795281128.csv"),
 "A17 Pro": ("ip15p", "11-22", "2026-11-22_gapsweep_A14_A17Pro/iPhone16,1_A17Pro/bench_iPhone16,1_1795281147.csv",
             "2026-11-22_gapsweep_A14_A17Pro/iPhone16,1_A17Pro/placement_iPhone16,1_1795281147.csv"),
}
GAPS = {"A14": "2026-11-22_gapsweep_A14_A17Pro/iPhone13,2_A14/gaps_iPhone13,2_1795281128.csv",
        "A17 Pro": "2026-11-22_gapsweep_A14_A17Pro/iPhone16,1_A17Pro/gaps_iPhone16,1_1795281147.csv"}
DEADLINE = {"A14": ("B3 11-22", "2026-11-22_b3_callercontext_A14/gaps2_iPhone13,2_1795283954.csv"),
            "A17 Pro": ("B4 11-28", "2026-11-28_b4_callercontext_A17Pro/gaps2_iPhone16,1_1795827003.csv")}
WL = {"ink": "ink", "heat_128x256_s32": "heat s32", "heat_128x256_s8": "heat s8", "grayscott": "grayscott s8",
      "heat": "heat s32"}
COREML = ("ne", "cpu", "gpu")
PATHS = ("ne", "cpu", "gpu", "metal", "metal-exec")

def wl(stem):
    for k in ("heat_128x256_s32", "heat_128x256_s8", "grayscott", "ink", "heat"):
        if stem.startswith(k): return WL[k]
    return stem

def rows_of(path):
    f = csv.reader(open(os.path.join(R, path))); hdr = next(f); out = []
    for v in f:
        if len(v) == len(hdr) + 1 and hdr[0] == "device": v = [v[0] + "," + v[1]] + v[2:]   # unquoted model id
        out.append(dict(zip(hdr, v)))
    return out

def bench(path):
    """(workload, K, units, mode) -> [(ms per submission, thermal)]"""
    d = collections.defaultdict(list)
    for r in rows_of(path):
        if not r.get("ms_per_submission"): continue
        d[(wl(r["workload"]), int(r["K"]), r["units"], r["mode"])].append((float(r["ms_per_submission"]), int(r.get("thermal") or 0)))
    return d

def placement(path):
    d = {}
    for r in rows_of(path):
        stem = r["model"]; k = int(stem.rsplit("_u", 1)[1])
        tot = sum(int(r[c]) for c in ("ops_ne", "ops_cpu", "ops_gpu", "ops_unplaced"))
        d[(wl(stem), k)] = dict(ne=int(r["ops_ne"]), cpu=int(r["ops_cpu"]), gpu=int(r["ops_gpu"]), unplaced=int(r["ops_unplaced"]),
                                tot=tot, cost_cpu=float(r["cost_cpu"]), cost_ne=float(r["cost_ne"]),
                                types=r.get("off_ne_op_types", ""))
    return d

def cell(v):
    """repeat values -> (median, min, max, n, hot)"""
    xs = [x for x, _ in v]
    return (st.median(xs), min(xs), max(xs), len(xs), sum(1 for _, t in v if t > 0)) if xs else None

def f3(x): return "" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.3f}"
def f2(x): return "" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.2f}"
def rng(c): return f"{c[1]:.3f}-{c[2]:.3f}" if c else ""

TIE_MS = 0.05   # D19 tie margin (author decision, 11-28, data-analysis review Q4): smaller path differences are ties
FORM = {"A12X": "tablet", "A15": "tablet", "A14": "phone", "A17 Pro": "phone", "A19 Pro": "phone", "M5": "Mac (archived)"}

def q(xs, p):
    """linear-interpolation quantile (same convention as numpy's default)"""
    xs = sorted(xs); h = (len(xs) - 1) * p; i = int(h)
    return xs[i] if i + 1 >= len(xs) else xs[i] + (h - i) * (xs[i + 1] - xs[i])

def spread(vals): return f"{q(vals, 0.05):.3f}-{q(vals, 0.95):.3f}" if vals else ""

def h1_class(ratio, lo):
    """H1 (the study design): supported >= 2x; contradicted < 1.5x; between = inconclusive. Classified on the cell ratio;
    'robust' when the conservative repeat pairing gives the same class."""
    def c(x): return "supported" if x >= 2 else ("contradicted" if x < 1.5 else "inconclusive")
    a, b = c(ratio), c(lo)
    return a if a == b else f"{a} (conservative: {b})"

def write(name, text):
    p = os.path.join(OUT, name); open(p, "w").write(text); print("wrote", os.path.relpath(p, INK))

def write_csv(name, hdr, rows):
    p = os.path.join(OUT, name)
    with open(p, "w", newline="") as f:
        w = csv.writer(f); w.writerow(hdr); w.writerows(rows)
    print("wrote", os.path.relpath(p, INK))

# ---------------------------------------------------------------- per-call loaders
def gapcells(path):
    """fixed-gap sweep -> (wl, units, gap, wait) -> rep -> [(i, ms, thermal)] and run order per (wl, units, rep)."""
    calls = collections.defaultdict(lambda: collections.defaultdict(list)); seq = collections.defaultdict(list)
    for r in csv.DictReader(open(os.path.join(R, path))):
        key = (wl(r["workload"]), r["units"], float(r["gap_ms"]), r["wait"])
        calls[key][int(r["rep"])].append((int(r["i"]), float(r["ms"]), int(r["thermal"])))
        s = seq[(key[0], key[1], int(r["rep"]))]
        if not s or s[-1] != key[2:]: s.append(key[2:])
    return calls, seq

def repmeds(c): return {rep: st.median(m for _, m, _ in v) for rep, v in c.items()}

def deadcells(path):
    """B3/B4 deadline log -> (wl, units, cond) -> block -> [ms]; plus per-cell real period (median diff of t_start)."""
    calls = collections.defaultdict(lambda: collections.defaultdict(list))
    starts = collections.defaultdict(lambda: collections.defaultdict(list))
    waits = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in csv.DictReader(open(os.path.join(R, path))):
        key = (wl(r["workload"]), r["units"], r["cond"])
        calls[key][int(r["block"])].append(float(r["ms"])); starts[key][int(r["block"])].append(float(r["t_start_ms"]))
        waits[key][int(r["block"])].append(float(r["wait_ms"]))
    per = {}
    for key, b in starts.items():
        d = [y - x for v in b.values() for x, y in zip(v, v[1:])]
        per[key] = st.median(d) if d else float("nan")
    # RE-20261129-1 P12: measured wait before each call (wait_ms = loop top to call start), median of block medians
    wait = {key: st.median(st.median(v) for v in b.values()) for key, b in waits.items()}
    return calls, per, wait

# ---------------------------------------------------------------- step 3
def step3():
    L = ["# Step 3: cadence table (Table 2, Fig. 4 data)", "",
         "study plan step 3 with design review (cell definition for H1, budget share, reversal check with the",
         "withdraw rule). Generated by `netime/spe_steps.py 3`; do not edit by hand.", "",
         "**Statistic.** Repeat-mean protocols (b2b, paced-grid): median of the repeat values [min-max, n]. Per-call",
         "protocols (fixed-gap, deadline): median of the repeat (block) medians. All at K = 1 unless stated; ms per call.",
         "**H1 cell rule (the study design):** eligible = graph x chip x Core ML path with a b2b cell and a paced-grid or 33 ms",
         "cell in the same session. Supported >= 2x, contradicted < 1.5x, between = inconclusive. The conservative",
         "ratio pairs the slowest b2b repeat with the fastest paced repeat. Metal wall is reported, not classified.",
         "Metal GPU execution: separate statement, |change| <= 20 % (median only).",
         "**Protocols are never pooled:** panels A (paced-grid, September + 11-22 standard cells), B (fixed-gap, 11-22),",
         "C (deadline, B3/B4) are separate. The 1.17 -> 9.26 ms A14 example is a fixed-gap number (panel B).", ""]
    csvrows = []
    # Panel A
    L += ["## Panel A: paced-grid vs back to back (archived September sessions + 11-22 standard cells)", "",
          "| chip | session | workload | path | b2b ms [range, n] | paced ms [range, n] | paced/b2b | conservative | H1 class | therm>0 rows | note |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    elig = collections.Counter(); metal_exec = []
    sessions = [(c, *SEPT[c][:3], SEPT[c][4]) for c in SEPT] + [(c, NOV[c][0], NOV[c][1], NOV[c][2], "standard cells, gap-sweep build") for c in NOV]
    A = {}
    for chip, short, sess, path, note in sessions:
        d = bench(path)
        for w in ("ink", "heat s32", "heat s8", "grayscott s8"):
            for u in PATHS:
                b, p = cell(d.get((w, 1, u, "b2b"), [])), cell(d.get((w, 1, u, "paced"), []))
                if not b or not p: continue
                ratio, lo = p[0] / b[0], p[1] / b[2]
                A[(chip, sess, w, u)] = (b, p)
                n2 = ("NE-selected = CPU execution (plan: CPU)" if chip == "A12X" and u == "ne" else ("" if chip == "A12X" else note))
                if u in COREML:
                    cls = h1_class(ratio, lo); elig[cls.split(" ")[0]] += 1
                elif u == "metal-exec":
                    cls = "GPU exec " + ("<= 20 %" if abs(ratio - 1) <= 0.20 else "> 20 %"); metal_exec.append((chip, w, ratio))
                else: cls = "(not classified)"
                L.append(f"| {chip} | {short} {sess} | {w} | {u} | {f3(b[0])} [{rng(b)}, {b[3]}] | {f3(p[0])} [{rng(p)}, {p[3]}] "
                         f"| {f2(ratio)} | {f2(lo)} | {cls} | {b[4]}/{p[4]} | {n2} |")
                csvrows.append(["A paced-grid", chip, f"{short} {sess}", w, u, 1, f3(b[0]), f3(b[1]), f3(b[2]), b[3],
                                f3(p[0]), f3(p[1]), f3(p[2]), p[3], f2(ratio), f2(lo), cls])
    L += ["", f"Panel A H1 classes (Core ML cells): {dict(elig)}.",
          "Metal GPU execution paced/b2b: " + ", ".join(f"{c} {w} {r:.2f}" for c, w, r in metal_exec) + ".", ""]

    # Panel B: fixed-gap
    L += ["## Panel B: fixed gap (11-22 gap sweep; requested gap, start times not logged)", "",
          "Ratio = 33 ms sleep cell / gap-0 cell, per repeat (min..max over the 2 repeats). For A17 Pro ink NE the gap-0",
          "cell was unsettled (repeat medians 1.325 / 0.766), so the standard-cell pair (Panel A) is the A17 Pro number (D4).", "",
          "p05-p95 = spread of the single calls of the cell (both repeats). Nominal-only 33/0 [S4] = the same ratio from",
          "calls with thermal state nominal only, shown when either cell has non-nominal calls.", "",
          "| chip | workload | path | gap 0 [p05-p95] | 33 sleep [p05-p95] | 33 spin | 100 sleep | 33/0 (per rep) | nominal-only 33/0 [S4] | H1 class (33 ms) | spin removes (per rep) | therm>0 calls (gap 0 / 33 sleep) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    elig = collections.Counter()
    for chip, gp in GAPS.items():
        calls, _ = gapcells(gp)
        for w in ("ink", "heat s32"):
            for u in ("ne", "cpu", "metal", "metal-exec"):
                g0, s33, p33, s100 = (repmeds(calls[(w, u, g, t)]) for g, t in ((0.0, "sleep"), (33.0, "sleep"), (33.0, "spin"), (100.0, "sleep")))
                reps = sorted(g0)
                rr = [s33[r] / g0[r] for r in reps]; ratio = st.median(s33.values()) / st.median(g0.values())
                share = [(s33[r] - p33[r]) / (s33[r] - g0[r]) if s33[r] - g0[r] > 0.05 else float("nan") for r in reps]
                hot = sum(1 for v in calls[(w, u, 33.0, "sleep")].values() for _, _, t in v if t > 0)
                hot0 = sum(1 for v in calls[(w, u, 0.0, "sleep")].values() for _, _, t in v if t > 0)
                allc = lambda key: [m for v in calls[key].values() for _, m, _ in v]
                nom = lambda key: st.median(st.median(m for _, m, t in v if t == 0) for v in calls[key].values() if any(t == 0 for _, _, t in v))
                has_nom = lambda key: any(t == 0 for v in calls[key].values() for _, _, t in v)
                if not (hot or hot0): s4 = "-"
                elif not (has_nom((w, u, 33.0, "sleep")) and has_nom((w, u, 0.0, "sleep"))): s4 = "n/a (no nominal calls)"
                else: s4 = f2(nom((w, u, 33.0, "sleep")) / nom((w, u, 0.0, "sleep")))
                if u in COREML: cls = h1_class(ratio, min(rr)); elig[cls.split(" ")[0]] += 1
                elif u == "metal-exec": cls = "GPU exec " + ("<= 20 %" if abs(ratio - 1) <= 0.2 else "> 20 %")
                else: cls = "(not classified)"
                L.append(f"| {chip} | {w} | {u} | {f3(st.median(g0.values()))} [{spread(allc((w, u, 0.0, 'sleep')))}] "
                         f"| {f3(st.median(s33.values()))} [{spread(allc((w, u, 33.0, 'sleep')))}] | {f3(st.median(p33.values()))} "
                         f"| {f3(st.median(s100.values()))} | {f2(ratio)} ({' / '.join(f2(x) for x in rr)}) | {s4} | {cls} "
                         f"| {' / '.join(f2(x) for x in share) if u in COREML else ''} | {hot0} / {hot} |")
                csvrows.append(["B fixed-gap", chip, "11-22", w, u, 1, f3(st.median(g0.values())), "", "", 2,
                                f3(st.median(s33.values())), "", "", 2, f2(ratio), f2(min(rr)), cls])
    L += ["", f"Panel B H1 classes (Core ML cells): {dict(elig)}.", ""]

    # Panel C: deadline (B3/B4)
    L += ["## Panel C: deadline 33.3 ms nominal (B3 A14, B4 A17 Pro)", "",
          "Real period = median difference of consecutive call start times in the cell (F1). **Primary estimator [S1]",
          "(author decision, 11-28, data-analysis review Q5):** per block, the block's median call; cells = median of the block",
          "medians; sleep/b2b = median of the per-block ratios (paired). 'Frozen pooled' = the B3/B4 frozen-rule",
          "estimator of `netime/callerctx.py` (median of all logged calls, blocks pooled), shown for reference: the B4",
          "confirmatory scorecard in `summary_v2_*` uses it and stays as frozen. p05-p95 = spread of the single calls.", "",
          "Median wait = median of the block medians of wait_ms, the measured time from the top of the loop iteration to",
          "the call start (RE-20261129-1 P12): the sleep or spin before the call, which ends at the next deadline.", "",
          "| chip | run | workload | path | b2b [p05-p95] | sleep [p05-p95] | spin | sleep/b2b (paired) | per block | H1 class | frozen pooled b2b, sleep/b2b | real period sleep / spin (ms) | median wait sleep / spin (ms) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for chip, (run, gp) in DEADLINE.items():
        calls, per, wait = deadcells(gp)
        for w, u in (("ink", "ne"), ("heat s32", "ne"), ("ink", "cpu")):
            b, s, p = (repmeds({k: [(0, x, 0) for x in v] for k, v in calls[(w, u, c)].items()}) for c in ("b2b", "sleep", "spin"))
            blocks = sorted(b); rr = [s[k] / b[k] for k in blocks]; ratio = st.median(rr)
            ab = [x for v in calls[(w, u, "b2b")].values() for x in v]; as_ = [x for v in calls[(w, u, "sleep")].values() for x in v]
            L.append(f"| {chip} | {run} | {w} | {u} | {f3(st.median(b.values()))} [{spread(ab)}] | {f3(st.median(s.values()))} [{spread(as_)}] | {f3(st.median(p.values()))} "
                     f"| {f2(ratio)} | {' / '.join(f2(x) for x in rr)} | {h1_class(ratio, min(rr))} "
                     f"| {f3(st.median(ab))}, {st.median(as_) / st.median(ab):.3f} "
                     f"| {per[(w,u,'sleep')]:.1f} / {per[(w,u,'spin')]:.1f} | {wait[(w,u,'sleep')]:.1f} / {wait[(w,u,'spin')]:.1f} |")
            csvrows.append(["C deadline", chip, run, w, u, 1, f3(st.median(b.values())), "", "", len(blocks),
                            f3(st.median(s.values())), "", "", len(blocks), f2(ratio), f2(min(rr)), h1_class(ratio, min(rr))])
    L.append("")

    # Budget share + reversal check (Panel A, K = 1 and 8, end-to-end paths only)
    L += ["## Share of the 33.3 ms budget and fastest path per protocol (D19)", "",
          "End-to-end paths only (Core ML ne/cpu/gpu wall, Metal wall; GPU execution excluded, D17). Per-step cost for",
          "K = 8 (submission / 8; the K = 8 submission runs every 8/30 s, so its share is of 8 frames' budget).",
          "Output correctness on Apple: checked on the Mac only (Core ML fp16 vs NumPy, 0.1-0.5 % of range after K steps,",
          "heat s32 K8 3.5 %; generality workloads); phone outputs were NOT checked, so this ranking assumes",
          "the same output on every Apple chip. A12X 'ne' is CPU execution. Withdraw rule (D19): a reversal counts only",
          "when the two paths' repeat ranges are separated by at least the tie margin, {TIE_MS} ms, under both protocols".replace("{TIE_MS}", str(TIE_MS)),
          "(data-analysis Q4: a smaller separation counts as a tie). Form factor kept apart (iPads are tablets).", "",
          "### Paced-grid protocol (September + 11-22 standard cells)", "",
          "Margin (RE-20261129-1 P7) = repeat-range minimum of the second-ranked path minus repeat-range maximum of the",
          "first-ranked path, per protocol, in ms; negative = the two ranges overlap (a tie at the top).", "",
          "| chip | form | workload | K | b2b fastest | paced fastest | ranks b2b | ranks paced | reversal | robust | budget share b2b / paced (ne, cpu, gpu, metal) | margin rank 1-2 b2b / paced (ms) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rev = []
    for chip, short, sess, path, note in sessions:
        d = bench(path)
        for w in ("ink", "heat s32"):
            for k in (1, 8):
                cb = {u: cell(d.get((w, k, u, "b2b"), [])) for u in ("ne", "cpu", "gpu", "metal")}
                cp = {u: cell(d.get((w, k, u, "paced"), [])) for u in ("ne", "cpu", "gpu", "metal")}
                us = [u for u in cb if cb[u] and cp[u]]
                if len(us) < 2: continue
                rb = sorted(us, key=lambda u: cb[u][0]); rp = sorted(us, key=lambda u: cp[u][0])
                reversal = rb[0] != rp[0]
                robust = ""
                if reversal:
                    a, z = rb[0], rp[0]   # a fastest b2b, z fastest paced
                    sep = min(cb[z][1] - cb[a][2], cp[a][1] - cp[z][2])   # gap between repeat ranges, worse protocol
                    if sep <= 0: robust = "no (ranges overlap)"
                    elif sep < TIE_MS: robust = f"no (tie: ranges {sep * 1000:.1f} us apart)"
                    else: robust = f"yes (ranges {sep:.3f} ms apart)"
                    rev.append((f"{chip} ({FORM[chip]})", w, k, a, z, robust))
                share = lambda c, u: f"{100 * c[u][0] / k / BUDGET:.0f}" if c.get(u) else "-"
                mg = lambda c, r: c[r[1]][1] - c[r[0]][2]
                L.append(f"| {chip} | {FORM[chip]} | {w} | {k} | {rb[0]} | {rp[0]} | {' < '.join(rb)} | {' < '.join(rp)} | {'YES' if reversal else 'no'} | {robust} "
                         f"| {', '.join(share(cb, u) for u in ('ne','cpu','gpu','metal'))} / {', '.join(share(cp, u) for u in ('ne','cpu','gpu','metal'))} % "
                         f"| {mg(cb, rb):.3f} / {mg(cp, rp):.3f} |")
    L += ["", "Reversals (paced-grid): " + ("; ".join(f"{c} {w} K={k}: b2b {a} -> paced {z} (robust: {r})" for c, w, k, a, z, r in rev) or "none") + ".", ""]
    # D19 fixed-gap block (11-22, phones; DA-04 / Q4)
    L += ["### Fixed-gap protocol (11-22 gap sweep, phones; K = 1)", "",
          "Gap 0 vs 33 ms sleep; paths in the sweep: Core ML NE-selected and CPU, Metal wall. Cell = median of the 2 repeat",
          "medians; robust = the two paths' repeat-median ranges are >= the tie margin apart under both gaps.", "",
          "| chip | form | workload | gap-0 fastest | 33 ms fastest | ranks gap 0 | ranks 33 ms | reversal | robust | budget share gap 0 / 33 ms (ne, cpu, metal) | margin rank 1-2 gap 0 / 33 ms (ms) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    revb = []
    for chip, gp in GAPS.items():
        calls, _ = gapcells(gp)
        for w in ("ink", "heat s32"):
            c0, c3 = {}, {}
            for u in ("ne", "cpu", "metal"):
                for cc, g in ((c0, 0.0), (c3, 33.0)):
                    v = list(repmeds(calls[(w, u, g, "sleep")]).values()); cc[u] = (st.median(v), min(v), max(v))
            r0 = sorted(c0, key=lambda u: c0[u][0]); r3 = sorted(c3, key=lambda u: c3[u][0]); a, z = r0[0], r3[0]
            robust = ""
            if a != z:
                sep = min(c0[z][1] - c0[a][2], c3[a][1] - c3[z][2])
                if sep <= 0: robust = "no (ranges overlap)"
                elif sep < TIE_MS: robust = f"no (tie: ranges {sep * 1000:.1f} us apart)"
                else: robust = f"yes (ranges {sep:.3f} ms apart)"
                revb.append((chip, w, a, z, robust))
            sh = lambda c: ", ".join(f"{100 * c[u][0] / BUDGET:.0f}" for u in ("ne", "cpu", "metal"))
            mg = lambda c, r: c[r[1]][1] - c[r[0]][2]
            L.append(f"| {chip} | {FORM[chip]} | {w} | {a} | {z} | {' < '.join(r0)} | {' < '.join(r3)} | {'YES' if a != z else 'no'} | {robust} | {sh(c0)} / {sh(c3)} % "
                     f"| {mg(c0, r0):.3f} / {mg(c3, r3):.3f} |")
    L += ["", "Reversals (fixed-gap): " + ("; ".join(f"{c} {w}: gap 0 {a} -> 33 ms {z} (robust: {r})" for c, w, a, z, r in revb) or "none") + ".",
          "Fixed-gap cells were checked for output on no device either; the ranking assumes the Mac-checked outputs hold.", ""]
    write("step3_cadence.md", "\n".join(L) + "\n")
    write_csv("step3_cadence.csv", ["panel", "chip", "session", "workload", "path", "K", "base_ms", "base_min", "base_max", "base_n",
                                    "cadence_ms", "cad_min", "cad_max", "cad_n", "ratio", "ratio_conservative", "class"], csvrows)

# ---------------------------------------------------------------- step 3c: caller table (paper Table 4)
def step3c():
    """Paper Table 4 (RE-20261129-1 P5): share of the sleep penalty removed per caller condition and thread CPU over
    the extra wall time, per block (paired), median of the three blocks with their range. Same estimator as
    callerctx.py (block medians; share = (sleep - cell) / (sleep - b2b)), with the b2b baseline either pooled (all
    logged b2b calls of the block) or settled (the last third of the block's logged b2b calls, as callerctx --check).
    The paper's table uses the settled baseline for heat s32 NE-selected, whose b2b cell did not settle, and the
    pooled one elsewhere (settled and pooled agree there to the shown precision; both are listed)."""
    sys.path.insert(0, HERE); import callerctx as cc
    conds = [("spin", "Caller spins"), ("helper", "Helper thread spins"), ("sleep_qosUI", "User-interactive priority"),
             ("render60", "Frame-like work"), ("queueIN", "Serial queue")]
    L = ["# Step 3c: caller conditions, B3 (A14) and B4 (A17 Pro), K = 1 (paper Table 4)", "",
         "Generated by `netime/spe_steps.py 3c` from the B3/B4 gaps2 logs with the estimator of `netime/callerctx.py`",
         "(blocks with a row at thermal serious or worse excluded: none). Per block: block medians of wall and thread CPU",
         "time; share removed = (sleep - cell) / (sleep - b2b); thread CPU over extra wall = (thread CPU sleep - b2b) /",
         "(wall sleep - b2b). Value = median of the 3 per-block values (min, max). Baseline 'pooled' = all logged b2b",
         "calls of the block; 'settled' = the last third of the block's logged b2b calls (RE-20261129-1 P5).", "",
         "| chip | run | workload | path | baseline | quantity | value (min, max) | per block |", "|---|---|---|---|---|---|---|---|"]
    rows = []
    for chip, (run, gp) in DEADLINE.items():
        _, d = cc.load(os.path.join(R, gp))
        for w, u in (("ink", "ne"), ("heat", "ne"), ("ink", "cpu")):
            bl = sorted({r["block"] for r in d[(w, u, "b2b")]})
            bs = list(cc.block_stats(d, w, u).values())
            for base in ("pooled", "settled"):
                B = []
                for b, x in zip(bl, bs):
                    if base == "settled":
                        rb = cc.last_third([r for r in d[(w, u, "b2b")] if r["block"] == b])
                        x = dict(x, b2b=(cc.med(rb, "ms"), cc.med(rb, "cpu_thread_ms")))
                    B.append(x)
                qs = [(lab, lambda x, c=c: cc.share(x["sleep"][0] - x[c][0], x)) for c, lab in conds]
                qs.append(("Thread CPU over extra wall time", lambda x: cc.share(x["sleep"][1] - x["b2b"][1], x)))
                qs.append(("Penalty sleep - b2b (ms)", lambda x: x["sleep"][0] - x["b2b"][0]))
                qs.append(("Sleep over b2b", lambda x: x["sleep"][0] / x["b2b"][0]))
                for lab, f in qs:
                    v = [f(x) for x in B]
                    z = lambda x: f"{x:.2f}".replace("-0.00", "0.00")
                    val = f"{z(st.median(v))} ({z(min(v))}, {z(max(v))})"
                    L.append(f"| {chip} | {run} | {wl(w)} | {u} | {base} | {lab} | {val} | {' / '.join(f'{x:.3f}' for x in v)} |")
                    rows.append([chip, run, wl(w), u, base, lab, f"{st.median(v):.4f}", f"{min(v):.4f}", f"{max(v):.4f}"])
    # RE-20261129-1 P12: measured wait before the call per caller condition (wait_ms: loop top to call start; for
    # queueIN the latency from dispatch to the call start, for render60 the 2 ms of frame work), median of block medians
    L += ["", "## Measured wait before the call per condition (ms, median of the block medians of wait_ms)", "",
          "| chip | run | workload | path | " + " | ".join(cc.CELLS) + " |", "|---|---|---|---|" + "---|" * len(cc.CELLS)]
    for chip, (run, gp) in DEADLINE.items():
        _, d = cc.load(os.path.join(R, gp))
        for w, u in (("ink", "ne"), ("heat", "ne"), ("ink", "cpu")):
            vals = []
            for c in cc.CELLS:
                by = collections.defaultdict(list)
                for r in d.get((w, u, c), []): by[r["block"]].append(float(r["wait_ms"]))
                vals.append(f"{st.median(st.median(v) for v in by.values()):.3f}" if by else "")
            L.append(f"| {chip} | {run} | {wl(w)} | {u} | " + " | ".join(vals) + " |")
    write("step3c_caller.md", "\n".join(L) + "\n")
    write_csv("step3c_caller.csv", ["chip", "run", "workload", "path", "baseline", "quantity", "median", "min", "max"], rows)

# ---------------------------------------------------------------- step 4
def step4():
    L = ["# Step 4: transitions between regimes (Fig. 3 data, H2b)", "",
         "Source: 11-22 fixed-gap sweep (every call logged from index 0; idle() runs BEFORE each call, so call 0 of a",
         "cell already follows one gap of the cell's own type). Generated by `netime/spe_steps.py 4`.", "",
         "**Predecessor check (D4).** A switch counts only when the preceding cell is known (not the first cell of the",
         "path) and was in the other regime at its end: hot = its last 50 calls' median <= check ref x 1.25; cold = >=",
         "check ref + 0.5 x penalty. Check ref (qualification only) = median of the gap-0 and 33-spin cells' last-200",
         "medians (A17 Pro ink NE: the 33-spin cell only, its gap-0 cell being unsettled).",
         "**Hot level per switch (data-analysis review DA-03 fix, 11-28):** hot->cold = the predecessor's own last-50 median in",
         "the same repeat (the level the switch starts from); cold->hot = the hot cell's own last-200 median in the same",
         "repeat. Cold level = the cold cell's last-200 median in the same repeat. The earlier version used one pooled",
         "hot ref per path, which put the A17 Pro ink NE call-0 share at 1 % instead of about 21 %.",
         "**Penalty share of call j** = (ms_j - hot level) / (cold level - hot level). H2b is contradicted if call 0 after",
         "one 33 ms gap carries >= 80 % of the penalty (the study design). Calls-to-90 % = first call index whose centred 5-call",
         "running median reaches 90 % of the penalty; the window shrinks symmetrically at the cell's ends (call 0 alone,",
         "call 1 over calls 0-2), so it never looks ahead further than behind (RE-20261129-1 P4). Elapsed ms is REBUILT as the cumulative sum of requested gap +",
         "wall time (start times were not logged), so it is a lower bound of real elapsed time.", "",
         "Cold cells are the sleep cells with gap >= 16 ms (the penalty is near its plateau there on the NE-selected",
         "and CPU paths); gap 1 and 4 ms cells are listed under 'partial' and not used for H2b.", ""]
    rows = []; fig = []
    for chip, gp in GAPS.items():
        calls, seq = gapcells(gp)
        for w in ("ink", "heat s32"):
            for u in ("ne", "cpu"):
                last200 = lambda key: st.median(m for v in calls[key].values() for i, m, _ in v if i >= 100)
                refs = [(0.0, "sleep"), (33.0, "spin")] if not (chip == "A17 Pro" and w == "ink" and u == "ne") else [(33.0, "spin")]
                hot = st.median(last200((w, u, g, t)) for g, t in refs)
                for rep in (1, 2):
                    s = seq[(w, u, rep)]
                    for j in range(1, len(s)):
                        pg, pt = s[j - 1]; g, t = s[j]
                        prev = sorted(calls[(w, u, pg, pt)][rep]); cur = sorted(calls[(w, u, g, t)][rep])
                        cold_lvl = st.median(m for i, m, _ in cur if i >= 100)
                        prev_end = st.median(m for _, m, _ in prev[-50:])
                        cur_cold = t == "sleep" and g >= 16; cur_hot = (t == "spin") or g == 0
                        prev_cold_lvl = st.median(m for i, m, _ in prev if i >= 100)
                        if cur_cold:
                            kind = "hot->cold"; ok = prev_end <= hot * 1.25
                            lvl = prev_end; pen = cold_lvl - lvl
                        elif cur_hot:
                            kind = "cold->hot"; ok = (pt == "sleep" and pg >= 16) and prev_end >= hot + 0.5 * (prev_cold_lvl - hot)
                            lvl = cold_lvl; pen = prev_cold_lvl - lvl   # cold_lvl here = the hot cell's own last-200
                        else:
                            kind = "partial"; lvl = prev_end; pen = cold_lvl - lvl; ok = False
                        if pen <= 0.1: continue
                        ms = [m for _, m, _ in cur]
                        share = [(x - lvl) / pen for x in ms]
                        # centred 5-call running median; near either end of the cell the window shrinks symmetrically
                        # (call 0 alone, call 1 over calls 0-2), so it never looks further ahead than behind
                        # (RE-20261129-1 P4; the earlier window share[max(0, i-2):i+3] read calls 1-2 at call 0)
                        hw = lambda i: min(2, i, len(share) - 1 - i)
                        rm = [st.median(share[i - hw(i):i + hw(i) + 1]) for i in range(len(share))]
                        if kind == "hot->cold": n90 = next((i for i, x in enumerate(rm) if x >= 0.9), None)
                        else: n90 = next((i for i, x in enumerate(rm) if x <= 0.1), None)
                        el = 0.0; el90 = None
                        for i, x in enumerate(ms):
                            el += g + x
                            if n90 is not None and i == n90: el90 = el
                        rows.append((chip, w, u, rep, f"{pg:g}{' spin' if pt=='spin' else ''}", f"{g:g}{' spin' if t=='spin' else ''}",
                                     kind, ok, lvl, prev_end, cold_lvl if kind != "cold->hot" else prev_cold_lvl, ms[0], share[0],
                                     share[1], share[2], st.median(share[:5]), n90, el90))
                        if ok and kind != "partial":
                            for i, x in enumerate(ms[:60]): fig.append([chip, w, u, rep, kind, f"{pg:g}{pt[0]}->{g:g}{t[0]}", i, f"{x:.4f}", f"{share[i]:.3f}"])
    L += ["## All switches", "",
          "| chip | workload | path | rep | from | to | kind | predecessor ok | hot level | prev last-50 | cold level | call 0 ms | share call 0 | call 1 | call 2 | median calls 0-4 | calls to 90 % | rebuilt ms to 90 % |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append("| " + " | ".join([r[0], r[1], r[2], str(r[3]), r[4], r[5], r[6], "yes" if r[7] else "no",
                                     f3(r[8]), f3(r[9]), f3(r[10]), f3(r[11]), f2(r[12]), f2(r[13]), f2(r[14]), f2(r[15]),
                                     "" if r[16] is None else str(r[16]), "" if r[17] is None else f"{r[17]:.0f}"]) + " |")
    # H2b verdict: hot->cold with a 33 ms (or >=16) cold cell and predecessor ok
    hc = [r for r in rows if r[6] == "hot->cold" and r[7]]
    L += ["", "## H2b verdict", "",
          f"Qualifying hot->cold switches (predecessor hot, cold cell gap >= 16 ms): {len(hc)}.", ""]
    L += ["| chip | workload | path | switches | share of penalty on call 0: median [min-max] | calls to 90 %: median [min-max] | rebuilt ms to 90 %: median |",
          "|---|---|---|---|---|---|---|"]
    verdict_bad = []
    for key in sorted({(r[0], r[1], r[2]) for r in hc}):
        rr = [r for r in hc if (r[0], r[1], r[2]) == key]
        sh = [r[12] for r in rr]; n9 = [r[16] for r in rr if r[16] is not None]; e9 = [r[17] for r in rr if r[17] is not None]
        if any(x >= 0.8 for x in sh): verdict_bad.append((key, max(sh)))
        L.append(f"| {key[0]} | {key[1]} | {key[2]} | {len(rr)} | {f2(st.median(sh))} [{f2(min(sh))}-{f2(max(sh))}] "
                 f"| {st.median(n9) if n9 else ''} [{min(n9) if n9 else ''}-{max(n9) if n9 else ''}] | {f'{st.median(e9):.0f}' if e9 else ''} |")
    exact = [r for r in hc if r[5] == "33"]
    ink_n90 = collections.defaultdict(list); ink_el = []; rec = collections.defaultdict(list)
    for r in hc:
        if r[1] == "ink" and r[16] is not None: ink_n90[r[5]].append(r[16]); ink_el.append(r[17])
    for r in rows:
        if r[1] == "ink" and r[6] == "cold->hot" and r[7] and r[5] == "0" and r[16] is not None:
            rec["NE-selected" if r[2] == "ne" else "CPU"].append(r[16])
    heat100 = collections.defaultdict(list)
    for r in rows:
        if r[1] == "heat s32" and r[2] == "ne" and r[6] == "hot->cold" and r[7] and r[5] == "100": heat100[r[0]].append(r[12])
    bad33 = [r for r in exact if r[12] >= 0.8]
    L += ["", "**Frozen rule applied as written (switches into the 33 ms sleep cell, predecessor hot):** " +
          "; ".join(f"{r[0]} {r[1]} {r[2]} rep {r[3]} from {r[4]}: call 0 {r[11]:.3f} ms = {r[12]:.2f} of the penalty, 90 % by call {r[16]}" for r in exact) + ".",
          "Workloads with no qualifying 33 ms switch (their 33 ms cell followed a cold cell in both repeats): " +
          ", ".join(f"{c} {w} {u}" for c, w, u in sorted({(r[0], r[1], r[2]) for r in hc} - {(r[0], r[1], r[2]) for r in exact})) + ".",
          "", "**Verdict (H2b, rule as frozen in the study design):** " +
          ("CONTRADICTED for " + ", ".join(f"{r[0]} {r[1]} {r[2]}" for r in bad33) if bad33 else
           "supported on every qualifying 33 ms switch (" + "; ".join(f"{r[0]} {r[1]} {r[2]} rep {r[3]}: call 0 {100*r[12]:.0f} %" for r in exact) +
           f"); 90 % reached by call {min(r[16] for r in exact if r[16] is not None)}-{max(r[16] for r in exact if r[16] is not None)}."
           " Untested at 33 ms for heat s32 (no qualifying switch).") +
          " 'Supported' means 'not explained solely by a first-call wake-up penalty'; it does not exclude other wake-up,"
          " frequency or polling effects (D5).",
          "", "**Outside the rule (report, do not hide):** on the 16 and 100 ms cells the onset is set by elapsed time more"
          " than by call count: ink reaches 90 % after " + ", ".join(f"{min(v)}-{max(v)} calls at {g} ms" for g, v in sorted(ink_n90.items(), key=lambda x: float(x[0])))
          + f", i.e. after roughly {min(ink_el):.0f}-{max(ink_el):.0f} ms of rebuilt elapsed time on every ink switch."
          + " Recovery (cold -> gap 0) takes " + "; ".join(f"{u} {min(v)}-{max(v)} calls" for u, v in sorted(rec.items()))
          + " on ink; a spinning caller recovers at once. heat s32 NE-selected after gap 0 -> 100 ms carries"
          + "".join(f" {c}: {min(v):.2f}-{max(v):.2f};" for c, v in sorted(heat100.items())) +
          " of its (small, ~1 ms) penalty on call 0. So the text may say the"
          " cost builds over the first 100-300 ms of low duty, measured on ink; for the smaller heat graph a single"
          " 100 ms gap is enough to pay most of it on the first call.", ""]
    ch = [r for r in rows if r[6] == "cold->hot" and r[7]]
    L += ["## Cold -> hot (recovery)", "",
          f"Qualifying cold->hot switches: {len(ch)}. Calls until the 5-call running median falls to <= 10 % of the penalty: "
          + "; ".join(f"{r[0]} {r[1]} {r[2]} {r[4]}->{r[5]}: {r[16]}" for r in ch) + ".", ""]
    write("step4_transitions.md", "\n".join(L) + "\n")
    write_csv("step4_fig3_transitions.csv", ["chip", "workload", "path", "rep", "kind", "switch", "call", "ms", "share_of_penalty"], fig)

# ---------------------------------------------------------------- step 5 + 8
def step5():
    L = ["# Steps 5 + 8: planned placement against cost (Table 4; H5 as an association)", "",
         "Generated by `netime/spe_steps.py 5`. Plan = MLComputePlan (the planner's anticipated device per operation and",
         "its estimated cost share, `cost_cpu`); it is an estimate, not observed execution (D10). Penalty = paced-grid",
         "minus b2b, ms per submission, NE-selected path, same session; ratio = paced / b2b. K variants, operations and",
         "calls are not independent samples (S5): no pooled correlation, no test. Within-chip ordering only.", "",
         "| chip | session | workload | K | ops NE / CPU / unplaced (total) | CPU op share | plan cost_cpu | b2b ms | paced ms | penalty ms | paced/b2b |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    csvrows = []; within = collections.defaultdict(list)
    sess = [(c, SEPT[c][0], SEPT[c][1], SEPT[c][2], SEPT[c][3]) for c in SEPT] + [(c, NOV[c][0], NOV[c][1], NOV[c][2], NOV[c][3]) for c in NOV]
    plans = {}
    for chip, short, s, bp, pp in sess:
        d = bench(bp); pl = placement(pp); plans[(chip, s)] = pl
        for w in ("ink", "heat s32", "heat s8", "grayscott s8"):
            for k in (1, 2, 4, 8):
                p = pl.get((w, k)); b, c = cell(d.get((w, k, "ne", "b2b"), [])), cell(d.get((w, k, "ne", "paced"), []))
                if not p or not (b and c): continue
                pen = c[0] - b[0] if b and c else None
                cs = "n/a (no estimate)" if p["cost_cpu"] == 0 and p["cost_ne"] == 0 else f2(p["cost_cpu"])
                L.append(f"| {chip} | {short} {s} | {w} | {k} | {p['ne']} / {p['cpu']} / {p['unplaced']} ({p['tot']}) | {f2(p['cpu']/p['tot'])} "
                         f"| {cs} | {f3(b[0]) if b else ''} | {f3(c[0]) if c else ''} | {f3(pen)} | {f2(c[0]/b[0]) if b and c else ''} |")
                csvrows.append([chip, f"{short} {s}", w, k, p["ne"], p["cpu"], p["unplaced"], p["tot"], f"{p['cpu']/p['tot']:.3f}",
                                p["cost_cpu"], f3(b[0]) if b else "", f3(c[0]) if c else "", f3(pen)])
                if pen is not None: within[(chip, s)].append((p["cpu"] / p["tot"], p["cost_cpu"], w, k, pen, c[0] / b[0]))
    L += ["", "## Within chip at fixed K: graphs ordered by the plan's CPU cost share", "",
          "Penalty in ms per submission at the same K, so graph size still differs (ink 136 ops, heat s32 100, grayscott 164,",
          "heat s8 28 at K = 1). 'monotone' = the penalty order follows the cost-share order. Descriptive only (S5).", ""]
    for key, v in within.items():
        if len({round(x[1], 3) for x in v}) < 2 and len({round(x[0], 3) for x in v}) < 2:
            L.append(f"- {key[0]} {key[1]}: planned CPU share does not vary (all {v[0][0]:.2f}); no within-chip contrast."); continue
        for k in (1, 2, 4, 8):
            g = sorted((x for x in v if x[3] == k), key=lambda x: (x[1], x[0]), reverse=True)
            if len(g) < 2: continue
            pens = [x[4] for x in g]; mono = all(pens[i] >= pens[i + 1] for i in range(len(pens) - 1))
            L.append(f"- {key[0]} {key[1]} K{k}: " + "; ".join(f"{w} cost {c:.2f} / ops {s_:.2f}: +{pn:.2f} ms (x{r:.1f})" for s_, c, w, _, pn, r in g)
                     + (f" -> {'monotone' if mono else 'NOT monotone'}." if len({round(x[1], 2) for x in g}) > 1 else " -> no cost-share contrast at this K."))
    L += ["", "M5 heat s8 is the one graph whose plan changes with K (CPU at K 1-2, NE at K 4-8). It is NOT evidence for H5",
          "(data-analysis review DA-10): the plan change is confounded with K, and at fixed K = 1-2 its absolute penalty is smaller",
          "than ink's although its planned CPU share is higher. H5 rests on the within-chip fixed-K absolute penalties",
          "above, i.e. on the A14 ink contrast. A12X plans every graph on the CPU (no cost estimate is reported there);",
          "its penalties are the largest in absolute terms, a between-chip observation only.", ""]
    # 11-22 fixed-gap per-call evidence (ink vs heat on A14; all-NE on A17 Pro)
    L += ["", "## Per-call evidence (fixed-gap 33 ms minus gap 0, NE-selected, K = 1)", ""]
    for chip, gp in GAPS.items():
        calls, _ = gapcells(gp); pl = plans[(chip, "11-22")]
        for w in ("ink", "heat s32"):
            g0 = st.median(repmeds(calls[(w, "ne", 0.0, "sleep")]).values()); s33 = st.median(repmeds(calls[(w, "ne", 33.0, "sleep")]).values())
            p = pl[(w, 1)]
            L.append(f"- {chip} {w}: plan {p['ne']} NE / {p['cpu']} CPU ops (cost_cpu {p['cost_cpu']:.2f}); 33 ms sleep {s33:.3f} - gap 0 {g0:.3f} = +{s33-g0:.2f} ms.")
    # A14 plan identical across sessions?
    a, b = plans[("A14", "09-21")], plans[("A14", "11-22")]
    diff = [k for k in a if (a[k]["ne"], a[k]["cpu"], a[k]["unplaced"], a[k]["cost_cpu"]) != (b[k]["ne"], b[k]["cpu"], b[k]["unplaced"], b[k]["cost_cpu"])]
    L += ["", f"**A14 plan, September vs November:** {'identical for all 16 graphs (op counts per device and cost_cpu)' if not diff else 'DIFFERS for ' + ', '.join(f'{w} K{k}' for w, k in diff)}.", ""]
    a17 = plans[("A17 Pro", "11-22")]
    L.append(f"**A17 Pro plan:** {'all 16 graphs wholly on the NE' if all(v['cpu'] == 0 and v['unplaced'] == 0 for v in a17.values()) else 'not all on the NE'}.")
    write("step5_8_placement.md", "\n".join(L) + "\n")
    write_csv("step5_8_table4.csv", ["chip", "session", "workload", "K", "ops_ne", "ops_cpu", "ops_unplaced", "ops_total", "cpu_op_share",
                                     "plan_cost_cpu", "b2b_ms", "paced_ms", "penalty_ms"], csvrows)

# ---------------------------------------------------------------- step 7
def step7():
    L = ["# Step 7: batching in two sessions (Fig. 6 data; D5, D11, G-C4)", "",
         "Generated by `netime/spe_steps.py 7`. Per-step cost = submission / K; median of repeat MEANS [min-max]. No cause",
         "is named for the session difference. The text must say 'the large September increase did not recur' and must",
         "not say 'a/K + b forbids' or 'regime change' (D11). The a/K + b fit residuals are reported as residuals only.", ""]
    series = [("A14", "09-21", SEPT["A14"][2], "ink", "ne"), ("A14", "11-22", NOV["A14"][2], "ink", "ne"),
              ("A17 Pro", "11-22", NOV["A17 Pro"][2], "ink", "ne"), ("A15", "09-19", SEPT["A15"][2], "ink", "ne"),
              ("A19 Pro", "09-19", SEPT["A19 Pro"][2], "ink", "ne"), ("M5", "09-19", SEPT["M5"][2], "heat s8", "ne"),
              ("M5", "09-19", SEPT["M5"][2], "ink", "ne")]
    L += ["paced / b2b (RE-20261129-1 P3) = the paced row's per-step cost over the b2b row's at the same K, K = 1 and K = 8.", "",
          "| chip | session | workload | mode | K=1 | K=2 | K=4 | K=8 | K=8 / K=1 per step | fit a, b (ms) | max |residual| / value | paced / b2b, K=1 / K=8 |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    fig = []
    for chip, s, path, w, u in series:
        d = bench(path); per_b = None
        for mode in ("b2b", "paced"):
            cs = {k: cell(d.get((w, k, u, mode), [])) for k in (1, 2, 4, 8)}
            if not all(cs.values()): continue
            per = {k: cs[k][0] / k for k in cs}
            ks = [1, 2, 4, 8]; ts = [cs[k][0] for k in ks]
            mk, mt = st.mean(ks), st.mean(ts); bb = sum((k - mk) * (t - mt) for k, t in zip(ks, ts)) / sum((k - mk) ** 2 for k in ks); aa = mt - bb * mk
            res = max(abs(t - aa - bb * k) / t for k, t in zip(ks, ts))
            pb = f"{per[1] / per_b[1]:.2f} / {per[8] / per_b[8]:.2f}" if mode == "paced" and per_b else ""
            if mode == "b2b": per_b = per
            L.append(f"| {chip} | {s} | {w} | {mode} | " + " | ".join(f"{per[k]:.3f} [{cs[k][1]/k:.3f}-{cs[k][2]/k:.3f}]" for k in ks)
                     + f" | {per[8]/per[1]:.2f} | {aa:.3f}, {bb:.3f} | {res:.2f} | {pb} |")
            for k in ks: fig.append([chip, s, w, u, mode, k, f"{per[k]:.4f}", f"{cs[k][1]/k:.4f}", f"{cs[k][2]/k:.4f}", cs[k][3]])
    pm5 = placement(SEPT["M5"][3])
    L += ["", "**M5 heat s8 plan change with K:** " + "; ".join(f"K{k}: {pm5[('heat s8', k)]['ne']} NE / {pm5[('heat s8', k)]['cpu']} CPU ops" for k in (1, 2, 4, 8)) + ".", "",
          "## What differed between the two A14 sessions (G-C4; no cause named)", "",
          "| item | September (09-21) | November (11-22) |", "|---|---|---|",
          "| iOS | 26.6.1 | 27.0.1 |",
          "| build | InkBench at 09-21 (manifest harness_commit_before/after) | gap-sweep build (gaps launch), standard cells after the sweep |",
          "| session order | full 16-model sweep: workload x K x path | 240 s ink NE warm-up, gap sweep (ink, heat; ne, cpu, metal), then the standard ink NE cells K 1-8 |",
          "| warm-up | 20 calls per condition | 240 s ink NE b2b, 20 calls per path; standard cells run LAST (20 calls each), session 17:13:18-17:32:39 UTC = 19 min incl. warm-up (start.txt, DONE.txt) |",
          "| run length per cell | 3 x 300 calls b2b, 2 x 10 s paced | 3 x 300 b2b, 2 x 10 s paced (same) |",
          "| power | plugged in (session README, written by hand; the harness did not log it) | unplugged, 100 -> 95 % (start.txt 'charging 1' = UIDevice batteryState raw 1 = unplugged; logged) |",
          "| plan | see step5_8_placement.md (A14 plan identity line) | same |", ""]
    for chip, s, path in (("A14", "09-21", SEPT["A14"][2]), ("A14", "11-22", NOV["A14"][2])):
        d = bench(path); hot = sum(t > 0 for (w, k, u, m), v in d.items() if w == "ink" and u == "ne" for _, t in v)
        tot = sum(1 for (w, k, u, m), v in d.items() if w == "ink" and u == "ne" for _ in v)
        L.append(f"- thermal, {chip} {s}: ink NE standard rows above nominal: {hot} of {tot}.")
    write("step7_batching.md", "\n".join(L) + "\n")
    write_csv("step7_fig6_batching.csv", ["chip", "session", "workload", "path", "mode", "K", "ms_per_step", "min", "max", "n"], fig)

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    for n, f in (("3", step3), ("3c", step3c), ("4", step4), ("5", step5), ("7", step7)):
        if which in (n, "all"): f()
