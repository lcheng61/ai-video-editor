import Cocoa
import AVKit

func analysisLabel(_ path: String) -> NSTextField {
    let label = NSTextField(labelWithString: "Preparing analysis…")
    label.font = .monospacedDigitSystemFont(ofSize: 13, weight: .medium)
    label.setContentCompressionResistancePriority(.required, for: .horizontal)
    let timer = Timer.scheduledTimer(withTimeInterval: 0.4, repeats: true) { _ in
        if let text = try? String(contentsOfFile: path, encoding: .utf8), !text.isEmpty {
            label.stringValue = text
        }
    }
    timer.fire()
    return label
}

// Show progress even between clips when review catches up with analysis.
if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--loading" {
    let loadingApp = NSApplication.shared
    loadingApp.setActivationPolicy(.regular)
    let panel = NSWindow(contentRect: NSRect(x:0,y:0,width:420,height:72),
                         styleMask: [.titled], backing: .buffered, defer: false)
    panel.title = "Smart Trim   •   Preparing review"
    let label = analysisLabel(CommandLine.arguments[2])
    label.frame = NSRect(x:16,y:24,width:388,height:24)
    label.alignment = .center
    panel.contentView?.addSubview(label)
    panel.center()
    panel.makeKeyAndOrderFront(nil)
    loadingApp.activate(ignoringOtherApps:true)
    loadingApp.run()
    exit(0)
}

struct Plan: Decodable {
    let graded, proxy: String?
    let index, total, width, height: Int
    let statusPath: String
    let cached: Bool
    let path, output, head, tail: String
    let start, end, duration, fps: Double
    let points: [Double]
}
let plan = try JSONDecoder().decode(Plan.self, from: FileHandle.standardInput.readDataToEndOfFile())
func stamp(_ seconds: Double) -> String {
    let ms = Int((seconds * 1000).rounded())
    return String(format: "%02d:%02d.%03d", ms / 60000, ms / 1000 % 60, ms % 1000)
}
func time(_ seconds: Double) -> CMTime {
    CMTime(seconds: seconds, preferredTimescale: 1000000)
}

final class Timeline: NSView {
    var a = plan.start, b = plan.end, position = 0.0
    var drag = 0
    var changed: (Double) -> Void = { _ in }
    func x(_ t: Double) -> CGFloat { 14 + t / plan.duration * (bounds.width - 28) }
    override func draw(_ dirtyRect: NSRect) {
        func bar(_ left: CGFloat, _ width: CGFloat, _ height: CGFloat, _ color: NSColor) {
            color.setFill()
            NSBezierPath(roundedRect: NSRect(x: left, y: (bounds.height-height)/2,
                                              width: width, height: height),
                         xRadius: min(4,width/2), yRadius: min(4,width/2)).fill()
        }
        bar(14, bounds.width-28, 18, .darkGray)
        bar(x(a), x(b)-x(a), 18, .systemTeal)
        bar(14, max(0,x(position)-14), 4, .white)
        for p in [x(a)-12,x(b)] where plan.graded == nil {
            bar(p, 12, 36, .systemYellow)
            bar(p+5, 2, 16, .black)
        }
        bar(x(position)-1, 2, 46, .white)
    }
    override func mouseDown(with event: NSEvent) {
        let p = convert(event.locationInWindow, from: nil).x
        if plan.graded != nil { drag = 0; mouseDragged(with:event); return }
        let left = abs(p-x(a)+6), right = abs(p-x(b)-6)
        drag = min(left,right) > 10 ? 0 : (left < right ? 1 : 2)
        if drag == 0 { mouseDragged(with: event) }
    }
    override func mouseDragged(with event: NSEvent) {
        let p = convert(event.locationInWindow, from: nil).x
        let offset: CGFloat = drag == 1 ? 6 : (drag == 2 ? -6 : 0)
        let t = max(0,min(plan.duration,(p+offset-14)/(bounds.width-28)*plan.duration))
        if drag == 0 { changed(t); return }
        let allowed = plan.points.filter { drag == 1 ? $0 <= b-0.5 : $0 >= a+0.5 }
        guard let k = allowed.min(by: { abs($0-t) < abs($1-t) }) else { return }
        if drag == 1 { a = k } else { b = k }
        changed(drag == 1 ? a : b-1/plan.fps)
    }
}

