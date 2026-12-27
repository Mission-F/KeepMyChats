import SwiftUI

struct RootView: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        ZStack {
            Backdrop()
            if let job = model.job { JobView(job: job) }
            else if let v = model.viewer { ViewerView(session: v).id(ObjectIdentifier(v)) }
            else {
                switch model.page {
                case .home: HomePage()
                case .transfer: TransferPage()
                case .backup: BackupPage()
                case .restore: RestorePage()
                case .library: LibraryPage()
                }
            }
        }
        .foregroundColor(.night)
        .frame(minWidth: 960, minHeight: 660)
        .tint(.pink)
        .task { await model.refreshBackups() }
        .task { await model.watchPhones() }
        .alert("Qualcosa non va", isPresented: Binding(get: { model.alert != nil }, set: { if !$0 { model.alert = nil } })) {
            Button("OK") {}
        } message: { Text(model.alert ?? "") }
    }
}

// MARK: - Schermata iniziale

struct HomePage: View {
    @EnvironmentObject var model: AppModel
    @State private var showSettings = false
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 26) {
                HStack(spacing: 12) {
                    Image(nsImage: NSApp.applicationIconImage).resizable().frame(width: 44, height: 44).accessibilityHidden(true)
                    VStack(alignment: .leading, spacing: 1) {
                        Text(appName).font(.system(size: 19, weight: .bold))
                        Text("Chat Backup & Transfer").font(.system(size: 12)).foregroundColor(.dim)
                    }
                    Spacer()
                    Picker("App da gestire", selection: $model.app) {
                        Text("WhatsApp").tag(WAApp.whatsapp)
                        Text("Business").tag(WAApp.business)
                    }.pickerStyle(.segmented).labelsHidden().frame(width: 190)
                    Button { showSettings = true } label: { Image(systemName: "gearshape") }.buttonStyle(Quiet())
                        .help("Impostazioni").accessibilityLabel("Impostazioni")
                        .popover(isPresented: $showSettings, arrowEdge: .bottom) { SettingsView() }
                }
                Hero()
                VStack(alignment: .leading, spacing: 14) {
                    Text("Cosa vuoi fare?").font(.system(size: 22, weight: .bold))
                    HStack(spacing: 14) {
                        ForEach([Page.backup, .transfer, .restore, .library]) { ActionCard(page: $0) }
                    }.fixedSize(horizontal: false, vertical: true)
                }
                if let last = model.visibleBackups.first {
                    VStack(alignment: .leading, spacing: 12) {
                        HStack {
                            Text("Ultimo backup").font(.system(size: 17, weight: .semibold))
                            Spacer()
                            if model.visibleBackups.count > 1 {
                                Button("Vedi tutti (\(model.visibleBackups.count))") { model.page = .library }
                                    .buttonStyle(.plain).font(.system(size: 13, weight: .medium)).foregroundColor(.pinkText)
                            }
                        }
                        HStack {
                            BackupLabel(backup: last)
                            Button("Leggi le chat") { model.open(last) }.buttonStyle(Quiet())
                        }.padding(16).card()
                    }
                }
            }
            .padding(.horizontal, 36).padding(.top, 8).padding(.bottom, 32).frame(maxWidth: 1080).frame(maxWidth: .infinity)
        }
    }
}

/// Dice subito se il telefono c'è e qual è la mossa successiva.
struct Hero: View {
    @EnvironmentObject var model: AppModel
    private var usable: [Phone] { model.phones.filter { $0.error == nil } }
    var body: some View {
        HStack(alignment: .center, spacing: 24) {
            VStack(alignment: .leading, spacing: 14) {
                if let p = usable.first, usable.count == 1 {
                    status("Collegato", .sun)
                    Text(p.name).font(.system(size: 30, weight: .bold)).lineLimit(2)
                    if let v = p.apps?[model.app.rawValue] {
                        Text("iOS \(p.ios ?? "?")  ·  \(model.app.name) \(v)").font(.system(size: 14)).opacity(0.85)
                        action("Salva le chat sul Mac", .backup)
                    } else { Text("\(model.app.name) non è installata su questo iPhone.").font(.system(size: 14)).opacity(0.85) }
                } else if usable.count > 1 {
                    status("\(usable.count) iPhone collegati", .sun)
                    Text(usable.map(\.name).joined(separator: "  e  ")).font(.system(size: 26, weight: .bold)).lineLimit(2)
                    action("Trasferisci le chat", .transfer)
                } else {
                    status(model.phonesLoaded ? "Nessun iPhone collegato" : "Cerco il tuo iPhone…", .white.opacity(0.6))
                    Text(model.phones.first?.error?.sentence ?? model.engineProblem ?? L("Collega il tuo iPhone"))
                        .font(.system(size: model.phones.isEmpty && model.engineProblem == nil ? 30 : 19, weight: .bold)).fixedSize(horizontal: false, vertical: true)
                    HStack(spacing: 22) { hint(1, "Usa un cavo USB"); hint(2, "Sblocca il telefono"); hint(3, "Tocca «Autorizza»") }
                }
            }
            Spacer(minLength: 0)
            PhoneArt(active: !usable.isEmpty)
        }
        .foregroundColor(.white)
        .padding(.horizontal, 34).frame(maxWidth: .infinity, minHeight: 210, maxHeight: 210)
        .background {
            ZStack {
                LinearGradient(colors: [.night, .deep], startPoint: .leading, endPoint: .trailing)
                RadialGradient(colors: [.pink, .pink.opacity(0.45), .clear], center: UnitPoint(x: 0.98, y: 1.1), startRadius: 0, endRadius: 430)
            }.clipShape(RoundedRectangle(cornerRadius: 26)).shadow(color: .deep.opacity(0.25), radius: 20, y: 10)
        }
        .clipShape(RoundedRectangle(cornerRadius: 26))
    }
    private func status(_ text: LocalizedStringKey, _ color: Color) -> some View {
        HStack(spacing: 8) {
            Circle().fill(color).frame(width: 8, height: 8)
            Text(text).font(.system(size: 13, weight: .medium))
        }
    }
    private func action(_ title: LocalizedStringKey, _ page: Page) -> some View {
        Button { model.page = page } label: {
            HStack(spacing: 8) { Text(title); Image(systemName: "arrow.right") }
                .font(.system(size: 14, weight: .semibold)).foregroundColor(.night)
                .padding(.horizontal, 20).padding(.vertical, 11).background(Color.sun, in: Capsule()).contentShape(Capsule())
        }.buttonStyle(.plain)
    }
    private func hint(_ n: Int, _ text: LocalizedStringKey) -> some View {
        HStack(spacing: 8) {
            Text("\(n)").font(.system(size: 12, weight: .bold)).foregroundColor(.night).frame(width: 22, height: 22).background(Color.sun, in: Circle())
            Text(text).font(.system(size: 13))
        }
    }
}

