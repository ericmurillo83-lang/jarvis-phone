import SwiftUI
import UIKit

struct BuddyView: UIViewRepresentable {
    @Environment(\.accessibilityReduceMotion) private var isStill
    var mood: BuddyMood
    /// What you are writing; he types along.
    var text: String
    var isTyping: Bool
    var isInside: Bool
    var isPowered: Bool
    var saying: String
    var isActive: Bool

    func makeCoordinator() -> BuddyStage { BuddyStage() }

    func makeUIView(context: Context) -> StageView {
        if isInside { context.coordinator.life.go(inside: true, animated: false) }
        return context.coordinator.view
    }

    func updateUIView(_ view: StageView, context: Context) {
        let stage = context.coordinator
        stage.life.isStill = isStill
        stage.life.mood = mood
        stage.life.isPowered = isPowered
        stage.life.isTyping = isTyping
        stage.life.go(inside: isInside)
        stage.text = text
        stage.saying = saying
        stage.isActive = isActive
    }

    static func dismantleUIView(_ view: StageView, coordinator: BuddyStage) { coordinator.close() }
}

/// The neon city behind everything. It holds still while the app is away or Reduce Motion is on.
struct CityView: View {
    @Environment(\.accessibilityReduceMotion) private var isStill
    var isActive: Bool

    var body: some View {
        GeometryReader { space in
            ZStack {
                CityBuildings(size: space.size)
                TimelineView(.animation(minimumInterval: 1.0 / 20, paused: !isActive || isStill)) { moment in
                    Canvas { context, size in
                        let time = moment.date.timeIntervalSinceReferenceDate.truncatingRemainder(dividingBy: 10_000)
                        context.withCGContext { cg in
                            City(width: size.width, height: size.height).moving(time).forEach { $0.draw(in: cg) }
                        }
                    }
                }
            }
        }
        .ignoresSafeArea()
        .accessibilityHidden(true)
    }
}

/// Never changes for a given size, so it is drawn once.
private struct CityBuildings: View, Equatable {
    var size: CGSize

    var body: some View {
        Canvas { context, size in
            context.withCGContext { cg in
                City(width: size.width, height: size.height).still.forEach { $0.draw(in: cg) }
            }
        }
    }
}

extension Color {
    init(_ tint: Tint) { self.init(red: tint.r, green: tint.g, blue: tint.b) }
}

extension UIColor {
    convenience init(_ tint: Tint, alpha: Double = 1) { self.init(red: tint.r, green: tint.g, blue: tint.b, alpha: alpha) }
}

extension Ink {
    func draw(in cg: CGContext) {
        guard !steps.isEmpty, alpha > 0 else { return }
        let path = CGMutablePath()
        for step in steps {
            switch step {
            case let .move(x, y): path.move(to: CGPoint(x: x, y: y))
            case let .line(x, y): path.addLine(to: CGPoint(x: x, y: y))
            case let .quad(a, b, x, y): path.addQuadCurve(to: CGPoint(x: x, y: y), control: CGPoint(x: a, y: b))
            case let .curve(a, b, c, d, x, y):
                path.addCurve(to: CGPoint(x: x, y: y), control1: CGPoint(x: a, y: b), control2: CGPoint(x: c, y: d))
            case let .oval(x, y, rx, ry): path.addEllipse(in: CGRect(x: x - rx, y: y - ry, width: 2 * rx, height: 2 * ry))
            case let .box(x, y, w, h): path.addRect(CGRect(x: x, y: y, width: w, height: h))
            case let .tile(x, y, w, h, r):
                path.addRoundedRect(in: CGRect(x: x, y: y, width: w, height: h), cornerWidth: min(r, w / 2), cornerHeight: min(r, h / 2))
            case let .arc(x, y, r, from, to):
                path.move(to: CGPoint(x: x + r * cos(from), y: y + r * sin(from)))
                path.addArc(center: CGPoint(x: x, y: y), radius: r, startAngle: from, endAngle: to, clockwise: false)
            case .close: path.closeSubpath()
            }
        }
        cg.saveGState()
        defer { cg.restoreGState() }
        cg.setAlpha(min(alpha, 1))
        let color = UIColor(tint).cgColor
        if glow > 0 { cg.setShadow(offset: .zero, blur: glow, color: color) }
        cg.addPath(path)
        if let width {
            cg.setLineWidth(width)
            cg.setLineCap(.round)
            cg.setLineJoin(.round)
            cg.setStrokeColor(color)
            cg.strokePath()
        } else if let fade {
            cg.clip()
            let colors = fade.stops.map { UIColor($0.tint, alpha: $0.alpha).cgColor } as CFArray
            guard let space = CGColorSpace(name: CGColorSpace.sRGB),
                  let gradient = CGGradient(colorsSpace: space, colors: colors, locations: fade.stops.map { CGFloat($0.at) }) else { return }
            let (from, to) = (CGPoint(x: fade.from.x, y: fade.from.y), CGPoint(x: fade.to.x, y: fade.to.y))
            let ends: CGGradientDrawingOptions = [.drawsBeforeStartLocation, .drawsAfterEndLocation]
            if fade.round {
                cg.drawRadialGradient(gradient, startCenter: from, startRadius: 0, endCenter: from, endRadius: hypot(to.x - from.x, to.y - from.y), options: ends)
            } else {
                cg.drawLinearGradient(gradient, start: from, end: to, options: ends)
            }
        } else {
            cg.setFillColor(color)
            cg.fillPath()
        }
    }
}
