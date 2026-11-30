#!/usr/bin/env python3
"""Provenance manifest + coverage matrix for inklab/results (study plan step 1, design review).

usage: python3 netime/manifest.py            (from inklab/; writes results/manifest.csv and results/COVERAGE.md)

Two kinds of fields:
- HAND (the SESSIONS table below): taken from each folder's README on 2026-11-28; "not recorded" where the README
  does not say. Change a HAND field only together with its README.
- AUTO (read from the files every run): data files, rows, sha256, thermal states and battery range where the CSV
  has those columns, and the last commit that touched the harness before the session started and the first one
  after it (`harness_commit_before` / `_after`). Builds often carried uncommitted changes that were committed after
  the run (the 11-22 gap sweep and B3), so the build lies between the two; neither is proof of the exact source.

Protocol names (the study design "Protocols", never pooled):
  b2b          back to back, one repeat = loop wall time / calls (a MEAN per call)
  paced-grid   September "paced": one call every K/30 s on fixed deadlines t0 + i*period (catch-up after a late
               call), one repeat = busy time / calls (a MEAN); Android: the same rule in MainActivity
  fixed-gap    11-22 gap sweep: usleep(requested gap) after every call; every call logged; start times NOT logged
  deadline     B3 gaps2: 33.3 ms deadline that moves on a late call (no catch-up); start time, wait, thread and
               process CPU per call; real periods 33-38 ms (utility ~100)
  in-game      the game's own 30 Hz fluid clock inside a 60 Hz frame loop; per-frame CSV
  powermetrics Mac energy sampling, 1 s samples
"""
import csv, os, glob, hashlib, subprocess, collections, datetime

HERE = os.path.dirname(os.path.abspath(__file__)); INK = os.path.dirname(HERE); RES = os.path.join(INK, "results")

