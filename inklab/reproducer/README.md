# Standalone reproducer: tight loop versus frame rate

A minimal check of the paper's main effect that needs nothing else from this archive.
`FramePacing.swift` (Foundation and Core ML only) loads one compiled Core ML model, fills its inputs with
small random float32 values, and times `prediction(from:)` alone under three caller behaviours, interleaved
in blocks with a fresh order per block:

| Cell | What the caller does before each call |
| --- | --- |
| `b2b` | nothing: the next call follows at once (the usual benchmark loop) |
| `sleep` | sleeps `gap` ms (default 33 ms, one 30 Hz frame) |
| `spin` | busy-waits the same `gap` ms on the calling thread |

It prints the median, 5th and 95th percentile per cell and each cell's median over the `b2b` median. On the
Apple phones and tablets in the paper, paths requesting the Neural Engine or the CPU had `sleep` at about 2 to
10 times `b2b`, and keeping the calling thread busy (`spin`) removed most of that penalty. Results on other
devices, OS versions and models may differ; that is what the reproducer is for.

## On a Mac

```sh
swiftc -O FramePacing.swift main.swift -o framepacing
./framepacing ../netime/ink_step_128x256_j26_fp16.mlmodelc --units ne        # NE-selected path
./framepacing ../netime/ink_step_128x256_j26_fp16.mlmodelc --units cpu --csv cpu.csv
```

Options: `--units ne|cpu|gpu|all` (`ne` = CPU and Neural Engine), `--gap` ms, `--blocks`, `--calls` per block,
`--warm` seconds of paced warm-up calls (not kept), `--seed`, `--csv` to write every timed call. The first 10
calls of every block are run but not kept.

## On an iPhone or iPad (iOS 16 or later)

Add `FramePacing.swift` and a compiled model folder (for example `netime/ink_step_128x256_j26_fp16.mlmodelc`,
or any `.mlpackage` compiled with `xcrun coremlcompiler compile`) to any app target, then call it off the main
thread, for example:

```swift
DispatchQueue.global(qos: .userInitiated).async {
    let url = Bundle.main.url(forResource: "ink_step_128x256_j26_fp16", withExtension: "mlmodelc")!
    try? FramePacingReproducer.run(modelURL: url, units: .cpuAndNeuralEngine)
}
```

The table appears in the Xcode console. Run the device on its charger, at a nominal thermal state, with the app
in front; the paper's own protocol (longer warm-up, more gaps, caller-context cells, per-call logs, Metal
paths) is the InkBench harness in `ios/`.
