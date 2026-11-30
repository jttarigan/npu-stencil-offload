// InkBench for iOS: the netime / metaltime protocol on a phone, so every device
// gets the same per-submission cost model as the Mac (inklab/netime/sweep.sh).
//
// Phase A, every workload x K in {1,2,4,8}:
//   Core ML on ne / gpu / cpu, back to back, 3 x 300 submissions
//   Metal (K steps per command buffer), back to back, 3 x 300: wall + GPU execution
//   Core ML on ne, paced at the game cadence (one submission every K/30 s), 2 x 10 s
// Phase B, the pacing control (ink and heat_s32 at K = 1 and 8):
//   Core ML cpu / gpu and Metal, paced, 2 x 10 s
// Rows go to Documents/bench_<model>_<time>.csv (sweep.sh columns plus device and
// thermal state), and first Documents/placement_<model>_<time>.csv: where Core ML
// places each model's operations (MLComputePlan). Launch argument "quick" runs one
// repeat of everything (smoke test); "placement" writes the placement CSV and stops.
//
// Same caveat as the game: the file is main.swift, so no @main; the entry point is
// the UIApplicationMain call at the bottom.
import UIKit
import CoreML
import Metal

let quick = CommandLine.arguments.contains("quick")
let workloads: [(stem: String, kernel: String, sweeps: Int)] = [
    ("ink_unroll_128x256_j26_fp16", "ink", 0),
    ("heat_128x256_s32_fp16", "heat", 32),
    ("heat_128x256_s8_fp16", "heat", 8),
    ("grayscott_128x256_s8_fp16", "grayscott", 8),
]
let ks = [1, 2, 4, 8]
// "gaps": the idle-gap sweep (SPE plan B1/B2, 2026-11-22). K = 1, ink and heat s32; Core ML ne and cpu,
// Metal wall + GPU execution; an idle gap of 0, 1, 4, 16, 33 or 100 ms after every call (usleep), plus
// one 33 ms cell where the calling thread spins instead of sleeping; 300 calls per cell, EVERY call
// logged; 2 repeats with the gap order shuffled per repeat (fixed seed). Then the standard ink NE
// cells (K = 1, 2, 4, 8, back to back 3 x 300 and paced 2 x 10 s) as a second session.
let gapsMode = CommandLine.arguments.contains("gaps")
let gapList: [(ms: Double, spin: Bool)] = [(0, false), (1, false), (4, false), (16, false), (33, false), (100, false), (33, true)]
// "gaps2": caller-context cells (SPE plan B3, 2026-11-22, from the round-2 reviews). K = 1; ink NE, heat
// s32 NE, ink CPU; no long warm-up (20 calls per path, 2 s settle per cell); 3 blocks x 150 calls per cell,
// path and condition order shuffled per block with a different seed each block. Every call logged with its
// start time, the measured wait before it and the calling thread's QoS class.
let gaps2Mode = CommandLine.arguments.contains("gaps2")
enum G2: String { case sleep, spin, prespin, helper, render, queue }
struct G2Cond { let name: String; let mode: G2; let gap: Double; let pre: Double; let qos: QualityOfService? }
let g2Period = 1000.0 / 30   // ms: deadline pacing, every paced cell has the same call rate
let g2Conds: [G2Cond] = [
    G2Cond(name: "b2b", mode: .sleep, gap: 0, pre: 0, qos: nil),
    G2Cond(name: "sleep", mode: .sleep, gap: g2Period, pre: 0, qos: nil),
    G2Cond(name: "spin", mode: .spin, gap: g2Period, pre: 0, qos: nil),
    G2Cond(name: "sleep_qosUI", mode: .sleep, gap: g2Period, pre: 0, qos: .userInteractive),
    G2Cond(name: "sleep_qosUtility", mode: .sleep, gap: g2Period, pre: 0, qos: .utility),
    G2Cond(name: "helper", mode: .helper, gap: g2Period, pre: 0, qos: nil),
    G2Cond(name: "render60", mode: .render, gap: g2Period, pre: 2, qos: nil),
    G2Cond(name: "queueIN", mode: .queue, gap: g2Period, pre: 0, qos: .userInitiated),
]
func cpuThreadNs() -> UInt64 { var t = timespec(); clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return UInt64(t.tv_sec) * 1_000_000_000 + UInt64(t.tv_nsec) }
func cpuProcNs() -> UInt64 { var t = timespec(); clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t); return UInt64(t.tv_sec) * 1_000_000_000 + UInt64(t.tv_nsec) }
final class Flag { private let l = NSLock(); private var v = false
    func set(_ b: Bool) { l.lock(); v = b; l.unlock() }
    func get() -> Bool { l.lock(); defer { l.unlock() }; return v } }
