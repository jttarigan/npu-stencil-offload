"""study plan step 10 (design review D11/D12/D13/G-M1): Android "looked fine / was wrong" table (Table 5),
H6a/H6b/H6c evidence, reference independence, Fig. 7 data, developer-decision input.

Everything is rebuilt from the raw files under inklab/results (bench CSVs, check.txt, placement.txt, skipped.txt,
dump/*/{meta.txt,in*.f32,want*.f32,got*.f32}). The only values not read from a raw file are marked "README" in the
output. Optional: if the git-ignored raw logcats under inklab/android/results/ exist, the NNAPI device-compile lines
for the gather probe are read from them (marked "raw logcat").

  inklab/.venv-tf/bin/python -I step10_android.py        (needs numpy; writes next to this file)
"""
import csv, glob, math, os, re, statistics as st, sys
import collections
from collections import defaultdict, OrderedDict
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
INK = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
RES = os.path.join(INK, "results")
RAWLOG = os.path.join(INK, "android", "results")
SRC_MAIN = os.path.join(INK, "android", "app", "src", "main", "kotlin", "org", "inklab", "bench", "MainActivity.kt")
SRC_STEP = os.path.join(INK, "android", "app", "src", "main", "kotlin", "org", "inklab", "bench", "LiteRtStep.kt")
H, W = 256, 128

# ---------------------------------------------------------------- analysis parameters (stated, not data)
TOL = 0.01          # verdict tolerance: max |err| <= 1 % of the fp32 reference output's range, and no non-finite value
TOL_SENS = (0.005, 0.02, 0.05)   # sensitivity of the verdicts to the tolerance
FP16_HALF_ULP = 2.0 ** -15       # half the fp16 spacing for |v| in [0.0625, 0.125): inputs are uniform in (-0.1, 0.1)
BAND = 4                          # border band used by android/dump_check.py (kept for comparison)

# ---------------------------------------------------------------- sessions (configuration: folders and labels only)
S = [
    # device, chip, date, folder (under results), run label, notes
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-22", "2026-09-22_pocox6pro_D8300", "-", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-24", "2026-09-24_pocox6pro_D8300", "-", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-30", "2026-09-30_pocox6pro_D8300_checks/1_ink", "r1", "warm phone 35.7-40.7 C (README)"),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-30", "2026-09-30_pocox6pro_D8300_checks/2_ink_i32", "r2", "warm phone 40.4-41.0 C (README)"),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-30", "2026-09-30_pocox6pro_D8300_checks/3_stencils", "r3", "warm phone 39.1-41.0 C (README)"),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-30", "2026-09-30_pocox6pro_D8300_checks/4_padtest_dump", "r4", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "09-30", "2026-09-30_pocox6pro_D8300_checks/5_stencils_edgeconcat", "r5", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "10-02", "2026-10-02_pocox6pro_D8300_clean/1_stencils_ec", "r1", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "10-02", "2026-10-02_pocox6pro_D8300_clean/2_gathertest", "r2", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "10-02", "2026-10-02_pocox6pro_D8300_clean/3_ink_fixed", "r3", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "10-02", "2026-10-02_pocox6pro_D8300_clean/4_gpu_delegate/k1", "r4", ""),
    ("POCO X6 Pro", "Dimensity 8300 (MT6897)", "10-02", "2026-10-02_pocox6pro_D8300_clean/4_gpu_delegate/k248", "r4b", ""),
    ("Tab S7+", "Snapdragon 865+ (SM8250)", "09-24", "2026-09-24_tabS7plus_SD865plus", "-", ""),
    ("Tab S7+", "Snapdragon 865+ (SM8250)", "10-03", "2026-10-03_tabS7plus_SD865plus_ec/1_sweep_ec", "r1", ""),
    ("Tab S7+", "Snapdragon 865+ (SM8250)", "10-03", "2026-10-03_tabS7plus_SD865plus_ec/2_ink_k1_fp16_fp32", "r2",
     "TIMINGS INVALID: three concurrent benches in one process (README gotcha); outputs deterministic"),
    ("Galaxy A56", "Exynos 1580 (s5e8855)", "09-20", "2026-09-20_galaxyA56_exynos1580", "-",
     "charging over USB, other apps live, reduced protocol (README)"),
]
TIMING_INVALID = {("Tab S7+", "10-03", "r2")}   # README (2026-10-03 run 2 gotcha)

# ---------------------------------------------------------------- parsers
def bench_rows(folder):
    """{(workload, K, units, mode): [ms per submission, ...]} from every bench*.csv; rejoins comma decimals (A56 bug)."""
    out, fixed = defaultdict(list), 0
    for f in sorted(glob.glob(os.path.join(RES, folder, "bench*.csv"))):
        for i, line in enumerate(open(f)):
            p = line.strip().split(",")
            if i == 0 or len(p) < 10:
                continue
            if len(p) == 11:                    # "60,2586" written by a comma-decimal locale (fixed 2026-09-20)
                p = p[:7] + [p[7] + "." + p[8]] + p[9:]; fixed += 1
            out[(p[2], int(p[3]), p[4], p[5])].append(float(p[7]))
    return out, fixed

CHK = re.compile(r"CHECK (\S+) K=(\d+) (\S+) out(\d+) n=(\d+) range=(\S+) maxabs=(\S+) rms=(\S+) "
                 r"max_of_range=(\S+) rms_of_range=(\S+) nonfinite=(\d+)")

def checks(folder):
    """{(workload, K, backend): {out: dict}}; duplicate identical lines collapse; conflicting duplicates are reported."""
    out, dup, conflict = defaultdict(dict), 0, []
    p = os.path.join(RES, folder, "check.txt")
    if not os.path.exists(p):
        return out, dup, conflict
    for line in open(p):
        m = CHK.search(line)
        if not m:
            continue
        wl, k, be, o = m.group(1), int(m.group(2)), m.group(3), int(m.group(4))
        d = dict(n=int(m.group(5)), range=float(m.group(6)), maxabs=float(m.group(7)), rms=float(m.group(8)),
                 max_of_range=float(m.group(9)), rms_of_range=float(m.group(10)), nonfinite=int(m.group(11)))
        if o in out[(wl, k, be)]:
            dup += 1
            if out[(wl, k, be)][o] != d:
                conflict.append((wl, k, be, o))
            continue
        out[(wl, k, be)][o] = d
    return out, dup, conflict

REP = re.compile(r"Replacing (\d+) out of (\d+) node\(s\) with delegate \((\w+)\) node, yielding (\d+) partitions")
BEG = re.compile(r"PLACEMENT-BEGIN (\S+) K=(\d+) (\S+)")
DELEGATE = {"nnapi": "TfLiteNnapiDelegate", "nnapi-fp32": "TfLiteNnapiDelegate", "litert-gpu": "TfLiteGpuDelegateV2",
            "litert-cpu": "TfLiteXNNPackDelegate"}

def placement(folder):
    """{(wl, K, backend): (claimed, total, partitions) or None, plus the check reference's XNNPACK line}.
    The backend's own line is the FIRST 'Replacing' line after its PLACEMENT-BEGIN (interpreter creation); the next
    XNNPACK line in the same segment is the CHECK reference interpreter (litert-cpu)."""
    own, ref = {}, {}
    files = sorted(glob.glob(os.path.join(RES, folder, "placement*.txt")))
    for f in files:
        tag, seen = None, 0
        for line in open(f, errors="replace"):
            b = BEG.search(line)
            if b:
                tag, seen = (b.group(1), int(b.group(2)), b.group(3)), 0
                own.setdefault(tag, "none")
                continue
            r = REP.search(line)
            if r and tag:
                seen += 1
                v = (int(r.group(1)), int(r.group(2)), int(r.group(4)), r.group(3))
                if seen == 1 and own.get(tag) == "none" and v[3] == DELEGATE.get(tag[2]):
                    own[tag] = v
                elif seen == 2 and tag[2] != "litert-cpu" and v[3] == "TfLiteXNNPackDelegate":
                    ref.setdefault(tag, v)
    return own, ref

SKP = re.compile(r"(SKIP|FAIL) (\S+) K=(\d+) (\S+?): (.*)")

def skipped(folder):
    out = {}
    for p in [os.path.join(RES, folder, "skipped.txt")] + sorted(glob.glob(os.path.join(RES, folder, "placement*.txt"))):
        if not os.path.exists(p):
            continue
        for line in open(p, errors="replace"):
            m = SKP.search(line)
            if m and ("InkBench" in line or line.startswith(m.group(1))):
                out.setdefault((m.group(2), int(m.group(3)), m.group(4)), m.group(1) + ": " + m.group(5).strip()[:110])
    return out

def harness_constants():
    s = open(SRC_MAIN).read(); t = open(SRC_STEP).read()
    warm = int(re.search(r"repeat\((\d+)\) \{ runner.first\(\) \}\n\s+for \(rep", s).group(1))
    b2b = int(re.search(r"repeat\((\d+)\) \{ runner.first\(\) \}\n\s+val ms", s).group(1))
    paced = int(re.search(r"val calls = (\d+) / k", s).group(1))
    reps = int(re.search(r"for \(rep in 1\.\.(\d+)\)", s).group(1))
    seed = re.search(r"java.util.Random\((\d+)\)", t).group(1)
    return dict(warm=warm, b2b=b2b, paced=paced, reps=reps, seed=seed)

# ---------------------------------------------------------------- dumps
def load_dump(d):
    meta = OrderedDict()
    for line in open(os.path.join(d, "meta.txt")):
        k, name, shape = line.split()
        meta[k] = (name, tuple(int(s) for s in shape.split("x")))
    rd = lambda f, k: np.fromfile(os.path.join(d, f), "<f4").reshape(meta[k][1])
    ins = {meta[k][0].split("serving_default_")[1].split(":")[0]: rd(k + ".f32", k) for k in meta if k.startswith("in")}
    outs = OrderedDict((k, (rd("want" + k[3:] + ".f32", k), rd("got" + k[3:] + ".f32", k)))
                       for k in meta if k.startswith("out") and os.path.exists(os.path.join(d, "got" + k[3:] + ".f32")))
    return meta, ins, outs

def pad(x, mode):
    return np.pad(x, ((1, 1), (1, 1), (0, 0)), mode=mode)