# folder -> HAND fields. date/time = local WIB as in the README; os = as recorded; stat = what one row holds.
S = lambda **k: k
SESSIONS = {
 "2026-09-13_battery_lpm_off": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="netime (Mac)",
    protocol="b2b", stat="median of 500 calls", power="battery, LPM off", warmup="not recorded", order="not recorded",
    thread="netime main thread", models="ink_step 128x256 j26 fp16/fp32, 256x512; Jacobi ladder j8-j26",
    role="archived Mac latencies (Mac archived in the SPE design)", caveat="old platform (MacBook Air M5)"),
 "2026-09-13_energy_paced_clean": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="energy (powermetrics)",
    protocol="powermetrics", stat="1 s samples", power="mains", warmup="-", order="-", thread="-", models="ink step",
    role="WITHDRAWN (superseded by 2026-09-19_energy_k8; idle ~1.13 W)", caveat="no README; superseded"),
 "2026-09-13_lowpower_battery": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="netime + trace harness + Python",
    protocol="b2b", stat="netime 500 calls; Python predict", power="battery, LPM ON", warmup="not recorded", order="not recorded",
    thread="netime main thread", models="ink_step 128x256 j26 fp16/fp32, 256x512", role="reference only (superseded)",
    caveat="Low Power Mode on"),
 "2026-09-15_splat_lag": S(device="Mac (NumPy)", chip="-", os="-", harness="trace/lag_check.py", protocol="offline",
    stat="PSNR per frame", power="-", warmup="-", order="-", thread="-", models="ink step, recorded game seed 12345",
    role="perceptual cost of K-step batching (offline)", caveat=""),
 "2026-09-15_unroll_prelim": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="netime", protocol="b2b; paced-grid",
    stat="300 calls b2b; ~10 s paced", power="battery, LPM off", warmup="not recorded", order="not recorded", thread="netime main thread",
    models="ink_unroll u1-u8", role="SUPERSEDED (simulator running in background)", caveat="preliminary"),
 "2026-09-15_unroll_validated": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="netime", protocol="b2b; paced-grid",
    stat="median of 3 repeat means (500 calls b2b; ~15 s paced)", power="AC, LPM off, quiet machine", warmup="not recorded",
    order="K ascending", thread="netime main thread", models="ink_unroll u1-u8", role="archived Mac K sweep", caveat="old platform"),
 "2026-09-19_energy_k8": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="energy/measure_k.sh (powermetrics)",
    protocol="powermetrics", stat="median of 1 s samples after 8 trimmed", power="mains, quiet", warmup="first 8 samples dropped",
    order="idle, metal k1/k8, ne k1/k8, cpu k1", thread="usleep pacing", models="ink unroll K=1, 8", role="archived Mac energy",
    caveat="first_run_noisy/ kept, not used"),
 "2026-09-19_generality": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="netime/sweep.sh + metalsweep.sh",
    protocol="b2b; paced-grid", stat="repeat means (3x300 b2b; 3x~15 s paced NE; 2x~10 s paced cpu/gpu)", power="battery, LPM off",
    warmup="20 calls", order="workload x K x path", thread="netime main thread", models="ink, heat s32, heat s8, grayscott s8 x K 1-8",
    role="archived Mac generality + cost model", caveat="old platform"),
 "2026-09-19_ipad_mini_A15": S(device="ipadmini", chip="Apple A15", os="iPadOS 26.7", harness="InkBench (iOS)", protocol="b2b; paced-grid",
    stat="repeat means (3x300 b2b; 2x10 s paced)", power="plugged in", warmup="20 calls per condition", order="workload x K x path",
    thread="bench Thread, default QoS", models="16 models (4 workloads x K 1,2,4,8); placement 2026-09-24",
    role="H1 cadence table; placement ladder", caveat="CSV device id unquoted (costmodel.py rejoins)"),
 "2026-09-19_ipadpro_A12X": S(device="ipadpro", chip="Apple A12X", os="iPadOS 26.7", harness="InkBench (iOS)", protocol="b2b; paced-grid",
    stat="repeat means (3x300 b2b; 2x10 s paced)", power="plugged in", warmup="20 calls per condition", order="workload x K x path",
    thread="bench Thread, default QoS", models="16 models; placement 2026-10-04: planned on the CPU",
    role="H1 table, labelled CPU execution (NE-selected rows ran on the CPU)", caveat="NE rows are CPU execution (D10)"),
 "2026-09-19_iphone17pro_A19": S(device="ip17pm", chip="Apple A19 Pro", os="iOS 26.6.2", harness="InkBench (iOS)", protocol="b2b; paced-grid",
    stat="repeat means (3x300 b2b; 2x10 s paced)", power="plugged in", warmup="20 calls per condition", order="workload x K x path",
    thread="bench Thread, default QoS", models="16 models, all on the NE", role="H1 cadence table; placement ladder",
    caveat="thermal fair on every row; borrowed phone"),
 "2026-09-19_placement": S(device="M5 Air", chip="Apple M5", os="macOS not recorded", harness="netime/placement.swift", protocol="placement",
    stat="MLComputePlan", power="-", warmup="-", order="-", thread="-", models="16 models", role="placement ladder (Mac, archived)", caveat=""),
 "2026-09-20_galaxyA56_exynos1580": S(device="a56", chip="Exynos 1580", os="Android 15", harness="InkBench (Android)", protocol="b2b; paced-grid",
    stat="median of 3 repeat means", power="charging over USB", warmup="not recorded", order="K x backend", thread="bench thread",
    models="ink (TFLite) K 1-8; GLES", role="Android: NNAPI fell back to CPU; GLES fixed cost",
    caveat="other apps live; first CSV needed a locale repair; borrowed device"),
 "2026-09-21_iphone12_A14": S(device="ip12", chip="Apple A14", os="iOS 26.6.1", harness="InkBench (iOS) + game", protocol="b2b; paced-grid; in-game",
    stat="repeat means (3x300 b2b; 2x10 s paced); game per frame", power="plugged in", warmup="20 calls per condition",
    order="workload x K x path", thread="bench Thread, default QoS; game render thread (sync) / queue (npua)",
    models="16 models (ink plans 22/136 ops on the CPU); game backends off/gpu/npu/npu4/npua",
    role="H1 table; September A14 batching (b2b reversal, withdrawn explanation); in-game RQ5",
    caveat="npua played 09-22 after the blackout feature; game played by hand"),
 "2026-09-21_tabS7plus_SD865plus": S(device="s7+", chip="Snapdragon 865+", os="Android 13", harness="InkBench (Android)", protocol="b2b; paced-grid",
    stat="median of 3 repeat means", power="charging; Wi-Fi adb", warmup="not recorded", order="K x backend", thread="bench thread",
    models="ink, heat s8, grayscott s8 at K 1, 8", role="SUPERSEDED by 2026-09-24 (quick passes, placement only)", caveat="quick passes"),
 "2026-09-22_pocox6pro_D8300": S(device="x6p", chip="Dimensity 8300", os="Android 16 (HyperOS 3)", harness="InkBench (Android)",
    protocol="b2b; paced-grid", stat="median of 3 repeat means", power="52% charging, then unplugged", warmup="not recorded",
    order="workload x K x backend", thread="bench thread", models="ink, heat s32 K 1-8; heat s8 K 1-2", role="POCO NNAPI reaches the NPU",
    caveat="partial session; pre-reset 11-11"),
 "2026-09-24_ipadmini_A15_game": S(device="ipadmini", chip="Apple A15", os="iPadOS 26.7", harness="game autoplay", protocol="in-game",
    stat="per frame", power="not recorded", warmup="-", order="off, gpu, npu, npu4, npua x 2 rounds", thread="render thread / queue",
    models="game backends", role="in-game RQ5 (A15, whole graph on NE)", caveat="iPhone app in compatibility mode on iPad"),
 "2026-09-24_pocox6pro_D8300": S(device="x6p", chip="Dimensity 8300", os="Android 16 (HyperOS 3)", harness="InkBench (Android)",
    protocol="b2b; paced-grid", stat="median of 3 repeat means", power="unplugged 95-88%", warmup="not recorded",
    order="workload x K x backend", thread="bench thread", models="heat s8, grayscott s8 K 1-8", role="POCO sweep, second session",
    caveat="brightness changed by hand mid-run; pre-reset 11-11"),
 "2026-09-24_tabS7plus_SD865plus": S(device="s7+", chip="Snapdragon 865+", os="Android 13", harness="InkBench (Android)",
    protocol="b2b; paced-grid", stat="median of 3 repeat means", power="unplugged 72-50%", warmup="not recorded",
    order="workload x K x backend", thread="bench thread", models="ink, heat s32, heat s8, grayscott s8 K 1-8", role="Tab S7+ full sweep",
    caveat=""),
 "2026-09-30_pocox6pro_D8300_checks": S(device="x6p", chip="Dimensity 8300", os="Android 16 (HyperOS 3)", harness="InkBench (Android) CHECK/DUMP",
    protocol="b2b; paced-grid; output checks", stat="median of 3 repeat means; max/RMS error vs fp32", power="see README",
    warmup="not recorded", order="see README", thread="bench thread", models="ink, ink_i32, *_ec, padtest",
    role="H6a-c correctness: MIRROR_PAD, gather faults", caveat="pre-reset 11-11"),
 "2026-10-02_pocox6pro_D8300_clean": S(device="x6p", chip="Dimensity 8300", os="Android 16 (HyperOS 3)", harness="InkBench (Android) CHECK/DUMP",
    protocol="b2b; paced-grid; output checks", stat="median of 3 repeat means; error vs fp32", power="see README", warmup="not recorded",
    order="see README", thread="bench thread", models="*_ec stencils, gathertest, ink_i32_ec_fs", role="H6 repair + clean stencil rows",
    caveat="pre-reset 11-11"),
 "2026-10-03_tabS7plus_SD865plus_ec": S(device="s7+", chip="Snapdragon 865+", os="Android 13", harness="InkBench (Android) CHECK/DUMP",
    protocol="b2b; paced-grid; output checks", stat="median of 3 repeat means; error vs fp32", power="unplugged 99%",
    warmup="not recorded", order="see README", thread="bench thread", models="*_ec stencils, ink_i32_ec_fs",
    role="H6 control device (Qualcomm)", caveat="thermal light in the last 23 rows; airplane mode off"),
 "2026-11-16_litert_fidelity": S(device="M5 Pro", chip="-", os="-", harness="trace/tflite_graph.py (TFLite CPU fp32)", protocol="offline",
    stat="max abs error after 8 steps", power="-", warmup="-", order="-", thread="-", models="ink 8, ink --int-index --edge-concat --fp16-safe",
    role="graph fidelity vs NumPy", caveat=""),
 "2026-11-17_reanalysis": S(device="-", chip="-", os="-", harness="device/game_frames.py, netime/bootstrap_ci.py", protocol="offline",
    stat="see README", power="-", warmup="-", order="-", thread="-", models="-", role="async delivered steps; bootstrap a/b (PMC revision)",
    caveat="bootstrap over repeats within one session (S2: no bootstrap over blocks in SPE)"),
 "2026-11-22_gapsweep_A14_A17Pro/iPhone13,2_A14": S(device="ip12", chip="Apple A14", os="iOS 27.0.1", harness="InkBench gaps (iOS)",
    protocol="fixed-gap; b2b; paced-grid", stat="per call (gap cells); repeat means (standard cells)", power="charger, 95-100%",
    warmup="240 s ink NE b2b, then 20 calls per path", order="gap order shuffled per repeat (seed 0x5EED0B1)",
    thread="bench Thread, default QoS", models="ink u1, heat s32 u1 (ne, cpu, metal); ink u1-u8 standard cells",
    role="H1, H2a, H2b, H3 (spin); second A14 session of the standard cells", caveat="ink NE cells partly thermal fair"),
 "2026-11-22_gapsweep_A14_A17Pro/iPhone16,1_A17Pro": S(device="ip15p", chip="Apple A17 Pro", os="iOS 27.2.1", harness="InkBench gaps (iOS)",
    protocol="fixed-gap; b2b; paced-grid", stat="per call (gap cells); repeat means (standard cells)", power="charger, 75-80% (80% limit)",
    warmup="240 s ink NE b2b, then 20 calls per path", order="gap order shuffled per repeat (seed 0x5EED0B1)",
    thread="bench Thread, default QoS", models="ink u1, heat s32 u1 (ne, cpu, metal); ink u1-u8 standard cells",
    role="H1, H2a, H2b, H3 on a wholly-NE chip", caveat="ink NE gap-0 cell unsettled; ink NE and part of ink CPU thermal fair"),
 "2026-11-22_b3_callercontext_A14": S(device="ip12", chip="Apple A14", os="iOS 27.0.1", harness="InkBench gaps2 (iOS)", protocol="deadline; b2b",
    stat="per call", power="charger, 95%", warmup="10 s paced per path; 60 unlogged calls per cell",
    order="path and cell order shuffled per block (seed 0xB3B30000 + 7919 b)", thread="8 caller contexts (see README)",
    models="ink u1 (ne, cpu), heat s32 u1 (ne)", role="H3, H4 (B3); replication of the penalty (session 3 on the A14)",
    caveat="heat NE b2b unsettled after sleep cells; real periods 33-38 ms"),
 "2026-11-28_b4_callercontext_A17Pro": S(device="ip15p", chip="Apple A17 Pro", os="iOS 27.2.1", harness="InkBench gaps2 (iOS)",
    protocol="deadline; b2b", stat="per call", power="UNPLUGGED, 80% (user's decision; B3 plan said charger)",
    warmup="untimed gaps2 quick launch 07:45 + 10 s paced per path; 60 unlogged calls per cell",
    order="path and cell order shuffled per block (same seeds as B3)", thread="8 caller contexts (as B3)",
    models="ink u1 (ne, cpu), heat s32 u1 (ne); all on the NE", role="B4: the confirmatory run (frozen predictions)",
    caveat="harness with code review fixes (timed path unchanged); unplugged"),
}

