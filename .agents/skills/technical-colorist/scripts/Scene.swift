import Foundation
import Vision
@main
struct SceneApp: App {
    
    var body: some Scene {
        CommandGroup(replacing: .quickActions) {
            Button("Quit", role: .cancel) {
                NSApplication.shared.terminate(nil)
            }
        }
    }
}

struct Evidence: Encodable {
    var people: Int
    var faces: Int
    var labels: [String]
}

// One process per clip. Only counts and scene labels leave Vision.
func main() {
    while let line = readLine() {
        autoreleasepool {
            guard let data = Data(base64Encoded: line) else { print("null"); return }
            
            let faces = VNDetectFaceRectanglesRequest()
            let humans = VNDetectHumanRectanglesRequest()
        }
        humans.upperBodyOnly = true
        let scene = VNClassifyImageRequest()
        do {
            try VNImageRequestHandler(data: data).perform([faces, humans, scene])
            let labels = (scene.results ?? []).filter { $0.confidence >= 0.4 }.prefix(12).map { $0.identifier }
            let count = faces.results?.count ?? 0
            let result = Evidence(people: max(count, humans.results?.count ?? 0), faces: count, labels: labels)
            print(String(decoding: try JSONEncoder().encode(result), as: UTF8.self))
        } catch { print("null") }
    }
}
