#if SNAPSHOT
import SwiftUI

/// Solo nelle build di prova: apre una schermata e la salva come PNG.
/// MMC_SHOT="pagina|file.png|secondi", con MMC_DEMO = cartella del motore simulato.
@MainActor enum Snapshot {
    static func run(_ model: AppModel) {
        let env = ProcessInfo.processInfo.environment
        guard let spec = env["MMC_SHOT"]?.split(separator: "|").map(String.init), spec.count == 3 else { return }
        Task {
            while !model.phonesLoaded { try? await Task.sleep(nanoseconds: 100_000_000) }
            try? await Task.sleep(nanoseconds: 700_000_000)
            let ids = model.phones.map(\.udid)
            let closing = spec[0].hasPrefix("x-"), page = closing ? String(spec[0].dropFirst(2)) : spec[0]
            switch page {
            case "view": if let b = model.visibleBackups.first(where: { !$0.encrypted }) { model.open(b) }
            case "locked": if let b = model.visibleBackups.first(where: \.encrypted) { model.open(b) }
            case "run-backup": model.start(.backup, title: "Backup di prova", ["cmd": "backup", "udid": ids[0], "full": false])
            case "run-transfer": model.start(.transfer, title: "Da vecchio a nuovo", safety: true, ["cmd": "transfer", "from": ids[0], "udid": ids[1], "safety": true])
            case "run-fail": model.start(.transfer, title: "Da vecchio a nuovo", safety: true, ["cmd": "transfer", "from": ids[1], "udid": ids[0], "safety": true])
            case "run-export":
                if let b = model.visibleBackups.first(where: { !$0.encrypted }) {
                    model.openAfterExport = false
                    model.start(.export, title: "Esportazione", ["cmd": "export", "path": b.path, "out": spec[1] + ".export"])
                }
            case "restore": model.restoreChoice = model.visibleBackups.first?.path; model.page = .restore
            default: model.page = Page(rawValue: page) ?? .home
            }
            if closing { await close(model, cancelling: env["MMC_CANCEL"] != nil) }
            try? await Task.sleep(nanoseconds: UInt64((Double(spec[2]) ?? 1) * 1e9))
            if let v = NSApp.windows.first(where: { $0.contentView != nil && $0.isVisible })?.contentView,
               let rep = v.bitmapImageRepForCachingDisplay(in: v.bounds) {
                v.cacheDisplay(in: v.bounds, to: rep)
                try? rep.representation(using: .png, properties: [:])?.write(to: URL(fileURLWithPath: spec[1]))
            }
            EngineProcess.stopAll()
            exit(0)
        }
    }

    /// Preme la X rossa durante l'operazione e annota cosa succede finché la finestra non torna.
    private static func close(_ model: AppModel, cancelling: Bool) async {
        func pause(_ s: Double) async { try? await Task.sleep(nanoseconds: UInt64(s * 1e9)) }
        await pause(0.6)
        let w = NSApp.windows.first { $0.styleMask.contains(.closable) && $0.isVisible }!
        w.standardWindowButton(.closeButton)!.performClick(nil)
        let bar = Delegate.current!.menuBar!
        for i in 0..<24 {
            await pause(0.25)
            let m = bar.item?.menu?.items.map { $0.title + ($0.isEnabled ? "" : " (spento)") }.joined(separator: " | ") ?? "-"
            print("finestra=\(w.isVisible) dock=\(NSApp.activationPolicy() == .regular) barra=\(bar.item?.button?.title ?? "-") menu=\(m)")
            if cancelling, i == 2 {
                bar.cancel()
                await pause(0.8)
                print("conferma=\(model.job!.confirming) in corso=\(model.job!.isRunning) avviso=\(w.attachedSheet != nil)")
                model.job!.cancel()
                await pause(0.8)
                print("annullato: in corso=\(model.job!.isRunning) avviso=\(w.attachedSheet != nil)")
            }
            if !bar.isActive { return }
            if model.job?.isRunning != true { break }
        }
        await pause(0.5)
        print("alla fine: barra=\(bar.item?.button?.title ?? "-")")
        bar.item?.button?.performClick(nil)
        await pause(0.3)
        print("dopo il clic: finestra=\(w.isVisible) dock=\(NSApp.activationPolicy() == .regular) barra=\(bar.isActive)")
    }
}
#endif
