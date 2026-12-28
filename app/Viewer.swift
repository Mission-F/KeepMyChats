import AVFoundation
import QuickLook
import SwiftUI

enum Category: String, CaseIterable, Identifiable {
    case all, photos, videos, audio, docs, links, contacts, stickers
    var title: LocalizedStringKey {
        switch self {
        case .all: return "Messaggi"
        case .photos: return "Foto"
        case .videos: return "Video"
        case .audio: return "Audio"
        case .docs: return "Documenti"
        case .links: return "Link"
        case .contacts: return "Contatti"
        case .stickers: return "Sticker"
        }
    }
    var id: String { rawValue }
    var kinds: [String]? {
        switch self {
        case .all: return nil
        case .photos: return ["immagine"]
        case .videos: return ["video", "gif"]
        case .audio: return ["audio"]
        case .docs: return ["documento"]
        case .links: return ["link"]
        case .contacts: return ["contatto"]
        case .stickers: return ["sticker"]
        }
    }
    var icon: String {
        switch self {
        case .all: return "text.bubble"
        case .photos: return "photo"
        case .videos: return "play.rectangle"
        case .audio: return "waveform"
        case .docs: return "doc"
        case .links: return "link"
        case .contacts: return "person.crop.circle"
        case .stickers: return "face.smiling"
        }
    }
    var isGrid: Bool { self == .photos || self == .videos || self == .stickers }
}

/// Iniziali su una sfera il cui colore resta sempre lo stesso per ogni chat.
struct Avatar: View {
    let name: String, icon: String, seed: Int?
    var body: some View {
        let blend = seed.map { [Blend.dusk, .tide, .rose, .lime][$0 % 4] } ?? .tide
        let letters = name.split(separator: " ").prefix(2).compactMap(\.first).filter(\.isLetter).map(String.init).joined().uppercased()
        ZStack {
            Circle().fill(blend.gradient)
            Circle().fill(RadialGradient(colors: [.white.opacity(0.3), .clear], center: UnitPoint(x: 0.3, y: 0.2), startRadius: 0, endRadius: 20))
            Group { if seed == nil || letters.isEmpty { Image(systemName: icon) } else { Text(letters) } }
                .font(.system(size: 13, weight: .bold)).foregroundColor(.white).shadow(color: .night.opacity(0.6), radius: 2)
        }.frame(width: 36, height: 36).accessibilityHidden(true)
    }
}

struct ViewerView: View {
    @EnvironmentObject var model: AppModel
    @ObservedObject var session: ViewerSession
    @State private var password = ""
    @State private var chat: Int?
    @State private var filter = ""
    @State private var search = ""
    @State private var category = Category.all
    @State private var since: Date?
    @State private var until: Date?
    @State private var showDates = false
    @State private var showExport = false
    @State private var picking = false
    @State private var picked: Set<Int> = []
    @State private var messages: [Message] = []
    @State private var more = false
    @State private var loading = false
    @State private var preview: URL?
    @State private var missing = false
    private let pageSize = 150

    var body: some View {
        VStack(spacing: 0) {
            header
            Divider()
            if session.askPassword { unlock }
            else if let p = session.problem { notice("exclamationmark.triangle", p) }
            else if !session.ready { Spacer(); ProgressView("Apro il backup"); Spacer() }
            else if session.chats.isEmpty { notice("bubble.left", L("In questo backup non ci sono chat.")) }
            else {
                HStack(spacing: 0) {
                    chatList.frame(width: 270)
                    Divider()
                    VStack(spacing: 0) { tools; Divider(); content }
                }
            }
        }
        .onDisappear { session.close() }
        .quickLookPreview($preview)
        .alert("Allegato non disponibile", isPresented: $missing) { Button("OK") {} } message: {
            Text("Questo file non è nel backup: forse non era stato scaricato sull’iPhone.")
        }
        .sheet(isPresented: $showExport) {
            ExportSheet(session: session, picked: picking ? picked : [], current: chat, since: since, until: until)
        }
        .task(id: Query(ready: session.ready, chat: chat, category: category, search: search, since: since, until: until)) {
            guard session.ready else { return }
            // Aspetta che si smetta di scrivere prima di cercare.
            if !search.isEmpty { try? await Task.sleep(nanoseconds: 300_000_000) }
            if Task.isCancelled { return }
            await load(reset: true)
        }
    }
    private struct Query: Equatable { let ready: Bool, chat: Int?, category: Category, search: String, since: Date?, until: Date? }

