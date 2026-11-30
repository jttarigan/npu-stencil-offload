# Idle-gap sweep, iPhone 12 (A14) and iPhone 15 Pro (A17 Pro), 2026-11-22 00:11-00:33 WIB

Sessions B1 + B2 of the study plan. Times are local (UTC+7).
InkBench launch argument `gaps` (inklab/ios/main.swift, added 2026-11-22; default runs unchanged):
240 s ink-on-NE warm-up (not logged), then K = 1, ink and heat s32, Core ML `ne` (cpuAndNeuralEngine) and
`cpu`, Metal wall + GPU execution; an idle gap after every call of 0, 1, 4, 16, 33, 100 ms (usleep) and
one 33 ms cell where the calling thread SPINS; 300 calls per cell, every call logged; 2 repeats, gap order
shuffled per repeat (SplitMix64 seed 0x5EED0B1). Then the standard ink NE cells (K = 1, 2, 4, 8; back to
back 3 x 300, paced 2 x 10 s) as a second session of the September sweep. Summaries: summary_A14.md,
summary_A17Pro.md (`python3 netime/gapsweep.py <gaps csv> [--old <Sept bench csv>] --md`).

Conditions: both on their chargers, unlocked, app in front, timed on the phone (Mac only launched and
pulled). A14: iOS 27.0.1, battery 95-100 %. A17 Pro: iOS 27.2.1, 75-80 % (80 % limit). Thermal state
"fair" (1) during the ink NE cells (run first, right after the warm-up) on both phones and part of the
A17 Pro ink CPU cells; nominal (0) for everything else. Placement unchanged from September on the A14
(ink: resample + 20 ops on the CPU); A17 Pro: all 16 models wholly on the NE.

## Corrections (2026-11-22 00:5x, after the round-2 re-analysis, checked against the tables)
- A17 Pro ink NE "1.9x" rests on an unsettled gap-0 cell (repeat medians 1.325 / 0.766); against the
  standard back-to-back cell (0.665 ms) the 33 ms penalty is about 3.7x.
- "Saturates by ~16 ms" holds for A14 ink NE only; A14 ink CPU (10.0 at 16 ms, 12.65 at 33), heat NE and
  A17 Pro ink NE keep rising.
- A17 Pro GPU execution is flat in the median only (a fast mode near 0.3 ms in 15-30 % of calls).
- Spin removes ~100 % of the penalty on the Core ML CPU path and ~98 % on A14 ink NE, but ~80 % on A17 Pro
  ink NE: an engine-side share is not excluded there.

## Findings as first written (medians per call, ms; x = ratio to gap 0)
1. **The cadence penalty is a dose-response, saturating by ~16 ms of idle.** A14 ink NE 1.17 (gap 0) ->
   2.96 (1 ms) -> 5.08 (4) -> 9.23 (16) -> 9.26 (33) -> 9.30 (100): 7.9x. A14 heat NE 0.51 -> 1.39 at 33 ms
   (2.7x). A17 Pro ink NE 1.28 -> 2.45 (1.9x), heat NE 0.51 -> 1.67 (3.3x). Core ML CPU path largest:
   A14 ink 1.32 -> 12.65 (9.6x), A17 Pro ink 0.94 -> 7.61 (8.1x).
2. **Keeping the calling thread busy removes most of it** (reworded 2026-11-28, step 2). 33 ms gap with the
   caller spinning: A14 ink NE 1.35 (vs 9.26 sleeping), heat NE 0.51 (vs 1.39), ink CPU 1.32 (vs 12.65);
   A17 Pro ink NE 1.02 (vs 2.45), heat NE 0.57 (vs 1.67). Spin is a control, not a mechanism: it shows that
   an idle caller pays the penalty and a busy one does not. No clock, core or power-state reading was taken,
   so nothing here says why (the first wording, "the caller's core cooling down / clocking down", is
   withdrawn). On the A14, B3 (11-22) found that a second spinning thread removes it as well, so it is not
   tied to the calling thread there. Share removed: about 100 % on both Core ML CPU paths and both heat NE
   paths, 97-98 % on A14 ink NE, 80-81 % on A17 Pro ink NE against the standard back-to-back cell
   (0.35 ms left; an engine-side share is not excluded).
