import SwiftUI
import AVKit
import UniformTypeIdentifiers

struct Plan: Codable {
    let movie, title, details, style, creative: String
    let styles: [String]
    let error: String?
    let wb: Bool
    let adjustments: [String: Double]
}

func readPlan() -> Plan? {
    guard let line = readLine() else { return nil }
    return try? JSONDecoder().decode(Plan.self, from: Data(line.utf8))
}

let initial: Plan = { guard let plan = readPlan() else { exit(1) }; return plan }()
let player = AVPlayer(url: URL(fileURLWithPath: initial.movie))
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
    @State var plan = initial
    @State var busy = false
    @State var style = initial.style
    @State var creative = initial.creative
    @State var wb = initial.wb

    @State var custom = initial.style == "adjusted"
    @State var values = initial.adjustments

    func apply(_ look: String, clean: Bool = false) {
        let change: [String: Any] = ["style": look, "creative": clean ? "" : creative,
                                     "wb": clean ? false : wb, "adjustments": values]
        guard !busy else { return }
        busy = true
        player.pause()
        let message = try! JSONSerialization.data(withJSONObject: change) + Data([10])
        DispatchQueue.global(qos: .userInitiated).async {
            FileHandle.standardOutput.write(message)
            guard let next = readPlan() else { exit(1) }
            DispatchQueue.main.async {
                busy = false
                plan = next
                guard next.error == nil else { return }
                style = next.style
                creative = next.creative
                wb = next.wb
                custom = next.style == "adjusted"
                values = next.adjustments
                player.replaceCurrentItem(with: AVPlayerItem(url: URL(fileURLWithPath: next.movie)))
                player.play()
            }
        }
    }

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Text("Before · Original").frame(maxWidth: .infinity)
                Text("After · " + plan.style).frame(maxWidth: .infinity)
            }.font(.headline)
            Playback().frame(minHeight: 180)
                .overlay {
                    if busy {
                        ProgressView("Updating preview…").padding().background(.regularMaterial, in: RoundedRectangle(cornerRadius: 10))
                    }
                }
            if let error = plan.error {
                Text(error).foregroundColor(.red).lineLimit(2)
            }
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
        }.padding().disabled(busy)
    }
}

app.setActivationPolicy(.regular)
let screen = NSScreen.main!.visibleFrame
let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: min(1360, screen.width * 0.96),
    height: min(860, screen.height * 0.91)), styleMask: [.titled, .closable, .resizable, .miniaturizable],
    backing: .buffered, defer: false)
window.title = initial.title
window.isReleasedWhenClosed = false
window.contentView = NSHostingView(rootView: Comparison())
window.center()
let observer = NotificationCenter.default.addObserver(forName: NSWindow.willCloseNotification,
    object: window, queue: .main) { _ in app.terminate(nil) }
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
player.play()
app.run()
