import Foundation

/// What is on the robot's face, on the phone he is in, and behind him.
extension BuddyLife {
    static let faceSize = (width: 512.0, height: 352.0)
    static let phoneSize = (width: 240.0, height: 500.0)

    var faceInk: [Ink] {
        let night = Tint(0x06101A), color = glow
        func f(_ look: BuddyLook) -> Double { Double(face[look]) }
        var ink: [Ink] = []
        for side in [-1.0, 1.0] {
            let isLeft = side < 0
            let (cx, cy) = (256 + side * 90 + f(.x) * 18, 166 + f(.eyeDrop) + f(.y) * 13)
            let (arc, scale) = (isLeft ? f(.arcL) : f(.arcR), isLeft ? 1 : f(.eyeR))
            let oval = min(max(1 - max(arc, f(.closed), f(.heart)), 0), 1)
            if oval > 0.02 {
                let (rx, ry) = (27 * f(.eyeW) * scale, max(2, 36 * f(.eyeH) * scale * Double(blink)))
                ink.append(Ink(steps: [.oval(cx, cy, rx, ry)], tint: color, alpha: oval, glow: 14))
                ink.append(Ink(steps: [.oval(cx + rx * 0.3, cy - ry * 0.4, 6, min(6, ry))], alpha: oval * 0.75))
                if f(.pupil) > 0.02 {
                    ink.append(Ink(steps: [.oval(cx + f(.x) * 6, cy + f(.y) * 5, 11 * f(.pupil), 11 * f(.pupil))], tint: night, alpha: oval))
                }
                let (outer, inner) = (cy + f(.lidOut), cy + f(.lidIn))
                if min(outer, inner) > cy - 60 {                // lids: slanted when sad, flat when serious
                    ink.append(Ink(steps: [.move(cx + side * 52, cy - 80), .line(cx - side * 52, cy - 80),
                                           .line(cx - side * 52, inner), .line(cx + side * 52, outer), .close], tint: night))
                }
            }
            if arc > 0.02 {
                let squash = 0.28 + 0.72 * Double(blink), y = cy + 6
                ink.append(Ink(steps: [.move(cx - 43, y + 12 * squash),
                                       .curve(cx - 32, y - 42 * squash, cx + 32, y - 42 * squash, cx + 43, y + 12 * squash),
                                       .curve(cx + 35, y + 24 * squash, cx, y - 25 * squash, cx - 43, y + 12 * squash), .close],
                               tint: color, alpha: min(arc, 1), glow: 14))
            }
            if f(.closed) > 0.02 {
                ink.append(Ink(steps: [.move(cx - 32, cy - 2), .quad(cx, cy + 28, cx + 32, cy - 2)], tint: color, alpha: f(.closed), width: 12, glow: 14))
            }
            if f(.heart) > 0.02 {
                let s = 1 + 0.1 * Double(sin(now * 7)), y = cy + 4
                ink.append(Ink(steps: [.move(cx, y + 38 * s), .curve(cx - 62 * s, y - 4 * s, cx - 36 * s, y - 52 * s, cx, y - 20 * s),
                                       .curve(cx + 36 * s, y - 52 * s, cx + 62 * s, y - 4 * s, cx, y + 38 * s), .close],
                               tint: Tint(0xFF7FB2), alpha: f(.heart), glow: 14))
            }
            let brow = 1 - max(arc, f(.closed) * 0.6)
            if brow > 0.02 {
                let y = 88 + (isLeft ? f(.browL) : f(.browR)), angle = (isLeft ? f(.angleL) : f(.angleR)) * .pi / 180
                let (dx, dy) = (32 * cos(angle), 32 * sin(angle))
                ink.append(Ink(steps: [.move(cx - dx, y - dy), .line(cx + dx, y + dy)], tint: color, alpha: brow, width: 10, glow: 14))
            }
            if f(.blush) > 0.02 {
                ink.append(Ink(steps: [.oval(256 + side * 168, 246, 24, 14)], tint: Tint(0xFF7AA8), alpha: f(.blush)))
            }
        }
        if f(.tear) > 0.02 {
            let y = 210 + Double(tear) * 80
            ink.append(Ink(steps: [.move(150, y), .quad(128, y + 34, 150, y + 46), .quad(172, y + 34, 150, y), .close],
                           tint: Tint(0x8EC5FF), alpha: f(.tear) * sin(.pi * Double(tear)), glow: 6))
        }
        let open = min(max(max(f(.open), Double(mouthOpen)), 0), 1.2), half = f(.mouth) + Double(mouthOpen) * 10, y = 268.0
        var mouth: [Ink.Step] = [.move(256 - half, y), .quad(256, y + f(.curve) * 40 - open * 24, 256 + half, y)]
        if open > 0.06 {
            mouth += [.quad(256, y + f(.curve) * 40 + open * 66, 256 - half, y), .close]
            ink.append(Ink(steps: mouth, tint: color, alpha: 0.95, glow: 14))
        }
        ink.append(Ink(steps: mouth, tint: color, width: 11, glow: open > 0.06 ? 0 : 14))
        if f(.tongue) > 0.05 { ink.append(Ink(steps: [.oval(286, y + 26, 17, 21)], tint: Tint(0xFF7A9A), alpha: f(.tongue))) }
        return ink
    }

