# Timer-boundary audit (D16, D17; data-analysis review DA-14), 11-28

Read from the harness sources as run: `inklab/ios/main.swift` (InkBench, iOS) and
`inklab/android/app/src/main/kotlin/org/inklab/bench/{MainActivity,LiteRtStep,GlesStep}.kt` (Android). No code changed.

## Clocks
| quantity | clock | note |
|---|---|---|
| iOS wall | `DispatchTime.now().uptimeNanoseconds` (mach absolute time, ns) | monotonic; stops in device sleep (screen stays on during runs) |
| iOS thread CPU / process CPU (gaps2 only) | `clock_gettime(CLOCK_THREAD_CPUTIME_ID / CLOCK_PROCESS_CPUTIME_ID)` | read right before and after the call, same thread |
| Metal GPU execution (`metal-exec`) | `MTLCommandBuffer.gpuEndTime - gpuStartTime` (s, host time base) | GPU-side span of that one command buffer; whether it includes GPU wake-up after idle is not documented by Apple (A19 Pro / M5 caveat) |
| Android wall | `SystemClock.elapsedRealtimeNanos()` | monotonic, counts deep sleep |

## What lies inside each timer
| path | inside the timer | outside the timer |
|---|---|---|
| Core ML (iOS) | `model.prediction(from: provider)`: input binding, the run, output allocation/copy by Core ML | input MLMultiArrays (built once at load, reused); the returned output is **never read** |
| Metal (iOS) | command-buffer creation, encoding of K steps, `commit`, `waitUntilCompleted` | texture/pipeline creation (once); no readback |
| LiteRT (Android) | `rewind()` of the input/output ByteBuffers + `runForMultipleInputsOutputs`: delegate run and the copy of outputs into the app's direct ByteBuffers | input fill (once, seeded), output check (separate run after timing) |
| GLES (Android) | K compute steps + `glFinish()` | program/texture creation, seed |

Boundary difference to state in Methods: Android LiteRT timings include the output copy into app buffers; iOS Core ML
timings include Core ML's own output materialisation but no read by the app. Neither includes input preparation.

## Timing loops (pseudocode)
```
warm-up: 20 calls per condition (gaps: plus 240 s ink NE b2b once; gaps2: 'settle' calls not logged)

b2b (iOS + Android):      t0 = now; repeat N: call();  value = (now - t0) / N            # repeat MEAN incl. loop overhead
paced-grid (iOS):         t0 = now; for i in 0..<n: a = now; call(); busy += now - a
                                     next = t0 + (i+1)·K/30 s; if next > now: usleep(next - now)   # late call: no sleep = catch-up
                          value = busy / n                                                    # repeat MEAN of busy time
paced (Android):          same rule (Thread.sleep to t0 + (i+1)·K/30 s, catch-up when late); 450/K calls x 3 repeats
fixed-gap (gaps, iOS):    for each call: idle(gap: usleep or spin) ; a = now; call(); log(now - a)   # per call; idle BEFORE the call
deadline (gaps2, iOS):    next = now; per call: w0 = now; a = now, thread0, proc0; call(); z = now
                          log(start a, wait a - w0, wall z - a, dThread, dProc); sleep/spin to next; next = max(next, now) + period
                          # a late call moves the schedule: no catch-up burst
```
Logging (string append, thermal and battery reads) happens after the end timestamp, outside the timed call.

## Findings
1. **Corrected:** `step10_android.md` described Android paced as "no catch-up"; the code catches up (as iOS paced-grid).
   Header fixed and regenerated 11-28. So iOS paced-grid and Android paced use the same rule; gaps2 (deadline) differs.
2. Android paced has 450/K calls x 3 repeats (iOS paced-grid: 10 s x 2 repeats); state per platform.
3. `metal-exec` is the command buffer's GPU span, not kernel time; the A19 Pro / M5 rise at 30 Hz cannot be split into
   compute vs GPU wake-up with these timestamps (caveat, no claim).
4. The .f32 probe dumps are re-read and checked by `step10_android/step10_android.py` (padtest, stencils, gathertest, ink
   dye row 0); Table 4 placement rows were cross-checked 11-28: all 88 rows match a raw `placement_*.csv` row
   (op counts + cost_cpu). DA-01 / DA-14 closed.