func qosName() -> String {
    switch qos_class_self() {
    case QOS_CLASS_USER_INTERACTIVE: return "UI"; case QOS_CLASS_USER_INITIATED: return "IN"
    case QOS_CLASS_DEFAULT: return "DF"; case QOS_CLASS_UTILITY: return "UT"
    case QOS_CLASS_BACKGROUND: return "BG"; default: return "UN" }
}
func spinFor(_ ms: Double) { if ms <= 0 { return }; let end = now() + UInt64(ms * 1e6); while now() < end {} }
func sleepFor(_ ms: Double) { if ms > 0 { usleep(UInt32(ms * 1000)) } }
func battery() -> Int { let l = UIDevice.current.batteryLevel; return l < 0 ? -1 : Int((l * 100).rounded()) }   // -1 if unknown (code review M3)
struct SplitMix64 { var s: UInt64
    mutating func next() -> UInt64 { s &+= 0x9E3779B97F4A7C15; var z = s
        z = (z ^ (z >> 30)) &* 0xBF58476D1CE4E5B9; z = (z ^ (z >> 27)) &* 0x94D049BB133111EB; return z ^ (z >> 31) } }

func deviceModel() -> String {
    var s = utsname(); uname(&s)
    return withUnsafeBytes(of: &s.machine) { String(cString: $0.bindMemory(to: CChar.self).baseAddress!) }
}
func thermal() -> Int { ProcessInfo.processInfo.thermalState.rawValue }   // 0 nominal .. 3 critical
func now() -> UInt64 { DispatchTime.now().uptimeNanoseconds }

// MARK: - Core ML runner (as netime: preallocated float32 inputs, random small values)

final class CoreMLRunner {
    let model: MLModel
    let provider: MLDictionaryFeatureProvider
    init(url: URL, units: String) throws {
        let cfg = MLModelConfiguration()
        cfg.computeUnits = units == "cpu" ? .cpuOnly : units == "gpu" ? .cpuAndGPU : .cpuAndNeuralEngine
        model = try MLModel(contentsOf: url, configuration: cfg)
        var inputs: [String: MLFeatureValue] = [:]
        for (name, desc) in model.modelDescription.inputDescriptionsByName {
            let arr = try MLMultiArray(shape: desc.multiArrayConstraint!.shape, dataType: .float32)
            let p = arr.dataPointer.bindMemory(to: Float.self, capacity: arr.count)
            for i in 0..<arr.count { p[i] = Float.random(in: -1...1) * 0.1 }
            inputs[name] = MLFeatureValue(multiArray: arr)
        }
        provider = try MLDictionaryFeatureProvider(dictionary: inputs)
    }
    func submit() throws { _ = try model.prediction(from: provider) }
}

// MARK: - Metal runner (as metaltime: the game's ink kernels, K steps per command buffer)

final class MetalRunner {
    let W = 128, H = 256, jacobi = 26
    let kernel: String, sweeps: Int, K: Int
    let queue: MTLCommandQueue
    var pso: [String: MTLComputePipelineState] = [:]
    var vel: [MTLTexture], dye: [MTLTexture], pr: [MTLTexture], div: MTLTexture, fld: [MTLTexture]
    let splatBuf: MTLBuffer
    var u: (SIMD4<Float>, SIMD4<Float>)
    var gpuSec = 0.0