HARNESS_DIR = {"Android": "android", "game": "../main.swift", "energy": "energy", "trace": "trace", "device": "device",
               "netime": "netime", "InkBench": "ios"}   # first match wins: "InkBench (Android)" -> android

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:12]

def session_start(folder, files):
    """Earliest unix time in a file name (InkBench names files *_<unix>.csv), else the folder date at 00:00 WIB."""
    ts = []
    for f in files:
        for part in os.path.basename(f).replace(".", "_").split("_"):
            if part.isdigit() and len(part) == 10: ts.append(int(part))
    if ts: return min(ts)
    d = datetime.datetime.strptime(folder[:10], "%Y-%m-%d").replace(tzinfo=datetime.timezone(datetime.timedelta(hours=7)))
    return int(d.timestamp()) + 86400   # end of that day: the commit before the day's end

def harness_commit(harness, t):
    """(last commit touching the harness before t, first one after t): the build lies between the two."""
    for key, sub in HARNESS_DIR.items():
        if key in harness:
            path = os.path.normpath(os.path.join(INK, sub))
            g = lambda *a: subprocess.run(["git", "-C", INK, "log", *a, "--format=%h %cs", "--", path],
                                          capture_output=True, text=True).stdout.strip().splitlines()
            before = g("-1", f"--before={t}"); after = g(f"--after={t}", "--reverse")
            return (before[0] if before else "none"), (after[0] if after else "none")
    return "-", "-"

