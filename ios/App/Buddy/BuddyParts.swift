import Foundation

/// The little robot, built from simple shapes. Places are where each part sits when he stands still.
enum BuddyParts {
    enum Paint: String, CaseIterable { case metal, silver, black, steel, orange, light, reactor }

    /// What can move, and what it hangs from.
    enum Joint: String, CaseIterable {
        case root, body, torso, head, antenna, earL, earR, armL, armR, foreL, foreR, legL, legR, desk, phone

        var parent: Joint? {
            switch self {
            case .root, .phone: nil
            case .body, .desk: .root
            case .torso, .head, .armL, .armR, .legL, .legR: .body
            case .antenna, .earL, .earR: .head
            case .foreL: .armL
            case .foreR: .armR
            }
        }

        var place: V3 {
            switch self {
            case .root, .body, .desk, .phone: V3(0, 0, 0)
            case .torso: V3(0, -0.92, 0)
            case .head: V3(0, -0.08, 0)
            case .antenna: V3(-0.22, 1.22, 0.02)
            case .earL: V3(-0.96, 0.54, 0)
            case .earR: V3(0.96, 0.54, 0)
            case .armL: V3(-0.73, -0.6, 0)
            case .armR: V3(0.73, -0.6, 0)
            case .foreL: V3(-0.81, -1, 0)
            case .foreR: V3(0.81, -1, 0)
            case .legL: V3(-0.38, -1.32, 0)
            case .legR: V3(0.38, -1.32, 0)
            }
        }

        fileprivate var otherSide: Joint {
            switch self {
            case .earL: .earR
            case .armL: .armR
            case .foreL: .foreR
            case .legL: .legR
            default: self
            }
        }
    }

    struct Piece {
        var joint: Joint
        var paint: Paint
        var mesh: Mesh
    }

    static let floor: Float = -2.23
    static let screen = (size: SIMD2<Float>(1.35, 0.93), place: V3(0, 0.54, 0.712))
    static let name = (size: SIMD2<Float>(0.4, 0.1), place: V3(0, -0.735, 0.612), tilt: Float(-17))
    static let bulb = V3(-0.34, 1.79, -0.05)
    static let chest = V3(0, -1, 0.72)
    static let phoneScreen = (size: SIMD2<Float>(0.98, 2.04), depth: Float(0.052))

