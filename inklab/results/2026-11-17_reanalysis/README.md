# Re-analysis of existing logs for an earlier manuscript revision (2026-11-17, no new runs)

Asked for by an external review (M1, M5).

## async_steps.tsv: delivered fluid steps in the async (`npua`) game runs (M1)
`python3 device/game_frames.py <dir> --steps`. In async mode a frame's inkMs is non-zero only when it launches a
step, and a launch needs the previous step done (the game's asynchronous ink advance), so launches = steps delivered.
Intended = 30 Hz x the frame dt clamped to 50 ms (the fluid's own clock, main.swift InkFrame dt).
- iPhone 12 (A14), game_full: 3,433 steps in 115.2 s = 29.81/s, 0.0 % short of the 30 Hz clock; finale 29.95/s.
  Launch gaps: median 33.0 ms, 18 of 3,432 (0.5 %) over 50 ms, longest 68 ms after start-up (694 ms = the first frame).
- iPad mini 6 (A15), game_auto / game_auto_r2: 29.85 / 29.84 steps/s, 0.0 % short; finale 29.94 / 30.00.
  One gap over 50 ms each (exactly 50 ms), median 33.0 ms.
- "play" longest gap (about 8 s) is an artefact of the phase split: frames after the finale (win panel) fall
  below the instance threshold and count as play, so the gap spans the finale.
- Not in the logs: event-to-display delay and field age.

## bootstrap_ab_gain.md: 95 % bootstrap intervals for a, b and the observed K=8 gain (M5)
`python3 netime/bootstrap_ci.py <csv> --md` (seed 1, 4000 resamples, 3 repeats per K, within one session).
Reproduces the paper's a and a-interval columns exactly. Gain = t(1) / (t(8)/8), observed, not the model's.