    private var header: some View {
        HStack(spacing: 14) {
            Button { session.close(); model.viewer = nil } label: { Image(systemName: "chevron.left").font(.system(size: 14, weight: .semibold)) }
                .buttonStyle(Quiet()).accessibilityLabel("Indietro")
            VStack(alignment: .leading, spacing: 2) {
                Text(session.backup.device).font(.system(size: 16, weight: .semibold)).foregroundColor(.night)
                Text(session.backup.when.formatted(date: .long, time: .shortened)).font(.system(size: 12)).foregroundColor(.dim)
            }
            Spacer()
            Button { picking.toggle(); picked = [] } label: { Text(picking ? "Fine selezione" : "Seleziona chat") }.buttonStyle(Quiet())
            Button(picking && !picked.isEmpty ? "Esporta \(picked.count)…" : "Esporta…") { showExport = true }.buttonStyle(Primary())
        }.padding(.horizontal, 20).padding(.vertical, 12).disabled(!session.ready)
        .overlay(alignment: .leading) { // il tasto indietro resta attivo anche mentre si carica
            if !session.ready {
                Button { session.close(); model.viewer = nil } label: { Image(systemName: "chevron.left").font(.system(size: 14, weight: .semibold)) }
                    .buttonStyle(Quiet()).padding(.leading, 20).accessibilityLabel("Indietro")
            }
        }
    }

    private var unlock: some View {
        VStack(spacing: 14) {
            Spacer()
            Orb(icon: "lock.fill", blend: .rose, size: 84).padding(.bottom, 8)
            Text("Questo backup è protetto da password").font(.system(size: 16, weight: .semibold)).foregroundColor(.night)
            SecureField("Password del backup", text: $password).textFieldStyle(.roundedBorder).frame(width: 280).onSubmit(tryPassword)
            if session.wrongPassword { Text("Password errata, riprova.").font(.system(size: 12)).foregroundColor(.pinkText) }
            Button("Apri", action: tryPassword).buttonStyle(Primary()).disabled(password.isEmpty)
            Spacer()
        }
    }
    private func tryPassword() { if !password.isEmpty { session.open(password: password) } }

    private func notice(_ icon: String, _ text: String) -> some View {
        VStack(spacing: 12) {
            Spacer()
            Image(systemName: icon).font(.system(size: 36, weight: .light))
            Text(text).font(.system(size: 14)).multilineTextAlignment(.center).textSelection(.enabled)
            Spacer()
        }.foregroundColor(.dim).padding(30).frame(maxWidth: .infinity)
    }

    private var chatList: some View {
        VStack(spacing: 0) {
            TextField("Cerca una chat", text: $filter).textFieldStyle(.roundedBorder).padding(12)
            ScrollView {
                LazyVStack(spacing: 2) {
                    if filter.isEmpty && !picking { row(nil, L("Tutte le chat"), "tray.full", session.chats.count == 1 ? L("1 conversazione") : L("\(session.chats.count) conversazioni")) }
                    ForEach(session.chats.filter { filter.isEmpty || $0.nome.localizedCaseInsensitiveContains(filter) }) { c in
                        row(c.id, c.nome, c.gruppo ? "person.2.fill" : "person.fill",
                            c.messaggi == 1 ? L("1 messaggio") : L("\(c.messaggi.formatted()) messaggi"))
                    }
                }.padding(.horizontal, 8).padding(.bottom, 8)
            }
        }
    }
    private func row(_ id: Int?, _ name: String, _ icon: String, _ detail: String) -> some View {
        Button {
            if picking, let id { if picked.remove(id) == nil { picked.insert(id) } }
            chat = id
        } label: {
            HStack(spacing: 10) {
                if picking, let id { Tick(on: picked.contains(id)) }
                Avatar(name: name, icon: icon, seed: id)
                VStack(alignment: .leading, spacing: 2) {
                    Text(name).font(.system(size: 13, weight: .semibold)).lineLimit(1)
                    Text(detail).font(.system(size: 11)).foregroundColor(.dim)
                }
                Spacer(minLength: 0)
            }.padding(8).background(chat == id ? Color.deep.opacity(0.08) : .clear, in: RoundedRectangle(cornerRadius: 12)).contentShape(Rectangle())
        }.buttonStyle(.plain)
    }