3. **GPU execution does not show the penalty in the median** (reworded 2026-11-28, step 2): A14 ink 0.74-0.75
   ms and heat 0.69 ms at every gap; A17 Pro ink 0.49-0.58 and heat 0.51-0.58. The A17 Pro has a fast mode
   (below 0.4 ms) in 23-28 % of calls at 16 and 33 ms (sleep and spin) and in 0-6 % at the other gaps, so its
   distribution is not flat. Standalone Metal wall time rises 1.1-1.2x by 100 ms.
4. **Second session of the September A14 standard cells:** paced/back-to-back reproduces (K=1: 9.15 vs
   1.17 ms, Sept 10.49 vs 1.45). **The back-to-back batching reversal does NOT reproduce:** per step
   1.17, 1.25, 1.30, 1.32 ms at K = 1, 2, 4, 8 (Sept 1.45, 2.15, 3.13, 3.68), same placement plan, iOS
   26.6.1 -> 27.0.1. Paced still improves with K (9.15 -> 5.38).
5. A17 Pro standard cells: back to back 0.67 -> 0.33 ms per step (K 1 -> 8), paced 2.47 -> 0.92.

## Step 2 re-analysis (2026-11-28, study plan step 2 + design review)
New tables: `summary_v2_A14.md`, `summary_v2_A17Pro.md` (`python3 netime/gapsweep.py <gaps csv> [--old <Sept bench
csv>] --md`; the 11-22 `summary_*.md` stay as first written). Added: median of the two repeat medians as the main
statistic, the pooled and last-200-call medians beside it, first 30 / last 200 calls per cell, per-repeat ratios to
the gap-0 cell (paired), the ratio to the standard back-to-back cell for ink NE, calls above nominal thermal and the
nominal-only median per cell, the cell that ran before each cell, and the spin share per repeat.
- **Real gap and period are unknown:** start times were not logged in this mode, so every axis is the requested
  gap (B3 logs them; there the default-QoS 33.3 ms deadline cells ran at a real period of about 38 ms).
- **Unsettled baselines:** A17 Pro ink NE gap 0 has first 30 / last 200 = 2.29 and repeat medians 1.325 / 0.766
  (last 200: 0.873); its per-repeat ratio at 33 ms is 1.87 / 3.16, against 3.68 to the standard cell. A14 ink NE
  gap 0 (2.36) and A17 Pro heat NE gap 0 (2.15) also start slow but settle within the cell (last 200: 1.156 and
  0.502). Use the standard cell (ink NE) or the last-200 median as the warm reference, and say so.
- **Transitions (first 30 / last 200, pooled over the two repeats):** gap-0 cells start slow, 1.08-2.36x on the
  A14 and 1.19-2.29x on the A17 Pro (ink NE the slowest on both). Spin cells start at 0.98-1.01 whatever ran before.
  Cells at 16 ms and above: 0.87-1.04. The 1 and 4 ms cells range 0.55-1.28; their two repeats had different
  predecessors, so the pooled ratio mixes a hot and a cold start. Per-predecessor analysis against call index is
  step 4.
- **Thermal:** A14 ink NE ran "fair" in 300-600 of 600 calls in every cell. Where both states occur, the
  nominal-only median is within 0.03 ms of the pooled one, except at 4 ms: repeat 1 (fair) 5.938, repeat 2
  (nominal) 4.980, so heat and the different predecessor (100 vs 1 ms) cannot be told apart there. A17 Pro: ink NE all fair; ink CPU 0, 33, 33 spin and 100 ms partly fair
  (nominal-only medians within 0.005 ms).
- **Statistic of the standard cells:** each repeat row is a MEAN per call (b2b: loop wall time / 300; paced: busy
  time / calls), and the table gives the median of the repeat means. The September paced rule is a fixed deadline
  grid with catch-up, which is neither the fixed gap here nor B3's moving deadline. Name the rule wherever a paced
  number appears.