struct PhoneArt: View {
    let active: Bool
    var body: some View {
        ZStack(alignment: .top) {
            RoundedRectangle(cornerRadius: 24).fill(Color.white.opacity(active ? 1 : 0.16))
            RoundedRectangle(cornerRadius: 19).fill(active ? Color.paper : Color.night.opacity(0.35)).padding(5)
            Capsule().fill(Color.night.opacity(active ? 1 : 0.5)).frame(width: 34, height: 9).padding(.top, 12)
            if active {
                VStack(spacing: 8) {
                    bubble(62, .leading, AnyShapeStyle(Color.hair))
                    bubble(54, .trailing, AnyShapeStyle(Blend.dusk.gradient))
                    bubble(72, .leading, AnyShapeStyle(Color.hair))
                    bubble(44, .trailing, AnyShapeStyle(Color.sun))
                    bubble(58, .leading, AnyShapeStyle(Color.hair))
                    bubble(66, .trailing, AnyShapeStyle(Blend.dusk.gradient))
                }.padding(.horizontal, 14).padding(.top, 36)
            }
        }
        .frame(width: 128, height: 236).rotationEffect(.degrees(8)).offset(x: -34, y: 34).accessibilityHidden(true)
    }
    private func bubble(_ w: CGFloat, _ side: Alignment, _ fill: AnyShapeStyle) -> some View {
        RoundedRectangle(cornerRadius: 8).fill(fill).frame(width: w, height: 18).frame(maxWidth: .infinity, alignment: side)
    }
}

struct ActionCard: View {
    @EnvironmentObject var model: AppModel
    let page: Page
    @State private var hover = false
    var body: some View {
        Button { model.page = page } label: {
            VStack(alignment: .leading, spacing: 8) {
                page.art(size: 40).padding(.bottom, 8)
                Text(page.title).font(.system(size: 15, weight: .semibold))
                Text(page.summary).font(.system(size: 12.5)).foregroundColor(.dim).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 0)
            }
            .multilineTextAlignment(.leading).padding(18).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            .card(selected: hover).contentShape(Rectangle())
        }.buttonStyle(.plain).onHover { hover = $0 }
    }
}

extension Page {
    var title: String { L(titleKey) }
    private var titleKey: String.LocalizationValue {
        switch self {
        case .home: return "Inizio"
        case .backup: return "Salva sul Mac"
        case .transfer: return "Passa a un altro iPhone"
        case .restore: return "Ripristina su iPhone"
        case .library: return "Leggi ed esporta"
        }
    }
    var summary: LocalizedStringKey {
        switch self {
        case .home: return ""
        case .backup: return "Fai una copia delle chat. Il telefono non viene modificato."
        case .transfer: return "Copia le chat dal vecchio iPhone al nuovo."
        case .restore: return "Rimetti sull’iPhone le chat salvate sul Mac."
        case .library: return "Apri un backup, cerca nei messaggi, crea pagine da conservare."
        }
    }
    @ViewBuilder func art(size: CGFloat) -> some View {
        switch self {
        case .home: EmptyView()
        case .backup: Flow(from: "iphone", to: "laptopcomputer", blend: .rose, size: size)
        case .transfer: Flow(from: "iphone", to: "iphone", blend: .dusk, size: size)
        case .restore: Flow(from: "laptopcomputer", to: "iphone", blend: .lime, size: size)
        case .library: Orb(icon: "text.bubble", blend: .tide, size: size)
        }
    }
}

// MARK: - Struttura guidata

struct BackHome: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        Button { model.page = .home } label: { Label("Inizio", systemImage: "chevron.left") }.buttonStyle(Quiet())
    }
}

/// Passi numerati e, sempre visibile in basso, la mossa successiva o ciò che manca per farla.
struct Guided<Content: View>: View {
    let page: Page, missing: LocalizedStringKey?, ready: LocalizedStringKey, button: LocalizedStringKey
    let go: () -> Void
    @ViewBuilder var content: Content
    var body: some View {
        VStack(spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 24) {
                    BackHome()
                    HStack(spacing: 22) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text(page.title).font(.system(size: 30, weight: .bold))
                            Text(page.summary).font(.system(size: 14)).foregroundColor(.dim)
                        }
                        Spacer()
                        page.art(size: 54)
                    }
                    content
                }.padding(.horizontal, 36).padding(.top, 8).padding(.bottom, 28).frame(maxWidth: 860).frame(maxWidth: .infinity)
            }
            HStack(spacing: 12) {
                Image(systemName: missing == nil ? "checkmark.circle.fill" : "hand.point.up.left.fill").foregroundColor(missing == nil ? .good : .pinkText)
                Text(missing ?? ready).font(.system(size: 13, weight: .medium)).fixedSize(horizontal: false, vertical: true)
                Spacer()
                Button(button, action: go).buttonStyle(Primary()).disabled(missing != nil)
            }
            .padding(.horizontal, 36).padding(.vertical, 16).frame(maxWidth: 860).frame(maxWidth: .infinity)
            .background { Color.white.overlay(alignment: .top) { Color.hair.frame(height: 1) }.ignoresSafeArea() }
        }
    }
}

