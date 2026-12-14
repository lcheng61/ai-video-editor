import SwiftUI
import AVKit
import UniformTypeIdentifiers

struct Plan: Codable {
    let movie, title, details, style, creative: String
    let styles, options, comparisons: [String]
    let lut, strip: String
    let intensity: Double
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
    @State var lut = initial.lut
    @State var comparisons = initial.comparisons
    @State var intensity = initial.intensity
    @State var showLooks = !initial.strip.isEmpty
    @State var stripImage = initial.strip.isEmpty ? nil : NSImage(contentsOfFile: initial.strip)

    @State var custom = initial.style == "adjusted"
    @State var values = initial.adjustments

    func apply(_ look: String, clean: Bool = false) {
        let change: [String: Any] = ["style": look, "creative": clean ? "" : creative,
                                     "comparisons": comparisons, "lut": clean ? "" : lut, "intensity": intensity, "wb": clean ? false : wb, "adjustments": values]
        guard !busy else { return }
        let changedStrip = comparisons != plan.comparisons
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
                lut = next.lut
                intensity = next.intensity
                comparisons = next.comparisons
                stripImage = next.strip.isEmpty ? nil : NSImage(contentsOfFile: next.strip)
                if changedStrip { showLooks = stripImage != nil }
                wb = next.wb
                custom = next.style == "adjusted"
                values = next.adjustments
                player.replaceCurrentItem(with: AVPlayerItem(url: URL(fileURLWithPath: next.movie)))
                if !showLooks { player.play() }
            }
        }
    }

    var body: some View {
        VStack(spacing: 10) {
            if showLooks, let image = stripImage {
                ScrollView(.horizontal) {
                    Image(nsImage: image).resizable().scaledToFit().frame(height: 260)
                }
            } else {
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
            }
            if let error = plan.error {
                Text(error).foregroundColor(.red).lineLimit(2)
            }
            ScrollView {
                Text(plan.details).frame(maxWidth: .infinity, alignment: .leading)
                    .textSelection(.enabled).lineSpacing(3)
            }.frame(height: 136)
            HStack {
                Picker("Library", selection: $lut) {
                    Text("None").tag("")
                    ForEach(plan.options, id: \.self) { Text($0) }
                }.frame(maxWidth: 380).onChange(of: lut) { _, value in
                    if !value.isEmpty { creative = "" }
                }
                Text("Intensity \(Int((intensity * 100).rounded()))%")
                Slider(value: $intensity, in: 0...1, step: 0.01).frame(width: 130)
                if !plan.options.isEmpty {
                    Menu("Compare (\(comparisons.count))") {
                        ForEach(plan.options, id: \.self) { key in
                            Button((comparisons.contains(key) ? "✓ " : "") + key) {
                                if comparisons.contains(key) { comparisons.removeAll { $0 == key } }
                                else { comparisons.append(key) }
                            }
                        }
                        Button("Clear comparisons") { comparisons = [] }
                    }.frame(width: 136)
                }
                if !plan.strip.isEmpty {
                    Toggle("Compare stills", isOn: $showLooks)
                        .onChange(of: showLooks) { _, value in
                            if value { player.pause() } else { player.play() }
                        }
                }
                if busy && showLooks { ProgressView().controlSize(.small) }
            }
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
                    if panel.runModal() == .OK, let url = panel.url { lut = ""; creative = url.path }
                }
                Button("Clear LUT") { creative = ""; lut = "" }.disabled(creative.isEmpty && lut.isEmpty)
                Spacer()
                Button("Apply & replay") { apply(custom ? "adjusted" : style) }
                Button("Done") { app.terminate(nil) }
            }
            Text("Selected LUT · " + (lut.isEmpty ? (creative.isEmpty ? "None" : creative) : lut))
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
if initial.strip.isEmpty { player.play() }
app.run()
