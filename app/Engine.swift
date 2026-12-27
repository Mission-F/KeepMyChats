import Foundation

/// Messaggio del motore: una riga JSON.
struct Line {
    struct Head: Decodable {
        let event: String
        var text: String?, key: String?, value: Double?, password: Bool?, id: Int?, path: String?
    }
    let head: Head
    let data: Data
    func decode<T: Decodable>(_ type: T.Type) throws -> T { try JSONDecoder().decode(type, from: data) }
}

extension String {
    /// I messaggi del motore iniziano in minuscolo e senza punto finale.
    var sentence: String { isEmpty ? self : prefix(1).uppercased() + dropFirst() + (last!.isPunctuation ? "" : ".") }
}

struct EngineError: LocalizedError {
    let text: String
    var needsPassword = false
    var errorDescription: String? { text.sentence }
}

/// Un processo del motore Python. Le richieste, password comprese, passano da stdin.
@MainActor final class EngineProcess {
    private let process = Process()
    private let input = Pipe(), output = Pipe(), errors = Pipe()
    private var buffer = Data()
    private static var alive: [ObjectIdentifier: EngineProcess] = [:]

    static func stopAll() { alive.values.forEach { $0.stop() } }

    private static let python: String? = {
        let fm = FileManager.default
        // La versione da scaricare ha già Python al suo interno.
        var list = [Bundle.main.resourceURL!.appendingPathComponent("python/bin/python3").path, "/usr/local/bin/python3", "/opt/homebrew/bin/python3",
                    "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"]
        // Senza gli strumenti Apple, /usr/bin/python3 aprirebbe solo una finestra d'installazione.
        if fm.fileExists(atPath: "/Library/Developer/CommandLineTools/usr/bin/python3") { list.append("/usr/bin/python3") }
        return list.first { fm.isExecutableFile(atPath: $0) }
    }()

    /// Le chiusure sono sempre chiamate sul thread principale; onEnd una volta sola.
    init(_ request: [String: Any], onLine: @escaping @MainActor (Line) -> Void, onEnd: @escaping @MainActor (String?) -> Void) {
        guard let python = Self.python else {
            Task { @MainActor in onEnd(L("Serve Python 3: installalo da python.org e riapri l’app.")) }
            return
        }
        var path = Bundle.main.resourceURL!.appendingPathComponent("engine").path
        var module = "wa_transfer.bridge"
        #if SNAPSHOT
        if let demo = ProcessInfo.processInfo.environment["MMC_DEMO"] { path = demo + ":" + path; module = "demo_bridge" }
        #endif
        process.executableURL = URL(fileURLWithPath: python)
        process.arguments = ["-B", "-s", "-m", module]
        process.currentDirectoryURL = FileManager.default.temporaryDirectory
        var env = ProcessInfo.processInfo.environment
        env["PYTHONPATH"] = path
        env["KMC_LANG"] = Bundle.main.preferredLocalizations.first ?? "en"
        env["PYTHONIOENCODING"] = "utf-8"
        process.environment = env
        process.standardInput = input
        process.standardOutput = output
        process.standardError = errors

        // stderr va comunque svuotato, o il processo si bloccherebbe a pipe piena.
        var complaint = Data()
        errors.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil }
            DispatchQueue.main.async { complaint = (complaint + d).suffix(2000) }
        }
        output.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil }
            DispatchQueue.main.async {
                if d.isEmpty {
                    Self.alive[ObjectIdentifier(self)] = nil
                    onEnd(complaint.isEmpty ? nil : String(data: complaint, encoding: .utf8))
                    return
                }
                self.buffer.append(d)
                while let end = self.buffer.firstIndex(of: 10) {
                    let row = Data(self.buffer[self.buffer.startIndex..<end])
                    self.buffer = Data(self.buffer[(end + 1)...])
                    if let head = try? JSONDecoder().decode(Line.Head.self, from: row) { onLine(Line(head: head, data: row)) }
                }
            }
        }
        do {
            try process.run()
            Self.alive[ObjectIdentifier(self)] = self
            send(request)
        } catch {
            output.fileHandleForReading.readabilityHandler = nil
            errors.fileHandleForReading.readabilityHandler = nil
            Task { @MainActor in onEnd(error.localizedDescription) }
        }
    }

    func send(_ message: [String: Any]) {
        guard var data = try? JSONSerialization.data(withJSONObject: message) else { return }
        data.append(10)
        try? input.fileHandleForWriting.write(contentsOf: data)
    }

    func stop() { if process.isRunning { process.terminate() } }

    /// Richiesta con una sola risposta.
    @MainActor static func ask<T: Decodable>(_ request: [String: Any], as type: T.Type) async throws -> T {
        try await withCheckedThrowingContinuation { go in
            var result: Result<T, Error>?
            _ = EngineProcess(request, onLine: { line in
                switch line.head.event {
                case "result": result = Result { try line.decode(T.self) }
                case "error": result = .failure(EngineError(text: line.head.text ?? "", needsPassword: line.head.password ?? false))
                default: break
                }
            }, onEnd: { problem in
                go.resume(with: result ?? .failure(EngineError(text: problem ?? L("Il motore si è interrotto."))))
            })
        }
    }
}

// MARK: - Dati

struct Phone: Decodable, Identifiable, Equatable {
    let udid: String, name: String
    var ios: String?, apps: [String: String]?, encrypted: Bool?, find_my: Bool?, error: String?
    var id: String { udid }
}
struct PhoneList: Decodable { let devices: [Phone] }

struct SavedBackup: Decodable, Identifiable, Equatable {
    let path: String, container: String, origin: String, device: String
    var ios: String?, size: Int64?
    let safety: Bool, date: Double, encrypted: Bool, complete: Bool, apps: [String]
    var id: String { path }
    var when: Date { Date(timeIntervalSince1970: date) }
}
struct BackupList: Decodable { let backups: [SavedBackup], finder_blocked: Bool }
struct Located: Decodable { let path: String }

struct ChatInfo: Decodable, Identifiable, Equatable {
    let id: Int, nome: String, gruppo: Bool, messaggi: Int
    var ultimo: Double?
}
struct Message: Decodable, Identifiable, Equatable {
    let id: Int, chat: Int, mittente: String, mio: Bool, tipo: String
    var istante: Double?, testo: String?, allegato: String?, posizione: [Double]?, importante: Bool?
    var when: Date? { istante.map { Date(timeIntervalSince1970: $0) } }
}

struct JobResult: Decodable {
    var path: String?, files: Int?, safety: String?, chat: Int?, messaggi: Int?, allegati: Int?, out: String?
}

enum WAApp: String, CaseIterable, Identifiable {
    case whatsapp, business
    var id: String { rawValue }
    var name: String { self == .whatsapp ? "WhatsApp" : "WhatsApp Business" }
}