struct StepBox<Content: View>: View {
    let number: Int, title: LocalizedStringKey, done: Bool
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                ZStack {
                    if done { Circle().fill(Blend.dusk.gradient); Image(systemName: "checkmark").font(.system(size: 11, weight: .bold)).foregroundColor(.white) }
                    else { Circle().fill(Color.sun); Text("\(number)").font(.system(size: 13, weight: .bold)) }
                }.frame(width: 26, height: 26)
                Text(title).font(.system(size: 17, weight: .semibold))
            }
            content
        }
    }
}

// MARK: - iPhone

struct PhoneRow: View {
    let phone: Phone, app: WAApp
    var blend = Blend.tide
    var body: some View {
        HStack(spacing: 14) {
            Orb(icon: phone.error == nil ? "iphone" : "iphone.slash", blend: blend, size: 42)
            VStack(alignment: .leading, spacing: 3) {
                Text(phone.name).font(.system(size: 15, weight: .semibold)).lineLimit(1)
                Text(phone.error?.sentence ?? "iOS \(phone.ios ?? "?")  ·  " + (phone.apps?[app.rawValue].map { "\(app.name) \($0)" } ?? L("\(app.name) non installata")))
                    .font(.system(size: 12)).foregroundColor(phone.error == nil ? .dim : .warn).fixedSize(horizontal: false, vertical: true)
            }
            Spacer(minLength: 0)
        }
    }
}

struct NoPhone: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        HStack(spacing: 14) {
            if model.phonesLoaded { Image(systemName: "cable.connector").font(.system(size: 22)).foregroundColor(.dim).frame(width: 42, height: 42) }
            else { ProgressView().controlSize(.small).frame(width: 42, height: 42) }
            VStack(alignment: .leading, spacing: 3) {
                Text(model.engineProblem ?? (model.phonesLoaded ? L("Collega l’iPhone con il cavo USB") : L("Cerco gli iPhone collegati"))).font(.system(size: 15, weight: .semibold))
                Text("Poi sbloccalo e tocca «Autorizza» se te lo chiede. Comparirà qui da solo.").font(.system(size: 12)).foregroundColor(.dim)
            }
            Spacer(minLength: 0)
        }.padding(16).overlay(RoundedRectangle(cornerRadius: 18).stroke(Color.dim.opacity(0.4), style: StrokeStyle(lineWidth: 1.5, dash: [6, 5])))
    }
}

struct PhonePicker: View {
    @EnvironmentObject var model: AppModel
    @Binding var choice: String?
    var body: some View {
        VStack(spacing: 10) {
            if model.phones.isEmpty { NoPhone() }
            ForEach(model.phones) { p in
                Button { choice = p.udid } label: {
                    HStack { PhoneRow(phone: p, app: model.app); if p.error == nil { Tick(on: choice == p.udid) } }
                        .padding(16).card(selected: choice == p.udid).contentShape(Rectangle())
                }.buttonStyle(.plain).disabled(p.error != nil)
            }
        }
        .onAppear(perform: pick).onChange(of: model.phones) { _ in pick() }
    }
    private func pick() {
        let usable = model.phones.filter { $0.error == nil }
        if !usable.contains(where: { $0.udid == choice }) { choice = usable.count == 1 ? usable[0].udid : nil }
    }
}

// MARK: - Controlli prima di scrivere

struct Check: Identifiable {
    let title: String, ok: Bool, help: String
    var id: String { title }

    static func target(_ p: Phone, app: WAApp, originIOS: String?) -> [Check] {
        func item(_ ok: Bool, _ yes: String, _ no: String, _ help: String) -> Check { Check(title: ok ? yes : no, ok: ok, help: help) }
        let recent = (p.ios ?? "0").compare(originIOS ?? "0", options: .numeric) != .orderedAscending
        return [
            item(p.apps?[app.rawValue] != nil, L("\(app.name) è installata su «\(p.name)»"), L("\(app.name) non è installata su «\(p.name)»"),
                 L("Installala dall’App Store e accedi con lo stesso numero.")),
            item(p.find_my != true, L("«Trova il mio iPhone» è disattivato"), L("«Trova il mio iPhone» è attivo"),
                 L("Sull’iPhone: Impostazioni › il tuo nome › Dov’è › Trova il mio iPhone. Riattivalo alla fine.")),
            item(recent, L("La versione di iOS è adatta"), L("La versione di iOS è troppo vecchia"),
                 L("Le chat vengono da iOS \(originIOS ?? "?"): aggiorna questo iPhone.")),
        ]
    }
}

struct Checklist: View {
    let checks: [Check]
    @Binding var safety: Bool
    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            ForEach(checks) { c in
                HStack(alignment: .firstTextBaseline, spacing: 10) {
                    Image(systemName: c.ok ? "checkmark.circle.fill" : "exclamationmark.circle.fill").foregroundColor(c.ok ? .good : .warn)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(c.title).font(.system(size: 13, weight: .medium))
                        if !c.ok { Text(c.help).font(.system(size: 12)).foregroundColor(.dim) }
                    }
                }
            }
            Divider()
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Salva prima le chat che ci sono ora su questo iPhone").font(.system(size: 13, weight: .medium))
                    Text(safety ? "Consigliato: potrai tornare indietro." : "Le chat sostituite andranno perse.")
                        .font(.system(size: 12)).foregroundColor(safety ? .dim : .warn)
                }
                Spacer()
                Toggle("Salva prima le chat attuali", isOn: $safety).labelsHidden().toggleStyle(.switch)
            }
        }.padding(18).frame(maxWidth: .infinity, alignment: .leading).card()
    }
}