final class Review: NSObject, NSWindowDelegate {
    let window = NSWindow(contentRect: NSRect(x:0,y:0,width:900,height:720),
                          styleMask:[.titled,.closable,.miniaturizable,.resizable],
                          backing:.buffered, defer:false)
    let player = AVPlayer(url: URL(fileURLWithPath: plan.proxy ?? plan.path))
    var usingProxy = plan.proxy != nil
    let mediaButton = NSButton()
    var playbackWatch: NSKeyValueObservation?
    let line = Timeline()
    let status = NSTextField(labelWithString:"")
    let selection = NSTextField(labelWithString:"")
    let save = NSButton()
    var after = false
    var observer: Any?
    var generation = 0
    var result = ""
    var lower: Double { after ? line.a : 0 }
    var upper: Double { after ? line.b : plan.duration }

    func show() {
        window.delegate = self
        let grading = plan.graded != nil
        window.title = grading ? "Grade Preview   •   " + plan.output
                               : "Smart Trim   •   " + URL(fileURLWithPath:plan.path).lastPathComponent
        window.appearance = NSAppearance(named:.darkAqua)
        window.minSize = NSSize(width:760,height:550)
        window.isReleasedWhenClosed = false
        let stack = NSStackView()
        stack.orientation = .vertical
        stack.spacing = 9
        stack.translatesAutoresizingMaskIntoConstraints = false
        let root = window.contentView!
        root.addSubview(stack)
        NSLayoutConstraint.activate([stack.topAnchor.constraint(equalTo:root.topAnchor,constant:14),
           stack.bottomAnchor.constraint(equalTo:root.bottomAnchor,constant:-16),
           stack.leadingAnchor.constraint(equalTo:root.leadingAnchor,constant:20),
           stack.trailingAnchor.constraint(equalTo:root.trailingAnchor,constant:-20)])
        func row(_ v: NSView) {
            stack.addArrangedSubview(v)
            v.widthAnchor.constraint(equalTo:stack.widthAnchor).isActive = true
        }
        let header = NSStackView()
        let clip = NSTextField(labelWithString: "Clip \(plan.index) of \(plan.total)")
        clip.font = .boldSystemFont(ofSize: 14)
        if !grading { header.addArrangedSubview(clip) }
        let uhd = [plan.width,plan.height].sorted() == [2160,3840] ? "4K UHD  " : ""
        let source = NSTextField(labelWithString:
            "\(uhd)\(plan.width) × \(plan.height)   •   \(String(format:"%.2f", plan.fps)) fps")
        source.textColor = .systemTeal
        header.addArrangedSubview(source)
        if plan.cached { header.addArrangedSubview(NSTextField(labelWithString:"Cached")) }
        header.addArrangedSubview(NSView())
        if !grading { header.addArrangedSubview(analysisLabel(plan.statusPath)) }
        else { header.addArrangedSubview(NSTextField(labelWithString:"Source dimensions • Preview only")) }
        row(header)
        if plan.proxy != nil {
            mediaButton.title = "LRF preview  •  Switch to original"
            mediaButton.target = self
            mediaButton.action = #selector(switchMedia)
            mediaButton.bezelStyle = .rounded
            stack.addArrangedSubview(mediaButton)
            watchProxy()
        }
        let progress = NSProgressIndicator()
        progress.isIndeterminate = false
        progress.maxValue = Double(plan.total)
        progress.doubleValue = Double(plan.index)
        progress.controlSize = .small
        if !grading { row(progress) }
        let movie = AVPlayerView()
        movie.player = player
        movie.controlsStyle = .none
        movie.setContentHuggingPriority(.init(1), for:.vertical)
        movie.setContentCompressionResistancePriority(.init(1), for:.vertical)
        row(movie)
        status.font = .monospacedDigitSystemFont(ofSize:13,weight:.medium)
        row(status)
        row(line)
        line.heightAnchor.constraint(equalToConstant:48).isActive = true
        line.changed = { [weak self] t in self?.seek(t, grading && self?.after == true, false) }
        selection.font = .monospacedDigitSystemFont(ofSize:14,weight:.semibold)
        if !grading {
            row(selection)
            row(NSTextField(labelWithString:"Drag yellow handles to keyframes. Click the track to scrub the original."))
        }
        for text in [plan.head,plan.tail] {
            row(NSTextField(wrappingLabelWithString:text))
        }
        let controls = NSStackView()
        func button(_ title:String, _ action:Selector) -> NSButton {
            let b = NSButton(title:title,target:self,action:action)
            controls.addArrangedSubview(b)
            return b
        }
        _ = button("▶ Before",#selector(before))
        _ = button("▶ After",#selector(preview))
        button("Pause / Resume",#selector(toggle)).keyEquivalent = " "
        if !grading { _ = button("Reset",#selector(reset)) }
        controls.addArrangedSubview(NSView())
        _ = button(grading ? "Done" : "Skip",#selector(skip))
        save.title = "Approve & Save"
        save.bezelStyle = .rounded
        save.target = self
        save.action = #selector(approve)
        save.bezelColor = .systemBlue
        save.isEnabled = false
        if !grading { controls.addArrangedSubview(save) }
        row(controls)
        if !grading { row(NSTextField(labelWithString:"New file   •   " + plan.output)) }
        player.allowsExternalPlayback = false
        observer = player.addPeriodicTimeObserver(forInterval:time(0.05), queue:.main) {
            [weak self] t in self?.update(t.seconds)
        }
        window.center()
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps:true)
        before()
    }
    func watchProxy() {
        playbackWatch = player.currentItem?.observe(\.status, options: [.initial, .new]) {
            [weak self] item, _ in
            guard item.status == .failed else { return }
            DispatchQueue.main.async {
                guard let self = self, self.usingProxy, self.player.currentItem === item else { return }
                self.switchMedia()
                self.mediaButton.title = "LRF unavailable  •  Playing original"
                self.mediaButton.isEnabled = false
            }
        }
    }
    @objc func switchMedia() {
        guard let proxy = plan.proxy else { return }
        let t = player.currentTime().seconds
        let playing = player.rate != 0 || player.currentItem?.status == .failed
        playbackWatch = nil
        usingProxy.toggle()
        mediaButton.title = usingProxy ? "LRF preview  •  Switch to original" : "Original  •  Switch to LRF"
        save.isEnabled = false
        let url = URL(fileURLWithPath: usingProxy ? proxy : plan.path)
        player.replaceCurrentItem(with: AVPlayerItem(url: url))
        if usingProxy { watchProxy() }
        seek(t.isFinite && t < upper ? max(lower,t) : lower, after, playing)
    }
    func update(_ t:Double) {
        guard t.isFinite else { return }
        line.position = t
        line.needsDisplay = true
        status.stringValue = (after ? "AFTER    " : "BEFORE   ") + stamp(max(0,t-lower)) +
            " / " + stamp(upper-lower) + (plan.graded == nil ? "      Source   " + stamp(t) : "")
        selection.stringValue = "Keep   " + stamp(line.a) + "  →  " + stamp(line.b) +
            "      Duration   " + stamp(line.b-line.a)
        if player.currentItem?.status == .failed {
            status.stringValue = "Playback failed. Close to skip."
        }
        save.isEnabled = player.currentItem?.status == .readyToPlay &&
            (line.a > 0 || line.b < plan.duration)
    }
    func seek(_ t:Double, _ trimmed:Bool, _ play:Bool) {
        generation += 1
        let token = generation
        player.pause()
        if let graded = plan.graded, trimmed != after {
            let media = URL(fileURLWithPath: trimmed ? graded : plan.path)
            player.replaceCurrentItem(with: AVPlayerItem(url: media))
        }
        after = trimmed
        player.currentItem?.forwardPlaybackEndTime = time(upper)
        update(t)
        player.seek(to:time(t), toleranceBefore:.zero, toleranceAfter:.zero) { [weak self] done in
            if let self = self, done && play && token == self.generation { self.player.play() }
        }
    }
    @objc func before() { seek(0,false,true) }
    @objc func preview() { seek(line.a,true,true) }
    @objc func toggle() {
        if player.rate != 0 { player.pause() }
        else if player.currentTime().seconds >= upper-0.02 { seek(lower,after,true) }
        else { player.play() }
    }
    @objc func reset() { line.a = plan.start; line.b = plan.end; preview() }
    @objc func skip() { window.close() }
    @objc func approve() {
        guard plan.graded == nil, save.isEnabled else { return }
        result = "[\(line.a),\(line.b)]"
        window.close()
    }
    func windowWillClose(_ notification:Notification) {
        player.pause()
        if !result.isEmpty { print(result) }
        NSApp.terminate(nil)
    }
}
let app = NSApplication.shared
app.setActivationPolicy(.regular)
let review = Review()
review.show()
app.run()
