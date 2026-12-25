import Foundation

/// The neon city at night behind the robot, drawn from numbers. `still` never changes, so it is
/// drawn once; `moving` is the light grid rolling closer, the stars, the traffic and the searchlights.
struct City {
    let width: Double, height: Double
    var horizon: Double { min(height * 0.42, 440) }

    private struct Dice: RandomNumberGenerator {        // the same city every time
        var state: UInt64
        mutating func next() -> UInt64 {
            state &+= 0x9E37_79B9_7F4A_7C15
            var z = state
            z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
            z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
            return z ^ (z >> 31)
        }
        mutating func roll(_ low: Double, _ high: Double) -> Double { Double.random(in: low...high, using: &self) }
    }

    private func down(_ box: Ink.Step, _ from: Double, _ to: Double, _ stops: [(at: Double, tint: Tint, alpha: Double)]) -> Ink {
        Ink(steps: [box], fade: Ink.Fade(stops: stops, from: (0, from), to: (0, to)))
    }

    var still: [Ink] {
        let haze = Tint(0x1B5A96), edge = Tint(0x3AA0FF)
        var ink = [
            down(.box(0, 0, width, horizon + 1), 0, horizon,
                 [(0, Tint(0x04060F), 1), (0.35, Tint(0x080F2A), 1), (0.65, Tint(0x122052), 1), (0.88, Tint(0x1D5596), 1), (1, Tint(0x2F93D8), 1)]),
            down(.box(0, horizon, width, height - horizon), horizon, height,
                 [(0, haze, 1), (0.07, Tint(0x0A2747), 1), (0.25, Tint(0x050F20), 1), (1, Tint(0x03070F), 1)]),
        ]
        var dice = Dice(state: 7)
        for far in [true, false] {
            let body = far ? Tint(0x14315F) : Tint(0x0A1731)
            var x = -10.0
            while x < width + 10 {
                let wide = dice.roll(far ? 14 : 20, far ? 30 : 42)
                let middle = abs((x + wide / 2) / width - 0.5) * 2                  // low in the middle, where he stands
                let tall = horizon * dice.roll(far ? 0.2 : 0.1, far ? 0.42 : 0.32) * (0.45 + 0.75 * middle)
                let top = horizon - tall
                ink.append(down(.box(x, top, wide, tall), top, horizon + tall * 0.35, [(0, body, 1), (1, haze, 1)]))
                ink.append(Ink(steps: [.box(x, top, wide, 1.2)], tint: edge, alpha: far ? 0.45 : 0.85))
                var cool: [Ink.Step] = [], warm: [Ink.Step] = []
                for wy in stride(from: top + 5, to: horizon - 6, by: far ? 5 : 6.5) {
                    for wx in stride(from: x + 3, to: x + wide - 4, by: far ? 4.5 : 6) where dice.roll(0, 1) > 0.58 {
                        let window = Ink.Step.box(wx, wy, far ? 2 : 3, far ? 2.2 : 3)
                        if dice.roll(0, 1) > 0.8 { warm.append(window) } else { cool.append(window) }
                    }
                }
                ink.append(Ink(steps: cool, tint: Tint(0x7FE8FF), alpha: far ? 0.4 : 0.75))
                ink.append(Ink(steps: warm, tint: Tint(0xFFC46B), alpha: far ? 0.5 : 0.85))
                x += wide + dice.roll(far ? 0 : 2, far ? 3 : 14)
            }
        }
        ink.append(down(.box(0, horizon - 40, width, 40), horizon - 40, horizon, [(0, Tint(0x2F93D8), 0), (1, Tint(0x2F93D8), 0.45)]))
        return ink
    }

    func moving(_ time: Double) -> [Ink] {
        var ink: [Ink] = []
        var dice = Dice(state: 13)
        let beam = Tint(0x8FD8FF), line = Tint(0x38C8FF), deep = height - horizon
        // Searchlights
        for (at, phase) in [(0.16, 0.0), (0.86, 2.1)] {
            let angle = sin(time * 0.21 + phase) * 0.45 + (at < 0.5 ? 0.12 : -0.12), length = horizon * 1.05
            let x = width * at, tipX = x + sin(angle) * length, tipY = horizon - cos(angle) * length
            ink.append(Ink(steps: [.move(x - 1.5, horizon), .line(tipX - 17, tipY), .line(tipX + 17, tipY), .line(x + 1.5, horizon), .close],
                           fade: Ink.Fade(stops: [(0, beam, 0.26), (1, beam, 0)], from: (x, horizon), to: (tipX, tipY))))
        }
        // Stars, grouped by brightness so there is little to draw
        var stars = Array(repeating: [Ink.Step](), count: 5)
        for _ in 0..<70 {
            let x = dice.roll(0, width), y = dice.roll(0, horizon * 0.62), r = dice.roll(0.4, 1.1)
            let shine = 0.5 + 0.5 * sin(time * dice.roll(0.5, 1.8) + dice.roll(0, 6.28))
            stars[min(4, Int(shine * 5))].append(.oval(x, y, r, r))
        }
        for (i, steps) in stars.enumerated() where !steps.isEmpty {
            ink.append(Ink(steps: steps, tint: Tint(0xDDEBFF), alpha: 0.25 + 0.17 * Double(i)))
        }
        // Traffic between the towers
        for i in 0..<9 {
            let y = horizon - dice.roll(10, horizon * 0.2), speed = dice.roll(9, 22) * (i % 2 == 0 ? 1 : -1)
            let across = (dice.roll(0, 1) + time * speed / width).truncatingRemainder(dividingBy: 1)
            let x = (across < 0 ? across + 1 : across) * (width + 40) - 20
            ink.append(Ink(steps: [.oval(x, y, 1.3, 1.3)], tint: Tint([0xE9FBFF, 0xFFB36B, 0xFF5A6A][i % 3]), alpha: 0.9))
        }
        // The light grid: lines run to one point on the horizon, and the ones across roll closer
        var rays: [Ink.Step] = []
        for i in -14...14 {
            rays += [.move(width / 2 + Double(i) * 9, horizon), .line(width / 2 + Double(i) * width * 0.42, horizon + deep)]
        }
        ink.append(Ink(steps: rays, tint: line, alpha: 0.13, width: 1))
        for i in 0..<16 {
            let z = Double(i) + 1 - (time * 0.35).truncatingRemainder(dividingBy: 1)
            let below = deep * 0.21 / (z * 0.75 + 0.08)
            guard below < deep else { continue }
            ink.append(Ink(steps: [.move(0, horizon + below), .line(width, horizon + below)], tint: line,
                           alpha: 0.34 * (1 - below / deep) * min(1, below / 10), width: 1))
        }
        // Dust drifting up through the light
        for _ in 0..<18 {
            let x = dice.roll(0, width), start = dice.roll(0, 1), r = dice.roll(0.7, 1.8)
            let up = (start + time * dice.roll(0.012, 0.03)).truncatingRemainder(dividingBy: 1)
            ink.append(Ink(steps: [.oval(x + sin(time * 0.8 + start * 20) * 5, height * (1 - up), r, r)], tint: beam, alpha: 0.4 * sin(.pi * up)))
        }
        return ink
    }
}