    /// The phone's screen: his face behind the glass, and the apps he is reaching for lighting up around it.
    var phoneInk: [Ink] {
        let (w, h, t) = (Self.phoneSize.width, Self.phoneSize.height, Double(now))
        var ink = [Ink(steps: [.box(0, 0, w, h)], fade: Ink.Fade(stops: [(0, Tint(0x0A1E3C), 1), (0.5, Tint(0x06101E), 1), (1, Tint(0x0B2A4A), 1)],
                                                                from: (0, 0), to: (0, h)))]
        guard spot == .inside || joints[.phone] != nil else { return ink }
        let isIn = !isRobotOut
        let colors = [0x5CE1E6, 0xFFB36B, 0x9DFF9D, 0xFF7FB2, 0xB9A2FF, 0x7FB0FF]
        let beat = t / 0.55, busy = Int(beat) * 7 % 16, pulse = beat - floor(beat)
        func place(_ i: Int) -> (x: Double, y: Double) {
            (24 + Double(i % 4) * 52, i < 8 ? 34 + Double(i / 4) * 52 : 378 + Double(i / 4 - 2) * 52)
        }
        for i in 0..<16 {
            let (x, y) = place(i)
            let isBusy = isIn && i == busy
            let grow = isBusy ? 4 * sin(.pi * pulse) : 0
            let tint = Tint(colors[(i * 5 + i / 4) % colors.count])
            ink.append(Ink(steps: [.tile(x - grow, y - grow, 36 + 2 * grow, 36 + 2 * grow, 10)], tint: tint, alpha: isBusy ? 0.95 : 0.28, glow: isBusy ? 12 : 0))
            if isBusy {
                ink.append(Ink(steps: [.oval(x + 18, y + 18, 18 + 26 * pulse, 18 + 26 * pulse)], alpha: 0.7 * (1 - pulse), width: 3))
            }
        }
        guard isIn else { return ink }
        // Him, reaching for the app he is on; the other hand holds on to the last one.
        let last = (Int(beat) - 1) * 7 % 16, reach = min(1, pulse * 3), color = glow
        let sway = 7 * sin(t * 2.1), headY = 158 + 3 * sin(t * 3.4), middle = 120 + sway
        let (now, then) = (place(busy), place(max(last, 0)))
        let hand = (x: then.x + (now.x - then.x) * reach + 18, y: then.y + (now.y - then.y) * reach + 18)
        let isLeft = hand.x < 120
        for (side, x, y) in [(isLeft ? -1.0 : 1.0, hand.x, hand.y), (isLeft ? 1.0 : -1.0, middle + (isLeft ? 74 : -74), 322 + 6 * sin(t * 5))] {
            let shoulder = (x: middle + side * 38, y: 298.0)
            let arm: [Ink.Step] = [.move(shoulder.x, shoulder.y), .quad(shoulder.x + side * 34, (shoulder.y + y) / 2, x, y)]
            ink.append(Ink(steps: arm, tint: Tint(0x20262F), width: 17))
            ink.append(Ink(steps: arm, tint: Tint(0xA69F96), width: 11))
            ink.append(Ink(steps: [.oval(x, y, 11, 11)], tint: Tint(0x20262F)))
            ink.append(Ink(steps: [.oval(x, y, 7, 7)], tint: color, glow: 8))
        }
        ink.append(Ink(steps: [.oval(middle, 314, 42, 40)], tint: Tint(0x262E3A)))
        ink.append(Ink(steps: [.arc(middle, 314, 40, .pi * 1.12, .pi * 1.88)], tint: Tint(0xA69F96), width: 7))
        ink.append(Ink(steps: [.oval(middle, 318, 12, 12)], tint: color, alpha: 0.5 + 0.5 * reactor, width: 6, glow: 10))
        ink.append(Ink(steps: [.move(middle - 14, headY), .line(middle - 22, headY - 22)], tint: Tint(0x3A4C64), width: 3))
        ink.append(Ink(steps: [.oval(middle - 22, headY - 24, 6, 6)], tint: color, glow: 10))
        for side in [-1.0, 1.0] {
            ink.append(Ink(steps: [.tile(middle + side * 78 - 11, headY + 28, 22, 48, 9)], tint: Tint(0xA69F96)))
            ink.append(Ink(steps: [.tile(middle + side * 85 - 2, headY + 36, 4, 32, 2)], tint: color, glow: 6))
        }
        ink.append(Ink(steps: [.tile(middle - 78, headY - 2, 156, 114, 36)], tint: Tint(0x2B323D)))
        ink.append(Ink(steps: [.tile(middle - 68, headY + 8, 136, 97, 24)], tint: Tint(0xA69F96)))
        ink.append(Ink(steps: [.tile(middle - 63, headY + 13, 126, 87, 20)], tint: Tint(0x060F19)))
        ink += faceInk.map { $0.placed(middle - 63, headY + 13, scale: 126 / 512) }
        return ink
    }