struct PasswordBox: View {
    @Binding var password: String
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            SecureField("Password del backup", text: $password).textFieldStyle(.roundedBorder).frame(maxWidth: 320)
            Text("È quella scelta nel Finder o in iTunes per i backup codificati, non il codice dell’iPhone.").font(.system(size: 12)).foregroundColor(.dim)
        }.padding(18).frame(maxWidth: .infinity, alignment: .leading).card()
    }
}

// MARK: - Operazioni

struct BackupPage: View {
    @EnvironmentObject var model: AppModel
    @State private var udid: String?
    @State private var full = false
    private var phone: Phone? { model.phones.first { $0.udid == udid } }
    private var missing: LocalizedStringKey? {
        guard let phone else { return model.phones.isEmpty ? "Collega un iPhone per continuare" : "Scegli l’iPhone da salvare" }
        return phone.apps?[model.app.rawValue] == nil ? "\(model.app.name) non è installata su questo iPhone" : nil
    }
    var body: some View {
        Guided(page: .backup, missing: missing, ready: "Tutto pronto. Tieni l’iPhone sbloccato.", button: "Avvia il backup", go: start) {
            StepBox(number: 1, title: "Quale iPhone?", done: phone != nil) { PhonePicker(choice: $udid) }
            StepBox(number: 2, title: "Cosa salvare?", done: true) {
                HStack(spacing: 12) {
                    option("Solo \(model.app.name)", "Chat, foto, video e audio. Occupa meno spazio.", false)
                    option("Tutto l’iPhone", "Anche i dati delle altre app. Occupa molto di più.", true)
                }.fixedSize(horizontal: false, vertical: true)
            }
            StepBox(number: 3, title: "Dove?", done: true) {
                HStack(spacing: 14) {
                    Image(systemName: "folder.fill").font(.system(size: 20)).foregroundStyle(Blend.tide.gradient)
                    Text((model.folder as NSString).abbreviatingWithTildeInPath).font(.system(size: 13, weight: .medium)).lineLimit(1).truncationMode(.middle)
                    Spacer()
                    Button("Cambia cartella…") { model.chooseFolder() }.buttonStyle(Quiet())
                }.padding(16).card()
                if phone?.encrypted == false {
                    Label("Chi usa questo Mac potrà leggere le chat: su questo iPhone i backup codificati sono disattivati.", systemImage: "lock.open")
                        .font(.system(size: 12)).foregroundColor(.dim)
                }
            }
        }
    }
    private func option(_ title: LocalizedStringKey, _ text: LocalizedStringKey, _ value: Bool) -> some View {
        Button { full = value } label: {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(title).font(.system(size: 14, weight: .semibold))
                    Text(text).font(.system(size: 12)).foregroundColor(.dim).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 8)
                Tick(on: full == value)
            }.padding(16).frame(maxHeight: .infinity, alignment: .top).card(selected: full == value).contentShape(Rectangle())
        }.buttonStyle(.plain)
    }
    private func start() {
        guard let phone else { return }
        model.start(.backup, title: L("Salvo le chat di \(phone.name)"), ["cmd": "backup", "udid": phone.udid, "full": full])
    }
}

struct TransferPage: View {
    @EnvironmentObject var model: AppModel
    @State private var from: String?
    @State private var to: String?
    @State private var safety = true
    @State private var password = ""
    @State private var confirm = false
    private var source: Phone? { model.phones.first { $0.udid == from && $0.error == nil } }
    private var target: Phone? { model.phones.first { $0.udid == to && $0.error == nil } }
    private var checks: [Check] { target.map { Check.target($0, app: model.app, originIOS: source?.ios) } ?? [] }
    private var missing: LocalizedStringKey? {
        guard let source, target != nil, from != to else {
            return source == nil && target == nil ? "Collega i due iPhone per continuare" : "Collega anche l’altro iPhone"
        }
        if source.apps?[model.app.rawValue] == nil { return "\(model.app.name) non è installata su «\(source.name)»" }
        if !checks.allSatisfy(\.ok) { return "Completa i controlli segnalati al passo 2" }
        return source.encrypted == true && password.isEmpty ? "Scrivi la password dei backup di «\(source.name)»" : nil
    }
    var body: some View {
        Guided(page: .transfer, missing: missing, ready: "Tutto pronto. Tieni sbloccati entrambi gli iPhone.", button: "Trasferisci le chat", go: { confirm = true }) {
            StepBox(number: 1, title: "Controlla la direzione", done: source != nil && target != nil) {
                HStack(spacing: 12) {
                    slot("DA QUI", source, .tide, $from, other: $to)
                    Image(systemName: "arrow.right").font(.system(size: 20, weight: .bold)).foregroundStyle(Blend.dusk.gradient).accessibilityLabel("verso")
                    slot("A QUI", target, .dusk, $to, other: $from)
                }
                if source != nil, target != nil {
                    Button { swap(&from, &to) } label: { Label("Inverti la direzione", systemImage: "arrow.left.arrow.right") }.buttonStyle(Quiet())
                }
            }
            if target != nil, source != nil {
                StepBox(number: 2, title: "Prepara «\(target!.name)»", done: checks.allSatisfy(\.ok)) { Checklist(checks: checks, safety: $safety) }
                if source?.encrypted == true {
                    StepBox(number: 3, title: "Password dei backup di «\(source!.name)»", done: !password.isEmpty) { PasswordBox(password: $password) }
                }
            }
        }
        .onAppear(perform: pick).onChange(of: model.phones) { _ in pick() }
        .alert("Sostituire le chat su «\(target?.name ?? "")»?", isPresented: $confirm) {
            Button("Sostituisci", role: .destructive) {
                guard let source, let target else { return }
                var r: [String: Any] = ["cmd": "transfer", "from": source.udid, "udid": target.udid, "safety": safety]
                if source.encrypted == true { r["password"] = password }
                model.start(.transfer, title: L("Da \(source.name) a \(target.name)"), safety: safety, r)
            }
            Button("Annulla", role: .cancel) {}
        } message: { Text("Le chat di \(model.app.name) presenti su quel telefono verranno sostituite. Alla fine l’iPhone si riavvierà.") }
    }
    private func pick() {
        let ids = model.phones.filter { $0.error == nil }.map(\.udid)
        if !ids.contains(from ?? "") { from = ids.first { $0 != to } }
        if !ids.contains(to ?? "") { to = ids.first { $0 != from } }
    }
    private func slot(_ label: LocalizedStringKey, _ phone: Phone?, _ blend: Blend, _ choice: Binding<String?>, other: Binding<String?>) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(label).font(.system(size: 11, weight: .bold)).foregroundColor(.dim)
                Spacer()
                if model.phones.count > 2 {
                    Menu("Cambia") {
                        ForEach(model.phones.filter { $0.error == nil }) { p in
                            Button(p.name) { if other.wrappedValue == p.udid { other.wrappedValue = choice.wrappedValue }; choice.wrappedValue = p.udid }
                        }
                    }.menuStyle(.borderlessButton).fixedSize()
                }
            }
            if let phone { PhoneRow(phone: phone, app: model.app, blend: blend) }
            else {
                HStack(spacing: 14) {
                    Image(systemName: "cable.connector").font(.system(size: 20)).frame(width: 42, height: 42)
                    Text("Collega l’iPhone").font(.system(size: 15, weight: .semibold))
                    Spacer(minLength: 0)
                }.foregroundColor(.dim)
            }
        }.padding(16).frame(maxWidth: .infinity).card()
    }
}

