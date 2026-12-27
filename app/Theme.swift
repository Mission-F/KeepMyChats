import SwiftUI

/// Testo tradotto (vedi en.lproj); l'italiano fa da chiave. I testi scritti direttamente in Text, Button e simili lo sono già.
func L(_ text: String.LocalizationValue) -> String { String(localized: text) }

let appName = Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String ?? "Chat"

extension Color {
    init(hex v: UInt32) {
        self.init(.sRGB, red: Double(v >> 16 & 255) / 255, green: Double(v >> 8 & 255) / 255, blue: Double(v & 255) / 255)
    }
    // La palette: blu notte, rosa, blu profondo, giallo.
    static let night = Color(hex: 0x1A1A2E)
    static let pink = Color(hex: 0xE94560)
    static let deep = Color(hex: 0x0F3460)
    static let sun = Color(hex: 0xF9F871)
    // Derivati, con contrasto sufficiente per i testi.
    static let paper = Color(hex: 0xF8F9FC)
    static let hair = Color(hex: 0xE3E6EF)
    static let dim = Color(hex: 0x5B6178)
    static let pinkText = Color(hex: 0xC22B48)
    static let good = Color(hex: 0x1B7F5C)
    static let warn = Color(hex: 0x95590A)
}

enum Blend {
    case rose, dusk, lime, tide
    var colors: [Color] {
        switch self {
        case .rose: return [.pink, Color(hex: 0x8A3350), .night]
        case .dusk: return [.deep, Color(hex: 0x6E3C60), .pink]
        case .lime: return [.sun, Color(hex: 0x7F9A6B), .deep]
        case .tide: return [Color(hex: 0x3F6FA8), .deep, .night]
        }
    }
    var gradient: LinearGradient { LinearGradient(colors: colors, startPoint: .topLeading, endPoint: .bottomTrailing) }
}

/// Sfera sfumata: identifica ogni azione in tutta l'app.
struct Orb: View {
    let icon: String, blend: Blend
    var size: CGFloat = 52
    var body: some View {
        ZStack {
            Circle().fill(blend.gradient)
            Circle().fill(RadialGradient(colors: [.white.opacity(0.38), .clear], center: UnitPoint(x: 0.3, y: 0.2), startRadius: 0, endRadius: size * 0.55))
            Image(systemName: icon).font(.system(size: size * 0.38, weight: .medium)).foregroundColor(.white)
                .shadow(color: .night.opacity(0.45), radius: 3)
        }
        .frame(width: size, height: size)
        .shadow(color: blend.colors[1].opacity(0.32), radius: size * 0.16, y: size * 0.1)
        .accessibilityHidden(true)
    }
}

/// «Da qui a lì»: spiega l'operazione senza parole.
struct Flow: View {
    let from: String, to: String, blend: Blend
    var size: CGFloat = 52
    var body: some View {
        HStack(spacing: size * 0.14) {
            Orb(icon: from, blend: .tide, size: size)
            HStack(spacing: size * 0.09) {
                ForEach(0..<3) { i in Circle().fill(blend.colors[1].opacity(0.35 + 0.3 * Double(i))).frame(width: size * 0.09, height: size * 0.09) }
            }
            Orb(icon: to, blend: blend, size: size)
        }.accessibilityHidden(true)
    }
}

struct Primary: ButtonStyle {
    @Environment(\.isEnabled) var enabled
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(.system(size: 14, weight: .semibold)).foregroundColor(enabled ? .white : .dim)
            .padding(.horizontal, 24).padding(.vertical, 12)
            .background {
                if enabled {
                    Capsule().fill(LinearGradient(colors: [Color(hex: 0xDB3854), Color(hex: 0xA92C58)], startPoint: .leading, endPoint: .trailing))
                        .shadow(color: .pink.opacity(0.3), radius: 10, y: 4)
                } else { Capsule().fill(Color.hair) }
            }
            .opacity(c.isPressed ? 0.8 : 1).contentShape(Capsule())
    }
}

struct Quiet: ButtonStyle {
    @Environment(\.isEnabled) var enabled
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(.system(size: 13, weight: .medium)).foregroundColor(.night)
            .padding(.horizontal, 14).padding(.vertical, 8)
            .background(Color.white.opacity(c.isPressed ? 0.5 : 1), in: Capsule())
            .overlay(Capsule().stroke(Color.hair))
            .opacity(enabled ? 1 : 0.45).contentShape(Capsule())
    }
}

extension View {
    func card(selected: Bool = false, radius: CGFloat = 18) -> some View {
        background {
            RoundedRectangle(cornerRadius: radius).fill(.white).shadow(color: .deep.opacity(0.07), radius: 14, y: 5)
        }
        .overlay(RoundedRectangle(cornerRadius: radius).strokeBorder(
            selected ? AnyShapeStyle(LinearGradient(colors: [.pink, .deep], startPoint: .leading, endPoint: .trailing)) : AnyShapeStyle(Color.hair),
            lineWidth: selected ? 2.5 : 1))
    }
}

/// Sfondo bianco con due aloni appena percettibili.
struct Backdrop: View {
    var body: some View {
        ZStack {
            Color.paper
            RadialGradient(colors: [.pink.opacity(0.07), .clear], center: .topTrailing, startRadius: 0, endRadius: 520)
            RadialGradient(colors: [.deep.opacity(0.08), .clear], center: .bottomLeading, startRadius: 0, endRadius: 620)
        }.ignoresSafeArea()
    }
}

struct Tag: View {
    let text: LocalizedStringKey
    var color = Color.dim
    var body: some View {
        Text(text).font(.system(size: 11, weight: .medium)).foregroundColor(color)
            .padding(.horizontal, 8).padding(.vertical, 3).background(color.opacity(0.1), in: Capsule())
    }
}

struct Tick: View {
    let on: Bool
    var body: some View {
        Image(systemName: on ? "checkmark.circle.fill" : "circle").font(.system(size: 20))
            .foregroundStyle(on ? AnyShapeStyle(LinearGradient(colors: [.pink, .pinkText], startPoint: .top, endPoint: .bottom)) : AnyShapeStyle(Color.dim.opacity(0.6)))
            .accessibilityLabel(on ? "Selezionato" : "Non selezionato")
    }
}
