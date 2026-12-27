import AppKit
import Combine

/// Se si chiude la finestra durante un'operazione, l'app continua nella barra dei menu.
@MainActor final class MenuBar: NSObject, NSWindowDelegate, NSMenuDelegate {
    private let model: AppModel
    private weak var window: NSWindow?
    private weak var original: NSWindowDelegate? // quello di SwiftUI, a cui passa tutto il resto
    private(set) var item: NSStatusItem?
    private var updates: AnyCancellable?

    init(model: AppModel, window: NSWindow) {
        self.model = model
        self.window = window
        original = window.delegate
        super.init()
        window.delegate = self
    }
    override func responds(to s: Selector!) -> Bool { super.responds(to: s) || original?.responds(to: s) == true }
    override func forwardingTarget(for s: Selector!) -> Any? { original }

    func windowShouldClose(_ w: NSWindow) -> Bool {
        guard let job = model.job, job.isRunning else { return original?.windowShouldClose?(w) ?? true }
        hide(job)
        return false
    }

    var isActive: Bool { item != nil }

    private func hide(_ job: Job) {
        let i = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        i.button?.imagePosition = .imageLeading
        i.button?.font = .monospacedDigitSystemFont(ofSize: 0, weight: .regular)
        i.button?.target = self
        item = i
        updates = job.objectWillChange.receive(on: RunLoop.main).sink { [weak self, weak job] _ in
            if let job { self?.refresh(job) }
        }
        refresh(job)
        window?.orderOut(nil)
        NSApp.setActivationPolicy(.accessory)
    }

    @objc func show() {
        updates = nil
        if let item { NSStatusBar.system.removeStatusItem(item) }
        item = nil
        NSApp.setActivationPolicy(.regular)
        window?.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
    }

    private func refresh(_ job: Job) {
        guard let item, let button = item.button else { return }
        let look: (icon: String, text: String)
        switch job.state {
        case .running: look = ("text.bubble.fill", job.progress.map { "\(Int($0))%" } ?? "…")
        case .done: look = ("checkmark.circle.fill", L("Fatto"))
        case .failed: look = ("exclamationmark.triangle.fill", L("Non riuscito"))
        case .cancelled: return show()
        }
        button.image = NSImage(systemSymbolName: look.icon, accessibilityDescription: appName)
        button.title = " " + look.text
        button.toolTip = "\(appName): \(job.title)"
        if job.isRunning {
            if item.menu == nil {
                let m = NSMenu()
                m.autoenablesItems = false
                m.delegate = self
                item.menu = m
            }
            fill(item.menu!, job)
        } else { // finito: basta un clic per vedere l'esito
            item.menu = nil
            button.action = #selector(show)
        }
    }

    private func fill(_ menu: NSMenu, _ job: Job) {
        let step = job.steps.first { $0.id == job.phase }?.title ?? L("Un attimo…")
        let texts = [job.title, step + (job.progress.map { "  \(Int($0))%" } ?? ""), "", L("Apri \(appName)"),
                     job.isWritingToPhone ? L("Non scollegare l’iPhone") : L("Annulla l’operazione…")]
        if menu.items.isEmpty {
            for t in texts { menu.addItem(t.isEmpty ? .separator() : NSMenuItem(title: t, action: nil, keyEquivalent: "")) }
            menu.items[0].isEnabled = false
            menu.items[1].isEnabled = false
            for (i, action) in [(3, #selector(show)), (4, #selector(cancel))] { menu.items[i].target = self; menu.items[i].action = action }
        }
        for (i, t) in texts.enumerated() where !t.isEmpty && menu.items[i].title != t { menu.items[i].title = t }
        menu.items[4].isEnabled = !job.isWritingToPhone
    }
    /// La conferma si chiede nella finestra, dove si vede cosa si sta per annullare.
    @objc func cancel() {
        show()
        model.job?.confirming = true
    }
}