    private var tools: some View {
        VStack(spacing: 10) {
            HStack(spacing: 10) {
                TextField("Cerca nei messaggi", text: $search).textFieldStyle(.roundedBorder).controlSize(.large)
                Button { showDates = true } label: { Label(since == nil && until == nil ? "Tutte le date" : "Date filtrate", systemImage: "calendar") }
                    .buttonStyle(Quiet())
                    .popover(isPresented: $showDates, arrowEdge: .bottom) { DateRange(since: $since, until: $until).padding(18) }
            }
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    ForEach(Category.allCases) { c in
                        Button { category = c } label: {
                            Label(c.title, systemImage: c.icon).font(.system(size: 12, weight: .medium))
                                .foregroundColor(category == c ? .white : .night).padding(.horizontal, 12).padding(.vertical, 7)
                                .background { if category == c { Capsule().fill(LinearGradient(colors: [.deep, .night], startPoint: .leading, endPoint: .trailing)) } else { Capsule().fill(Color.deep.opacity(0.06)) } }
                                .contentShape(Capsule())
                        }.buttonStyle(.plain).accessibilityAddTraits(category == c ? .isSelected : [])
                    }
                }
            }
        }.padding(12)
    }

    @ViewBuilder private var content: some View {
        if messages.isEmpty {
            if loading { Spacer(); ProgressView(); Spacer() } else { notice("magnifyingglass", L("Nessun risultato qui. Prova a cambiare chat, tipo o periodo.")) }
        } else if category.isGrid {
            ScrollView {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 130), spacing: 8)], spacing: 8) {
                    ForEach(messages.reversed()) { m in
                        Button { open(m) } label: { Thumb(session: session, message: m).frame(height: 130).clipShape(RoundedRectangle(cornerRadius: 10)) }
                            .buttonStyle(.plain).help(caption(m)).accessibilityLabel(caption(m))
                    }
                }.padding(12)
                moreButton
            }
        } else {
            ScrollViewReader { scroll in
                ScrollView {
                    moreButton
                    LazyVStack(spacing: 4) {
                        ForEach(messages) { m in Bubble(session: session, message: m, chatName: chat == nil ? name(m.chat) : nil) { open(m) }.id(m.id) }
                    }.padding(14)
                }
                .onAppear { if let l = messages.last { scroll.scrollTo(l.id, anchor: .bottom) } }
                .onChange(of: messages.last?.id) { id in if let id { scroll.scrollTo(id, anchor: .bottom) } }
            }
        }
    }
    @ViewBuilder private var moreButton: some View {
        if more { Button(loading ? "Carico…" : "Mostra i precedenti") { Task { await load(reset: false) } }.buttonStyle(Quiet()).disabled(loading).padding(12) }
    }

    private func name(_ id: Int) -> String { session.chats.first { $0.id == id }?.nome ?? "" }
    private func caption(_ m: Message) -> String {
        L("\(m.kindName) di \(m.mittente)") + (m.when.map { ", " + $0.formatted(date: .abbreviated, time: .shortened) } ?? "")
    }

    private func load(reset: Bool) async {
        loading = true
        var q: [String: Any] = ["limit": pageSize, "offset": reset ? 0 : messages.count]
        if let chat { q["chat"] = chat }
        if let k = category.kinds { q["kinds"] = k }
        if !search.isEmpty { q["search"] = search }
        q.merge(DateRange.bounds(since, until)) { $1 }
        let page = await session.messages(q)
        if Task.isCancelled { return }
        messages = reset ? page : page + messages
        more = page.count == pageSize
        loading = false
    }

    private func open(_ m: Message) {
        guard let path = m.allegato else { return }
        Task { if let url = await session.file(path) { preview = url } else { missing = true } }
    }
}

