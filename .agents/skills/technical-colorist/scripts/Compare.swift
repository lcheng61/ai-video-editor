import SwiftUI
import AVKit
import UniformTypeIdentifiers

struct Plan: Codable {
    let movie, title, details, style, creative: String
    let styles: [String]
    let wb: Bool
    let adjustments: [String: Double]
}

let plan = try JSONDecoder().decode(Plan.self, from: FileHandle.standardInput.readDataToEndOfFile())
let player = AVPlayer(url: URL(fileURLWithPath: plan.movie))
let app = NSApplication.shared

// Reference AVPlayerView directly so standalone swiftc builds link AVKit.
struct Playback: NSViewRepresentable {
    func makeNSView(context: Context) -> AVPlayerView {
        let view = AVPlayerView()
        view.player = player
        view.controlsStyle = .floating
        view.videoGravity = .resizeAspect
        return view
    }

    func updateNSView(_ view: AVPlayerView, context: Context) {}
}

struct Comparison: View {
    @State var style = plan.style
    @State var creative = plan.creative
    @State var wb = plan.wb

    @State var custom = plan.style == "adjusted"
    @State var values = plan.adjustments

    func apply(_ look: String, clean: Bool = false) {
        let change: [String: Any] = ["style": look, "creative": clean ? "" : creative,
                                     "wb": clean ? false : wb, "adjustments": values]
        FileHandle.standardOutput.write(try! JSONSerialization.data(withJSONObject: change))
        app.terminate(nil)
    }

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Text("Before · Original").frame(maxWidth: .infinity)
                Text("After · " + plan.style).frame(maxWidth: .infinity)
            }.font(.headline)
            Playback().frame(minHeight: 180)
            ScrollView {
                Text(plan.details).frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled).lineSpacing(3)
            }.frame(height: 176)
            HStack {
                Button("Apply recommendations") { apply("recommended", clean: true) }
                Button("Reset to conversion only") { apply("rec709", clean: true) }
                Toggle("Customize", isOn: $custom)
                Text("Recommendations and reset clear creative LUT and Auto WB.").font(.caption)
            }
            if custom {
                HStack {
                    ForEach(["gamma", "contrast", "saturation"], id: \.self) { key in
                        Text("\(key) \(values[key]!, specifier: "%.2f")")
                        Slider(value: Binding(get: { values[key]! }, set: { values[key] = $0 }),
                               in: 0.75...1.25, step: 0.01)
                    }
                }
            }
            HStack {
                Picker("Look", selection: $style) {
                    ForEach(plan.styles, id: \.self) { Text($0) }
                }.frame(width: 210).disabled(custom)
                Toggle("Auto WB", isOn: $wb)
                Button("Load creative LUT…") {
                    let panel = NSOpenPanel()
                    panel.allowedContentTypes = [UTType(filenameExtension: "cube") ?? .data]
                    if panel.runModal() == .OK, let url = panel.url { creative = url.path }
                }
                Button("Clear LUT") { creative = "" }.disabled(creative.isEmpty)
                Spacer()
                Button("Apply & replay") { apply(custom ? "adjusted" : style) }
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
