import SwiftUI

@main struct MainApp: App {
    @NSApplicationDelegateAdaptor(Delegate.self) var delegate
    @StateObject private var model = AppModel()
    var body: some Scene {
        Window(appName, id: "main") {
            RootView().environmentObject(model).onAppear {
                delegate.model = model
                delegate.attach()
                #if SNAPSHOT
                Snapshot.run(model)
                #endif
            }
        }
        .windowStyle(.hiddenTitleBar).defaultSize(width: 1080, height: 720)
        Settings { SettingsView().environmentObject(model) }
    }
}

final class Delegate: NSObject, NSApplicationDelegate {
    weak var model: AppModel?
    private(set) var menuBar: MenuBar?
    #if SNAPSHOT
    static weak var current: Delegate?
    override init() { super.init(); Self.current = self }
    #endif

    @MainActor func attach() {
        // La finestra esiste solo al giro successivo.
        DispatchQueue.main.async { [self] in
            guard menuBar == nil, let model, let w = NSApp.windows.first(where: { $0.styleMask.contains(.closable) && $0.isVisible }) else { return }
            menuBar = MenuBar(model: model, window: w)
        }
    }

    func applicationWillFinishLaunching(_ n: Notification) {
        signal(SIGPIPE, SIG_IGN) // scrivere a un motore gia' chiuso non deve chiudere l'app
    }
    @MainActor func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { menuBar?.isActive != true }
    @MainActor func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows: Bool) -> Bool {
        guard let menuBar, menuBar.isActive else { return true }
        menuBar.show()
        return false
    }

    @MainActor func applicationShouldTerminate(_ s: NSApplication) -> NSApplication.TerminateReply {
        guard let job = model?.job, job.isRunning else { return .terminateNow }
        NSApp.activate(ignoringOtherApps: true)
        let a = NSAlert()
        if job.isWritingToPhone {
            a.messageText = L("Sto scrivendo sull’iPhone")
            a.informativeText = L("Chiudere adesso può lasciare WhatsApp senza chat sul telefono. Aspetta la fine del ripristino.")
            a.runModal()
            return .terminateCancel
        }
        a.messageText = L("Interrompere l’operazione in corso?")
        a.informativeText = L("Quello che non è ancora completo verrà eliminato dal Mac.")
        a.addButton(withTitle: L("Continua l’operazione"))
        a.addButton(withTitle: L("Interrompi e chiudi"))
        return a.runModal() == .alertFirstButtonReturn ? .terminateCancel : .terminateNow
    }
    @MainActor func applicationWillTerminate(_ n: Notification) { EngineProcess.stopAll() }
}