def fix_row(hdr, row):
    """Two known CSV faults: an unquoted Apple model id ("iPad14,1" split in two) and Android ms written with a
    comma decimal separator before the 2026-09-20 locale fix ("60,2586" split in two)."""
    if len(row) != len(hdr) + 1: return row
    if row[0][:4] in ("iPad", "iPho") and row[1].isdigit(): return [row[0] + "," + row[1]] + row[2:]
    if "ms_per_submission" in hdr:
        i = hdr.index("ms_per_submission"); return row[:i] + [row[i] + "." + row[i + 1]] + row[i + 2:]
    return row

def read_rows(p):
    with open(p, newline="") as f:
        r = csv.reader(f); hdr = next(r, [])
        return hdr, [dict(zip(hdr, fix_row(hdr, x))) for x in r]

def csv_facts(p):
    try: hdr, rows = read_rows(p)
    except Exception: return None
    facts = {"rows": len(rows), "cols": hdr}
    if "thermal" in hdr:
        c = collections.Counter(x.get("thermal") for x in rows)
        facts["thermal"] = " ".join(f"{k}:{v}" for k, v in sorted(c.items(), key=lambda kv: str(kv[0])))
    for name in ("battery", "battery_c"):
        if name in hdr:
            v = [float(x[name]) for x in rows if (x.get(name) or "").replace(".", "").isdigit()]
            if v: facts[name] = f"{min(v):g}-{max(v):g}"
    return facts