struct DateRange: View {
    @Binding var since: Date?
    @Binding var until: Date?
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            line("Dal", $since, fallback: Calendar.current.date(byAdding: .year, value: -1, to: .now)!)
            line("Al", $until, fallback: .now)
        }
    }
    private func line(_ label: LocalizedStringKey, _ date: Binding<Date?>, fallback: Date) -> some View {
        HStack {
            Toggle(label, isOn: Binding(get: { date.wrappedValue != nil }, set: { date.wrappedValue = $0 ? fallback : nil })).frame(width: 60, alignment: .leading)
            DatePicker(label, selection: Binding(get: { date.wrappedValue ?? fallback }, set: { date.wrappedValue = $0 }), displayedComponents: .date)
                .labelsHidden().disabled(date.wrappedValue == nil)
        }
    }
    /// Giorni interi, estremo finale compreso.
    static func bounds(_ since: Date?, _ until: Date?) -> [String: Any] {
        let cal = Calendar.current
        var out: [String: Any] = [:]
        if let since { out["since"] = cal.startOfDay(for: since).timeIntervalSince1970 }
        if let until { out["until"] = cal.date(byAdding: .day, value: 1, to: cal.startOfDay(for: until))!.timeIntervalSince1970 }
        return out
    }
}

extension Message {
    /// Il motore usa sempre gli stessi identificatori, qualunque sia la lingua.
    var kindName: String {
        switch tipo {
        case "testo": return L("Testo")
        case "immagine": return L("Immagine")
        case "video": return L("Video")
        case "audio": return L("Audio")
        case "contatto": return L("Contatto")
        case "posizione": return L("Posizione")
        case "link": return L("Link")
        case "documento": return L("Documento")
        case "eliminato": return L("Messaggio eliminato")
        case "sticker": return L("Sticker")
        case "gif": return "GIF"
        default: return L("Altro")
        }
    }
}

struct Bubble: View {
    let session: ViewerSession, message: Message, chatName: String?
    let open: () -> Void
    private var strong: Color { message.mio ? .white : .night }
    private var soft: Color { message.mio ? .white.opacity(0.8) : .dim }
    var body: some View {
        if message.tipo == "sistema" {
            Text(message.testo ?? L("Evento di sistema")).font(.system(size: 11)).foregroundColor(.dim).padding(6)
        } else {
            HStack {
                if message.mio { Spacer(minLength: 60) }
                VStack(alignment: .leading, spacing: 4) {
                    if let c = chatName { Text(c).font(.system(size: 12, weight: .semibold)).foregroundColor(message.mittente == c ? .pinkText : soft) }
                    if !message.mio, message.mittente != chatName { Text(message.mittente).font(.system(size: 12, weight: .semibold)).foregroundColor(.pinkText) }
                    if message.allegato != nil {
                        Button(action: open) {
                            if ["immagine", "video", "gif", "sticker"].contains(message.tipo) {
                                Thumb(session: session, message: message).frame(width: 220, height: 160).clipShape(RoundedRectangle(cornerRadius: 10))
                            } else {
                                Label(message.kindName, systemImage: Thumb.icon(message.tipo)).font(.system(size: 13, weight: .medium)).foregroundColor(strong)
                            }
                        }.buttonStyle(.plain)
                    }
                    if let t = message.testo, !t.isEmpty { Text(t).font(.system(size: 13)).foregroundColor(strong).textSelection(.enabled) }
                    else if let p = message.posizione, p.count == 2 {
                        Link("Apri la posizione in Mappe", destination: URL(string: "https://maps.apple.com/?ll=\(p[0]),\(p[1])")!)
                    } else if message.allegato == nil { Text(message.kindName).italic().font(.system(size: 13)).foregroundColor(soft) }
                    HStack(spacing: 4) {
                        if message.importante == true { Image(systemName: "star.fill").accessibilityLabel("Importante") }
                        if let w = message.when { Text(w.formatted(date: .abbreviated, time: .shortened)) }
                    }.font(.system(size: 10)).foregroundColor(soft)
                }
                .padding(.horizontal, 12).padding(.vertical, 8)
                .background {
                    if message.mio { RoundedRectangle(cornerRadius: 16).fill(LinearGradient(colors: [Color(hex: 0x1D4A80), .deep], startPoint: .top, endPoint: .bottom)) }
                    else { RoundedRectangle(cornerRadius: 16).fill(.white).shadow(color: .deep.opacity(0.07), radius: 6, y: 2) }
                }
                if !message.mio { Spacer(minLength: 60) }
            }
        }
    }
}