def stencil(name, S_, field, src, mode):
    """NumPy model of tflite_graph.py's stencil_program, written from the operator definitions (not from the device)."""
    ALPHA, DU, DV, F, KILL = 0.2, 0.16, 0.08, 0.035, 0.065
    x = field[0].astype(np.float32)
    for s in range(src.shape[0]):
        x = x + src[s]
        for _ in range(S_):
            p = pad(x, mode)
            lap = p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] - 4 * x
            if name == "heat":
                x = x + np.float32(ALPHA) * lap
            else:
                u, v = x[..., 0], x[..., 1]; uvv = u * v * v
                x = np.stack([u + DU * lap[..., 0] - uvv + F * (1 - u), v + DV * lap[..., 1] + uvv - (F + KILL) * v],
                             -1).astype(np.float32)
    return x[None]

def gather_ref(vel, x1, x2, x3):
    """NumPy model of tflite_graph.py's gather_program (int32 index of the lower-left corner, +-4-cell back-trace)."""
    GSHIFT = np.float32(40.0)
    ys, xs = np.mgrid[0:H, 0:W]
    PX = (xs + 0.5).astype(np.float32)[None, ..., None]; PY = (ys + 0.5).astype(np.float32)[None, ..., None]
    bx = PX - vel[..., 0:1] * GSHIFT; by = PY - vel[..., 1:2] * GSHIFT
    x0 = np.clip(np.floor(bx - np.float32(0.5)), 0, W - 1).astype(np.float32)
    y0 = np.clip(np.floor(by - np.float32(0.5)), 0, H - 1).astype(np.float32)
    ii = (y0.astype(np.int64) * W + x0.astype(np.int64)).reshape(H * W)
    gc = (np.clip(ys - 3, 0, H - 1) * W + np.clip(xs - 5, 0, W - 1)).reshape(H * W)
    g = lambda x, idx: x.reshape(H * W, -1)[idx].reshape(1, H, W, -1)
    return OrderedDict([("y0", (y0, None, None)), ("x0", (x0, None, None)), ("gather 1-ch", (g(x1, ii), x1, ii)),
                        ("gather 2-ch", (g(x2, ii), x2, ii)), ("gather 3-ch", (g(x3, ii), x3, ii)),
                        ("gather 3-ch const idx", (g(x3, gc), x3, gc))])

def f16(a):
    return a.astype(np.float16).astype(np.float32)

def dist_to_edge(h, w):
    yy, xx = np.mgrid[0:h, 0:w]
    return np.minimum(np.minimum(yy, h - 1 - yy), np.minimum(xx, w - 1 - xx))

# ---------------------------------------------------------------- formatting
def g3(x):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return ""
    if x == 0:
        return "0"
    a = abs(x)
    return f"{x:.3g}" if (a < 1e-3 or a >= 1e4) else f"{x:.4g}" if a < 1 else f"{x:.3f}"

def med(v):
    return (st.median(v), min(v), max(v), len(v)) if v else None

def cell(c):
    return f"{c[0]:.3f} [{c[1]:.3f}-{c[2]:.3f}]" if c else "-"

WLNAME = {"padtest": "padtest (1 op: MIRROR_PAD SYMMETRIC)", "gathertest": "gathertest (index chain + 4 GATHER)"}

def family(wl):
    return wl.split("_")[0] if not wl.startswith(("heat", "grayscott")) else "_".join(wl.split("_")[:2])

def variant(wl):
    if wl in ("padtest", "gathertest"):
        return "probe"
    v = []
    if "_i32" in wl: v.append("int32 index")
    if "_ec" in wl: v.append("edge-concat pad")
    if "_fs" in wl: v.append("fp16-safe vort.")
    return ", ".join(v) if v else "MIRROR_PAD graph" + (", float index" if wl.startswith("ink") else "")

# ---------------------------------------------------------------- collect
def collect():
    hc = harness_constants()
    rows, notes = [], []
    for dev, chip, date, folder, run, note in S:
        b, fixed = bench_rows(folder)
        if fixed:
            notes.append(f"{dev} {date}: {fixed} CSV rows rejoined (comma decimal separator, README bug note)")
        c, dup, conflict = checks(folder)
        if dup:
            notes.append(f"{dev} {date} {run}: {dup} duplicate CHECK lines collapsed (identical: {not conflict})")
        own, ref = placement(folder)
        sk = skipped(folder)
        conds = set((w, k, u) for (w, k, u, m) in b) | set(c) | set(own) | set(sk)
        for (w, k, u) in sorted(conds):
            pv = own.get((w, k, u))
            rows.append(dict(dev=dev, chip=chip, date=date, folder=folder, run=run, note=note, wl=w, K=k, be=u,
                             b2b=med(b.get((w, k, u, "b2b"), [])), paced=med(b.get((w, k, u, "paced"), [])),
                             check=c.get((w, k, u)), place=pv if isinstance(pv, tuple) else None,
                             place_state=("logged" if isinstance(pv, tuple) else
                                          "none (delegate created, no Replacing line)" if pv == "none" else
                                          "not in placement.txt"),
                             refplace=ref.get((w, k, u)), skip=sk.get((w, k, u)),
                             timing_invalid=(dev, date, run) in TIMING_INVALID))
    # verdict by inference: an unchecked row whose device, graph file, K and backend were checked in another session
    for r in rows:
        r["inferred"] = None
        if r["check"] or r["be"] in ("litert-cpu", "gles") or r["skip"]:
            continue
        twins = [t for t in rows if t["check"] and t["dev"] == r["dev"] and t["wl"] == r["wl"] and t["K"] == r["K"]
                 and t["be"] == r["be"]]
        if twins:
            r["inferred"] = (verdict(twins[0]["check"]), f"{twins[0]['date']} {twins[0]['run']}")
    return rows, notes, hc

INK_OUT = {65536: "vel", 98304: "dye", 32768: "pr"}

def outname(r, o, d, gmap):
    if r["wl"].startswith("ink"):
        return INK_OUT.get(d["n"], f"out{o}")
    if r["wl"] == "gathertest":
        return gmap.get(f"out{o}", f"out{o}")
    return f"out{o}"

def mechanism(r, ink_row0):
    """Evidence-based reading of a wrong or out-of-tolerance check (computed in this script unless marked README)."""
    if not r["check"] or verdict(r["check"]) == "within tol":
        return ""
    if r["dev"] == "POCO X6 Pro":
        if r["wl"] == "padtest":
            return "border ring = REFLECT (H6a)"
        if r["wl"] == "gathertest":
            return "GATHER outputs = table row 0 (H6b)"
        if r["wl"] in ("heat_s32", "heat_s8", "grayscott_s8"):
            return "border error; K=1 dumps = REFLECT model (H6a)" if r["K"] == 1 else "border error (K=1 dumps = REFLECT)"
        if r["wl"] == "ink_i32_ec_fs" and r["K"] == 1:
            return f"dye = row-0 gather prediction (max {g3(ink_row0)})"
        if r["wl"].startswith("ink"):
            nf = max(d["nonfinite"] for d in r["check"].values())
            return ("non-finite (fp16) + wrong reads" if nf else "wrong reads (no dump; same gather route)")
    if r["dev"] == "Tab S7+" and r["wl"].startswith("ink") and r["be"] == "nnapi":
        return "fp16 allowed; nnapi-fp32 = CPU to 9.6e-8 of range (README reads coordinate precision)"
    return ""

def verdict(chk, tol=TOL):
    if not chk:
        return "not checked"
    worst = max(o["max_of_range"] for o in chk.values())
    if any(o["nonfinite"] for o in chk.values()):
        return "WRONG (non-finite)"
    return "within tol" if worst <= tol else "OUTSIDE tol"

# ---------------------------------------------------------------- dump analyses
def padtest_analysis():
    d = os.path.join(RES, "2026-09-30_pocox6pro_D8300_checks/4_padtest_dump/dump/padtest_K1_nnapi")
    meta, ins, outs = load_dump(d)
    x = ins["x"][0]
    want, got = outs["out0"]; want, got = want[0], got[0]
    sym = pad(x, "symmetric"); edge = pad(x, "edge"); refl = pad(x, "reflect")
    ring = np.zeros(got.shape[:2], bool); ring[0] = ring[-1] = True; ring[:, 0] = ring[:, -1] = True
    r = dict(shape_in=x.shape, shape_out=got.shape,
             sym_eq_edge=float(np.abs(sym - edge).max()),
             cpu_vs_sym=float(np.abs(want - sym).max()),
             ring_vs_sym=float(np.abs(got - sym)[ring].max()), int_vs_sym=float(np.abs(got - sym)[~ring].max()),
             ring_vs_refl=float(np.abs(got - refl)[ring].max()), int_vs_refl=float(np.abs(got - refl)[~ring].max()),
             all_vs_f16refl=float(np.abs(got - f16(refl)).max()),
             n_eq_f16refl=int((got == f16(refl)).sum()), n_all=int(got.size),
             ring_match_refl=float((np.abs(got - refl)[ring] <= FP16_HALF_ULP).mean()),
             ring_match_sym=float((np.abs(got - sym)[ring] <= FP16_HALF_ULP).mean()),
             ring_n=int(ring.sum()), rng=float(want.max() - want.min()), x=x, sym=sym, refl=refl, got=got, want=want)
    # corner cells: where symmetric and reflect take different input cells
    return r