    init(dev: MTLDevice, lib: MTLLibrary, kernel: String, sweeps: Int, K: Int) throws {
        self.kernel = kernel; self.sweeps = sweeps; self.K = K
        queue = dev.makeCommandQueue()!
        for n in ["ink_step", "ink_vorticity", "ink_divergence", "ink_jacobi", "ink_project", "heat", "grayscott"] {
            pso[n] = try dev.makeComputePipelineState(function: lib.makeFunction(name: n)!)
        }
        let (w, h) = (128, 256)
        func tex(_ f: MTLPixelFormat) -> MTLTexture {
            let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: w, height: h, mipmapped: false)
            d.usage = [.shaderRead, .shaderWrite]; d.storageMode = .private
            return dev.makeTexture(descriptor: d)!
        }
        vel = [tex(.rg16Float), tex(.rg16Float)]; dye = [tex(.rgba16Float), tex(.rgba16Float)]
        pr = [tex(.r16Float), tex(.r16Float)]; div = tex(.r16Float)
        let ff: MTLPixelFormat = kernel == "heat" ? .r16Float : .rg16Float
        fld = [tex(ff), tex(ff)]
        // Two splats per step, the same load as metaltime and the Android GLES path.
        let splats: [Float] = [40, 60, 20, -10, 0.9, 0.4, 0.2, 0, 3, 0.9, 0, 0,
                               90, 180, 0, 0, 1, 1, 1, 0, 4, 0.6, 5, 0]
        splatBuf = dev.makeBuffer(bytes: splats, length: splats.count * 4)!
        u = (SIMD4(1 / 30, 0.3, 0.03, 2), SIMD4(2.5, Float(w), Float(h), 0))
    }

    func submit() {
        let cb = queue.makeCommandBuffer()!
        let e = cb.makeComputeCommandEncoder()!
        let tg = MTLSize(width: 8, height: 8, depth: 1)
        let grid = MTLSize(width: (W + 7) / 8, height: (H + 7) / 8, depth: 1)
        for _ in 0..<K {
            if kernel == "ink" {
                e.setComputePipelineState(pso["ink_step"]!)
                e.setTexture(vel[0], index: 0); e.setTexture(dye[0], index: 1)
                e.setTexture(vel[1], index: 2); e.setTexture(dye[1], index: 3)
                e.setBytes(&u, length: 32, index: 0); e.setBuffer(splatBuf, offset: 0, index: 1)
                e.dispatchThreadgroups(grid, threadsPerThreadgroup: tg)
                e.setComputePipelineState(pso["ink_vorticity"]!)
                e.setTexture(vel[1], index: 0); e.setTexture(vel[0], index: 1)
                e.setBytes(&u, length: 32, index: 0); e.dispatchThreadgroups(grid, threadsPerThreadgroup: tg)
                e.setComputePipelineState(pso["ink_divergence"]!)
                e.setTexture(vel[0], index: 0); e.setTexture(div, index: 1)
                e.setBytes(&u, length: 32, index: 0); e.dispatchThreadgroups(grid, threadsPerThreadgroup: tg)
                e.setComputePipelineState(pso["ink_jacobi"]!)
                e.setBytes(&u, length: 32, index: 0)
                for _ in 0..<jacobi {
                    e.setTexture(pr[0], index: 0); e.setTexture(div, index: 1); e.setTexture(pr[1], index: 2)
                    e.dispatchThreadgroups(grid, threadsPerThreadgroup: tg); pr.swapAt(0, 1)
                }
                e.setComputePipelineState(pso["ink_project"]!)
                e.setTexture(vel[0], index: 0); e.setTexture(pr[0], index: 1); e.setTexture(vel[1], index: 2)
                e.setBytes(&u, length: 32, index: 0); e.dispatchThreadgroups(grid, threadsPerThreadgroup: tg)
                vel.swapAt(0, 1); dye.swapAt(0, 1)
            } else {
                e.setComputePipelineState(pso[kernel]!)
                for _ in 0..<sweeps {
                    e.setTexture(fld[0], index: 0); e.setTexture(fld[1], index: 1)
                    e.dispatchThreadgroups(grid, threadsPerThreadgroup: tg); fld.swapAt(0, 1)
                }
            }
        }
        e.endEncoding(); cb.commit(); cb.waitUntilCompleted()
        lastGpu = cb.gpuEndTime - cb.gpuStartTime
        gpuSec += lastGpu
    }
    var lastGpu = 0.0
}

// MARK: - protocol

final class Bench {
    let log: (String) -> Void
    let out: URL
    let dev = MTLCreateSystemDefaultDevice()!
    let lib: MTLLibrary
    let reps: Int, pacedReps: Int, calls: Int, pacedSeconds: Double

