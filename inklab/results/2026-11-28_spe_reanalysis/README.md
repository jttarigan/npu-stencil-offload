# SPE re-analysis, study plan steps 3-11 (2026-11-28, no device, no new data)

Design: the study design approved 11-25, with the design review's step changes. Steps 1-2 are in `results/manifest.csv`,
`results/COVERAGE.md` and the `summary_v2_*` files of the 11-22 folders. Every table here is generated from the raw
CSVs; regenerate with (from `inklab/`):

    python3 netime/spe_steps.py all    # steps 3, 4, 5+8, 7
    python3 netime/spe_app.py          # steps 6+11 (one application section, design review Q4) and step 9
    .venv-tf/bin/python results/2026-11-28_spe_reanalysis/step10_android/step10_android.py   # step 10 (Android; needs numpy)

| step | file | figure / table data |
|---|---|---|
| 3 cadence (H1, budget share, reversal check) | `step3_cadence.md` | `step3_cadence.csv` (Table 2, Fig. 4) |
| 4 transitions (H2b, predecessor check) | `step4_transitions.md` | `step4_fig3_transitions.csv` (Fig. 3) |
| 5 + 8 placement vs cost (H5, association) | `step5_8_placement.md` | `step5_8_table4.csv` (Table 4) |
| 6 + 11 application (RQ5) and 9 GPU accounting | `step6_9_11_application.md` | `step6_fig5_ingame_calls.csv` (Fig. 5), `step9_gpu_per_frame.csv` |
| 7 batching, two A14 sessions | `step7_batching.md` | `step7_fig6_batching.csv` (Fig. 6) |
| 10 Android correctness (H6a-c) | `step10_android/step10_android.md` | `step10_android/step10_fig7_mirrorpad.csv` (Fig. 7) |

## Results against the approved hypotheses (detail and exact numbers in the step files)

**Revised 11-28 evening after data-analysis review** (verdict: ready with caveats; author decisions in
its recap). Script fixes: step 4 hot level per switch (DA-03), Panel B nominal-only ratio + p05-p95, Panel C paired
per-block estimator (Q5), D19 tie margin 0.05 ms + fixed-gap block (Q4), Android cadence and wrong-path tables (Q1,
DA-09), timer audit (`TIMER_AUDIT.md`).

- **H1 (cadence), per protocol, never pooled.** Paced-grid (Panel A): 32 of 34 mobile Core ML cells supported, 2
  inconclusive (heat s32 Core ML GPU path, A14 1.76x and A15 1.85x), none contradicted (of the 34: 18 on phones, 16
  on iPads); the archived M5 Air adds 10 of 10 supported, reported apart. Fixed-gap (Panel B, 11-22, phones): 8 of 8
  supported; A17 Pro ink NE is supported on the cell ratio 2.34 but inconclusive on the conservative pairing 1.83 (min of the 33 ms repeats over max of the gap-0 repeats; per-repeat 1.87 / 3.16)
  (gap-0 cell unsettled), so the A17 Pro number is the standard-cell pair 3.72 (D4). Deadline (Panel C, B3 A14 /
  B4 A17 Pro): 6 of 6 supported; paired per-block ratios, e.g. B4 heat s32 NE 2.18 (frozen pooled estimator 2.26,
  used unchanged in the B4 scorecard). Thermal: the 11-22 gap-0 and 33 ms ink NE cells were non-nominal on every call (A14 and
  A17 Pro, after the 240 s ink NE warm-up); A17 Pro ink CPU 50 % of calls, nominal-only 33/0 = 8.07 (all calls 8.08).
- **Metal GPU execution is not invariant everywhere.** paced/b2b 0.98-1.01 on A12X, A14, A15 and 0.90-1.02 in the
  fixed-gap cells (A14, A17 Pro); 4.9x on the A19 Pro (thermal fair on every row) and 3.8-7.5x on the archived M5.
  `metal-exec` is the command buffer's GPU span (TIMER_AUDIT.md), so compute vs wake-up cannot be split: caveat, no
  mechanism.
- **Cadence is not Core ML only (DA-15).** Android sub-frame paths (b2b < 15 ms) also rise at 30 Hz: LiteRT CPU
  (XNNPACK) median 2.3-5.3x per device, GLES 1.7-4.1x, LiteRT GPU 1.4-1.8x, POCO NNAPI 1.4x (1.2-2.1); paths at >= 33
  ms have no idle gap and stay near 1.0 (`step10_android.md`, cadence section). Verified-correct POCO NNAPI vs CPU
  rises from 2.16x b2b to 4.81x paced on heat s8 (edge-concat).
- **Developer decision / rank change (D19, withdraw rule + 0.05 ms tie margin).** Paced-grid: robust reversals only on
  the A15 iPad mini (ink K=1 and K=8: NE-selected fastest b2b, Metal fastest paced). The A12X heat s32 K=1 reversal is
  a tie (repeat ranges 0.2 us apart) and the A14 ink K=1 reversal does not survive (ranges overlap). Fixed-gap, phones:
  robust reversals on A14 ink (NE-selected -> Metal) and A17 Pro ink and heat s32 (Core ML CPU -> Metal). Budget share,
  ink K=1, A14: NE-selected 31 % / CPU 34 % of 33.3 ms paced-grid, 28 % / 38 % fixed-gap (4-5 % back to back). Phone
  outputs were not checked on device; the ranking assumes the Mac-checked outputs (D13, author decision Q3).