struct RestorePage: View {
    @EnvironmentObject var model: AppModel
    @State private var udid: String?
    @State private var safety = true
    @State private var password = ""
    @State private var confirm = false
    private var usable: [SavedBackup] { model.visibleBackups.filter(\.complete) }
    private var backup: SavedBackup? { usable.first { $0.path == model.restoreChoice } }
    private var phone: Phone? { model.phones.first { $0.udid == udid } }
    private var checks: [Check] { phone.map { Check.target($0, app: model.app, originIOS: backup?.ios) } ?? [] }
    private var missing: LocalizedStringKey? {
        if usable.isEmpty { return "Prima serve un backup sul Mac" }
        guard let backup else { return "Scegli il backup da ripristinare" }
        if phone == nil { return model.phones.isEmpty ? "Collega l’iPhone su cui ripristinare" : "Scegli l’iPhone su cui ripristinare" }
        if !checks.allSatisfy(\.ok) { return "Completa i controlli segnalati al passo 3" }
        return backup.encrypted && password.isEmpty ? "Scrivi la password del backup" : nil
    }
    var body: some View {
        Guided(page: .restore, missing: missing, ready: "Tutto pronto. Tieni l’iPhone sbloccato.", button: "Ripristina le chat", go: { confirm = true }) {
            StepBox(number: 1, title: "Quale backup?", done: backup != nil) {
                if usable.isEmpty {
                    HStack(spacing: 10) {
                        Text("Non hai ancora backup di \(model.app.name).").font(.system(size: 14))
                        Spacer()
                        Button("Importa una cartella…") { model.importBackup() }.buttonStyle(Quiet())
                        Button("Crea un backup") { model.page = .backup }.buttonStyle(Quiet())
                    }.padding(16).card()
                }
                VStack(spacing: 10) {
                    ForEach(usable) { b in
                        Button { model.restoreChoice = b.path; password = "" } label: {
                            HStack { BackupLabel(backup: b); Tick(on: b == backup) }.padding(16).card(selected: b == backup).contentShape(Rectangle())
                        }.buttonStyle(.plain)
                    }
                }
                if backup?.encrypted == true { PasswordBox(password: $password) }
            }
            StepBox(number: 2, title: "Su quale iPhone?", done: phone != nil) { PhonePicker(choice: $udid) }
            if backup != nil, let phone {
                StepBox(number: 3, title: "Prepara «\(phone.name)»", done: checks.allSatisfy(\.ok)) { Checklist(checks: checks, safety: $safety) }
            }
        }
        .onAppear { if backup == nil, usable.count == 1 { model.restoreChoice = usable[0].path } }
        .alert("Sostituire le chat su «\(phone?.name ?? "")»?", isPresented: $confirm) {
            Button("Sostituisci", role: .destructive) {
                guard let backup, let phone else { return }
                var r: [String: Any] = ["cmd": "restore", "path": backup.path, "udid": phone.udid, "safety": safety]
                if backup.encrypted { r["password"] = password }
                model.start(.restore, title: L("Ripristino su \(phone.name)"), safety: safety, r)
            }
            Button("Annulla", role: .cancel) {}
        } message: { Text("Le chat di \(model.app.name) presenti su quel telefono verranno sostituite. Alla fine l’iPhone si riavvierà.") }
    }
}

// MARK: - Backup salvati

struct BackupLabel: View {
    let backup: SavedBackup
    var body: some View {
        HStack(spacing: 14) {
            Orb(icon: backup.encrypted ? "lock.fill" : "text.bubble.fill", blend: backup.safety ? .lime : .tide, size: 42)
            VStack(alignment: .leading, spacing: 4) {
                HStack(spacing: 6) {
                    Text(backup.device).font(.system(size: 15, weight: .semibold)).lineLimit(1)
                    if backup.safety { Tag(text: "Copia di sicurezza") }
                    if backup.origin == "finder" { Tag(text: "Dal Finder") }
                    if backup.origin == "importato" { Tag(text: "Importato") }
                    if backup.encrypted { Tag(text: "Con password") }
                    if !backup.complete { Tag(text: "Incompleto", color: .warn) }
                }
                Text(details).font(.system(size: 12)).foregroundColor(.dim)
            }
            Spacer(minLength: 0)
        }
    }
    private var details: String {
        var parts = [backup.when.formatted(date: .long, time: .shortened)]
        if let s = backup.size { parts.append(s.formatted(.byteCount(style: .file))) }
        if let i = backup.ios { parts.append("iOS \(i)") }
        return parts.joined(separator: "  ·  ")
    }
}

