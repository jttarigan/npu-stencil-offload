# B4 caller-context cells, iPhone 15 Pro (A17 Pro), 2026-11-28 07:50-08:02 WIB

The study's one confirmatory run: predictions written and frozen by hash before the run (06:37, times local
UTC+7; addendum 1 before the run; the rules are coded in `netime/callerctx.py --check`). The run code passed a
code review first (fixes marked in the code, no change to the timed path). Same cells as B3 (`gaps2`): K = 1; ink NE-selected, heat s32 NE-selected, ink
Core ML CPU; 8 cells; 3 blocks; 60 settle + 200 logged calls per cell. Placement: all four graphs wholly on the NE
(`placement_*.csv`). Table: `summary_v2_A17Pro.md` = `python3 netime/callerctx.py gaps2_*.csv --md --check`.

**Conditions.** Time window 07:45-08:25. **Unplugged** at 80 % for the whole run (iOS battery state "unplugged", level 80 % at start, after
the warm-up and at the end; iOS reports 5 % steps), the authors' decision and a deviation from the plan's charger
condition (addendum 1). The phone fast-charged until about 07:20, so the run started 07:50:03 (30-min rule). Low
Power Mode off; thermal nominal in all 14,400 rows; iOS 27.2.1; Xcode 27.2; untimed `gaps2 quick` warm-up launch
07:45:25 (clean, not analysed). Mac launcher at nice 5 (lab-wide setting 11-28; the run is timed on the
phone). App terminated and checked gone 08:02:50. Complete: 72 of 72 path x cell x block groups of 200 calls; no
failed predictions (DONE.txt written).

## Frozen rules against the predictions
| Rule | ink NE | heat NE | ink CPU | Predicted | Outcome |
|---|---|---|---|---|---|
| R1 sleep/b2b >= 2 | 2.99 pooled / 3.02 settled | 2.26 / 2.65 | 8.06 / 8.05 | supported on all paths | **as predicted** (ink NE lower than the predicted ~3.5) |
| R2 spin - b2b <= 0.35 ms | 0.305 / 0.313 | -0.08 / 0.005 | 0.02 / 0.02 | met, met; **not met for ink NE** | **ink NE prediction wrong**: met, 0.31 ms (inside the predicted 0.3-0.45 residual, under the threshold) |
| R3 helper - b2b <= 0.35 ms | **0.391 / 0.399** | -0.12 / -0.04 | 0.08 / 0.08 | same verdicts as R2 | heat, CPU met; ink NE **not met** (so "same as R2" fails on ink NE). Pooled ink NE not met in 2 of 3 blocks (block 1: 0.315) |
| R4 alternatives remove < 50 % | UI 0.02, render60 -0.01, queue -0.02 | 0.05, 0.02, 0.01 | -0.05, 0.12, -0.05 | met on all | **as predicted** |
| R5 dThread/dWall >= 0.8 | **0.69** | **0.66 / 0.65** | 1.00 | met on CPU, not met on the NE paths | **as predicted** |
| R6 abs(helper - spin) <= 0.15 ms | 0.086 | 0.042 | 0.060 | met on all | **as predicted** |

All verdicts hold in every block except R3 ink NE pooled (above). Nominal-only = all data (no row above nominal).

## What it shows (median per call, ms; no mechanism named)
1. **The sleep penalty appears on a second chip under the same design.** A17 Pro: ink NE 2.01 vs 0.67 b2b, heat NE
   1.28 vs 0.56 (0.48 settled), ink CPU 7.58 vs 0.94. Smaller in ms than on the A14 (9.23 / 1.44 / 12.65), larger on
   the CPU path than on the NE paths, as on the A14.
2. **QoS, ordinary frame work and the async queue do not remove it** on any path (R4); render60 removes 12 % on the
   CPU path (A14: 32 %). Utility QoS oversleeps (periods 95-97 ms) and costs 5-13 % more.
3. **Spinning (caller or helper) removes most of it but not all on ink NE:** 0.31 ms (caller) and 0.39 ms (helper)
   stay above b2b, i.e. spin removes 77 %, helper 71 % of ink NE's 1.33 ms penalty; heat NE and ink CPU go to b2b
   (within 0.08 ms). The 11-22 gap sweep left 0.35 ms on this path too (80 % removed). Not attributed.
4. **Thread CPU time explains less of the extra time on the NE paths** (69 % and 66 %; A14: 96 % ink NE, 80 % heat
   NE); on the CPU path it explains all of it (100 %). With the whole graph planned on the NE, about a third of the
   extra wall time on this chip is not CPU time of the calling thread (where it goes is not visible here).
5. Real periods as on the A14: default-QoS sleep cells 38.3-38.4 ms, UI 34.4, spin and render60 33.33.

## Differences from B3 to name in the text
Chip and plan (wholly NE vs 45 % of the ink plan's cost on the CPU), iOS 27.2.1 vs 27.0.1, **unplugged vs on the
charger** (but see the open question), the code review harness fixes (no change to the timed path), the quick warm-up
launch. **Open question:** the B3 and 11-22 gap-sweep `start.txt` files also show iOS battery state 1
("unplugged") although their READMEs say "on the charger"; iOS's 5 % battery steps cannot settle it (B3 95 % flat,
gap sweep 100 -> 95 % in the first quarter).