    init(log: @escaping (String) -> Void) throws {
        self.log = log
        reps = quick ? 1 : 3; pacedReps = quick ? 1 : 2; calls = quick ? 50 : 300; pacedSeconds = quick ? 3 : 10
        var docs = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
        if gapsMode || gaps2Mode {   // every gap launch gets its own folder, so no launch is judged by an older report
            docs = docs.appendingPathComponent("\(gaps2Mode ? "gaps2" : "gaps")_\(Int(Date().timeIntervalSince1970))\(quick ? "_quick" : "")")
            try FileManager.default.createDirectory(at: docs, withIntermediateDirectories: true)
        }
        out = docs.appendingPathComponent("bench_\(deviceModel())_\(Int(Date().timeIntervalSince1970))\(quick ? "_quick" : "").csv")
        try "device,workload,K,units,mode,rep,ms_per_submission,thermal\n".write(to: out, atomically: true, encoding: .utf8)
        lib = try dev.makeLibrary(source: benchKernelSource, options: nil)
    }

    func row(_ w: String, _ k: Int, _ units: String, _ mode: String, _ rep: Int, _ ms: Double) {
        let line = "\"\(deviceModel())\",\(w),\(k),\(units),\(mode),\(rep),\(String(format: "%.4f", ms)),\(thermal())\n"
        if let h = try? FileHandle(forWritingTo: out) { h.seekToEndOfFile(); h.write(line.data(using: .utf8)!); try? h.close() }
    }

    /// Back to back: ms per submission (wall).
    func b2b(_ submit: () throws -> Void) rethrows -> Double {
        let t0 = now()
        for _ in 0..<calls { try submit() }
        return Double(now() - t0) / 1e6 / Double(calls)
    }

    /// Paced at 30/K Hz: busy ms per submission.
    func paced(_ k: Int, _ submit: () throws -> Void) rethrows -> Double {
        let n = max(Int(pacedSeconds * 30 / Double(k)), 5)
        let period = UInt64(Double(k) / 30 * 1e9)
        var busy: UInt64 = 0
        let t0 = now()
        for i in 0..<n {
            let a = now(); try submit(); busy += now() - a
            let next = t0 + UInt64(i + 1) * period
            let t = now(); if next > t { usleep(UInt32((next - t) / 1000)) }
        }
        return Double(busy) / 1e6 / Double(n)
    }

    func url(_ stem: String, _ k: Int) -> URL {
        Bundle.main.url(forResource: "\(stem)_u\(k)", withExtension: "mlmodelc", subdirectory: "BenchModels")!
    }

    /// Where Core ML places each model's operations under cpuAndNeuralEngine
    /// (MLComputePlan), written next to the timing CSV before the sweep.
    func placement() {
        guard #available(iOS 17.4, *) else { log("placement: needs iOS 17.4"); return }
        let pout = out.deletingLastPathComponent().appendingPathComponent(
            out.lastPathComponent.replacingOccurrences(of: "bench_", with: "placement_"))
        let sem = DispatchSemaphore(value: 0)
        var text = "device," + placementHeader + "\n"
        Task {
            for w in workloads { for k in ks {
                do { text += "\"\(deviceModel())\"," + (try await placementRow(url(w.stem, k), units: .cpuAndNeuralEngine)) + "\n" }
                catch { text += "\"\(deviceModel())\",\(w.stem)_u\(k),ERROR \(error)\n" }
            } }
            sem.signal()
        }
        sem.wait()
        try? text.write(to: pout, atomically: true, encoding: .utf8)
        let offNE = text.split(separator: "\n").dropFirst().filter { !$0.contains(",1.000,0.000,0.000,") }.count
        log("placement: \(offNE) of \(workloads.count * ks.count) models not fully on the neural engine")
    }

