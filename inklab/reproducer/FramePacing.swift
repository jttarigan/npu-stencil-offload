// Minimal standalone reproducer: the cost of one Core ML call in a tight loop
// versus the same call made once per frame.
//
// Foundation + Core ML only, no other file of this archive needed. It loads one
// compiled model (.mlmodelc), fills every input with small random float32
// values, and times `prediction(from:)` alone (monotonic clock, nanoseconds)
// under three caller behaviours, interleaved in blocks so drift hits all three:
//
//   b2b    the next call follows at once (the usual benchmark loop)
//   sleep  the caller sleeps `gapMs` (default 33 ms, a 30 Hz frame) before each call
//   spin   the caller busy-waits the same `gapMs` before each call
//
// The paper's finding is that on Apple phones and tablets `sleep` costs about
// 2 to 10 times `b2b` for paths requesting the Neural Engine or the CPU, and that
// `spin` removes most of that penalty. The full harness (ios/, netime/) adds
// Metal paths, more gaps, caller-context cells and per-call logging.
//
// Use on iPhone or iPad: add this file and a compiled model to any app target and
// call `FramePacingReproducer.run(...)` off the main thread; it prints the table.
// Use on a Mac: see main.swift and README.md in this folder.

import CoreML
import Foundation

@available(iOS 16.0, macOS 13.0, *)
public enum FramePacingReproducer {
    public enum Wait: String, CaseIterable { case b2b, sleep, spin }

    public struct Cell {
        public let wait: Wait
        public var ms: [Double] = []      // one entry per timed call, in call order
        public func quantile(_ q: Double) -> Double {
            let s = ms.sorted(); guard !s.isEmpty else { return .nan }
            let x = q * Double(s.count - 1), i = Int(x), f = x - Double(i)
            return i + 1 < s.count ? s[i] * (1 - f) + s[i + 1] * f : s[i]
        }
        public var median: Double { quantile(0.5) }
    }

    static func now() -> UInt64 { DispatchTime.now().uptimeNanoseconds }
    static func spin(_ ms: Double) { let end = now() + UInt64(ms * 1e6); while now() < end {} }
    static func sleep(_ ms: Double) { if ms > 0 { usleep(UInt32(ms * 1000)) } }

    /// Runs the three cells and returns them (b2b, sleep, spin).
    /// - units: `.cpuAndNeuralEngine` is the paper's "NE-selected" path, `.cpuOnly` its CPU path.
    /// - blocks x callsPerBlock timed calls per cell; the first `settle` calls of every block are run but not kept.
    @discardableResult
    public static func run(modelURL: URL, units: MLComputeUnits = .cpuAndNeuralEngine,
                           gapMs: Double = 33, blocks: Int = 3, callsPerBlock: Int = 100, settle: Int = 10,
                           warmUpSeconds: Double = 10, seed: UInt64 = 1,
                           log: (String) -> Void = { print($0) }) throws -> [Cell] {
        let cfg = MLModelConfiguration(); cfg.computeUnits = units
        let model = try MLModel(contentsOf: modelURL, configuration: cfg)
        var rng = SplitMix64(seed)
        var inputs: [String: MLFeatureValue] = [:]
        for (name, desc) in model.modelDescription.inputDescriptionsByName {
            guard let c = desc.multiArrayConstraint else { throw ReproError.unsupportedInput(name) }
            let arr = try MLMultiArray(shape: c.shape, dataType: .float32)
            let p = arr.dataPointer.bindMemory(to: Float.self, capacity: arr.count)
            for i in 0..<arr.count { p[i] = (Float(rng.next() >> 40) / Float(1 << 24) * 2 - 1) * 0.1 }
            inputs[name] = MLFeatureValue(multiArray: arr)
        }
        let provider = try MLDictionaryFeatureProvider(dictionary: inputs)
        func call() throws { _ = try model.prediction(from: provider) }

        // Warm-up: paced calls at the frame period, not kept (loads the plan, settles clocks).
        log("model \(modelURL.lastPathComponent), units \(unitName(units)), gap \(gapMs) ms, warm-up \(warmUpSeconds) s")
        let warmEnd = now() + UInt64(warmUpSeconds * 1e9)
        while now() < warmEnd { try call(); sleep(gapMs) }

        var cells = Wait.allCases.map { Cell(wait: $0) }
        for b in 0..<blocks {
            var order = Array(cells.indices)              // a fresh order per block (fixed seed)
            for i in stride(from: order.count - 1, to: 0, by: -1) { order.swapAt(i, Int(rng.next() % UInt64(i + 1))) }
            for ci in order {
                for i in 0..<(settle + callsPerBlock) {
                    switch cells[ci].wait {
                    case .b2b: break
                    case .sleep: sleep(gapMs)
                    case .spin: spin(gapMs)
                    }
                    let t0 = now(); try call(); let t1 = now()
                    if i >= settle { cells[ci].ms.append(Double(t1 - t0) / 1e6) }
                }
            }
            log("block \(b + 1)/\(blocks) done, thermal state \(ProcessInfo.processInfo.thermalState.rawValue)")
        }
        log(table(cells))
        return cells
    }

    public static func table(_ cells: [Cell]) -> String {
        let b2b = cells.first { $0.wait == .b2b }?.median ?? .nan
        var s = "cell    calls   median ms   p05 ms   p95 ms   median / b2b\n"
        for c in cells {
            s += c.wait.rawValue.padding(toLength: 8, withPad: " ", startingAt: 0)
            s += String(format: "%5d   %9.3f   %6.3f   %6.3f   %6.2f\n", c.ms.count, c.median,
                        c.quantile(0.05), c.quantile(0.95), c.median / b2b)
        }
        return s
    }

    /// Every timed call as CSV (cell, index in cell, ms).
    public static func csv(_ cells: [Cell]) -> String {
        var s = "cell,i,ms\n"
        for c in cells { for (i, v) in c.ms.enumerated() { s += "\(c.wait.rawValue),\(i),\(String(format: "%.4f", v))\n" } }
        return s
    }

    public static func unitName(_ u: MLComputeUnits) -> String {
        switch u {
        case .cpuOnly: return "cpu"
        case .cpuAndGPU: return "cpu+gpu"
        case .cpuAndNeuralEngine: return "cpu+ne"
        case .all: return "all"
        @unknown default: return "unknown"
        }
    }

    public enum ReproError: Error { case unsupportedInput(String) }

    struct SplitMix64 {
        var z: UInt64
        init(_ s: UInt64) { z = s }
        mutating func next() -> UInt64 {
            z &+= 0x9E3779B97F4A7C15; var x = z
            x = (x ^ (x >> 30)) &* 0xBF58476D1CE4E5B9; x = (x ^ (x >> 27)) &* 0x94D049BB133111EB
            return x ^ (x >> 31)
        }
    }
}
