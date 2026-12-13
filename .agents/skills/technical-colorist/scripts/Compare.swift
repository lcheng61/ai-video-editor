import SwiftUI
import AVKit
import UniformTypeIdentifiers

struct Plan: Codable {
    let movie, title, details, style, creative: String
    let styles: [String]
    let wb: Bool
}

let plan = try JSONDecoder().decode(Plan.self, from: FileHandle.standardInput.readDataToEndOfFile())
let player = AVPlayer(url: URL(fileURLWithPath: plan.movie))
let app = NSApplication.shared

struct Comparison: View {
    @State var style = plan.style
    @State var creative = plan.creative
    @State var wb = plan.wb

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Text("Before · Original").frame(maxWidth: .infinity)
                Text("After · " + plan.style).frame(maxWidth: .infinity)
            }.font(.headline)
            VideoPlayer(player: player).frame(minHeight: 180)
            ScrollView {
                Text(plan.details).frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled).lineSpacing(3)
            }.frame(height: 176)
            HStack {
                Picker("Look", selection: $style) {
                    ForEach(plan.styles, id: \.self) { Text($0) }
                }.frame(width: 210)
                Toggle("Auto WB", isOn: $wb)
                Button("Load creative LUT…") {
                    let panel = NSOpenPanel()
                    panel.allowedContentTypes = [UTType(filenameExtension: "cube") ?? .data]
                    if panel.runModal() == .OK, let url = panel.url { creative = url.path }
                }
                Button("Clear LUT") { creative = "" }.disabled(creative.isEmpty)
                Spacer()
                Button("Apply & replay") {
                    let change: [String: Any] = ["style": style, "creative": creative, "wb": wb]
                    FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: change))
                    app.terminate(nil)
                }
                Button("Done") { app.terminate(nil) }
            }
            Text("Selected creative LUT · " + (creative.isEmpty ? "None" : creative))
                .font(.caption).lineLimit(1).truncationMode(.middle)
        }.padding()
    }
}

app.setActivationPolicy(.regular)
let screen = NSScreen.main!.visibleFrame
let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: min(1360, screen.width * 0.96),
    height: min(860, screen.height * 0.91)), styleMask: [.titled, .closable, .resizable, .miniaturizable],
    backing: .buffered, defer: false)
window.title = plan.title
window.isReleasedWhenClosed = false
window.contentView = NSHostingView(rootView: Comparison())
window.center()
let observer = NotificationCenter.default.addObserver(forName: NSWindow.willCloseNotification,
    object: window, queue: .main) { _ in app.terminate(nil) }
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
player.play()
app.run()