    /// Idle-gap sweep: one CSV row per call.
    func gaps() {
        let gout = out.deletingLastPathComponent().appendingPathComponent(
            out.lastPathComponent.replacingOccurrences(of: "bench_", with: "gaps_"))
        var text = "device,workload,K,units,gap_ms,wait,rep,order,i,ms,thermal,battery\n"
        func flush() { try? text.write(to: gout, atomically: true, encoding: .utf8) }
        let n = quick ? 30 : 300, gapReps = quick ? 1 : 2
        func idle(_ g: (ms: Double, spin: Bool)) {
            if g.ms <= 0 { return }
            if g.spin { let end = now() + UInt64(g.ms * 1e6); while now() < end {} }
            else { usleep(UInt32(g.ms * 1000)) }
        }
        // Warm-up (LAB.md: ip15p timings ran slow for the first ~4 min at some session starts): ink on the NE
        // back to back for 240 s, before anything is logged; the start state goes to start.txt.
        let warmSec = quick ? 5.0 : 240.0
        try? "start \(Date()) thermal \(thermal()) battery \(battery()) charging \(UIDevice.current.batteryState.rawValue) iOS \(UIDevice.current.systemVersion)\n"
            .write(to: out.deletingLastPathComponent().appendingPathComponent("start.txt"), atomically: true, encoding: .utf8)
        log("warm-up \(Int(warmSec)) s, thermal \(thermal()), battery \(battery())")
        if let r = try? CoreMLRunner(url: url(workloads[0].stem, 1), units: "ne") {
            let end = now() + UInt64(warmSec * 1e9); var c = 0
            while now() < end { try? r.submit(); c += 1 }
            log("warm-up done, \(c) calls, thermal \(thermal())")
        }
        var rng = SplitMix64(s: 0x5EED_0B1)
        for w in workloads where w.stem.hasPrefix("ink") || w.stem.hasPrefix("heat_128x256_s32") {
            for units in ["ne", "cpu", "metal"] {
                var coreml: CoreMLRunner? = nil, metal: MetalRunner? = nil
                do {
                    if units == "metal" { metal = try MetalRunner(dev: dev, lib: lib, kernel: w.kernel, sweeps: w.sweeps, K: 1) }
                    else { coreml = try CoreMLRunner(url: url(w.stem, 1), units: units) }
                    for _ in 0..<20 { if let m = metal { m.submit() } else { try coreml!.submit() } }
                    for rep in 1...gapReps {
                        var order = Array(gapList.indices)
                        for i in stride(from: order.count - 1, to: 0, by: -1) { order.swapAt(i, Int(rng.next() % UInt64(i + 1))) }
                        for (pos, gi) in order.enumerated() {
                            let g = gapList[gi]
                            for i in 0..<n {
                                idle(g)
                                let a = now()
                                if let m = metal { m.submit() } else { try coreml!.submit() }
                                let ms = Double(now() - a) / 1e6
                                let wait = g.spin ? "spin" : "sleep"
                                text += "\"\(deviceModel())\",\(w.stem),1,\(units),\(g.ms),\(wait),\(rep),\(pos),\(i),\(String(format: "%.4f", ms)),\(thermal()),\(battery())\n"
                                if let m = metal {
                                    text += "\"\(deviceModel())\",\(w.stem),1,metal-exec,\(g.ms),\(wait),\(rep),\(pos),\(i),\(String(format: "%.4f", m.lastGpu * 1e3)),\(thermal()),\(battery())\n"
                                }
                            }
                            flush()
                        }
                        log("G \(w.stem.split(separator: "_").first!) \(units) rep \(rep) done, thermal \(thermal()), battery \(battery())")
                    }
                } catch { log("FAIL gaps \(w.stem) \(units): \(error)") }
            }
        }
        flush()
        // The standard ink NE cells, as a second session of the September sweep.
        let ink = workloads[0]
        for k in ks {
            do {
                let r = try CoreMLRunner(url: url(ink.stem, k), units: "ne")
                for _ in 0..<20 { try r.submit() }
                for rep in 1...reps { row(ink.stem, k, "ne", "b2b", rep, try b2b { try r.submit() }) }
                for rep in 1...pacedReps { row(ink.stem, k, "ne", "paced", rep, try paced(k) { try r.submit() }) }
            } catch { log("FAIL std \(ink.stem) K=\(k): \(error)") }
            log("S ink K=\(k) done, thermal \(thermal()), battery \(battery())")
        }
        try? "done \(Date())\n".write(to: out.deletingLastPathComponent().appendingPathComponent("DONE.txt"), atomically: true, encoding: .utf8)
        log("DONE gaps \(out.deletingLastPathComponent().lastPathComponent)")
    }