def stencil_dumps():
    """K=1 dumps of the MIRROR_PAD graphs (09-30 r4) and the edge-concat graphs (09-30 r5): same inputs, same reference."""
    out = OrderedDict()
    for wl, S_ in (("heat_s32", 32), ("heat_s8", 8), ("grayscott_s8", 8)):
        name = wl.split("_")[0]
        dm = os.path.join(RES, f"2026-09-30_pocox6pro_D8300_checks/4_padtest_dump/dump/{wl}_K1_nnapi")
        de = os.path.join(RES, f"2026-09-30_pocox6pro_D8300_checks/5_stencils_edgeconcat/dump/{wl}_ec_K1_nnapi")
        _, im, om = load_dump(dm); _, ie, oe = load_dump(de)
        same_in = all(np.array_equal(im[k], ie[k]) for k in im)
        wm, gm = om["out0"]; we, ge = oe["out0"]
        f, s = im["field"], im["src"]
        e_np = stencil(name, S_, f, s, "edge"); r_np = stencil(name, S_, f, s, "reflect")
        dist = dist_to_edge(H, W)
        rng = float(wm.max() - wm.min())
        prof = {}
        for lab, arr in (("MIRROR_PAD graph, NNAPI (observed)", gm), ("edge-concat graph, NNAPI (repaired)", ge),
                         ("REFLECT model (NumPy)", r_np)):
            e = np.abs(arr - wm)[0].max(axis=-1)
            prof[lab] = [float(e[dist == k].max()) for k in range(16)]
        bm = dist < BAND
        out[wl] = dict(same_in=same_in, same_ref=bool(np.array_equal(wm, we)), rng=rng,
                       np_edge_vs_cpu=float(np.abs(e_np - wm).max()), np_refl_vs_cpu=float(np.abs(r_np - wm).max()),
                       mp_vs_cpu=(float(np.abs(gm - wm)[0][bm].max()), float(np.abs(gm - wm)[0][~bm].max())),
                       mp_vs_refl=(float(np.abs(gm - r_np)[0][bm].max()), float(np.abs(gm - r_np)[0][~bm].max())),
                       ec_vs_cpu=(float(np.abs(ge - we)[0][bm].max()), float(np.abs(ge - we)[0][~bm].max())),
                       ec_vs_refl=(float(np.abs(ge - r_np)[0][bm].max()), float(np.abs(ge - r_np)[0][~bm].max())),
                       prof=prof, col=(wm, gm, ge, r_np))
    return out

