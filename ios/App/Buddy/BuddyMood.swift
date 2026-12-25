import Foundation

/// How the robot feels.
enum BuddyMood: String, CaseIterable {
    case neutral, listening, thinking, happy, excited, playful, sad, worried, serious, surprised, curious, love, sleepy, content

    var glow: Tint {
        switch self {
        case .sad: Tint(0x7FB0FF)
        case .worried: Tint(0xFFD27A)
        case .serious: Tint(0xC4D4E8)
        case .love: Tint(0xFF7FB2)
        case .excited: Tint(0xFFE27A)
        case .playful: Tint(0x9DFF9D)
        case .surprised: Tint(0xFFFFFF)
        case .curious: Tint(0xB9A2FF)
        default: Tint(0x5CE1E6)
        }
    }
}

/// A set of named numbers that glide toward other settings together.
struct Dials<Name: RawRepresentable & CaseIterable> where Name.RawValue == Int {
    private var values: [Float]

    init(_ rest: [(Name, Float)], _ changes: [(Name, Float)] = []) {
        values = Array(repeating: 0, count: Name.allCases.count)
        for (name, value) in rest + changes { values[name.rawValue] = value }
    }

    subscript(name: Name) -> Float {
        get { values[name.rawValue] }
        set { values[name.rawValue] = newValue }
    }

    mutating func glide(to goal: Dials, _ speed: Float, _ dt: Float) {
        for i in values.indices { values[i] = BuddyLife.glide(values[i], goal.values[i], speed, dt) }
    }
}

enum BuddyLook: Int, CaseIterable {
    case eyeW, eyeH, eyeR, eyeDrop, arcL, arcR, closed, heart, pupil, lidOut, lidIn
    case browL, browR, angleL, angleR, curve, mouth, open, tongue, blush, tear, x, y

    static let resting: [(BuddyLook, Float)] = [(.eyeW, 1), (.eyeH, 1), (.eyeR, 1), (.lidOut, -80), (.lidIn, -80), (.curve, 0.35), (.mouth, 38)]

    static let faces: [BuddyMood: [(BuddyLook, Float)]] = [
        .listening: [(.browL, -5), (.browR, -5), (.curve, 0.3)],
        .thinking: [(.browR, -10), (.angleR, -6), (.curve, 0), (.mouth, 28)],
        .happy: [(.arcL, 1), (.arcR, 1), (.curve, 0.95), (.mouth, 48), (.open, 0.18), (.blush, 0.3)],
        .excited: [(.eyeW, 1.2), (.eyeH, 1.32), (.curve, 0.9), (.mouth, 56), (.open, 0.85), (.browL, -16), (.browR, -16), (.blush, 0.15)],
        .playful: [(.arcR, 1), (.curve, 0.85), (.mouth, 46), (.tongue, 1), (.blush, 0.25), (.angleR, -10), (.browR, -14)],
        .sad: [(.lidOut, 8), (.lidIn, -26), (.eyeDrop, 12), (.curve, -0.9), (.mouth, 34), (.angleL, -18), (.angleR, 18), (.tear, 1)],
        .worried: [(.lidOut, -8), (.lidIn, -32), (.eyeDrop, 4), (.curve, -0.15), (.mouth, 36),
                   (.angleL, -15), (.angleR, 15), (.browL, -12), (.browR, -12)],
        .serious: [(.lidOut, -16), (.lidIn, -16), (.curve, 0), (.mouth, 30), (.angleL, 13), (.angleR, -13), (.browL, 8), (.browR, 8)],
        .surprised: [(.eyeW, 1.15), (.eyeH, 1.4), (.pupil, 1), (.curve, 0), (.mouth, 13), (.open, 1), (.browL, -24), (.browR, -24)],
        .curious: [(.eyeR, 1.22), (.curve, 0.1), (.mouth, 15), (.open, 0.5), (.browR, -20), (.angleR, -8), (.browL, 3)],
        .love: [(.heart, 1), (.curve, 0.95), (.mouth, 46), (.open, 0.22), (.blush, 0.65)],
        .sleepy: [(.closed, 1), (.curve, 0.15), (.mouth, 24), (.browL, 6), (.browR, 6)],
        .content: [(.closed, 1), (.curve, 0.7), (.mouth, 40), (.blush, 0.25), (.browL, -2), (.browR, -2)],
    ]
}

enum BuddyStance: Int, CaseIterable {
    case hover, bob, speed, lean, tilt, roll, pitch, armsOut, armsAhead, flail, shiver, droop

    static let resting: [(BuddyStance, Float)] = [(.bob, 0.05), (.speed, 1.8), (.armsOut, 0.12)]

    static let stances: [BuddyMood: [(BuddyStance, Float)]] = [
        .listening: [(.lean, 0.1), (.pitch, 0.06), (.roll, 0.05)],
        .thinking: [(.pitch, -0.12), (.roll, -0.1), (.tilt, 0.04), (.armsOut, 0.05), (.armsAhead, 0.55)],
        .happy: [(.hover, 0.06), (.bob, 0.09), (.speed, 3.2)],
        .excited: [(.hover, 0.22), (.bob, 0.16), (.speed, 7.5), (.armsOut, 2.25), (.flail, 0.4)],
        .playful: [(.roll, 0.14), (.speed, 3.2), (.bob, 0.07), (.armsOut, 0.9), (.flail, 0.15)],
        .sad: [(.bob, 0.025), (.speed, 1.1), (.pitch, 0.2), (.lean, 0.1), (.armsOut, 0.04), (.armsAhead, 0.18), (.droop, 1)],
        .worried: [(.shiver, 1), (.armsOut, 0.5), (.armsAhead, 0.4), (.pitch, 0.05)],
        .serious: [(.bob, 0.008), (.speed, 1), (.armsOut, 0.02), (.pitch, 0.02), (.lean, 0.03)],
        .surprised: [(.hover, 0.28), (.lean, -0.15), (.armsOut, 0.9), (.bob, 0.02)],
        .curious: [(.roll, 0.2), (.lean, 0.1), (.pitch, -0.04)],
        .love: [(.roll, 0.08), (.bob, 0.08), (.speed, 2.2), (.armsOut, 0.5), (.armsAhead, 0.35)],
        .sleepy: [(.bob, 0.03), (.speed, 0.9), (.pitch, 0.28), (.roll, 0.1), (.armsOut, 0.04), (.droop, 1)],
        .content: [(.bob, 0.03), (.speed, 1.2), (.roll, 0.08), (.pitch, 0.06)],
    ]
}