struct LibraryPage: View {
    @EnvironmentObject var model: AppModel
    @State private var doomed: SavedBackup?
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 22) {
                BackHome()
                HStack(alignment: .bottom) {
                    VStack(alignment: .leading, spacing: 6) {
                        Text(Page.library.title).font(.system(size: 30, weight: .bold))
                        Text("Scegli un backup da aprire.").font(.system(size: 14)).foregroundColor(.dim)
                    }
                    Spacer()
                    Button { Task { await model.refreshBackups() } } label: { Label("Aggiorna", systemImage: "arrow.clockwise") }.buttonStyle(Quiet())
                    Button { model.importBackup() } label: { Label("Importa…", systemImage: "plus") }.buttonStyle(Quiet())
                }
                if model.finderBlocked {
                    Label("Per vedere anche i backup del Finder, concedi a \(appName) l’Accesso completo al disco in Impostazioni di Sistema › Privacy e sicurezza.", systemImage: "lock")
                        .font(.system(size: 12)).foregroundColor(.dim)
                }
                if model.visibleBackups.isEmpty {
                    VStack(spacing: 14) {
                        Page.backup.art(size: 60)
                        Text("Qui troverai le chat salvate").font(.system(size: 17, weight: .semibold))
                        Button("Salva le chat di un iPhone") { model.page = .backup }.buttonStyle(Primary())
                    }.padding(40).frame(maxWidth: .infinity).card()
                }
                VStack(spacing: 10) {
                    ForEach(model.visibleBackups) { b in
                        HStack(spacing: 8) {
                            BackupLabel(backup: b)
                            Button("Leggi le chat") { model.open(b) }.buttonStyle(Quiet())
                            Menu {
                                Button("Ripristina su un iPhone") { model.restoreChoice = b.path; model.page = .restore }.disabled(!b.complete)
                                Button("Mostra nel Finder") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: b.path)]) }
                                if b.origin == "importato" { Button("Togli dall’elenco") { model.remove(b) } }
                                if b.origin == "app" { Divider(); Button("Sposta nel Cestino…", role: .destructive) { doomed = b } }
                            } label: { Image(systemName: "ellipsis") }
                                .menuStyle(.borderlessButton).menuIndicator(.hidden).frame(width: 28).accessibilityLabel("Altre azioni")
                        }.padding(16).card()
                    }
                }
            }.padding(.horizontal, 36).padding(.top, 8).padding(.bottom, 32).frame(maxWidth: 860).frame(maxWidth: .infinity)
        }
        .alert("Spostare il backup nel Cestino?", isPresented: Binding(get: { doomed != nil }, set: { if !$0 { doomed = nil } }), presenting: doomed) { b in
            Button("Sposta nel Cestino", role: .destructive) { model.remove(b) }
            Button("Annulla", role: .cancel) {}
        } message: { b in Text("\(b.device), \(b.when.formatted(date: .long, time: .shortened)). Potrai recuperarlo finché non svuoti il Cestino.") }
    }
}

// MARK: - Operazione in corso

struct JobView: View {
    @EnvironmentObject var model: AppModel
    @ObservedObject var job: Job
    var body: some View {
        if job.isRunning { RunningView(job: job) } else {
            ScrollView {
                VStack(spacing: 26) {
                    switch job.state {
                    case .running: EmptyView()
                    case .done(let r): done(r)
                    case .failed(let text): ended("exclamationmark", .rose, "Non è andata a buon fine", text)
                    case .cancelled: ended("xmark", .tide, "Operazione annullata", cancelledText)
                    }
                    if !job.notes.isEmpty {
                        VStack(alignment: .leading, spacing: 6) { ForEach(job.notes, id: \.self) { Text($0) } }
                            .font(.system(size: 12)).foregroundColor(.dim).textSelection(.enabled)
                    }
                }.padding(.horizontal, 40).padding(.vertical, 20).frame(maxWidth: 600).frame(maxWidth: .infinity)
            }
        }
    }
    private var cancelledText: String {
        if job.cleaning { return L("Elimino i dati incompleti…") }
        return job.savedPath == nil ? L("I dati incompleti sono stati eliminati dal Mac.") : L("Il backup già completato resta tra quelli salvati.")
    }

