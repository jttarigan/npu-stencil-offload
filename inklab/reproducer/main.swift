// macOS command line for FramePacing.swift.
//
//   swiftc -O FramePacing.swift main.swift -o framepacing
//   ./framepacing <model.mlmodelc> [--units ne|cpu|gpu|all] [--gap 33] [--blocks 3]
//                 [--calls 100] [--warm 10] [--seed 1] [--csv out.csv]
//
// Example (the paper's one-step ink model):
//   ./framepacing ../netime/ink_step_128x256_j26_fp16.mlmodelc --units ne

import CoreML
import Foundation

var args = Array(CommandLine.arguments.dropFirst())
func opt(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    let v = args[i + 1]; args.removeSubrange(i...(i + 1)); return v
}
let unitsArg = opt("--units") ?? "ne"
let gap = Double(opt("--gap") ?? "33") ?? 33
let blocks = Int(opt("--blocks") ?? "3") ?? 3
let calls = Int(opt("--calls") ?? "100") ?? 100
let warm = Double(opt("--warm") ?? "10") ?? 10
let seed = UInt64(opt("--seed") ?? "1") ?? 1
let csvPath = opt("--csv")
guard args.count == 1 else {
    print("usage: framepacing <model.mlmodelc> [--units ne|cpu|gpu|all] [--gap ms] [--blocks n] [--calls n] [--warm s] [--seed n] [--csv path]")
    exit(2)
}
let units: MLComputeUnits
switch unitsArg {
case "ne": units = .cpuAndNeuralEngine
case "cpu": units = .cpuOnly
case "gpu": units = .cpuAndGPU
case "all": units = .all
default: print("unknown --units \(unitsArg)"); exit(2)
}
do {
    let cells = try FramePacingReproducer.run(modelURL: URL(fileURLWithPath: args[0]), units: units, gapMs: gap,
                                              blocks: blocks, callsPerBlock: calls, warmUpSeconds: warm, seed: seed)
    if let p = csvPath { try FramePacingReproducer.csv(cells).write(toFile: p, atomically: true, encoding: .utf8) }
} catch {
    print("failed: \(error)"); exit(1)
}