def gather_analysis():
    res = OrderedDict()
    for mode in ("nnapi-fp32", "nnapi"):
        d = os.path.join(RES, f"2026-10-02_pocox6pro_D8300_clean/2_gathertest/dump/gathertest_K1_{mode}")
        meta, ins, outs = load_dump(d)
        ref = gather_ref(ins["vel"], ins["x1"], ins["x2"], ins["x3"])
        per = OrderedDict()
        for k, (want, got) in outs.items():
            key = min((n for n in ref if ref[n][0].shape == want.shape), key=lambda n: np.abs(ref[n][0] - want).max())
            r, table, idx = ref[key]
            C = want.shape[-1]
            e = dict(out=k, tensor=meta[k][0], np_vs_cpu=float(np.abs(r - want).max()), n=int(want.size // C))
            fp16 = mode == "nnapi"
            if table is None:          # index outputs (integer-valued floats)
                wrong = np.abs(got - r) > 0
                e.update(wrong_cells=int(wrong.sum()), max_err=float(np.abs(got - r).max()))
            else:
                gr, wr = got.reshape(-1, C), r.reshape(-1, C)
                row0 = table.reshape(-1, C)[0]
                row0c = f16(row0) if fp16 else row0
                is0 = np.all(gr == row0c, axis=1)
                tol = FP16_HALF_ULP if fp16 else 0.0
                okc = np.all(np.abs(gr - wr) <= tol, axis=1)
                want_is0 = np.all(wr == row0, axis=1)
                u, cnt = np.unique(gr, axis=0, return_counts=True)
                not0 = np.nonzero(~is0)[0]
                e.update(row0=row0, row0_obs=row0c, frac_row0=float(is0.mean()), n_row0=int(is0.sum()),
                         n_not0=int((~is0).sum()), n_correct=int(okc.sum()), n_want_row0=int(want_is0.sum()),
                         n_correct_not0=int(okc[~is0].sum()), distinct=int(len(u)),
                         not0_rows=(sorted(set((not0 // W).tolist())) if len(not0) else []),
                         not0_vals=[gr[i].tolist() for i in not0[:6]], not0_idx=not0[:6].tolist(),
                         first_cells=[(i, wr[i].tolist(), gr[i].tolist()) for i in range(3)],
                         int_like=int(np.sum(np.all(np.abs(gr[not0] - np.round(gr[not0])) == 0, axis=1) &
                                             np.all(np.abs(gr[not0]) >= 1, axis=1))) if len(not0) else 0)
            per[key] = e
        res[mode] = per
    return res

def ink_dye_row0():
    """POCO NNAPI ink (int32 index, edge-concat, fp16-safe), K=1: is the dye output what you get if every bilinear
    GATHER returns table row 0?  dye_out = min(dye[0,0] * exp(-DT*DDAMP) + dyeAdd, 1.6) in that case (tflite_graph.py)."""
    d = os.path.join(RES, "2026-10-02_pocox6pro_D8300_clean/3_ink_fixed/dump/ink_i32_ec_fs_K1_nnapi")
    meta, ins, outs = load_dump(d)
    src = open(os.path.join(INK, "trace", "tflite_graph.py")).read()
    DT = eval(re.search(r"DT, VDAMP, DDAMP, VORT, ITERS = ([^,]+),", src).group(1))
    DDAMP = float(re.search(r"DT, VDAMP, DDAMP, VORT, ITERS = [^,]+, [^,]+, ([^,]+),", src).group(1))
    dye, dadd = ins["dye"], ins["dyeAdd"]
    k = [k for k in outs if meta[k][1][-1] == 3][0]
    want, got = outs[k]
    pred = np.minimum(dye.reshape(-1, 3)[0] * np.float32(np.exp(-DT * DDAMP)) + dadd[0], 1.6)
    e = np.abs(got[0] - pred)
    return dict(dye00=dye.reshape(-1, 3)[0], max=float(e.max()), med=float(np.median(e)),
                vs_want_max=float(np.abs(got - want).max()),
                vs_want_rms_of_range=float(np.sqrt(((got - want) ** 2).mean()) / (want.max() - want.min())),
                want_vs_pred_rms_of_range=float(np.sqrt(((want[0] - pred) ** 2).mean()) / (want.max() - want.min())),
                DT=DT, DDAMP=DDAMP)

def s7_ink_dumps():
    out = {}
    for mode in ("nnapi", "nnapi-fp32"):
        d = os.path.join(RES, f"2026-10-03_tabS7plus_SD865plus_ec/2_ink_k1_fp16_fp32/dump/ink_i32_ec_fs_K1_{mode}")
        meta, ins, outs = load_dump(d)
        dye_k = [k for k in outs if meta[k][1][-1] == 3][0]
        want, got = outs[dye_k]
        pred = np.minimum(ins["dye"].reshape(-1, 3)[0] * np.float32(np.exp(-1 / 30 * 0.03)) + ins["dyeAdd"][0], 1.6)
        out[mode] = dict(max_of_range=float(np.abs(got - want).max() / (want.max() - want.min())),
                         row0_pred_max=float(np.abs(got[0] - pred).max()))
    return out

def rawlog_gather():
    """NNAPI compile lines for the gather probe, from the git-ignored raw logcat (optional)."""
    p = os.path.join(RAWLOG, "2311DRK48G_2026-10-02_1030", "logcat_device_buffer.txt")
    if not os.path.exists(p):
        return None
    pid = None; lines = []
    for line in open(p, errors="replace"):
        if "InkBench(" in line and pid is None:
            pid = re.search(r"InkBench\(\s*(\d+)\)", line).group(1)
        if ("compilation finished successfully on" in line and f"( {pid})" not in line and f"({pid})" not in line) \
                or "MDLA: Cannot support Int32" in line:
            lines.append(line.strip()[:150])
    comp = [l for l in lines if "compilation finished" in l]
    mdla = [l for l in lines if "MDLA" in l]
    return dict(compiles=comp, mdla=mdla)

# ---------------------------------------------------------------- report
def main():
    rows, notes, hc = collect()
    pa = padtest_analysis(); sd = stencil_dumps(); ga = gather_analysis(); ink = ink_dye_row0(); s7 = s7_ink_dumps()
    rl = rawlog_gather()
    L = []
    w = L.append

    w("# Step 10: Android output checks, Table 5 and Fig. 7 data (D11, D12, D13, G-M1)")
    w("")
    w("Generated by `step10_android.py` from the raw files in `inklab/results` (no device run). Values not read from a raw")
    w("file are marked README. Times: ms per submission, K = 1 (one step per submission), median of the repeat MEANS")
    w(f"[min-max] over n repeats; each b2b repeat is the mean of {hc['b2b']} back-to-back submissions, each paced repeat")
    w(f"the mean busy time of {hc['paced']}/K submissions released every K/30 s (Android 'paced' rule: fixed deadlines")
    w(f"t0 + (i+1) K/30 s WITH catch-up: a late call is followed at once by the next, as iOS paced-grid; timer audit 11-28), after {hc['warm']} warm-up submissions; constants read from MainActivity.kt,")
    w("unchanged since 2026-09-19 (git log). Inputs: java.util.Random(" + hc["seed"] + ") uniform in (-0.1, 0.1), the same on every")
    w("backend of a condition. LiteRT 1.4.2 (app/build.gradle.kts). Non-CPU backends run with XNNPACK OFF, so nodes a")
    w("delegate does not claim run on LiteRT's builtin CPU kernels (LiteRtStep.kt).")
    w("")
    w(f"**Tolerance (stated here, D13).** A path is *within tolerance* if, for every output tensor, max |got - ref| <= {TOL:.0%}")
    w("of the fp32 reference output's range and no value is non-finite. The harness itself logs errors only, with no")
    w("verdict. Rationale: the paths without a known fault and the faulty POCO NNAPI paths are separated by an order of")
    w("magnitude around 1 % (exact gap under 'Tolerance gap'); the sensitivity of each verdict to 0.5 %, 2 % and 5 % is listed there.")
    w("")

    # ---------------- reference independence
    w("## Reference independence (D13)")
    w("")
    w("| check | reference | independent of the tested path? |")
    w("|---|---|---|")
    w("| on-device CHECK lines (every check.txt) | the SAME .tflite run once on litert-cpu (XNNPACK fp32, 4 threads) from the same seeded inputs, right after the timed run | Independent of the delegate/driver under test (different runtime path: XNNPACK + LiteRT builtin kernels on the CPU). NOT independent of the graph: a mistake in the graph itself would be in both. For MIRROR_PAD graphs the reference's pads run on LiteRT's builtin MIRROR_PAD kernel (XNNPACK claims e.g. 66/98 heat_s32 nodes in 65 partitions, placement.txt second line) |")
    sym_ok = pa["cpu_vs_sym"]
    w(f"| graph vs operator definition, padtest | NumPy `np.pad(mode='symmetric')` (= 'edge' for width 1: max diff {g3(pa['sym_eq_edge'])}) from the dumped input | Yes (NumPy from the definition). CPU reference vs NumPy symmetric: max {g3(sym_ok)} |")
    w("| graph vs operator definition, stencils | NumPy stencil (edge and reflect padding) written from the operator definitions, from the dumped inputs | Yes. CPU reference vs NumPy edge model: " +
      ", ".join(f"{k} {g3(v['np_edge_vs_cpu'])}" for k, v in sd.items()) + " |")
    gfp = ga["nnapi-fp32"]
    w("| graph vs operator definition, gathertest | NumPy gather/index model from the dumped inputs | Yes. CPU reference vs NumPy: max " +
      ", ".join(f"{k} {g3(v['np_vs_cpu'])}" for k, v in gfp.items()) + " |")
    w("| graph vs game, ink | NumPy InkRef (trace/reference.py) on the Mac, TFLite CPU fp32, 8 steps from a recorded game trace (2026-11-16_litert_fidelity) | Partly: InkRef was written from the Metal kernels and validated against a Metal trace, so a boundary/index convention shared with Metal would be shared here (README: max err vel 1.616e-04 of scale 35.7, dye 2.980e-07, pr 4.005e-05 for the i32_ec_fs graph; README). Not needed for the Android verdicts, which compare delegate vs CPU on the same graph |")
    w("| GLES (GlesStep.kt) | none on device | GLES runs its own shaders, never compared with any reference on Android: unverified |")
    w("")

    # ---------------- Table 5
    w("## Table 5 data: K = 1, every Android condition in the input folders")
    w("")
    w("Delegation = the backend's own 'Replacing N out of M node(s) ... yielding P partitions' line (placement.txt); "
      "'none' = delegate created but no Replacing line. Check: per output tensor `maxabs / rms` (absolute) and "
      "`max/range` (fraction of the fp32 reference output's range); nf = non-finite count.")
    w("")
    hdr = ["device", "session", "graph", "variant", "backend", "delegation N/M (partitions)", "b2b ms (n)", "paced ms (n)",
           "check per output: maxabs / rms ; max/range ; nf", "verdict (tol 1 %)", "what a timing-only benchmark would have said"]
    w("| " + " | ".join(hdr) + " |"); w("|" + "---|" * len(hdr))
    # CPU lookup for the timing-only view
    cpu = {}
    for r in rows:
        if r["be"] == "litert-cpu" and r["b2b"]:
            cpu.setdefault((r["dev"], r["wl"], r["K"]), []).append((r["date"], r["b2b"][0]))
    k1 = [r for r in rows if r["K"] == 1]
    gmap = {e["out"]: key for key, e in ga["nnapi-fp32"].items()}
    csv_rows = []
    for r in k1:
        pl = r["place"]
        if r["skip"]:
            deleg = r["skip"]
        elif pl:
            deleg = f"{pl[0]}/{pl[1]} ({pl[2]})"
        elif r["be"] == "gles":
            deleg = "own GLES shaders"
        else:
            deleg = r["place_state"]
        chk = r["check"]
        if chk:
            cs = "; ".join(f"{outname(r, o, d, gmap)}: {g3(d['maxabs'])} / {g3(d['rms'])} ; {g3(d['max_of_range'])} ; {d['nonfinite']}"
                           for o, d in sorted(chk.items()))
        else:
            cs = "reference itself" if r["be"] == "litert-cpu" else "-"
        v = verdict(chk) if r["be"] != "litert-cpu" else "reference"
        if r["be"] == "gles":
            v = "unverified"
        if v == "not checked" and r["inferred"]:
            v = f"not checked; inferred {r['inferred'][0]} ({r['inferred'][1]}: same model, inputs, phone)"
        m = mechanism(r, ink["max"])
        if m:
            v += f" [{m}]"
        # timing-only view
        tv = ""
        if r["skip"]:
            tv = "visible failure (" + r["skip"].split(":")[0] + ")"
        elif r["timing_invalid"]:
            tv = "timings invalid (README)"
        elif r["b2b"]:
            c = [x for x in cpu.get((r["dev"], r["wl"], 1), []) if x[0] == r["date"]] or cpu.get((r["dev"], r["wl"], 1), [])
            if r["be"] != "litert-cpu" and c:
                ratio = c[0][1] / r["b2b"][0]
                where = "same day" if c[0][0] == r["date"] else f"CPU from {c[0][0]}"
                tv = (f"{ratio:.2f}x faster than CPU ({where})" if ratio >= 1 else
                      f"{1 / ratio:.2f}x slower than CPU, i.e. CPU/path {ratio:.2f} ({where})")
            elif r["be"] == "litert-cpu":
                tv = "baseline"
            else:
                tv = "ran (no CPU timing of this graph)"
            if pl and pl[0] == pl[1] and pl[2] == 1 and r["be"] != "litert-cpu":
                tv += "; whole graph delegated"
        sess = f"{r['date']} {r['run']}".strip(" -")
        b2b = "invalid (README)" if r["timing_invalid"] else (cell(r["b2b"]) + f" ({r['b2b'][3]})" if r["b2b"] else "-")
        pac = "invalid (README)" if r["timing_invalid"] else (cell(r["paced"]) + f" ({r['paced'][3]})" if r["paced"] else "-")
        w("| " + " | ".join([r["dev"], sess, WLNAME.get(r["wl"], r["wl"]), variant(r["wl"]), r["be"], deleg, b2b, pac,
                             cs, v, tv]) + " |")
        worst = max((d["max_of_range"] for d in chk.values()), default=None) if chk else None
        csv_rows.append([r["dev"], r["chip"], r["date"], r["run"], r["wl"], variant(r["wl"]), r["be"],
                         pl[0] if pl else "", pl[1] if pl else "", pl[2] if pl else "", r["skip"] or "",
                         f"{r['b2b'][0]:.4f}" if r["b2b"] and not r["timing_invalid"] else "",
                         r["b2b"][3] if r["b2b"] else "",
                         f"{r['paced'][0]:.4f}" if r["paced"] and not r["timing_invalid"] else "",
                         r["paced"][3] if r["paced"] else "",
                         g3(worst) if worst is not None else "",
                         max((d["nonfinite"] for d in chk.values()), default="") if chk else "", v, tv, r["folder"]])
    w("")
    w("Session notes: " + "; ".join(f"{d} {dt} {rn}: {n}" for d, _, dt, _, rn, n in S if n) + ".")
    w("")
    w("Parser notes: " + "; ".join(notes) + ".")
    w("")
    with open(os.path.join(HERE, "step10_table5.csv"), "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["device", "chip", "date", "run", "workload", "variant", "backend", "claimed", "total", "partitions",
                     "skip_fail", "b2b_ms_median", "b2b_n", "paced_ms_median", "paced_n", "worst_max_of_range",
                     "nonfinite", "verdict_tol1pct", "timing_only_view", "folder"])
        cw.writerows(csv_rows)

    # gap between correct and wrong, sensitivity
    allchk = [(r, verdict(r["check"]), max(d["max_of_range"] for d in r["check"].values()))
              for r in rows if r["check"] and r["be"] != "litert-cpu"]
    w("### Tolerance gap and sensitivity (all K)")
    w("")
    fault = lambda r: (r["dev"] == "POCO X6 Pro" and r["be"].startswith("nnapi") and
                       (r["wl"] in ("padtest", "gathertest") or "_ec" not in r["wl"]
                        or r["wl"].startswith("ink")))
    ok = [x for x in allchk if not fault(x[0]) and not (x[0]["dev"] == "Tab S7+" and x[0]["wl"].startswith("ink")
                                                          and x[0]["be"] == "nnapi")]
    bad = [x for x in allchk if fault(x[0])]
    s7fp16 = [x for x in allchk if x[0]["dev"] == "Tab S7+" and x[0]["wl"].startswith("ink") and x[0]["be"] == "nnapi"]
    w(f"- Paths without a known fault (Tab S7+ ink fp16 aside): max/range {g3(min(x[2] for x in ok))} to {g3(max(x[2] for x in ok))} "
      f"({len(ok)} conditions, every K).")
    w(f"- POCO NNAPI paths with a MIRROR_PAD graph, the gather, or the ink: max/range {g3(min(x[2] for x in bad))} to "
      f"{g3(max(x[2] for x in bad))} ({len(bad)} conditions).")
    s7f32 = [x for x in allchk if x[0]["dev"] == "Tab S7+" and x[0]["wl"].startswith("ink") and x[0]["be"] == "nnapi-fp32"]
    w(f"- Tab S7+ ink NNAPI with fp16 allowed: " + ", ".join(f"K={x[0]['K']} ({x[0]['run']}) {g3(x[2])}" for x in sorted(s7fp16, key=lambda x: (x[0]['K'], x[0]['run']))) +
      f" (r1 and r2 identical; nnapi-fp32 K=1: {g3(s7f32[0][2])}; README reads the fp16 error as half-precision coordinates).")
    flips = []
    for t in TOL_SENS:
        for r, v, m in allchk:
            if verdict(r["check"], t) != v:
                flips.append(f"tol {t:.1%}: {r['dev']} {r['date']} {r['wl']} K={r['K']} {r['be']} ({g3(m)}) -> {verdict(r['check'], t)}")
    w("- Verdicts that change at other tolerances: " + ("; ".join(flips) if flips else "none") + ".")
    w("")

    # all-K check table (for H6c)
    w("### All-K checks (CHECK lines)")
    w("")
    w("| device | session | graph | backend | K | delegation | worst max/range | nf | verdict |")
    w("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if not r["check"] or r["K"] == 1 and False:
            continue
        pl = r["place"]
        w(f"| {r['dev']} | {r['date']} {r['run']} | {r['wl']} | {r['be']} | {r['K']} | "
          f"{f'{pl[0]}/{pl[1]} ({pl[2]})' if pl else '-'} | {g3(max(d['max_of_range'] for d in r['check'].values()))} | "
          f"{max(d['nonfinite'] for d in r['check'].values())} | {verdict(r['check'])} |")
    w("")

    # ---------------- H6a
    w("## H6a: one-operator symmetric MIRROR_PAD on the MediaTek NNAPI route returns reflect padding")
    w("")
    w("Probe: `padtest_128x256.tflite`, exactly 1 operator (MIRROR_PAD, mode SYMMETRIC, width 1 each side), input 1x256x128x1,"
      f" output 1x{pa['shape_out'][0]}x{pa['shape_out'][1]}x1. Run once: POCO 09-30 r4, backend `nnapi` (fp16 allowed); "
      "no nnapi-fp32 run of the probe exists.")
    pr = [r for r in rows if r["wl"] == "padtest"][0]
    w(f"Delegation: {pr['place'][0]}/{pr['place'][1]} node(s), {pr['place'][2]} partition. Timing: b2b {cell(pr['b2b'])}, paced {cell(pr['paced'])} ms.")
    w("")
    w(f"**Contradiction rule (operationalised here, after the data were collected: post-hoc, DA C-S2b; the paper says so).** Contradicted if the NNAPI output's 1-cell border ring ({pa['ring_n']} cells) "
      f"matches symmetric padding within half an fp16 step ({g3(FP16_HALF_ULP)}), or does not match reflect padding within it. "
      "Supported if the ring matches reflect and not symmetric, with the probe fully delegated. Inconclusive otherwise.")
    w("")
    w("| comparison (absolute, from the dump) | border ring | interior |")
    w("|---|---|---|")
    w(f"| NNAPI vs requested SYMMETRIC (NumPy) | {g3(pa['ring_vs_sym'])} | {g3(pa['int_vs_sym'])} |")
    w(f"| NNAPI vs REFLECT (NumPy) | {g3(pa['ring_vs_refl'])} | {g3(pa['int_vs_refl'])} |")
    w(f"| NNAPI vs fp16(REFLECT) (NumPy round-to-nearest-even) | {g3(pa['all_vs_f16refl'])}; bit-equal at {pa['n_eq_f16refl']} of {pa['n_all']} cells (whole output) | |")
    w(f"| ring cells matching reflect / symmetric within {g3(FP16_HALF_ULP)} | {pa['ring_match_refl']:.4f} / {pa['ring_match_sym']:.4f} | |")
    w(f"| CPU reference vs NumPy SYMMETRIC | {g3(pa['cpu_vs_sym'])} (whole output) | |")
    w("")
    x, sym, refl, got = pa["x"], pa["sym"], pa["refl"], pa["got"]
    w("Literal values, top-left corner of the padded output (rows 0-2, columns 0-3; padded (0,0) is the corner):")
    w("")
    w("| padded cell (r,c) | input it should copy (SYMMETRIC) | SYMMETRIC value | REFLECT value | NNAPI observed | CPU ref |")
    w("|---|---|---|---|---|---|")
    for (i, j) in [(0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (2, 0), (1, 1)]:
        si, sj = max(i - 1, 0), max(j - 1, 0)
        w(f"| ({i},{j}) | x[{si},{sj}] | {sym[i, j, 0]:.6f} | {refl[i, j, 0]:.6f} | {got[i, j, 0]:.6f} | {pa['want'][i, j, 0]:.6f} |")
    w("")
    h6a = ("supported" if pa["ring_match_refl"] == 1.0 and pa["ring_match_sym"] < 0.05 and pr["place"][0] == pr["place"][1]
           else "contradicted" if pa["ring_match_sym"] == 1.0 else "inconclusive")
    w(f"**Verdict H6a: {h6a}.** (The ring matches symmetric only where the two paddings coincide by chance; "
      f"{pa['ring_match_sym']:.4f} of ring cells.) Scope: this probe, this phone (HyperOS OS3.0.302.0, Android 16), LiteRT 1.4.2 "
      "NNAPI delegate with fp16 allowed; which NNAPI device/sub-unit executed the op is not in results/ (09-22 README: "
      "Neuron's MVPU/EDPA reject MIRROR_PAD for the ink graph, so the executing unit is unknown).")
    w("")
    w("Consequence in the full graphs (09-30 r3/r4, same inputs as the edge-concat run r5; abs max, border band 4 / interior):")
    w("")
    w("| graph K=1 | range | NNAPI vs CPU | NNAPI vs NumPy REFLECT | edge-concat NNAPI vs CPU | edge-concat NNAPI vs REFLECT | NumPy edge vs CPU |")
    w("|---|---|---|---|---|---|---|")
    for k, v in sd.items():
        w(f"| {k} | {g3(v['rng'])} | {g3(v['mp_vs_cpu'][0])} / {g3(v['mp_vs_cpu'][1])} | {g3(v['mp_vs_refl'][0])} / {g3(v['mp_vs_refl'][1])} | "
          f"{g3(v['ec_vs_cpu'][0])} / {g3(v['ec_vs_cpu'][1])} | {g3(v['ec_vs_refl'][0])} / {g3(v['ec_vs_refl'][1])} | {g3(v['np_edge_vs_cpu'])} |")
    w("")
    w("Inputs and CPU references of the r4 (MIRROR_PAD) and r5 (edge-concat) dumps are bit-identical: " +
      ", ".join(f"{k} inputs {v['same_in']}, ref {v['same_ref']}" for k, v in sd.items()) + ".")
    w("")

    # ---------------- H6b
    w("## H6b: the 30-operation probe containing GATHER returns table row 0")
    w("")
    gt = [r for r in rows if r["wl"] == "gathertest"]
    w("Probe: `gathertest_128x256.tflite`. Size from the model file (op list via the TFLite interpreter, 2026-11-28): 30 operators = "
      "STRIDED_SLICE x2, MUL x3, SUB x4, FLOOR x2, MINIMUM x2, RELU x2, CAST x2, ADD x1, RESHAPE x8, GATHER x4 "
      "(index chain y0/x0 -> int32 MUL/ADD -> RESHAPE; three GATHERs of 1-, 2-, 3-channel tables with the computed index; "
      "one 3-channel GATHER with a constant int32 index = shift by 3 rows, 5 columns, clipped). Six outputs: y0, x0 and the four gathers.")
    for r in gt:
        w(f"- {r['be']}: delegation {r['place'][0]}/{r['place'][1]} nodes, {r['place'][2]} partitions (placement.txt); "
          f"b2b {cell(r['b2b'])}, paced {cell(r['paced'])} ms; CPU reference interpreter: XNNPACK {r['refplace'][0]}/{r['refplace'][1]} in {r['refplace'][2]} partitions.")
    if rl:
        w(f"- raw logcat (git-ignored, local only, android/results/2311DRK48G_2026-10-02_1030): {len(rl['compiles'])} "
          "'compilation finished successfully on mtk-neuron' lines in the driver process for the two modes together, against "
          f"3 NNAPI partitions per mode in the TFLite line; {len(rl['mdla'])} 'MDLA: Cannot support Int32 input/output' lines "
          "(besides EDPA/MVPU/NEON rejections). Which node stayed on the CPU, which partition holds which GATHER, and which "
          "Neuron sub-unit executed it are not logged.")
    w("- So the probe does NOT isolate GATHER: the fault sits in the delegated part between the exact y0/x0 outputs and the "
      "gather outputs (int32 MUL/ADD, RESHAPE, GATHER, RESHAPE). The constant-index gather (no MUL/ADD) narrows it to "
      "GATHER/RESHAPE/int32-index handling, not to one operator.")
    w("")
    w("**Contradiction rule (operationalised here, after the data were collected: post-hoc, DA C-S2b; the paper says so).** Contradicted if, in fp32 mode (nnapi-fp32), the three computed-index "
      "gathers match the reference (NumPy = CPU) at more than 1 % of cells, or return anything other than table row 0 at "
      "more than 1 % of cells. Supported if they return row 0 at >= 99 % of cells while y0/x0 are exact. fp16 mode is "
      "reported separately (row 0 compared after fp16 rounding).")
    w("")
    w("| mode | output | cells | = table row 0 | correct (fp32 exact / fp16 within half-ulp) | requested row 0 | distinct output rows | not-row-0 cells: image rows, sample values | NumPy vs CPU |")
    w("|---|---|---|---|---|---|---|---|---|")
    for mode, per in ga.items():
        for key, e in per.items():
            if "row0" not in e:
                w(f"| {mode} | {key} | {e['n']} | - | wrong cells {e['wrong_cells']} (max err {g3(e['max_err'])}) | - | - | - | {g3(e['np_vs_cpu'])} |")
            else:
                rr = e["not0_rows"]
                rtxt = (f"{rr[0]}-{rr[-1]} ({len(rr)} rows)" if len(rr) > 3 else ",".join(map(str, rr))) if rr else "-"
                vals = "; ".join("[" + ", ".join(f"{v:.4g}" for v in vv) + "]" for vv in e["not0_vals"][:3])
                w(f"| {mode} | {key} | {e['n']} | {e['n_row0']} ({e['frac_row0']:.4f}) | {e['n_correct']} | {e['n_want_row0']} | "
                  f"{e['distinct']} | {rtxt}{': ' + vals if vals else ''} | {g3(e['np_vs_cpu'])} |")
    w("")
    e3 = ga["nnapi-fp32"]["gather 3-ch"]
    w("Literal row-0 values (table row 0 = cell (0,0)) and the first cells, fp32 mode, 3-channel computed-index gather:")
    w("")
    w(f"- table row 0: [{', '.join(f'{v:.8f}' for v in e3['row0'])}]")
    for i, wv, gv in e3["first_cells"]:
        w(f"- cell {i}: expected [{', '.join(f'{v:.8f}' for v in wv)}], observed [{', '.join(f'{v:.8f}' for v in gv)}]")
    for key in ("gather 1-ch", "gather 2-ch"):
        e = ga["nnapi-fp32"][key]
        w(f"- {key}: table row 0 [{', '.join(f'{v:.8f}' for v in e['row0'])}], observed at {e['n_row0']} of {e['n']} cells")
    e16 = ga["nnapi"]["gather 3-ch"]
    w(f"- fp16 mode, 3-channel: observed fp16(row 0) = [{', '.join(f'{v:.8f}' for v in e16['row0_obs'])}] at {e16['n_row0']} of {e16['n']} cells; "
      f"the other cell(s) {e16['not0_idx']} hold {e16['not0_vals']}")
    ec = ga["nnapi"]["gather 3-ch const idx"]
    w(f"- fp16 mode, constant index: {ec['n_not0']} cells not row 0, {ec['int_like']} of them integer-valued (not table values), e.g. {ec['not0_vals'][:3]}")
    fp32ok = all(ga["nnapi-fp32"][k]["frac_row0"] >= 0.99 for k in ("gather 1-ch", "gather 2-ch", "gather 3-ch")) and \
        all(ga["nnapi-fp32"][k]["wrong_cells"] == 0 for k in ("y0", "x0"))
    h6b = "supported" if fp32ok else "inconclusive"
    w("")
    w(f"**Verdict H6b: {h6b}** for fp32 mode (computed-index gathers: row 0 at every cell; index outputs exact). Also in fp16 "
      "mode the computed-index gathers return fp16(row 0) at all cells but one (index outputs off by one cell at "
      f"{ga['nnapi']['y0']['wrong_cells']} (y0) and {ga['nnapi']['x0']['wrong_cells']} (x0) cells, fp16 rounding). The constant-index "
      f"gather returns row 0 at {ga['nnapi-fp32']['gather 3-ch const idx']['frac_row0']:.4f} (fp32) / {ec['frac_row0']:.4f} (fp16) of cells; its other "
      f"cells are wrong too (fp32: image rows {ga['nnapi-fp32']['gather 3-ch const idx']['not0_rows'][0]}-{ga['nnapi-fp32']['gather 3-ch const idx']['not0_rows'][-1]}).")
    w("")
    w(f"Link to the ink (POCO 10-02 r3, `ink_i32_ec_fs` K=1 nnapi dump): if every bilinear GATHER returns row 0, the dye output is "
      f"min(dye[0,0]*exp(-DT*DDAMP) + dyeAdd, 1.6) everywhere (DT={g3(ink['DT'])}, DDAMP={ink['DDAMP']} read from tflite_graph.py). Observed "
      f"vs that prediction: max {g3(ink['max'])}, median {g3(ink['med'])} (fp16 rounding); vs the CPU reference: max {g3(ink['vs_want_max'])}, "
      f"rms/range {g3(ink['vs_want_rms_of_range'])}. So the ink's dye error is the same row-0 signature. (Tab S7+ ink dye vs the same prediction, "
      f"for contrast: fp16 {g3(s7['nnapi']['row0_pred_max'])}, fp32 {g3(s7['nnapi-fp32']['row0_pred_max'])}: not row 0.)")
    w("")

    # ---------------- H6c
    w("## H6c: edge-slice-and-concat repairs the stencils with full delegation, and does not repair the ink's gather")
    w("")
    w("**Contradiction rule (operationalised here, after the data were collected: post-hoc, DA C-S2b; the paper says so).** Contradicted if any edge-concat stencil condition on the POCO NNAPI route "
      "(09-30 r5, 10-02 r1; K = 1, 2, 4, 8) is outside the 1 % tolerance or not delegated whole (N/N nodes, 1 partition), or if "
      "the edge-concat ink (`ink_i32_ec_fs`) on the same route is within tolerance at any K. Supported if all stencil conditions "
      "pass whole and the ink fails at every K.")
    w("")
    ecs = [r for r in rows if r["dev"] == "POCO X6 Pro" and r["be"] == "nnapi" and r["wl"].endswith("_ec") and r["check"]]
    okc = [r for r in ecs if verdict(r["check"]) == "within tol" and r["place"] and r["place"][0] == r["place"][1] and r["place"][2] == 1]
    inkr = [r for r in rows if r["dev"] == "POCO X6 Pro" and r["be"] == "nnapi" and r["wl"] == "ink_i32_ec_fs" and r["check"]]
    w(f"- Stencils: {len(okc)} of {len(ecs)} POCO NNAPI edge-concat conditions within tolerance AND whole (worst max/range "
      f"{g3(max(max(d['max_of_range'] for d in r['check'].values()) for r in ecs))}); node counts "
      + ", ".join(sorted(set(f"{r['wl']} K={r['K']} {r['place'][0]}/{r['place'][1]}" for r in ecs if r['date'] == '10-02'))) + ".")
    w(f"- Dumps (K=1, r5): edge-concat output vs CPU at the border {', '.join(g3(v['ec_vs_cpu'][0]) for v in sd.values())} vs REFLECT "
      f"{', '.join(g3(v['ec_vs_refl'][0]) for v in sd.values())} ({', '.join(sd)}): matches edge padding, not reflect.")
    w("- Same graphs on other paths: POCO litert-gpu and Tab S7+ nnapi / litert-gpu within tolerance at every K (All-K table).")
    w("- Ink (int32 index + edge-concat + fp16-safe), POCO NNAPI: " +
      "; ".join(f"K={r['K']} {r['place'][0]}/{r['place'][1]} ({r['place'][2]}) worst max/range {g3(max(d['max_of_range'] for d in r['check'].values()))}"
                for r in sorted(inkr, key=lambda r: r['K'])) + ": outside tolerance at every K; non-finite 0 (fp16-safe form).")
    h6c = "supported" if len(okc) == len(ecs) and ecs and all(verdict(r["check"]) != "within tol" for r in inkr) else "contradicted"
    w("")
    w(f"**Verdict H6c: {h6c}.** Note the ink graph is NOT fully delegated (335/342 at K=1), so 'full delegation' applies to the stencils only.")
    w("")

    # ---------------- Fig 7 CSV
    figrows = []
    for j in range(0, 12):
        i = 0
        figrows.append(["A padtest top border", "padtest", "padded row 0", j, "input x[0,max(c-1,0)]", float(x[0, max(j - 1, 0), 0]), "09-30 r4 dump in0"])
        figrows.append(["A padtest top border", "padtest", "padded row 0", j, "input x[1,max(c-1,0)]", float(x[1, max(j - 1, 0), 0]), "09-30 r4 dump in0"])
        figrows.append(["A padtest top border", "padtest", "padded row 0", j, "requested SYMMETRIC (NumPy)", float(sym[0, j, 0]), "computed"])
        figrows.append(["A padtest top border", "padtest", "padded row 0", j, "REFLECT (NumPy)", float(refl[0, j, 0]), "computed"])
        figrows.append(["A padtest top border", "padtest", "padded row 0", j, "CPU fp32 reference", float(pa["want"][0, j, 0]), "09-30 r4 dump want0"])
        figrows.append(["A padtest top border", "padtest", "padded row 0", j, "NNAPI observed", float(got[0, j, 0]), "09-30 r4 dump got0"])
    for wl, v in sd.items():
        for lab, prof in v["prof"].items():
            for k, val in enumerate(prof):
                figrows.append(["B stencil error vs distance from edge", wl, "cells from nearest edge", k,
                                lab + " vs CPU fp32, max abs", val, "09-30 r4/r5 dumps"])
    with open(os.path.join(HERE, "step10_fig7_mirrorpad.csv"), "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["panel", "workload", "axis", "index", "series", "value", "source"])
        for row in figrows:
            cw.writerow(row[:5] + [f"{row[5]:.9g}"] + row[6:])
    w("## Fig. 7 data (step10_fig7_mirrorpad.csv)")
    w("")
    w("- Panel A (requested / observed, one-operator probe): padded row 0, columns 0-11: input rows 0 and 1, requested SYMMETRIC, "
      "REFLECT, CPU reference, NNAPI observed. The observed row equals input row 1 (reflect), not row 0.")
    w("- Panel B (observed / repaired, full stencils K=1, same inputs and same CPU reference): max abs error vs CPU by distance "
      "from the nearest edge (0-15 cells) for the MIRROR_PAD graph on NNAPI, the edge-concat graph on NNAPI, and the NumPy "
      "REFLECT model.")
    w("- NOT available: a 'repaired' one-operator probe. `padtest --edge-concat` (padtest_128x256_ec.tflite) is supported by "
      "tflite_graph.py but no such model is in android/models and no run exists; the repair is shown on the stencils only.")
    w("")
    w("| distance from edge | " + " | ".join(f"{wl} MIRROR_PAD / edge-concat / REFLECT model" for wl in sd) + " |")
    w("|---|" + "---|" * len(sd))
    for k in range(0, 8):
        w(f"| {k} | " + " | ".join(" / ".join(g3(v["prof"][lab][k]) for lab in v["prof"]) for v in sd.values()) + " |")
    w("")

    # ---------------- developer decision
    w("## Developer-decision input (D13, D19): correct-output paths per device and workload")
    w("")
    w("Status per path at K = 1: correct = within tolerance (CPU = the reference, counted correct); WRONG = checked and outside "
      "tolerance / non-finite; wrong* = not checked in that session but the same model + backend + K was checked wrong on the "
      "same phone in another session (inference); unverified = never checked (GLES always). Wrong and wrong* paths are left "
      "out of the correct-only ranking. 'Timing-only fastest' ranks every path that ran (what a timing table alone shows). "
      "Rankings use b2b medians; paced in brackets. Timing-invalid rows (Tab S7+ 10-03 r2) are not ranked.")
    w("")
    w("| device | workload | session | graph(s) | correct: b2b [paced] ms | WRONG / wrong*: b2b [paced] | unverified | failed | timing-only fastest (b2b; paced) | fastest without wrong paths (b2b; paced) | fastest verified correct (b2b; paced) | excluding wrong paths changes the winner? |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|")
    grp = OrderedDict()
    for r in k1:
        if r["wl"] in ("padtest", "gathertest"):
            continue
        grp.setdefault((r["dev"], family(r["wl"]), r["date"]), []).append(r)
    dd_rows = []
    def status(r):
        if r["skip"]: return "failed"
        if r["be"] == "litert-cpu": return "correct"
        if r["be"] == "gles": return "unverified"
        v = verdict(r["check"])
        if v == "within tol": return "correct"
        if v != "not checked": return "WRONG"
        if r["inferred"] and r["inferred"][0] != "within tol": return "wrong*"
        if r["inferred"]: return "correct*"
        return "unverified"
    lab = lambda r: r["be"] + ("" if r["wl"] == family(r["wl"]) else "(" + r["wl"][len(family(r["wl"])) + 1:] + ")") + \
        (f"[{r['run']}]" if r["run"] not in ("-",) else "")
    tim = lambda r: ("invalid" if r["timing_invalid"] else
                     f"{r['b2b'][0]:.3f} [{r['paced'][0]:.3f}]" if r["b2b"] and r["paced"] else
                     f"{r['b2b'][0]:.3f}" if r["b2b"] else "-")
    for (dev, fam, date), rs in grp.items():
        st_ = {id(r): status(r) for r in rs}
        corr = [r for r in rs if st_[id(r)] in ("correct", "correct*")]
        bad = [r for r in rs if st_[id(r)] in ("WRONG", "wrong*")]
        unv = [r for r in rs if st_[id(r)] == "unverified"]
        fail = [r for r in rs if st_[id(r)] == "failed"]
        ran = [r for r in rs if r["b2b"] and not r["timing_invalid"] and not r["skip"]]
        tfb = min(ran, key=lambda r: r["b2b"][0], default=None)
        tfp = min([r for r in ran if r["paced"]], key=lambda r: r["paced"][0], default=None)
        cr = [r for r in corr if r in ran]
        cfb = min(cr, key=lambda r: r["b2b"][0], default=None)
        cfp = min([r for r in cr if r["paced"]], key=lambda r: r["paced"][0], default=None)
        nw = [r for r in ran if r not in bad]
        nfb = min(nw, key=lambda r: r["b2b"][0], default=None)
        nfp = min([r for r in nw if r["paced"]], key=lambda r: r["paced"][0], default=None)
        ch = []
        if tfb and nfb and tfb is not nfb: ch.append("yes (b2b)")
        if tfp and nfp and tfp is not nfp: ch.append("yes (paced)")
        if not ch: ch.append("no")
        if len(cr) == 1 and len(nw) == 1: ch.append("only one correct path timed")
        graphs = sorted(set(r["wl"] for r in rs))
        w(f"| {dev} | {fam} | {date} | {', '.join(graphs)} | " + ", ".join(f"{lab(r)} {tim(r)}" + ("*" if st_[id(r)] == "correct*" else "") for r in corr) +
          " | " + ", ".join(f"{lab(r)} {tim(r)} ({st_[id(r)]})" for r in bad) + " | " + ", ".join(f"{lab(r)} {tim(r)}" for r in unv) +
          " | " + ", ".join(lab(r) for r in fail) + f" | {lab(tfb) if tfb else '-'}; {lab(tfp) if tfp else '-'} | "
          f"{lab(nfb) if nfb else '-'}; {lab(nfp) if nfp else '-'} | "
          f"{lab(cfb) if cfb else '-'}; {lab(cfp) if cfp else '-'} | {'; '.join(ch)} |")
        dd_rows.append([dev, fam, date, ";".join(graphs), ";".join(lab(r) for r in corr), ";".join(lab(r) for r in bad),
                        ";".join(lab(r) for r in unv), ";".join(lab(r) for r in fail), lab(tfb) if tfb else "",
                        lab(tfp) if tfp else "", lab(nfb) if nfb else "", lab(nfp) if nfp else "",
                        lab(cfb) if cfb else "", lab(cfp) if cfp else "", "; ".join(ch)])
    with open(os.path.join(HERE, "step10_developer_decision.csv"), "w", newline="") as f:
        cw = csv.writer(f)
        cw.writerow(["device", "workload", "date", "graphs", "correct", "wrong", "unverified", "failed",
                     "timing_only_fastest_b2b", "timing_only_fastest_paced", "fastest_without_wrong_b2b",
                     "fastest_without_wrong_paced", "fastest_verified_correct_b2b", "fastest_verified_correct_paced",
                     "changes"])
        cw.writerows(dd_rows)
    w("")
    w("Per device and workload, the latest session with a checked correct set (input to the D19 table):")
    w("")
    for (dev, fam) in OrderedDict(((k[0], k[1]), 1) for k in grp):
        sess = [(date, rs) for (d_, f_, date), rs in grp.items() if d_ == dev and f_ == fam]
        best = None
        for date, rs in sess:
            cr = [r for r in rs if status(r) == "correct" and r["b2b"] and not r["timing_invalid"]]
            if len(cr) >= 2 or (cr and any(r["check"] for r in cr)):
                best = (date, cr)
        if best:
            date, cr = best
            cr = sorted(cr, key=lambda r: r["b2b"][0])
            w(f"- {dev}, {fam}: {date}: " + " < ".join(f"{lab(r)} {r['b2b'][0]:.3f}" for r in cr) + " (b2b); paced: " +
              " < ".join(f"{lab(r)} {r['paced'][0]:.3f}" for r in sorted(cr, key=lambda r: r['paced'][0]) if r["paced"]))
        else:
            w(f"- {dev}, {fam}: no session with a checked accelerated path; only the CPU reference is known correct.")
    w("")
    # ---------------- wrong-path speed range (DA-09)
    cpu_b = lambda r: ([x for x in cpu.get((r["dev"], r["wl"], 1), []) if x[0] == r["date"]] or cpu.get((r["dev"], r["wl"], 1), []))
    wr = [(r, cpu_b(r)[0][1] / r["b2b"][0]) for r in k1 if status(r) in ("WRONG", "wrong*") and r["b2b"]
          and not r["timing_invalid"] and cpu_b(r) and r["wl"] not in ("padtest", "gathertest")]
    if wr:
        lo = min(wr, key=lambda x: x[1]); hi = max(wr, key=lambda x: x[1])
        w("## Speed of the wrong-output paths against CPU (DA-09)")
        w("")
        w(f"Every WRONG / wrong* path at K = 1 with a CPU timing of the same graph ({len(wr)} paths): CPU b2b / path b2b = "
          f"{lo[1]:.2f}x ({lo[0]['dev']} {lo[0]['date']} {lo[0]['wl']} {lo[0]['be']}) to {hi[1]:.2f}x ({hi[0]['dev']} {hi[0]['date']} "
          f"{hi[0]['wl']} {hi[0]['be']}); {sum(1 for _, x in wr if x < 1)} of them are slower than CPU. Report this full span, not "
          "only the fastest wrong paths.")
        w("")
        w("| device | session | graph | backend | status | CPU/path (b2b) |")
        w("|---|---|---|---|---|---|")
        for r, x in sorted(wr, key=lambda t: t[1]):
            w(f"| {r['dev']} | {r['date']} {r['run']} | {r['wl']} | {r['be']} | {status(r)} | {x:.2f} |")
        w("")

    # ---------------- cadence on Android (DA-15, C-S6.2a; author decision Q1 decision 11-28: short paragraph + small table)
    w("## Cadence on Android: paced / b2b at K = 1 (data-analysis review DA-15, C-S6.2a)")
    w("")
    w("Android 'paced' = deadline pacing every 1/30 s with sleep to the next deadline (see the header); b2b and paced are "
      "medians of repeat MEANS. Only paths whose b2b call is under 15 ms leave real idle time at 30 Hz ('sub-frame'); "
      "paths at >= 33 ms have no idle gap and are listed for completeness. Probes and timing-invalid rows left out. Status as in the "
      "developer-decision table.")
    w("")
    w("RE-20261129-1 P1: a path whose paced call takes at least the 33.3 ms period never sleeps under the catch-up rule, "
      "so its ratio is not an idle-gap penalty; such a row (only the Galaxy A56 LiteRT CPU ink, 70.9 ms paced, run while "
      "charging over USB with other apps open) is listed apart and left out of the sub-frame medians. The POCO NNAPI "
      "sub-frame row is also split by output status. P18: LiteRT CPU is the reference of the checks, labelled 'reference'.")
    w("")
    sub = [r for r in k1 if r["b2b"] and r["paced"] and not r["timing_invalid"] and not r["skip"] and r["wl"] not in ("padtest", "gathertest")]
    by = OrderedDict()
    PERIOD = 1000 / 30
    for r in sub:
        band = "sub-frame (b2b < 15 ms)" if r["b2b"][0] < 15 else ("15-33 ms" if r["b2b"][0] < 33.3 else ">= 33 ms (no idle gap)")
        if band != ">= 33 ms (no idle gap)" and r["paced"][0] >= PERIOD:
            band = "excluded: paced call >= 33.3 ms period"
        by.setdefault((r["dev"], r["be"], band), []).append(r)
    w("| device | backend | b2b band | n graph-sessions | paced/b2b median [min-max] | status of the paths |")
    w("|---|---|---|---|---|---|")
    bo = {"sub-frame (b2b < 15 ms)": 0, "15-33 ms": 1, ">= 33 ms (no idle gap)": 2, "excluded: paced call >= 33.3 ms period": 3}
    lab_st = lambda be, k: "reference" if be == "litert-cpu" and k == "correct" else k
    def line(dev, be, band, rs):
        x = [r["paced"][0] / r["b2b"][0] for r in rs]
        sts = collections.Counter(lab_st(be, status(r)) for r in rs)
        w(f"| {dev} | {be} | {band} | {len(rs)} | {st.median(x):.2f} [{min(x):.2f}-{max(x):.2f}] | {', '.join(f'{k} {v}' for k, v in sts.items())} |")
    for (dev, be, band), rs in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1], bo[kv[0][2]])):
        line(dev, be, band, rs)
        if be == "nnapi" and band.startswith("sub-frame") and len({status(r) for r in rs}) > 1:
            ok = [r for r in rs if status(r) == "correct"]; bad = [r for r in rs if status(r) in ("WRONG", "wrong*")]
            if ok: line(dev, be + ", verified correct", band, ok)
            if bad: line(dev, be + ", wrong output", band, bad)
    w("")
    w("Verified-correct accelerated paths against CPU, b2b vs paced (same session; CPU time / path time):")
    w("")
    w("| device | session | graph | backend | CPU/path b2b | CPU/path paced |")
    w("|---|---|---|---|---|---|")
    for r in sub:
        if r["be"] == "litert-cpu" or status(r) != "correct" or not r["check"]: continue
        c = [t for t in sub if t["be"] == "litert-cpu" and t["dev"] == r["dev"] and t["date"] == r["date"] and t["wl"] == r["wl"] and t["run"] == r["run"]] \
            or [t for t in sub if t["be"] == "litert-cpu" and t["dev"] == r["dev"] and t["date"] == r["date"] and t["wl"] == r["wl"]]
        if not c: continue
        c = c[0]
        w(f"| {r['dev']} | {r['date']} {r['run']} | {r['wl']} | {r['be']} | {c['b2b'][0] / r['b2b'][0]:.2f}x | {c['paced'][0] / r['paced'][0]:.2f}x |")
    w("")

    # ---------------- repair cost at K=1 (same session, 09-30 r4 vs r5)
    w("## Repair cost at K = 1, same session (09-30 r4 MIRROR_PAD vs r5 edge-concat, POCO NNAPI)")
    w("")
    w("| graph | MIRROR_PAD b2b [paced] | edge-concat b2b [paced] | edge-concat / MIRROR_PAD (b2b) |")
    w("|---|---|---|---|")
    for wl in ("heat_s32", "heat_s8", "grayscott_s8"):
        a_ = [r for r in rows if r["dev"] == "POCO X6 Pro" and r["date"] == "09-30" and r["run"] == "r4" and r["wl"] == wl and r["K"] == 1 and r["be"] == "nnapi"]
        b_ = [r for r in rows if r["dev"] == "POCO X6 Pro" and r["date"] == "09-30" and r["run"] == "r5" and r["wl"] == wl + "_ec" and r["K"] == 1 and r["be"] == "nnapi"]
        if a_ and b_:
            a_, b_ = a_[0], b_[0]
            w(f"| {wl} | {a_['b2b'][0]:.3f} [{a_['paced'][0]:.3f}] | {b_['b2b'][0]:.3f} [{b_['paced'][0]:.3f}] | {b_['b2b'][0] / a_['b2b'][0]:.3f} |")
    w("")

    # ---------------- discrepancies
    gc32 = ga["nnapi-fp32"]["gather 3-ch const idx"]; gc16 = ga["nnapi"]["gather 3-ch const idx"]
    g16 = ga["nnapi"]["gather 3-ch"]
    inkk = {r["K"]: r for r in rows if r["dev"] == "POCO X6 Pro" and r["wl"] == "ink_i32_ec_fs" and r["be"] == "nnapi"}
    s7r2 = [r for r in rows if r["dev"] == "Tab S7+" and r["run"] == "r2" and r["be"] == "nnapi-fp32"][0]
    w("## Discrepancies between READMEs and raw files")
    w("")
    w(f"1. 10-02 README, run 2: 'In fp16 mode the outputs take 2 distinct values per table'. True, but one of the two values is "
      f"fp16(table row 0), at {g16['n_row0']} of {g16['n']} cells (the other at cell {g16['not0_idx']}): the fp16 gathers ALSO return row 0. "
      "android/dump_check.py reported 'found in the table uniquely: 0%' for fp16 because fp16 rounding makes table values collide, "
      "not because the values are foreign.")
    w(f"2. 10-02 README: constant-index gather 'gives 27 distinct rows, nearly all row 0' (fp32). Raw: {gc32['n_row0']} of {gc32['n']} cells "
      f"({gc32['frac_row0']:.4f}) are row 0; the other {gc32['n_not0']} cells (image rows {gc32['not0_rows'][0]}-{gc32['not0_rows'][-1]}) hold other "
      f"table rows, and none of them is the requested one; correct cells = {gc32['n_correct']} (= the {gc32['n_want_row0']} cells whose "
      f"requested index is 0). fp16: {gc16['n_row0']} row 0, {gc16['int_like']} integer-valued cells (README: '127, 125, 126, 148, ... up to 175').")
    w("3. 10-02 README: 'the wrong cells ... are the driver's GATHER, not our graph and not the RESHAPE around it'. 'Not our graph' "
      "holds (CPU = NumPy exactly). 'Not the RESHAPE' is not shown: every GATHER in the probe sits between RESHAPEs (8 RESHAPE "
      "ops), and the int32 index ops are delegated too. The data localise the fault to the delegated GATHER/RESHAPE/int32-index "
      "portion of the route.")
    w("4. 10-02 README: 'the GATHER partition compiled on mtk-neuron (the driver rejects only the int32 MUL/ADD: MDLA ...)'. "
      "Not in results/ (placement.txt has only the TFLite lines). The git-ignored raw logcat shows 'compilation finished "
      "successfully on mtk-neuron' twice per mode for 3 partitions, and Neuron rejections from EDPA, MVPU and NEON as well as "
      "MDLA; 'rejects only' and which partition holds GATHER are not supported by the logs.")
    w(f"5. 09-30 README Finding 3: the ink's dye error 'is what fully uncorrelated values give ... so the gather returns values "
      f"from the wrong cells'. The 10-02 dump refines this: the NNAPI dye equals the every-gather-returns-row-0 prediction to "
      f"{g3(ink['max'])} (rms of CPU vs that prediction / range = {g3(ink['want_vs_pred_rms_of_range'])}, observed rms/range "
      f"{g3(ink['vs_want_rms_of_range'])}). The 0.205 in the README uses the INPUT std (0.2/sqrt(12) = 0.0577). The 09-30 ink models "
      "(float index, MIRROR_PAD) have no dumps, so row 0 is shown for the 10-02 graph only.")
    w(f"6. 10-02 README, run 3: 'K=4 and 8 values near 1e38, still finite'. Raw: maxabs {g3(inkk[4]['check'][1]['maxabs'])} (dye) and "
      f"pressure rms = maxabs = {g3(inkk[4]['check'][2]['rms'])} at K=4 (K=8 {g3(inkk[8]['check'][2]['rms'])}): the pressure field sits at the "
      "float32 maximum (3.40e38) everywhere, i.e. saturated, which a non-finite count does not catch.")
    w(f"7. 10-03 README, run 2 table: header says '% of the fp32 CPU output's range', but the nnapi-fp32 row (3.5e-8 / 6e-9, "
      f"9.6e-8 / 1e-8) is the raw fraction from check.txt ({g3(s7r2['check'][0]['max_of_range'])}, {g3(s7r2['check'][2]['max_of_range'])}), "
      "while the fp16 row is in percent (7.25 % = 0.0725). Mixed units in one table.")
    w("8. 09-30 README: padtest 'off by 0.189 ... on the border ring and exact inside'. Inside is fp16-rounded, not exact "
      f"(interior vs input max {g3(pa['int_vs_sym'])}); the probe ran with fp16 allowed only. dump_check.py's 'border' is a 4-cell band; "
      f"the fault is confined to the 1-cell ring ({pa['ring_n']} cells).")
    w("9. study plan D11 '[checked] manuscript line 512: 29 of whose 30 operations': the files show 30 operators, 29/30 "
      "nodes delegated with fp16 OFF (nnapi-fp32) and 27/30 with fp16 allowed (the bench's default nnapi), 3 partitions each. "
      "The manuscript must name the mode.")
    w("10. 09-22 README timing rows of the MIRROR_PAD graphs and the float-index ink on POCO NNAPI (e.g. APU 5.3x faster than "
      "XNNPACK for heat_s32) are timings of wrong-output paths (09-30 checks of the same models); READMEs of 09-30/10-02 already "
      "say so. No numeric mismatch found between README tables and the CSVs/check lines for the rows re-derived here.")
    w("")

    # ---------------- must not claim
    w("## What the paper must not claim")
    w("")
    w("- That the MediaTek APU/MDLA hardware or the Neuron driver alone computes MIRROR_PAD as reflect: the evidence is "
      "route-level (LiteRT 1.4.2 NNAPI delegate, fp16 allowed, HyperOS NNAPI, mtk-neuron); the executing sub-unit is not "
      "logged. The one-op probe was never run with fp16 off.")
    w("- That the gather probe is a one-operator probe or isolates GATHER: 30 operators (4 GATHER, 8 RESHAPE, int32 MUL/ADD, "
      "CAST, ...), 29/30 (fp32) or 27/30 (fp16) delegated in 3 partitions.")
    w("- That GATHER 'returns row 0' without qualification: exact for the three computed-index gathers in fp32 (all "
      "cells) and fp16 (all but one cell, fp16-rounded); the constant-index gather is row 0 at "
      f"{gc32['frac_row0']:.1%} (fp32) / {gc16['frac_row0']:.1%} (fp16) of cells and wrong elsewhere (other rows; integer garbage in fp16).")
    w("- That the edge-concat rewrite fixes the ink or gives it full delegation (335/342 at K=1; 777/2694 at K=8); it repairs "
      "the three stencils only.")
    w("- Any APU speed-up computed from the MIRROR_PAD graphs (09-22/24: 5.3x, 4.7x, 10.5x vs CPU at K=1) or any POCO NNAPI ink "
      "timing (39-53 ms) as usable performance. Correct-output POCO NNAPI vs CPU at K=1 (10-02, same session): " +
      ", ".join(f"{fam} {next(r for r in rows if r['date']=='10-02' and r['wl']==fam+'_ec' and r['K']==1 and r['be']=='litert-cpu')['b2b'][0] / next(r for r in rows if r['date']=='10-02' and r['wl']==fam+'_ec' and r['K']==1 and r['be']=='nnapi')['b2b'][0]:.2f}x"
                for fam in ("heat_s32", "heat_s8", "grayscott_s8")) + " (the CPU rows of the MIRROR_PAD graphs also carry the pad handicap).")
    w("- That Qualcomm's (Tab S7+) GATHER is correct: NNAPI claims 43/342 ink nodes there and op-level placement is not "
      "logged; what is shown is that the Tab S7+ NNAPI route returns the CPU result in fp32 mode (max 9.6e-8 of range) and is "
      "within 1 % for the stencils. Its fp16 ink error (5.6-8.4 % at K=1) is out of tolerance; the half-precision-coordinate "
      "reading is the README's analysis, and why K=4/8 are 20-100x closer is unexplained.")
    w("- Anything about GLES output correctness (never checked on any device), about A56 outputs (never checked), or that the "
      "A56 'nnapi' row ran on an NPU or through an NNAPI device: no Replacing line, XNNPACK off, so it timed LiteRT builtin CPU kernels.")
    w("- Tab S7+ 10-03 run 2 timings (three concurrent benches; README).")
    w("- That the current LiteRT delegate or a newer driver behaves the same: NNAPI is deprecated (Android 15) and only "
      "LiteRT 1.4.2 on these builds was tested (DESIGN: say this in the section, not only in Threats).")
    w("")

    out = "\n".join(L) + "\n"
    open(os.path.join(HERE, "step10_android.md"), "w").write(out)
    print(out)

if __name__ == "__main__":
    main()