    private func done(_ r: JobResult) -> some View {
        VStack(spacing: 20) {
            Orb(icon: "checkmark", blend: .lime, size: 104).padding(.bottom, 8)
            Text(doneTitle).font(.system(size: 30, weight: .bold))
            Text(summary(r)).font(.system(size: 14)).foregroundColor(.dim).multilineTextAlignment(.center)
            HStack(spacing: 10) {
                if job.kind == .backup, let p = r.path {
                    Button("Leggi le chat") { model.openViewer(path: p) }.buttonStyle(Primary())
                    Button("Mostra nel Finder") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: p)]) }.buttonStyle(Quiet())
                }
                if let out = r.out {
                    Button("Apri le pagine") { NSWorkspace.shared.open(URL(fileURLWithPath: out).appendingPathComponent("index.html")) }.buttonStyle(Primary())
                    Button("Mostra nel Finder") { NSWorkspace.shared.activateFileViewerSelecting([URL(fileURLWithPath: out)]) }.buttonStyle(Quiet())
                }
                Button(model.viewer == nil ? "Torna all’inizio" : "Torna alle chat") { model.job = nil; model.page = .home }.buttonStyle(Quiet())
            }
        }.padding(.top, 70)
    }
    private var doneTitle: LocalizedStringKey {
        switch job.kind {
        case .backup: return "Chat salvate sul Mac"
        case .export: return "Chat esportate"
        case .transfer: return "Chat trasferite"
        case .restore: return "Chat ripristinate"
        }
    }
    private func summary(_ r: JobResult) -> String {
        switch job.kind {
        case .backup:
            let size = model.backups.first { $0.path == r.path }?.size.map { ", " + $0.formatted(.byteCount(style: .file)) } ?? ""
            return L("Il backup è completo\(size). Aprilo per controllare che ci sia tutto.")
        case .export: return L("Chat: \((r.chat ?? 0).formatted())  ·  Messaggi: \((r.messaggi ?? 0).formatted())  ·  Allegati: \((r.allegati ?? 0).formatted())")
        default:
            return L("Quando l’iPhone si è riavviato, apri \(model.app.name) e controlla le chat. Poi riattiva «Trova il mio iPhone».")
                + (r.safety == nil ? "" : " " + L("Le chat di prima sono tra i backup salvati."))
        }
    }
    private func ended(_ icon: String, _ blend: Blend, _ title: LocalizedStringKey, _ text: String) -> some View {
        VStack(spacing: 20) {
            Orb(icon: icon, blend: blend, size: 92).padding(.bottom, 8)
            Text(title).font(.system(size: 28, weight: .bold))
            Text(text).font(.system(size: 14)).multilineTextAlignment(.center).textSelection(.enabled)
            if job.savedPath != nil, case .failed = job.state {
                Text("Il backup del primo iPhone è completo: puoi riprovare da «\(Page.restore.title)» senza rifarlo.").font(.system(size: 13)).foregroundColor(.dim)
            }
            HStack(spacing: 10) {
                Button("Riprova") { model.retry() }.buttonStyle(Primary())
                Button("Indietro") { model.job = nil }.buttonStyle(Quiet())
            }
        }.padding(.top, 70)
    }
}

/// Durante l'operazione: da dove a dove vanno le chat, a che punto siamo, cosa serve fare.
struct RunningView: View {
    @ObservedObject var job: Job
    private var phase: String { job.phase.isEmpty ? job.steps.first?.id ?? "" : job.phase }
    private var now: Int { job.steps.firstIndex { $0.id == phase } ?? 0 }
    private var reading: Bool { phase == "backup" || phase == "copia" }
    var body: some View {
        VStack(spacing: 0) {
            ScrollView {
                VStack(spacing: 18) {
                    stage
                    if job.steps.count > 1 { track }
                    HStack(spacing: 14) { tips }.fixedSize(horizontal: false, vertical: true)
                }.padding(.horizontal, 36).padding(.top, 14).padding(.bottom, 24).frame(maxWidth: 900).frame(maxWidth: .infinity)
            }
            HStack(spacing: 8) {
                Image(systemName: "clock").foregroundColor(.dim)
                (Text("Tempo trascorso ") + Text(job.started, style: .timer)).monospacedDigit()
                Spacer()
                if job.isWritingToPhone { Text("Ora non si può interrompere: sto scrivendo sull’iPhone").foregroundColor(.dim) }
                else { Button { job.confirming = true } label: { Text(cancelTitle) + Text("…") }.buttonStyle(Quiet()) }
            }
            .font(.system(size: 13)).frame(minHeight: 34)
            .padding(.horizontal, 36).padding(.vertical, 14).frame(maxWidth: 900).frame(maxWidth: .infinity)
            .background { Color.white.overlay(alignment: .top) { Color.hair.frame(height: 1) }.ignoresSafeArea() }
        }
        .alert(question, isPresented: $job.confirming) {
            Button("Continua", role: .cancel) {}.keyboardShortcut(.defaultAction)
            Button(role: .destructive) { job.cancel() } label: { Text(cancelTitle) }
        } message: {
            if job.kind == .export { Text("Le pagine create finora verranno eliminate.") }
            else if job.savedPath != nil { Text("Il backup già completato resta sul Mac. Le chat sull’iPhone non cambiano.") }
            else { Text("Dovrai ricominciare da capo: i dati incompleti verranno eliminati dal Mac. Le chat sull’iPhone non cambiano.") }
        }
    }

    private var stage: some View {
        VStack(spacing: 0) {
            Text(job.title).font(.system(size: 25, weight: .bold)).lineLimit(1).padding(.bottom, 26)
            HStack(spacing: 4) {
                device(reading ? "iphone" : "laptopcomputer", reading ? "iPhone" : "Mac")
                Stream().frame(height: 96)
                if job.kind == .export { device("doc.richtext", "Pagine") }
                else { device(reading ? "laptopcomputer" : "iphone", reading ? "Mac" : "iPhone") }
            }.frame(maxWidth: 560).padding(.bottom, 24)
            HStack(alignment: .firstTextBaseline) {
                Text(job.steps[now].title).font(.system(size: 15, weight: .medium)).opacity(0.9)
                Spacer()
                if let p = job.progress { Text("\(Int(p))%").font(.system(size: 34, weight: .bold)).monospacedDigit() }
                else { Text("Un attimo…").font(.system(size: 15, weight: .medium)).opacity(0.9) }
            }.frame(height: 42)
            GeometryReader { g in
                Capsule().fill(.white.opacity(0.16))
                Capsule().fill(LinearGradient(colors: [.sun, Color(hex: 0xF59A68), .pink], startPoint: .leading, endPoint: .trailing))
                    .frame(width: max(10, g.size.width * (job.progress ?? 0) / 100)).opacity(job.progress == nil ? 0 : 1)
                    .animation(.easeOut(duration: 0.3), value: job.progress)
            }.frame(height: 10).padding(.top, 6)
            if reading {
                Text("Può volerci tempo: l’iPhone invia tutto il suo contenuto.").font(.system(size: 12)).opacity(0.75).padding(.top, 14)
            }
        }
        .foregroundColor(.white).padding(.horizontal, 40).padding(.vertical, 30).frame(maxWidth: .infinity)
        .background {
            ZStack {
                LinearGradient(colors: [.deep, .night], startPoint: .topLeading, endPoint: .bottom)
                RadialGradient(colors: [.pink.opacity(0.75), .pink.opacity(0.25), .clear], center: UnitPoint(x: 1, y: 0), startRadius: 0, endRadius: 460)
            }.clipShape(RoundedRectangle(cornerRadius: 26)).shadow(color: .deep.opacity(0.25), radius: 20, y: 10)
        }
    }
    private func device(_ icon: String, _ name: LocalizedStringKey) -> some View {
        VStack(spacing: 9) {
            Image(systemName: icon).font(.system(size: 42, weight: .light)).frame(width: 96, height: 96)
                .background(LinearGradient(colors: [.white.opacity(0.24), .white.opacity(0.07)], startPoint: .topLeading, endPoint: .bottomTrailing), in: RoundedRectangle(cornerRadius: 26))
                .overlay(RoundedRectangle(cornerRadius: 26).strokeBorder(.white.opacity(0.22)))
            Text(name).font(.system(size: 13, weight: .medium)).opacity(0.85)
        }
    }