def main():
    out = []
    for folder, h in SESSIONS.items():
        d = os.path.join(RES, folder)
        files = sorted(f for f in glob.glob(os.path.join(d, "**", "*"), recursive=True)
                       if os.path.isfile(f) and f.endswith((".csv", ".tsv")))
        allfiles = [f for f in glob.glob(os.path.join(d, "**", "*"), recursive=True) if os.path.isfile(f)]
        therm, batt, rows, listing = set(), set(), 0, []
        for f in files:
            fx = csv_facts(f)
            if not fx: continue
            rows += fx["rows"]
            if "thermal" in fx: therm.add(fx["thermal"])
            for k in ("battery", "battery_c"):
                if k in fx: batt.add(("%" if k == "battery" else "C ") + fx[k])
            listing.append(f"{os.path.relpath(f, d)}({fx['rows']};{sha(f)})")
        t = session_start(folder, files)
        hb, ha = harness_commit(h["harness"], t)
        out.append({"session": folder, **h, "files_total": len(allfiles), "data_files": len(listing), "data_rows": rows,
                    "thermal_auto": " | ".join(sorted(therm)) or "no column", "battery_auto": " | ".join(sorted(batt)) or "no column",
                    "harness_commit_before": hb, "harness_commit_after": ha, "data": " ".join(listing)})
    cols = ["session", "device", "chip", "os", "harness", "harness_commit_before", "harness_commit_after", "protocol", "stat", "warmup", "order", "thread",
            "power", "thermal_auto", "battery_auto", "models", "role", "caveat", "files_total", "data_files", "data_rows", "data"]
    with open(os.path.join(RES, "manifest.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(out)
    missing = sorted(set(x for x in os.listdir(RES) if os.path.isdir(os.path.join(RES, x))) -
                     {k.split("/")[0] for k in SESSIONS})
    coverage(missing)
    print(f"manifest.csv: {len(out)} sessions; folders without a manifest row: {missing or 'none'}")

def coverage(missing):
    """Workload x device x session x protocol, from the timing CSVs (not from the READMEs)."""
    cell = collections.defaultdict(set)    # (workload, path) -> {(session label, protocol, Ks)}
    def short(w):
        w = w.split("_")
        return {"ink": "ink", "heat": "heat " + next((x for x in w if x.startswith("s") and x[1:].isdigit()), ""),
                "grayscott": "grayscott s8", "padtest": "padtest", "gathertest": "gathertest"}.get(w[0], w[0])
    for folder, h in SESSIONS.items():
        lab = f"{h['device']} {folder[5:10]}"
        ks = collections.defaultdict(set)      # pooled over the session's files
        for f in glob.glob(os.path.join(RES, folder, "**", "*.csv"), recursive=True):
            b = os.path.basename(f)
            try: _, rows = read_rows(f)
            except Exception: continue
            if not rows or "workload" not in rows[0]: continue
            for r in rows:
                if b.startswith("gaps2_"): proto = "deadline (B3)"
                elif b.startswith("gaps_"): proto = "fixed-gap"
                else: proto = {"b2b": "b2b", "paced": "paced-grid"}.get(r.get("mode", ""), r.get("mode", "?"))
                ks[(short(r["workload"]), r.get("units", "?"), proto)].add(r.get("K", "1"))
        for (w, u, p), k in ks.items():
            cell[(w, u)].add((lab, p, ",".join(sorted(k, key=lambda x: int(x) if x.isdigit() else 99))))
        for f in glob.glob(os.path.join(RES, folder, "**", "perf_*.csv"), recursive=True):
            be = os.path.basename(f).rsplit("_", 1)[-1][:-4]
            cell[("ink (game)", be)].add((lab, "in-game", "-"))
    with open(os.path.join(RES, "COVERAGE.md"), "w") as o:
        o.write("# Coverage matrix (generated by netime/manifest.py from the timing CSVs; do not edit)\n\n")
        o.write("Rows: workload x path (Core ML units: ne = cpuAndNeuralEngine requested, cpu, gpu; metal = standalone Metal "
                "wall, metal-exec = its GPU execution; Android backends by name). Cells: session (device short name, "
                "MM-DD), protocol, K values. Protocols are defined in manifest.py and the study design and are never pooled. "
                "Placement CSVs, output checks and energy files are listed in manifest.csv, not here.\n\n")
        o.write("| workload | path | sessions (protocol: K) |\n|---|---|---|\n")
        for (w, u) in sorted(cell):
            by = collections.defaultdict(list)
            for lab, p, k in sorted(cell[(w, u)]): by[lab].append(f"{p}: {k}" if k != "-" else p)
            o.write(f"| {w} | {u} | " + "; ".join(f"{lab} ({', '.join(v)})" for lab, v in sorted(by.items())) + " |\n")
        if missing: o.write(f"\nFolders without a manifest row: {', '.join(missing)}\n")

if __name__ == "__main__":
    main()
