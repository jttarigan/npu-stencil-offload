# B3 caller-context cells, iPhone 12 (A14), 2026-11-22 01:00-01:12 WIB

Session B3 of the study plan. Times are local (UTC+7).
InkBench launch argument `gaps2` (inklab/ios/main.swift `gaps2()`): K = 1; ink NE-selected, heat s32 NE-selected,
ink Core ML CPU; 10 s paced warm-up per path (no 240 s warm-up); 8 cells, 3 blocks, path and cell order shuffled
per block (SplitMix64, a different seed per block); each cell runs 60 unlogged calls of its own pattern, then
200 logged. Paced cells use 33.3 ms deadlines (a late call moves the schedule; no catch-up). Per call: start time,
measured wait before it, wall time, calling-thread and process CPU time over the call (clock_gettime), QoS class.
Cells: b2b; sleep (bench thread, default QoS); spin; sleep on a user-interactive thread; sleep on a utility thread;
helper (caller sleeps while a second thread spins); render60 (2 ms work every 16.7 ms frame, call every 2nd frame);
queueIN (the call dispatched to a serial `.userInitiated` queue on the deadline, the game's async pattern).
Conditions: on the charger, battery 95 %, thermal nominal (0) for all 14,400 rows, iOS 27.0.1, Xcode 27.2,
timed on the phone. Table: summary_A14.md.

## Findings (median per call, ms)
1. **The sleep penalty replicates** (session 3 on this phone): ink NE 9.23 vs 1.16 b2b (8.0x), heat NE 1.44 vs 0.55
   (2.6x), ink CPU 12.65 vs 1.29 (9.8x); block medians agree within 0.05 ms.
2. **QoS does not remove it.** User-interactive: ink NE 9.00, heat NE 1.39, ink CPU 12.01 (2-5 % lower). Utility
   oversleeps (~90 ms waits) and costs about the same. The "harness thread has low QoS" objection is closed.
3. **Ordinary application callers pay it.** render60 (2 ms of frame work every 16.7 ms): ink NE 9.08, heat NE 1.41,
   ink CPU 9.06. The async `.userInitiated` queue: 9.03, 1.43, 11.37. Async protects the frame, not the cost.
4. **A second spinning thread keeps the call warm, as the caller spinning does** (heading narrowed 2026-11-28 per
   KS D6: one helper thread at default QoS was tested, not "any busy thread"). helper (caller sleeps, another thread spins):
   ink NE 1.37, heat NE 0.55, ink CPU 1.35, the same as the caller spinning (1.32 / 0.51 / 1.29). So the effect is
   not tied to the calling thread: inference, CPU-cluster or system power state, no clock reading.
5. **The extra time is CPU time on the calling thread.** Thread CPU per call tracks wall time: ink NE 8.47 of 9.23
   (b2b 0.76 of 1.16), ink CPU 12.62 of 12.65 (b2b 1.28 of 1.29), heat NE 0.90 of 1.44 (b2b 0.19 of 0.55). The
   caller's thread is running (computing or busy-waiting inside Core ML), not blocked, during the extra time; a
   pure wait does not fit. CPU time shows that the thread ran, not why (computing, polling, or the same work run
   more slowly cannot be told apart; KS D7, wording narrowed 2026-11-28). No named mechanism. Per the H4 rule
   (dThread / dWall >= 0.8): ink NE 0.955 and ink CPU 0.998 meet it; heat NE 0.80 pooled and 0.77 against the
   settled baseline does not.
Cost of the keep-awake: the helper adds a full core of spinning (process CPU 3.1 ms per ink NE call vs 0.8).

## Step 2 re-analysis (2026-11-28, design review: F1, F2, S4)
`summary_v2_A14.md` = `python3 netime/callerctx.py gaps2_*.csv --md --check` (the frozen B4 analysis, run on B3; the
11-22 `summary_A14.md` was made ad hoc and agrees with it to the last digit).
- **`wait_ms` (F2):** time from the top of the loop iteration to the call start. Sleep, spin, QoS and helper cells:
  the idle before the call. queueIN: the queue latency after the deadline (0.1 ms). render60: the 2 ms of frame
  work. b2b: 0.
- **Real periods (F1),** median call start to call start, ink NE: b2b 1.19 ms, spin 33.33, sleep 38.40,
  sleep_qosUI 34.41, sleep_qosUtility 96.34, helper 38.34, render60 33.33, queueIN 38.39 (heat NE and ink CPU within 0.05 ms,
  except utility: 98.81 and 108.37). usleep wakes about 5 ms late at default QoS, about 1 ms at user-interactive and 63-75 ms at utility,
  and a late call moves the schedule. So the "fixed 33.3 ms period" held only for spin and render60; the other
  paced cells ran 34-38 ms (utility 96-108). The gap sweep puts the A14 penalty at its plateau from 16 ms on, so the
  QoS and queue verdicts do not depend on it, but the text must give the real periods.
- **Settle check (S4):** last third / first third of each cell's 200 logged calls is 0.98-1.01 in 23 of 24 cells.
  The exception is **heat NE b2b** after a sleeping cell (all 3 blocks): first third 1.20 ms, last third 0.44 ms;
  in blocks of 20 calls it falls 1.25 -> 0.44 over about 140 logged calls. So 60 settle calls are not enough for
  that cell, and its pooled median (0.548) is not a warm baseline. Against the settled baseline (last third):
  heat NE sleep / b2b 3.28 (pooled 2.62), spin - b2b +0.07 ms, helper - b2b +0.11 ms (both still within 0.35).
- **Paired block effects:** penalty per block ink NE 8.05-8.10 ms, heat NE 0.88-0.92, ink CPU 11.34-11.37; share
  removed by spin 0.98 / 1.01-1.05 / 1.00, by helper 0.97 / 0.97-1.01 / 0.99; by UI QoS, render60 and queueIN at
  most 0.08 on the NE paths; on ink CPU render60 removes 0.32, queueIN 0.11, UI QoS 0.06 (same in every block).