    /// Caller-context cells (B3, study plan): one CSV row per call. Paced cells use deadlines on a
    /// 33.3 ms period; each cell first runs its own pattern for 60 unlogged calls (2 s).
    func gaps2() {
        let dir = out.deletingLastPathComponent()
        let gout = dir.appendingPathComponent(out.lastPathComponent.replacingOccurrences(of: "bench_", with: "gaps2_"))
        // code review M3: Low Power Mode and the post-warm-up state are logged (start.txt, line 2 after the warm-up).
        func state() -> String { "thermal \(thermal()) battery \(battery()) charging \(UIDevice.current.batteryState.rawValue) lowPower \(ProcessInfo.processInfo.isLowPowerModeEnabled ? 1 : 0)" }
        let startLine = "start \(Date()) \(state()) iOS \(UIDevice.current.systemVersion) benchThreadQoS \(qosName())\n"
        try? startLine.write(to: dir.appendingPathComponent("start.txt"), atomically: true, encoding: .utf8)
        var text = "device,workload,units,cond,mode,period_ms,block,order,i,t_start_ms,wait_ms,ms,cpu_thread_ms,cpu_proc_ms,qos,thermal,battery\n"
        let textLock = NSLock()
        func add(_ s: String) { textLock.lock(); text += s; textLock.unlock() }
        // code review B1/M4: failed predictions and failed CSV writes are counted; DONE.txt only when both are 0.
        var fails = 0, writeFails = 0, firstError = ""
        func fail(_ e: Error) { textLock.lock(); if fails == 0 { firstError = "\(e)" }; fails += 1; textLock.unlock() }
        func flush() { textLock.lock(); let t = text; textLock.unlock()
            do { try t.write(to: gout, atomically: true, encoding: .utf8) } catch { textLock.lock(); writeFails += 1; textLock.unlock() } }
        let n = quick ? 20 : 200, blocks = quick ? 1 : 3, settle = quick ? 10 : 60
        let paths: [(stem: String, units: String)] = [("ink_unroll_128x256_j26_fp16", "ne"),
            ("heat_128x256_s32_fp16", "ne"), ("ink_unroll_128x256_j26_fp16", "cpu")]
        var runners: [CoreMLRunner] = []
        for p in paths {
            do { let r = try CoreMLRunner(url: url(p.stem, 1), units: p.units); for _ in 0..<20 { try r.submit() }; runners.append(r) }
            catch { log("FAIL load \(p.stem) \(p.units): \(error)"); return }
        }
        // Short warm-up instead of B1's 240 s: 10 s of paced calls per path, not logged.
        for r in runners { let end = now() + UInt64((quick ? 1.0 : 10.0) * 1e9); var nx = now()
            while now() < end { do { try r.submit() } catch { fail(error) }; nx += UInt64(g2Period * 1e6); let t = now(); if nx > t { usleep(UInt32((nx - t) / 1000)) } } }
        try? (startLine + "warmed \(Date()) \(state())\n").write(to: dir.appendingPathComponent("start.txt"), atomically: true, encoding: .utf8)
        let t0 = now()
        log("gaps2: \(g2Conds.count) cells x \(paths.count) paths x \(blocks) blocks x \(n) calls, thermal \(thermal()), battery \(battery())")
        for b in 1...blocks {
            var rng = SplitMix64(s: 0xB3B3_0000 &+ UInt64(b) &* 7919)
            func shuffled<T>(_ a: [T]) -> [T] { var a = a
                for i in stride(from: a.count - 1, to: 0, by: -1) { a.swapAt(i, Int(rng.next() % UInt64(i + 1))) }; return a }
            for pi in shuffled(Array(paths.indices)) {
                let p = paths[pi], r = runners[pi]
                for (pos, c) in shuffled(g2Conds).enumerated() {
                    let total = settle + n
                    func record(_ i: Int, _ w0: UInt64, _ a: UInt64, _ z: UInt64, _ ct: UInt64, _ cp: UInt64) {
                        if i < settle { return }
                        add("\"\(deviceModel())\",\(p.stem),\(p.units),\(c.name),\(c.mode.rawValue),\(String(format: "%.2f", c.gap)),\(b),\(pos),\(i - settle)," +
                            "\(String(format: "%.3f", Double(a - t0) / 1e6)),\(String(format: "%.3f", Double(a - w0) / 1e6)),\(String(format: "%.4f", Double(z - a) / 1e6))," +
                            "\(String(format: "%.4f", Double(ct) / 1e6)),\(String(format: "%.4f", Double(cp) / 1e6)),\(qosName()),\(thermal()),\(battery())\n")
                    }
                    func call(_ i: Int, _ w0: UInt64) {
                        let a = now(), c0 = cpuThreadNs(), p0 = cpuProcNs()
                        do { try r.submit() } catch { fail(error); return }   // a failed call is not a timing
                        let z = now(); record(i, w0, a, z, cpuThreadNs() - c0, cpuProcNs() - p0)
                    }
                    let period = UInt64(c.gap * 1e6)
                    func paced(spin: Bool) {   // deadline pacing on the current thread; a late call moves the
                        var next = now()           // schedule (no catch-up bursts, e.g. utility QoS oversleeps)
                        for i in 0..<total {
                            let w0 = now()
                            if period > 0 {
                                if spin { while now() < next {} } else { let t = now(); if next > t { usleep(UInt32((next - t) / 1000)) } }
                                next = max(next, now()) + period
                            }
                            call(i, w0)
                        }
                    }
                    switch c.mode {
                    case .sleep:
                        if let q = c.qos {
                            let done = DispatchSemaphore(value: 0)
                            let t = Thread { paced(spin: false); done.signal() }; t.qualityOfService = q; t.start(); done.wait()
                        } else { paced(spin: false) }
                    case .spin: paced(spin: true)
                    case .prespin: paced(spin: false)
                    case .helper:
                        let stop = Flag(), gone = DispatchSemaphore(value: 0)
                        let h = Thread { while !stop.get() {}; gone.signal() }; h.start()
                        paced(spin: false); stop.set(true); gone.wait()   // code review m2
                    case .render:
                        // 60 Hz frames: 2 ms of work at the start of each frame; the call after the work on every
                        // second frame (30 Hz); sleep to the next frame boundary.
                        let frame = UInt64(1e9 / 60); var f: UInt64 = 0, i = 0
                        let base = now()
                        while i < total {
                            let w0 = now(); spinFor(c.pre)
                            if f % 2 == 0 { call(i, w0); i += 1 }
                            f += 1; let next = base + f * frame; let t = now(); if next > t { usleep(UInt32((next - t) / 1000)) }
                        }
                    case .queue:
                        // The game's async pattern: the caller dispatches to a serial queue on the deadline and sleeps.
                        let q = DispatchQueue(label: "inkbench.async", qos: .userInitiated)
                        var next = now()
                        for i in 0..<total {
                            let t = now(); if next > t { usleep(UInt32((next - t) / 1000)) }; next = max(next, now()) + period
                            let issued = now()
                            q.async { call(i, issued) }
                        }
                        q.sync {}
                    }
                    flush()
                }
                log("B3 block \(b) \(p.stem.split(separator: "_").first!) \(p.units) done, thermal \(thermal()), battery \(battery())")
            }
        }
        flush()
        if fails == 0 && writeFails == 0 {
            try? "done \(Date()) \(state())\n".write(to: dir.appendingPathComponent("DONE.txt"), atomically: true, encoding: .utf8)
            log("DONE gaps2 \(dir.lastPathComponent)")
        } else {
            try? "FAILED \(Date()) predictionFailures \(fails) writeFailures \(writeFails) first \(firstError)\n"
                .write(to: dir.appendingPathComponent("FAIL.txt"), atomically: true, encoding: .utf8)
            log("FAILED gaps2: \(fails) prediction failures, \(writeFails) write failures, first: \(firstError)")
        }
    }