/// Miniatura caricata solo quando compare a schermo.
struct Thumb: View {
    let session: ViewerSession, message: Message
    @State private var image: NSImage?
    @State private var absent = false
    private static let cache: NSCache<NSString, NSImage> = { let c = NSCache<NSString, NSImage>(); c.countLimit = 400; return c }()

    static func icon(_ kind: String) -> String {
        ["immagine": "photo", "video": "play.rectangle", "gif": "play.rectangle", "audio": "waveform", "documento": "doc",
         "contatto": "person.crop.circle", "sticker": "face.smiling"][kind] ?? "paperclip"
    }
    var body: some View {
        ZStack {
            Color.hair
            if let image { Color.clear.overlay(Image(nsImage: image).resizable().aspectRatio(contentMode: message.tipo == "sticker" ? .fit : .fill)).clipped() }
            else {
                VStack(spacing: 6) {
                    Image(systemName: Self.icon(message.tipo)).font(.system(size: 22, weight: .light))
                    if absent { Text("Non nel backup").font(.system(size: 10)) }
                }.foregroundColor(.dim)
            }
            if image != nil, message.tipo == "video" || message.tipo == "gif" {
                Image(systemName: "play.circle.fill").font(.system(size: 30)).foregroundColor(.white).shadow(radius: 4)
            }
        }
        .contentShape(Rectangle())
        .task(id: message.id) {
            guard let path = message.allegato else { absent = true; return }
            let key = (session.backup.path + path) as NSString
            if let hit = Self.cache.object(forKey: key) { image = hit; return }
            guard let url = await session.file(path) else { absent = true; return }
            let video = message.tipo == "video" || message.tipo == "gif"
            if let made = await Task.detached(operation: { Self.make(url, video: video) }).value {
                Self.cache.setObject(made, forKey: key)
                image = made
            }
        }
    }
    private static func make(_ url: URL, video: Bool) -> NSImage? {
        let side = 480
        var cg: CGImage?
        if video {
            let g = AVAssetImageGenerator(asset: AVURLAsset(url: url))
            g.appliesPreferredTrackTransform = true
            g.maximumSize = CGSize(width: side, height: side)
            cg = try? g.copyCGImage(at: .zero, actualTime: nil)
        } else if let src = CGImageSourceCreateWithURL(url as CFURL, nil) {
            cg = CGImageSourceCreateThumbnailAtIndex(src, 0, [kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: side] as [CFString: Any] as CFDictionary)
        }
        return cg.map { NSImage(cgImage: $0, size: .zero) }
    }
}

struct ExportSheet: View {
    @EnvironmentObject var model: AppModel
    @Environment(\.dismiss) var dismiss
    let session: ViewerSession, picked: Set<Int>, current: Int?
    @State var since: Date?
    @State var until: Date?
    @State private var scope = 0
    @State private var anonymous = false
    @State private var alias = ""
    @State private var words = ""
    @State private var media = true
    @State private var dates = true
    @State private var data = true