    /// The light and the two rings that turn behind him, in white: BuddyStage colours them to his mood. Each is 512 wide.
    static let rings: [[Ink]] = {
        let c = 256.0
        func arc(_ radius: Double, _ from: Double, _ to: Double, _ width: Double, _ alpha: Double, glow: Double = 0) -> Ink {
            Ink(steps: [.arc(c, c, radius, from, to)], alpha: alpha, width: width, glow: glow)
        }
        let white = Tint(1, 1, 1)
        let light = Ink(steps: [.oval(c, c, c, c)], fade: Ink.Fade(stops: [(0, white, 0.4), (0.5, white, 0.15), (1, white, 0)],
                                                                 from: (c, c), to: (c + c, c), round: true))
        let ticks = (0..<60).flatMap { i -> [Ink.Step] in
            let angle = Double(i) / 60 * 2 * .pi, inner = i % 5 == 0 ? 196.0 : 205
            return [.move(c + cos(angle) * inner, c + sin(angle) * inner), .line(c + cos(angle) * 213, c + sin(angle) * 213)]
        }
        let outer = [arc(222, 0, 2 * .pi, 2.5, 0.3), Ink(steps: ticks, alpha: 0.4, width: 2)]
            + [(0.15, 0.95), (2.25, 2.85), (3.9, 4.35), (5.2, 5.5)].map { arc(234, $0.0, $0.1, 6, 0.8, glow: 10) }
        let inner = (0..<28).map { i -> Ink in
            let angle = Double(i) / 28 * 2 * .pi
            return arc(178, angle + 0.04, angle + 2 * .pi / 28 - 0.05, 11, 0.2)
        } + [(0.5, 1.7), (3.3, 4.2)].map { arc(178, $0.0, $0.1, 12, 0.7, glow: 8) }
        return [[light], outer, inner]
    }()

    /// The little signs that float around him, each 64 wide.
    static func sign(_ kind: Puff.Kind) -> [Ink] {
        switch kind {
        case .heart:
            [Ink(steps: [.move(32, 49), .curve(6, 31, 17, 10, 32, 24), .curve(47, 10, 58, 31, 32, 49), .close], tint: Tint(0xFF7FB2), glow: 6)]
        case .spark:
            [Ink(steps: (0..<8).map { i in
                let angle = Double(i) * .pi / 4, r = i % 2 == 0 ? 20.0 : 5.5
                let (x, y) = (32 + cos(angle) * r, 32 + sin(angle) * r)
                return i == 0 ? .move(x, y) : .line(x, y)
            } + [.close], tint: Tint(0xFFE27A), glow: 7)]
        case .drop:
            [Ink(steps: [.move(32, 13), .quad(15, 39, 32, 50), .quad(49, 39, 32, 13), .close], tint: Tint(0x8EC5FF), glow: 4)]
        case .z:
            [Ink(steps: [.move(20, 19), .line(43, 19), .line(20, 46), .line(43, 46)], tint: Tint(0x9DB3CC), width: 6, glow: 4)]
        case .question:
            [Ink(steps: [.move(21, 24), .curve(21, 8, 45, 9, 43, 24), .curve(42, 32, 32, 31, 32, 40)], tint: Tint(0xB9A2FF), width: 6.5, glow: 6),
             Ink(steps: [.oval(32, 51, 4, 4)], tint: Tint(0xB9A2FF), glow: 6)]
        case .exclaim:
            [Ink(steps: [.move(32, 12), .line(32, 38)], width: 7, glow: 6), Ink(steps: [.oval(32, 50, 4.2, 4.2)], glow: 6)]
        }
    }
}