    func run() {
        log("InkBench on \(deviceModel()), iOS \(UIDevice.current.systemVersion)\(quick ? " (quick)" : "")\(gapsMode ? " GAPS" : "")\(gaps2Mode ? " GAPS2" : "")")
        placement()
        if CommandLine.arguments.contains("placement") { log("DONE placement only"); return }
        if gaps2Mode { gaps2(); return }
        if gapsMode { gaps(); return }
        // Phase A
        for w in workloads { for k in ks {
            for units in ["ne", "gpu", "cpu"] {
                do {
                    let r = try CoreMLRunner(url: url(w.stem, k), units: units)
                    for _ in 0..<20 { try r.submit() }
                    for rep in 1...reps { row(w.stem, k, units, "b2b", rep, try b2b { try r.submit() }) }
                    if units == "ne" {
                        for rep in 1...pacedReps { row(w.stem, k, "ne", "paced", rep, try paced(k) { try r.submit() }) }
                    }
                } catch { log("FAIL \(w.stem) K=\(k) \(units): \(error)") }
            }
            do {
                let m = try MetalRunner(dev: dev, lib: lib, kernel: w.kernel, sweeps: w.sweeps, K: k)
                for _ in 0..<20 { m.submit() }
                for rep in 1...reps {
                    m.gpuSec = 0
                    let ms = b2b { m.submit() }
                    row(w.stem, k, "metal", "b2b", rep, ms)
                    row(w.stem, k, "metal-exec", "b2b", rep, m.gpuSec * 1e3 / Double(calls))
                }
            } catch { log("FAIL \(w.stem) K=\(k) metal: \(error)") }
            log("A \(w.stem.split(separator: "_").first!) K=\(k) done, thermal \(thermal())")
        } }
        // Phase B: the pacing control
        for w in workloads where w.stem.hasPrefix("ink") || w.stem.hasPrefix("heat_128x256_s32") {
            for k in [1, 8] {
                for units in ["cpu", "gpu"] {
                    do {
                        let r = try CoreMLRunner(url: url(w.stem, k), units: units)
                        for _ in 0..<10 { try r.submit() }
                        for rep in 1...pacedReps { row(w.stem, k, units, "paced", rep, try paced(k) { try r.submit() }) }
                    } catch { log("FAIL paced \(w.stem) K=\(k) \(units): \(error)") }
                }
                do {
                    let m = try MetalRunner(dev: dev, lib: lib, kernel: w.kernel, sweeps: w.sweeps, K: k)
                    for _ in 0..<10 { m.submit() }
                    for rep in 1...pacedReps {
                        m.gpuSec = 0
                        let n = max(Int(pacedSeconds * 30 / Double(k)), 5)
                        let ms = paced(k) { m.submit() }
                        row(w.stem, k, "metal", "paced", rep, ms)
                        row(w.stem, k, "metal-exec", "paced", rep, m.gpuSec * 1e3 / Double(n))
                    }
                } catch { log("FAIL paced \(w.stem) K=\(k) metal: \(error)") }
                log("B \(w.stem.split(separator: "_").first!) K=\(k) done, thermal \(thermal())")
            }
        }
        log("DONE \(out.lastPathComponent)")
    }
}