    /// Everything that shares a joint and a paint, joined into one shape so there is little to draw.
    static let pieces: [Piece] = {
        var found: [String: Piece] = [:]
        func put(_ joint: Joint, _ paint: Paint, _ mesh: Mesh, _ x: Float, _ y: Float, _ z: Float,
                 turned: V3 = V3(0, 0, 0), both: Bool = false) {
            for mirrored in both ? [false, true] : [false] {
                let joint = mirrored ? joint.otherSide : joint
                var part = mesh.placed(at: V3(x, y, z), turned: turned, mirrored: mirrored)
                part.points = part.points.map { $0 - joint.place }
                found[joint.rawValue + paint.rawValue, default: Piece(joint: joint, paint: paint, mesh: Mesh())].mesh.add(part)
            }
        }
        let flat = V3(-90, 0, 0), side = V3(0, 0, 90), ahead = V3(97, 0, 0)

        // Head
        put(.head, .metal, .block(1.82, 1.36, 1.3, corner: 0.46, edge: 0.26), 0, 0.54, -0.02)
        put(.head, .black, .block(1.836, 1.376, 0.022, corner: 0.465, edge: 0.004), 0, 0.54, 0.33)
        put(.head, .black, .block(1.836, 1.376, 0.022, corner: 0.465, edge: 0.004), 0, 0.54, -0.36)
        put(.head, .orange, .block(1.5, 1.04, 0.34, corner: 0.3, edge: 0.03), 0, 0.452, 0.49)
        put(.head, .silver, .block(1.54, 1.11, 0.34, corner: 0.27, edge: 0.045), 0, 0.54, 0.52)
        put(.head, .black, .block(1.4, 0.98, 0.04, corner: 0.22, edge: 0.012), 0, 0.54, 0.685)
        put(.head, .metal, .block(0.41, 0.5, 0.06, corner: 0.06, edge: 0.015), -0.38, 1.225, 0.1, turned: flat)
        put(.head, .metal, .block(0.57, 0.33, 0.06, corner: 0.05, edge: 0.015), 0.11, 1.235, -0.2, turned: flat)
        put(.head, .steel, .block(0.33, 0.19, 0.05, corner: 0.04, edge: 0.012), 0.11, 1.27, -0.2, turned: flat)
        put(.head, .black, .block(0.46, 0.075, 0.06, corner: 0.03, edge: 0.012), 0.16, 1.125, 0.57, turned: V3(-35, 0, 0))
        put(.head, .light, .block(0.07, 0.03, 0.03, corner: 0.012, edge: 0.008), 0.32, 1.137, 0.596, turned: V3(-35, 0, 0))
        put(.head, .orange, .block(0.05, 0.07, 0.2, corner: 0.02, edge: 0.012), -0.815, 0.03, 0.2, turned: V3(0, 0, 40), both: true)
        for (x, y) in [(Float(-0.7), Float(1.0)), (-0.7, 0.08), (-0.72, 0.54)] {
            put(.head, .black, .dome(0.022, 0.022, 0.014), x, y, 0.69, both: true)
        }
        put(.head, .steel, .block(0.81, 0.49, 0.05, corner: 0.08, edge: 0.015), 0, 0.57, -0.67)
        put(.head, .light, .block(0.22, 0.03, 0.02, corner: 0.012, edge: 0.006), 0, 0.39, -0.7)
        for i in 0..<4 { put(.head, .black, .block(0.55, 0.024, 0.02, corner: 0.01, edge: 0.006), 0, 0.47 + 0.073 * Float(i), -0.7) }

        // Ears
        put(.earL, .silver, .drum(top: 0.38, bottom: 0.38, height: 0.36, edge: 0.07), -0.98, 0.5, -0.02, turned: side, both: true)
        put(.earL, .black, .drum(top: 0.32, bottom: 0.32, height: 0.03, edge: 0.008), -1.165, 0.5, -0.02, turned: side, both: true)
        put(.earL, .light, .ring(0.272, 0.02), -1.18, 0.5, -0.02, turned: side, both: true)
        put(.earL, .steel, .drum(top: 0.22, bottom: 0.23, height: 0.06, edge: 0.014), -1.18, 0.5, -0.02, turned: side, both: true)
        put(.earL, .light, .ring(0.15, 0.01), -1.212, 0.5, -0.02, turned: side, both: true)
        put(.earL, .black, .drum(top: 0.1, bottom: 0.11, height: 0.05, edge: 0.012), -1.215, 0.5, -0.02, turned: side, both: true)
        put(.earL, .light, .block(0.035, 0.36, 0.05, corner: 0.017, edge: 0.012), -1.0, 0.5, 0.352, both: true)

        // Antenna
        let lean = V3(-9.5, 0, 16)
        put(.antenna, .steel, .drum(top: 0.085, bottom: 0.1, height: 0.06, edge: 0.014), -0.22, 1.25, 0.02)
        put(.antenna, .black, .drum(top: 0.045, bottom: 0.055, height: 0.1, edge: 0.01), -0.22, 1.3, 0.02)
        put(.antenna, .steel, .drum(top: 0.015, bottom: 0.019, height: 0.46, edge: 0.002), -0.28, 1.5, -0.01, turned: lean)
        put(.antenna, .black, .drum(top: 0.05, bottom: 0.035, height: 0.06, edge: 0.008), -0.32, 1.7, -0.04, turned: lean)
        put(.antenna, .light, .dome(0.098, 0.098, 0.098), bulb.x, bulb.y, bulb.z)

        // Neck and body
        put(.body, .black, .drum(top: 0.12, bottom: 0.12, height: 0.24, edge: 0.01), 0, -0.24, 0)
        for i in 0..<4 { put(.body, .steel, .ring(0.128, 0.022), 0, -0.31 + 0.047 * Float(i), 0) }
        put(.torso, .metal, .dome(0.64, 0.62, 0.6), 0, -0.92, 0)
        put(.torso, .silver, .dome(0.665, 0.645, 0.625, from: 31, to: 82), 0, -0.92, 0)
        put(.torso, .black, .dome(0.648, 0.628, 0.608, from: 28, to: 31), 0, -0.92, 0)
        put(.torso, .black, .dome(0.644, 0.624, 0.604, from: -43, to: -41), 0, -0.92, 0)
        for i in -4...4 {
            let angle = Float(i) * 0.29
            put(.torso, .steel, .dome(0.018, 0.018, 0.018), 0.56 * sin(angle), -0.575, 0.528 * cos(angle))
        }
        put(.torso, .silver, .drum(top: 0.225, bottom: 0.24, height: 0.12, edge: 0.018), 0, -1, 0.575, turned: ahead)
        put(.torso, .steel, .drum(top: 0.19, bottom: 0.2, height: 0.13, edge: 0.014), 0, -1, 0.59, turned: ahead)
        put(.torso, .black, .drum(top: 0.165, bottom: 0.165, height: 0.13, edge: 0.004), 0, -1, 0.596, turned: ahead)
        put(.torso, .reactor, .ring(0.112, 0.03), 0, -1, 0.665, turned: ahead)
        put(.torso, .reactor, .drum(top: 0.062, bottom: 0.062, height: 0.03, edge: 0.006), 0, -1, 0.665, turned: ahead)
        put(.torso, .black, .drum(top: 0.036, bottom: 0.036, height: 0.03, edge: 0.004), 0, -1, 0.675, turned: ahead)
        for i in 0..<12 {
            let angle = Float(i) / 12 * 2 * .pi
            put(.torso, .black, .block(0.08, 0.018, 0.03, corner: 0.004, edge: 0.003), 0.115 * cos(angle), -1 + 0.115 * sin(angle), 0.683,
                turned: V3(0, 0, angle * 180 / .pi))
        }
        for i in 0..<3 {
            put(.torso, .orange, .block(0.026, 0.15, 0.03, corner: 0.006, edge: 0.004), -0.4 + 0.052 * Float(i), -0.99, 0.468 + 0.028 * Float(i),
                turned: V3(0, -34 + 4 * Float(i), -9), both: true)
        }
        put(.torso, .steel, .block(0.43, 0.35, 0.12, corner: 0.07, edge: 0.025), 0, -0.86, -0.55)

        // Arms
        put(.armL, .metal, .dome(0.24, 0.21, 0.24), -0.73, -0.6, 0, both: true)
        put(.armL, .silver, .dome(0.29, 0.27, 0.285, from: 4), -0.77, -0.655, 0, turned: V3(0, 0, 14), both: true)
        put(.armL, .black, .drum(top: 0.1, bottom: 0.1, height: 0.1, edge: 0.01), -0.79, -0.64, 0.2, turned: V3(90, 0, 0), both: true)
        put(.armL, .light, .ring(0.075, 0.017), -0.79, -0.64, 0.254, turned: V3(90, 0, 0), both: true)
        put(.armL, .black, .drum(top: 0.095, bottom: 0.095, height: 0.24, edge: 0.01), -0.81, -0.83, 0, both: true)
        put(.armL, .silver, .drum(top: 0.18, bottom: 0.185, height: 0.2, edge: 0.03), -0.81, -0.85, 0, both: true)
        put(.armL, .black, .drum(top: 0.19, bottom: 0.19, height: 0.022, edge: 0.003), -0.81, -0.85, 0, both: true)
        put(.armL, .metal, .dome(0.14, 0.12, 0.14), -0.81, -1, 0, both: true)
        put(.foreL, .black, .drum(top: 0.175, bottom: 0.19, height: 0.04, edge: 0.004), -0.81, -1.08, 0, both: true)
        put(.foreL, .silver, .drum(top: 0.195, bottom: 0.18, height: 0.24, edge: 0.035), -0.81, -1.2, 0, both: true)
        put(.foreL, .black, .drum(top: 0.14, bottom: 0.13, height: 0.06, edge: 0.006), -0.81, -1.34, 0, both: true)
        put(.foreL, .metal, .block(0.27, 0.19, 0.25, corner: 0.07, edge: 0.05), -0.81, -1.43, 0.01, both: true)
        put(.foreL, .silver, .block(0.04, 0.15, 0.21, corner: 0.015, edge: 0.012), -0.95, -1.41, 0.01, both: true)
        for x: Float in [-0.905, -0.81, -0.715] {
            put(.foreL, .black, .dome(0.043, 0.085, 0.045), x, -1.55, 0.05, both: true)
            put(.foreL, .metal, .dome(0.04, 0.058, 0.046), x, -1.63, 0.095, turned: V3(-25, 0, 0), both: true)
        }
        put(.foreL, .black, .dome(0.043, 0.085, 0.045), -0.655, -1.48, 0.12, turned: V3(0, 0, 22), both: true)

        // Legs
        put(.legL, .black, .drum(top: 0.13, bottom: 0.12, height: 0.24, edge: 0.01), -0.38, -1.42, 0, both: true)
        put(.legL, .metal, .dome(0.165, 0.155, 0.17), -0.38, -1.57, 0.02, both: true)
        put(.legL, .steel, .drum(top: 0.115, bottom: 0.125, height: 0.08, edge: 0.012), -0.54, -1.56, 0.02, turned: side, both: true)
        put(.legL, .light, .ring(0.075, 0.016), -0.583, -1.56, 0.02, turned: side, both: true)
        put(.legL, .silver, .drum(top: 0.13, bottom: 0.215, height: 0.32, edge: 0.012), -0.38, -1.8, 0.01, both: true)
        put(.legL, .steel, .block(0.2, 0.2, 0.05, corner: 0.04, edge: 0.015), -0.38, -1.77, 0.185, turned: V3(-15, 0, 0), both: true)
        put(.legL, .black, .block(0.1, 0.07, 0.03, corner: 0.012, edge: 0.006), -0.38, -1.77, 0.215, turned: V3(-15, 0, 0), both: true)
        put(.legL, .silver, .block(0.4, 0.5, 0.14, corner: 0.15, edge: 0.05), -0.38, -1.98, 0.1, turned: flat, both: true)
        put(.legL, .metal, .block(0.5, 0.72, 0.2, corner: 0.17, edge: 0.05), -0.38, -2.09, 0.1, turned: flat, both: true)
        put(.legL, .black, .block(0.53, 0.76, 0.05, corner: 0.18, edge: 0.012), -0.38, -2.205, 0.1, turned: flat, both: true)
        put(.legL, .light, .block(0.24, 0.045, 0.03, corner: 0.02, edge: 0.01), -0.38, -2.1, 0.458, both: true)
        put(.legL, .orange, .block(0.28, 0.024, 0.03, corner: 0.01, edge: 0.006), -0.38, -2.02, 0.35, both: true)

        // The laptop he types on, on a little desk
        put(.desk, .steel, .block(2.1, 0.86, 0.06, corner: 0.08, edge: 0.02), 0, -1.12, 1.12, turned: flat)
        put(.desk, .light, .block(1.8, 0.02, 0.02, corner: 0.008, edge: 0.004), 0, -1.12, 1.552)
        put(.desk, .black, .drum(top: 0.06, bottom: 0.06, height: 1.04, edge: 0.01), -0.9, -1.67, 1.12, both: true)
        put(.desk, .steel, .drum(top: 0.16, bottom: 0.2, height: 0.05, edge: 0.012), -0.9, -2.2, 1.12, both: true)
        put(.desk, .silver, .block(1.0, 0.62, 0.045, corner: 0.05, edge: 0.014), 0, -1.065, 1.06, turned: flat)
        put(.desk, .black, .block(0.88, 0.34, 0.012, corner: 0.02, edge: 0.004), 0, -1.04, 0.98, turned: flat)
        for row in 0..<4 {
            for key in 0..<9 {
                put(.desk, .steel, .block(0.075, 0.06, 0.012, corner: 0.01, edge: 0.004),
                    -0.38 + 0.095 * Float(key), -1.031, 0.86 + 0.08 * Float(row), turned: flat)
            }
        }
        put(.desk, .silver, .block(1.0, 0.64, 0.035, corner: 0.05, edge: 0.012), 0, -0.75, 1.47, turned: V3(17, 0, 0))
        put(.desk, .light, .block(0.9, 0.54, 0.008, corner: 0.03, edge: 0.002), 0, -0.755, 1.449, turned: V3(17, 0, 0))
        put(.desk, .reactor, .ring(0.075, 0.016), 0, -0.745, 1.492, turned: V3(107, 0, 0))

        // The phone he jumps into
        put(.phone, .silver, .block(1.08, 2.14, 0.1, corner: 0.2, edge: 0.03), 0, 0, 0)
        put(.phone, .black, .block(1.03, 2.09, 0.1, corner: 0.18, edge: 0.012), 0, 0, 0.001)
        put(.phone, .steel, .block(0.02, 0.22, 0.05, corner: 0.008, edge: 0.004), 0.545, 0.3, 0)
        return found.keys.sorted().compactMap { found[$0] }
    }()
}
