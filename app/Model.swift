import SwiftUI

enum Page: String, CaseIterable, Identifiable {
    case home, transfer, backup, restore, library
    var id: String { rawValue }
}

/// Operazione lunga in corso o appena conclusa.
@MainActor final class Job: ObservableObject {
    enum State { case running, done(JobResult), failed(String), cancelled }
    enum Kind { case backup, transfer, restore, export }
    struct Step: Identifiable { let id: String, title: String }

    let kind: Kind, title: String, steps: [Step], request: [String: Any]
    @Published var state = State.running
    @Published var phase = ""
    @Published var progress: Double?
    @Published var notes: [String] = []
    @Published var savedPath: String?
    @Published var confirming = false
    @Published var cleaning = false
    let started = Date()
    private var process: EngineProcess?
    private var activity: NSObjectProtocol?

    init(kind: Kind, title: String, request: [String: Any], safety: Bool = false, onEnd: @escaping () -> Void) {
        self.kind = kind
        self.title = title
        self.request = request
        var s: [Step] = []
        if kind == .backup || kind == .transfer { s.append(.init(id: "backup", title: L("Leggo WhatsApp dall’iPhone"))) }
        if kind == .transfer || kind == .restore {
            if safety { s.append(.init(id: "copia", title: L("Copia di sicurezza della destinazione"))) }
            s.append(.init(id: "prepara", title: L("Preparo i dati")))
            s.append(.init(id: "ripristino", title: L("Scrivo le chat sull’iPhone")))
        }
        if kind == .export { s.append(.init(id: "esporta", title: L("Creo le pagine e copio gli allegati"))) }
        steps = s
        activity = ProcessInfo.processInfo.beginActivity(options: [.userInitiated, .idleSystemSleepDisabled], reason: title)
        process = EngineProcess(request, onLine: { [weak self] line in
            self?.handle(line)
        }, onEnd: { [weak self] problem in
            guard let self else { return }
            if case .running = self.state { self.state = .failed(problem ?? L("Il motore si è interrotto.")) }
            if let a = self.activity { ProcessInfo.processInfo.endActivity(a); self.activity = nil }
            self.process = nil
            self.cleaning = false
            onEnd()
        })
    }

    private func handle(_ line: Line) {
        if case .cancelled = state { return }
        switch line.head.event {
        case "phase":
            phase = line.head.key ?? ""
            progress = nil
            if isWritingToPhone { confirming = false }
        case "progress": progress = line.head.value
        case "note": if let t = line.head.text { notes.append(t) }
        case "saved": savedPath = line.head.path
        case "result": state = (try? line.decode(JobResult.self)).map(State.done) ?? .failed(L("Risposta non valida del motore."))
        case "error": state = .failed(line.head.text?.sentence ?? L("Errore sconosciuto."))
        default: break
        }
    }

    var isRunning: Bool { if case .running = state { return true } else { return false } }
    /// Una scrittura a metà lascerebbe il telefono in uno stato incerto.
    var isWritingToPhone: Bool { isRunning && phase == "ripristino" }

    func cancel() {
        guard isRunning, !isWritingToPhone else { return }
        confirming = false
        cleaning = true
        state = .cancelled
        process?.stop()
    }
}

@MainActor final class AppModel: ObservableObject {
    @Published var page = Page.home
    @Published var phones: [Phone] = []
    @Published var phonesLoaded = false
    @Published var engineProblem: String?
    @Published var backups: [SavedBackup] = []
    @Published var finderBlocked = false
    @Published var job: Job?
    @Published var viewer: ViewerSession?
    @Published var restoreChoice: String?
    @Published var alert: String?
    @Published var app: WAApp { didSet { UserDefaults.standard.set(app.rawValue, forKey: "app") } }
    @Published var folder: String { didSet { UserDefaults.standard.set(folder, forKey: "folder"); Task { await refreshBackups() } } }
    @Published var openAfterExport: Bool { didSet { UserDefaults.standard.set(openAfterExport, forKey: "openAfterExport") } }
    private var imported: [String] { didSet { UserDefaults.standard.set(imported, forKey: "imported") } }

    init() {
        let d = UserDefaults.standard
        app = WAApp(rawValue: d.string(forKey: "app") ?? "") ?? .whatsapp
        folder = d.string(forKey: "folder") ?? FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("ChatBackups").path
        openAfterExport = d.object(forKey: "openAfterExport") as? Bool ?? true
        imported = d.stringArray(forKey: "imported") ?? []
        #if SNAPSHOT
        if let f = ProcessInfo.processInfo.environment["MMC_FOLDER"] { folder = f }
        #endif
    }

    var visibleBackups: [SavedBackup] { backups.filter { $0.apps.contains(app.rawValue) } }

    /// Cerca gli iPhone finché l'app è aperta, ma non durante un'operazione.
    func watchPhones() async {
        while !Task.isCancelled {
            if job?.isRunning != true { await refreshPhones() }
            try? await Task.sleep(nanoseconds: 4_000_000_000)
        }
    }

    func refreshPhones() async {
        do {
            let list = try await EngineProcess.ask(["cmd": "devices"], as: PhoneList.self).devices
            if list != phones { phones = list }
            engineProblem = nil
        } catch { engineProblem = error.localizedDescription }
        phonesLoaded = true
    }

