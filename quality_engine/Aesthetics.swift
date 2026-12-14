import Foundation
import Vision
import CoreML

struct Sample: Encodable {
    let score: Float
    let utility: Bool
    let revision: Int
}

@available(macOS 15.0, *)
func evaluate(_ path: String, cpu: Bool) throws -> Sample {
    let request = VNCalculateImageAestheticsScoresRequest()
    request.revision = 1
    if cpu {
        for (stage, devices) in try request.supportedComputeStageDevices {
            guard let device = devices.first(where: { if case .cpu = $0 { return true }; return false }) else {
                throw NSError(domain: "CPU unavailable", code: 1)
            }
            request.setComputeDevice(device, for: stage)
        }
    }
    let handler = VNImageRequestHandler(url: URL(fileURLWithPath: path), options: [:])
    try handler.perform([request])
    guard let result = request.results?.first else {
        throw NSError(domain: "No observation", code: 2)
    }
    return Sample(score: result.overallScore, utility: result.isUtility, revision: request.revision)
}

if #available(macOS 15.0, *) {
    do {
        for path in CommandLine.arguments.dropFirst(2) {
            try autoreleasepool {
                let sample = try evaluate(path, cpu: CommandLine.arguments[1] == "cpu")
                print(String(decoding: try JSONEncoder().encode(sample), as: UTF8.self))
            }
        }
    } catch {
        fputs("Vision inference failed\n", stderr)
        exit(1)
    }
} else {
    exit(2)
}