    init(session: ViewerSession, picked: Set<Int>, current: Int?, since: Date?, until: Date?) {
        self.session = session; self.picked = picked; self.current = current
        _since = State(initialValue: since); _until = State(initialValue: until)
        _scope = State(initialValue: !picked.isEmpty ? 2 : current != nil ? 1 : 0)
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Text("Esporta le chat").font(.system(size: 22, weight: .bold))
            Text("Crea pagine da aprire con qualsiasi browser.")
                .font(.system(size: 13)).foregroundColor(.dim).fixedSize(horizontal: false, vertical: true)
            section("Chat") {
                Picker("Chat", selection: $scope) {
                    Text("Tutte le chat (\(session.chats.count))").tag(0)
                    if let current { Text("Solo «\(session.chats.first { $0.id == current }?.nome ?? "")»").tag(1) }
                    if !picked.isEmpty { Text("Le \(picked.count) selezionate").tag(2) }
                }.pickerStyle(.radioGroup).labelsHidden()
            }
            section("Periodo (facoltativo)") { DateRange(since: $since, until: $until) }
            section("Privacy") {
                Toggle("Nascondi nomi e numeri di telefono", isOn: $anonymous.animation(.easeOut(duration: 0.2)))
                if anonymous { privacy }
            }
            section("Cosa includere") {
                Toggle("Foto, video e altri allegati", isOn: $media)
                Toggle("Data e ora dei messaggi", isOn: $dates)
                Toggle("Copia dei messaggi in formato JSON", isOn: $data)
            }
            HStack {
                Spacer()
                Button("Annulla") { dismiss() }.buttonStyle(Quiet()).keyboardShortcut(.cancelAction)
                Button("Scegli dove salvare…", action: save).buttonStyle(Primary())
            }
        }.padding(28).frame(width: 480).background(Color.white)
    }
    /// La chat esportata, se è una sola: solo allora ha senso scegliere un nome.
    private var single: ChatInfo? {
        let id = scope == 1 ? current : scope == 2 && picked.count == 1 ? picked.first : session.chats.count == 1 ? session.chats[0].id : nil
        return session.chats.first { $0.id == id }
    }
    private func section(_ title: LocalizedStringKey, @ViewBuilder _ content: () -> some View) -> some View {
        VStack(alignment: .leading, spacing: 8) { Text(title).font(.system(size: 13, weight: .semibold)); content() }
    }
    private func field(_ title: LocalizedStringKey, _ hint: String, _ text: Binding<String>) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.system(size: 12)).foregroundColor(.dim)
            TextField(title, text: text, prompt: Text(hint)).labelsHidden().textFieldStyle(.roundedBorder)
        }
    }
    private var privacy: some View {
        VStack(alignment: .leading, spacing: 12) {
            if let single { field(single.gruppo ? "Nome da mostrare per il gruppo" : "Nome da mostrare", single.gruppo ? L("Gruppo 1") : L("Persona 1"), $alias) }
            if single == nil || single!.gruppo {
                Text("Ogni persona diventa «Persona 1», «Persona 2» e così via.").font(.system(size: 12)).foregroundColor(.dim)
            }
            field("Altre parole da nascondere, separate da virgole", L("Il tuo nome, un soprannome, un indirizzo"), $words)
            Text("Spariscono anche dal testo dei messaggi e dai nomi dei file. Contatti e posizioni condivisi non vengono esportati. Soprannomi ed errori di battitura possono restare, e il contenuto di foto, audio e documenti non cambia: ricontrolla prima di condividere.")
                .font(.system(size: 12)).foregroundColor(.dim).fixedSize(horizontal: false, vertical: true)
        }.padding(14).frame(maxWidth: .infinity, alignment: .leading).background(Color.paper, in: RoundedRectangle(cornerRadius: 12))
            .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(Color.hair))
    }
    private func save() {
        let p = NSOpenPanel()
        p.canChooseDirectories = true; p.canChooseFiles = false; p.canCreateDirectories = true
        p.prompt = L("Esporta qui")
        guard p.runModal() == .OK, let dir = p.url else { return }
        let stamp = DateFormatter()
        stamp.dateFormat = "yyyy-MM-dd HH.mm.ss"
        var r: [String: Any] = ["cmd": "export", "path": session.backup.path,
                                "out": dir.appendingPathComponent("Chat \(session.app.name) \(stamp.string(from: .now))").path]
        r["password"] = session.password
        if scope == 1, let current { r["chats"] = [current] }
        if scope == 2 { r["chats"] = Array(picked) }
        r.merge(DateRange.bounds(since, until)) { $1 }
        var options: [String: Any] = ["media": media, "dates": dates, "data": data, "anonymous": anonymous]
        if anonymous {
            options["hide"] = words.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
            if single != nil { options["alias"] = alias }
        }
        r["options"] = options
        dismiss()
        model.start(.export, title: L("Esportazione delle chat"), r)
    }
}