    func refreshBackups() async {
        do {
            let list = try await EngineProcess.ask(["cmd": "history", "folder": folder, "extra": imported], as: BackupList.self)
            backups = list.backups
            finderBlocked = list.finder_blocked
        } catch { alert = error.localizedDescription }
    }

    func start(_ kind: Job.Kind, title: String, safety: Bool = false, _ request: [String: Any]) {
        guard job?.isRunning != true else { return }
        var r = request
        r["app"] = app.rawValue
        r["folder"] = folder
        job = Job(kind: kind, title: title, request: r, safety: safety) { [weak self] in
            Task { @MainActor in
                await self?.refreshBackups()
                if case .done(let result)? = self?.job?.state, let out = result.out, self?.openAfterExport == true {
                    NSWorkspace.shared.open(URL(fileURLWithPath: out).appendingPathComponent("index.html"))
                }
            }
        }
    }

    func retry() {
        guard let old = job else { return }
        job = nil
        start(old.kind, title: old.title, safety: old.steps.contains { $0.id == "copia" }, old.request)
    }

    func open(_ backup: SavedBackup) { viewer = ViewerSession(backup: backup, app: app) }

    func openViewer(path: String) {
        job = nil
        page = .library
        if let b = backups.first(where: { $0.path == path }) { open(b) }
    }

    func importBackup() {
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.prompt = L("Importa")
        p.message = L("Scegli la cartella di un backup iPhone")
        guard p.runModal() == .OK, let url = p.url else { return }
        Task {
            do {
                let found = try await EngineProcess.ask(["cmd": "locate", "path": url.path], as: Located.self)
                if !imported.contains(found.path) { imported.append(found.path) }
                await refreshBackups()
            } catch { alert = error.localizedDescription }
        }
    }

    /// I backup creati dall'app vanno nel Cestino; quelli importati escono solo dall'elenco.
    func remove(_ b: SavedBackup) {
        if b.origin == "importato" { imported.removeAll { $0 == b.path }; Task { await refreshBackups() }; return }
        NSWorkspace.shared.recycle([URL(fileURLWithPath: b.container)]) { [weak self] _, error in
            Task { @MainActor in
                if let error { self?.alert = error.localizedDescription }
                await self?.refreshBackups()
            }
        }
    }

    func chooseFolder() {
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.canCreateDirectories = true
        p.prompt = L("Usa questa cartella")
        if p.runModal() == .OK, let url = p.url { folder = url.path }
    }
}

/// Anteprima di un backup: il motore resta aperto e risponde alle domande.
@MainActor final class ViewerSession: ObservableObject, Identifiable {
    let backup: SavedBackup, app: WAApp
    @Published var chats: [ChatInfo] = []
    @Published var ready = false
    @Published var askPassword = false
    @Published var wrongPassword = false
    @Published var problem: String?
    private(set) var password: String?
    private var process: EngineProcess?
    private var waiting: [Int: CheckedContinuation<Line?, Never>] = [:]
    private var counter = 0

    struct Messages: Decodable { let messages: [Message] }
    struct FileReply: Decodable { let file: String? }
    struct Ready: Decodable { let chats: [ChatInfo] }

    init(backup: SavedBackup, app: WAApp) {
        self.backup = backup
        self.app = app
        if backup.encrypted { askPassword = true } else { open(password: nil) }
    }

    func open(password: String?) {
        self.password = password
        askPassword = false
        problem = nil
        var r: [String: Any] = ["cmd": "view", "path": backup.path, "app": app.rawValue]
        r["password"] = password
        process = EngineProcess(r, onLine: { [weak self] line in
            self?.handle(line)
        }, onEnd: { [weak self] text in
            guard let self else { return }
            self.waiting.values.forEach { $0.resume(returning: nil) }
            self.waiting = [:]
            self.process = nil
            if !self.askPassword, self.problem == nil { self.problem = text ?? L("Anteprima interrotta.") }
        })
    }

    private func handle(_ line: Line) {
        switch line.head.event {
        case "ready": chats = (try? line.decode(Ready.self).chats) ?? []; ready = true
        case "reply": if let id = line.head.id { waiting.removeValue(forKey: id)?.resume(returning: line) }
        case "error":
            if line.head.password == true { wrongPassword = true; askPassword = true } else { problem = line.head.text?.sentence }
        default: break
        }
    }

    private func ask(_ message: [String: Any]) async -> Line? {
        guard let process else { return nil }
        counter += 1
        let id = counter
        return await withCheckedContinuation { go in
            register(id, go)
            process.send(message.merging(["id": id]) { $1 })
        }
    }

    private func register(_ id: Int, _ go: CheckedContinuation<Line?, Never>) { waiting[id] = go }

    func messages(_ query: [String: Any]) async -> [Message] {
        (try? await ask(["cmd": "messages", "query": query])?.decode(Messages.self).messages) ?? []
    }

    func file(_ path: String) async -> URL? {
        (try? await ask(["cmd": "file", "path": path])?.decode(FileReply.self).file).map { URL(fileURLWithPath: $0) }
    }

    func close() { process?.stop() }
}