// MARK: - app shell

final class ViewController: UIViewController {
    let label = UILabel()
    var lines: [String] = []
    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        label.textColor = .white; label.numberOfLines = 0
        label.font = .monospacedSystemFont(ofSize: 12, weight: .regular)
        label.frame = view.bounds.insetBy(dx: 16, dy: 60)
        label.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(label)
        UIApplication.shared.isIdleTimerDisabled = true
        UIDevice.current.isBatteryMonitoringEnabled = true
        Thread {
            do { try Bench(log: self.show).run() } catch { self.show("FAIL setup: \(error)") }
        }.start()
    }
    func show(_ s: String) {
        NSLog("InkBench: %@", s)
        DispatchQueue.main.async {
            self.lines.append(s); if self.lines.count > 40 { self.lines.removeFirst() }
            self.label.text = self.lines.joined(separator: "\n")
        }
    }
}

// Scene lifecycle: iOS 27 terminates apps that have not adopted UIScene, so the
// window is created per scene. The delegate class is supplied in code, which
// keeps Info.plist free of the module-qualified class name.
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication,
                     configurationForConnecting session: UISceneSession,
                     options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let c = UISceneConfiguration(name: nil, sessionRole: session.role)
        c.delegateClass = SceneDelegate.self
        return c
    }
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession,
               options connectionOptions: UIScene.ConnectionOptions) {
        guard let ws = scene as? UIWindowScene else { return }
        let w = UIWindow(windowScene: ws)
        w.rootViewController = ViewController()
        w.makeKeyAndVisible()
        window = w
    }
}

UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(AppDelegate.self))