    private var track: some View {
        HStack(alignment: .top, spacing: 0) {
            ForEach(Array(job.steps.enumerated()), id: \.element.id) { i, step in
                VStack(spacing: 9) {
                    ZStack {
                        HStack(spacing: 0) {
                            (i == 0 ? Color.clear : i <= now ? .pink : .hair).frame(height: 2)
                            (i == job.steps.count - 1 ? Color.clear : i < now ? .pink : .hair).frame(height: 2)
                        }
                        if i < now { Circle().fill(Blend.dusk.gradient).frame(width: 28); Image(systemName: "checkmark").font(.system(size: 11, weight: .bold)).foregroundColor(.white) }
                        else { Circle().fill(i == now ? Color.sun : .hair).frame(width: 28); Text("\(i + 1)").font(.system(size: 13, weight: .bold)) }
                    }.frame(height: 28)
                    Text(step.title).font(.system(size: 12.5, weight: i == now ? .semibold : .regular)).foregroundColor(i > now ? .dim : .night)
                        .multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true).padding(.horizontal, 8)
                }.frame(maxWidth: .infinity)
            }
        }.padding(.vertical, 18).padding(.horizontal, 10).card()
    }

    @ViewBuilder private var tips: some View {
        if job.kind != .export {
            if reading {
                tip("lock.open", "Tieni l’iPhone sbloccato e collegato")
                tip("circle.grid.3x3", "Se chiede il codice, digitalo sul telefono")
            } else {
                tip("cable.connector", "Non scollegare il cavo")
                tip("arrow.clockwise", "Alla fine l’iPhone si riavvierà da solo")
            }
        }
        tip("menubar.arrow.up.rectangle", "Puoi chiudere la finestra: continuo nella barra dei menu")
    }
    private func tip(_ icon: String, _ text: LocalizedStringKey) -> some View {
        HStack(spacing: 12) {
            Image(systemName: icon).font(.system(size: 18, weight: .medium)).foregroundStyle(Blend.dusk.gradient).frame(width: 26)
            Text(text).font(.system(size: 13)).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }.padding(16).frame(maxHeight: .infinity).card()
    }

    private var question: LocalizedStringKey {
        switch job.kind {
        case .backup: return "Annullare il backup?"
        case .transfer: return "Annullare il trasferimento?"
        case .restore: return "Annullare il ripristino?"
        case .export: return "Annullare l’esportazione?"
        }
    }
    private var cancelTitle: LocalizedStringKey {
        switch job.kind {
        case .backup: return "Annulla il backup"
        case .transfer: return "Annulla il trasferimento"
        case .restore: return "Annulla il ripristino"
        case .export: return "Annulla l’esportazione"
        }
    }
}

/// Fumetti che viaggiano da un dispositivo all'altro.
struct Stream: View {
    @Environment(\.accessibilityReduceMotion) var still
    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: still)) { t in
            Canvas { c, size in
                let time = still ? 0 : t.date.timeIntervalSinceReferenceDate / 3.6
                for x in stride(from: 10.0, to: size.width - 6, by: 12) {
                    c.fill(Path(ellipseIn: CGRect(x: x, y: size.height / 2 - 1.5, width: 3, height: 3)), with: .color(.white.opacity(0.22)))
                }
                for i in 0..<4 {
                    let p = (time + Double(i) / 4).truncatingRemainder(dividingBy: 1)
                    let w = i % 2 == 0 ? 46.0 : 34.0
                    let box = CGRect(x: p * (size.width - w), y: size.height / 2 - 12 + (i % 2 == 0 ? -17 : 17) * sin(.pi * p), width: w, height: 24)
                    c.opacity = min(1, sin(.pi * p) * 2.2)
                    c.fill(Path(roundedRect: box, cornerRadius: 11), with: .color([.sun, .white, .pink, .white][i]))
                    for d in 0..<(w > 40 ? 3 : 2) {
                        c.fill(Path(ellipseIn: CGRect(x: box.minX + 11 + Double(d) * 10, y: box.midY - 2, width: 4, height: 4)), with: .color(i == 2 ? .white : .night))
                    }
                }
            }
        }.accessibilityHidden(true)
    }
}

struct SettingsView: View {
    @EnvironmentObject var model: AppModel
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            VStack(alignment: .leading, spacing: 6) {
                Text("Cartella dei backup").font(.system(size: 13, weight: .semibold))
                HStack {
                    Text((model.folder as NSString).abbreviatingWithTildeInPath).font(.system(size: 13)).lineLimit(1).truncationMode(.middle)
                    Spacer()
                    Button("Cambia…") { model.chooseFolder() }
                }
            }
            Toggle("Apri le pagine al termine dell’esportazione", isOn: $model.openAfterExport).font(.system(size: 13))
        }.padding(22).frame(width: 400)
    }
}