- **H2a (gap dependence).** Every Core ML 33 ms cell lies above its gap-0 cell on both repeats (step 3 panel B).
- **H2b (transition shape).** Supported by the rule as frozen: on every qualifying switch into the 33 ms cell call 0
  carries 2-3 % of the penalty on ink (NE-selected and CPU, A14; CPU, A17 Pro) and 21 % on A17 Pro ink NE-selected,
  90 % by call 3-5. Untested at 33 ms for heat s32 (the shared seed put every heat s32 33 ms cell after a cold cell).
  Outside the rule: onset follows elapsed time (about 100-260 ms of rebuilt low-duty time on every ink switch; start
  times not logged, so elapsed time is nominal); heat s32 NE pays 0.63-0.99 (A14) and 0.03-0.60 (A17 Pro) of its
  small penalty on call 0 after one 100 ms gap. Recovery: NE-selected ink 68-124 calls, CPU ink 9-15.
- **H5 (placement, association).** Within the A14 at fixed K the one graph with a large planned CPU cost share (ink,
  0.46 at K=1) has by far the largest absolute penalty at every K (+9.0 ms vs +0.9-1.3 ms); among small shares
  (0.03-0.19) the penalty does not follow the share. A15, A17 Pro, A19 Pro: no variation in the plan. M5 heat s8 (plan
  changes with K) is NOT used: confounded with K, and at fixed K its absolute penalty is below ink's (DA-10). Wording:
  "is associated with", resting on the A14 ink contrast; cost shares are planner estimates. A14 plan identical in both
  sessions.
- **Batching, two A14 sessions (D5, D11, G-C4).** Back to back per step rose 1.45 -> 3.68 ms (K 1->8) in September and
  1.17 -> 1.32 in November; paced fell in both (10.49 -> 6.30; 9.15 -> 5.38). The large September increase did not
  recur; the "what differed" table names iOS, build, session order, warm-up and power (September plugged in per its
  README, not logged; November unplugged, logged), no cause.
- **Power state (DA-06).** All November iOS sessions ran unplugged (logged batteryState: 11-22 gap sweep 100 -> 95 % on
  A14 and 80 -> 75 % on A17 Pro, B3 95 %, B4 80 %); September iOS sessions plugged in (READMEs); M5 Air on battery. Caller
  conditions (helper, QoS) ran on two chips (B3 A14, B4 A17 Pro). Untested: a controlled plugged vs unplugged contrast.
- **Caller conditions, B3/B4 (RQ2).** B4 confirmatory scorecard: 12 of 15 rule rows met as frozen; not met: R3 ink NE helper
  0.391 > 0.35 ms and R5 dThread/dWall 0.69 / 0.66 on the NE paths; prediction missed on R2 ink NE (met, predicted not). H4 holds on
  CPU-only (1.00) and A14 ink NE (0.96), not on A14 heat s32 NE (0.77-0.80) or A17 Pro NE (0.66-0.69). Real periods:
  default and userInitiated 38.4 ms, UI 34.4, utility 94.9-108.4. heat s32 NE b2b was unsettled after the warm-up in
  both B3 and B4: report pooled and settled baselines. C0 not run (CPU OS-clock vs Core ML overhead not separable).
- **Application (RQ5, ecological validation).** In-game sync per-call medians sit at the paced level: A14 npu 8.90 /
  9.07 ms (paced 10.49, b2b 1.45), npu4 33.2 / 33.4 (paced 32.5); A15 npu 2.91 / 2.92 (paced 2.28, b2b 1.00), npu4
  5.92 / 5.93 (paced 4.60). Graph variant and splat/copy work inside the timer: a level comparison only. One
  application; A14 games hand-played.
- **Step 9 (Section 6.4 correction).** The prepass runs every frame. On the scripted A15 the in-frame GPU step lies
  between 0.54-0.86 ms (gpu - npu = prepass minus upload, lower bound) and 0.91-1.03 ms (gpu - off = prepass plus
  draw, upper bound), bracketing the standalone 0.63 ms: report the bounds, not "0.9-1.0 ms". The A14 hand-played
  games do not resolve it (between-game variation 3.5 ms/frame). Eq. (2) and "GPU time returned" are dropped.
- **H6a-c (Android, step 10).** All three supported; contradiction rules were set after the data (post-hoc, the paper
  says so). H6a: the one-op symmetric MIRROR_PAD probe on POCO NNAPI (1/1 node delegated) returns reflect values on
  all 772 border cells (within 3.05e-5; 0.189 off symmetric). H6b: a 30-op gather-subgraph probe (29/30 nodes
  delegated fp16 off, 27/30 fp16 on) returns table row 0 from every computed-index gather; the fault is in the
  delegated GATHER/RESHAPE/int32-index part, GATHER is not isolated. H6c: all 24 edge-concat stencil conditions pass
  (worst 0.204 % of range, 1 % tolerance) fully delegated; the edge-concat ink fails at every K with the row-0
  signature. Wrong-output paths span 0.13x to 10.9x of CPU speed (3 of 15 slower than CPU), so a timing-only table can
  flip the winner; correct POCO NNAPI stencils are 2.2-4.0x faster than CPU b2b. Scope: legacy NNAPI via LiteRT 1.4.2,
  deprecated in Android 15, stated in the section.
- **Frames and delivered steps (step 11).** A15: every backend holds 60 Hz. A14: sync backends lose frames (npu up to
  8 %, npu4 about 16-18 % long, p95 50 ms); npua 0.0-0.5 % and 29.8-29.9 steps/s.

## Not done here (later steps)
- C0 (native CPU control) and on-device output dumps: not run (author decision, 11-28, data-analysis Q2/Q3): "not tested" in Threats.
- Zenodo bundle (models, generators, harness, standalone reproducer, raw CSVs, manifest.csv, these tables; game private)
  when the data set is final (DESIGN Q7).
