import Foundation

typealias V3 = SIMD3<Float>

/// Simple solid shapes, made from numbers. Nothing here needs iOS, so the robot can be checked on the PC as well.
struct Mesh {
    var points: [V3] = []
    var normals: [V3] = []
    var triangles: [Int32] = []

    mutating func add(_ other: Mesh) {
        let first = Int32(points.count)
        points += other.points
        normals += other.normals
        triangles += other.triangles.map { $0 + first }
    }

    /// Turned (degrees), then moved, then flipped left to right if asked.
    func placed(at place: V3, turned degrees: V3, mirrored: Bool) -> Mesh {
        let turn = Turn(degrees * (.pi / 180))
        let flip: Float = mirrored ? -1 : 1
        var mesh = Mesh()
        mesh.points = points.map { let p = turn.apply($0) + place; return V3(p.x * flip, p.y, p.z) }
        mesh.normals = normals.map { let n = turn.apply($0); return V3(n.x * flip, n.y, n.z) }
        mesh.triangles = triangles
        if mirrored {
            for i in stride(from: 0, to: triangles.count, by: 3) { mesh.triangles.swapAt(i + 1, i + 2) }
        }
        return mesh
    }

    /// A shape turned on a lathe: `profile` runs from the bottom to the top as (distance from the middle, height).
    static func lathe(_ profile: [SIMD2<Float>]) -> Mesh {
        var mesh = Mesh()
        let widest = profile.map(\.x).max() ?? 0
        let around = widest < 0.06 ? 14 : widest < 0.2 ? 24 : 40
        let steps = (1..<profile.count).map { profile[$0] - profile[$0 - 1] }
        let flat = steps.map { step -> SIMD2<Float> in
            let length = max((step.x * step.x + step.y * step.y).squareRoot(), 1e-6)
            return SIMD2(step.y / length, -step.x / length)
        }
        func soft(_ a: Int, _ b: Int) -> SIMD2<Float> {         // round where the bend is small, crisp where it is sharp
            guard flat.indices.contains(b) else { return flat[a] }
            let (m, n) = (flat[a], flat[b])
            return m.x * n.x + m.y * n.y > 0.75 ? (m + n) / 2 : m
        }
        for s in steps.indices {
            let first = Int32(mesh.points.count)
            for (point, normal) in [(profile[s], soft(s, s - 1)), (profile[s + 1], soft(s, s + 1))] {
                let length = max((normal.x * normal.x + normal.y * normal.y).squareRoot(), 1e-6)
                for i in 0...around {
                    let angle = Float(i) / Float(around) * 2 * .pi
                    mesh.points.append(V3(point.x * sin(angle), point.y, point.x * cos(angle)))
                    mesh.normals.append(V3(normal.x / length * sin(angle), normal.y / length, normal.x / length * cos(angle)))
                }
            }
            for i in 0..<Int32(around) {
                let (a, b) = (first + i, first + i + Int32(around) + 1)
                mesh.triangles += [a, a + 1, b + 1, a, b + 1, b]
            }
        }
        return mesh
    }

    /// A box with rounded corners (seen from the front) and softened edges.
    static func block(_ width: Float, _ height: Float, _ depth: Float, corner: Float, edge: Float) -> Mesh {
        let perCorner = corner < 0.06 ? 3 : 8, perEdge = edge < 0.02 ? 1 : edge < 0.06 ? 3 : 6
        let around = Int32((perCorner + 1) * 4)
        var mesh = Mesh()
        func ring(inset: Float, z: Float, out: Float, front: Float) {
            let (x, y, r) = (width / 2 - inset, height / 2 - inset, max(corner - inset, 0))
            for quarter in 0..<4 {
                let (sx, sy): (Float, Float) = (quarter == 0 || quarter == 3 ? 1 : -1, quarter < 2 ? 1 : -1)
                for i in 0...perCorner {
                    let angle = (Float(quarter) + Float(i) / Float(perCorner)) * .pi / 2
                    mesh.points.append(V3(sx * (x - r) + r * cos(angle), sy * (y - r) + r * sin(angle), z))
                    mesh.normals.append(V3(out * cos(angle), out * sin(angle), front))
                }
            }
        }
        for side: Float in [1, -1] {
            for i in 0...perEdge {
                let step = side > 0 ? i : perEdge - i
                let angle = Float(step) / Float(perEdge) * .pi / 2
                ring(inset: edge * (1 - sin(angle)), z: side * (depth / 2 - edge * (1 - cos(angle))), out: sin(angle), front: side * cos(angle))
            }
        }
        let rings = Int32(2 * (perEdge + 1))
        for r in 0..<(rings - 1) {
            for i in 0..<around {
                let (a, b, next) = (r * around + i, (r + 1) * around + i, (i + 1) % around - i)
                mesh.triangles += [a, b, b + next, a, b + next, a + next]
            }
        }
        for (ringStart, side) in [(Int32(0), Float(1)), ((rings - 1) * around, Float(-1))] {
            let middle = Int32(mesh.points.count)
            mesh.points.append(V3(0, 0, side * depth / 2))
            mesh.normals.append(V3(0, 0, side))
            for i in 0..<around {
                let (a, b) = (ringStart + i, ringStart + (i + 1) % around)
                mesh.triangles += side > 0 ? [middle, a, b] : [middle, b, a]
            }
        }
        return mesh
    }

    /// A band of an egg shape between two heights, in degrees: -90 to 90 is the whole thing.
    static func dome(_ x: Float, _ y: Float, _ z: Float, from low: Float = -90, to high: Float = 90) -> Mesh {
        let steps = max(4, Int((high - low) / 9))
        var mesh = lathe((0...steps).map { i in
            let angle = (low + (high - low) * Float(i) / Float(steps)) * .pi / 180
            return SIMD2(max(cos(angle), 0), sin(angle))
        })
        for i in mesh.points.indices {
            mesh.points[i] *= V3(x, y, z)
            let n = mesh.normals[i] / V3(x, y, z)
            mesh.normals[i] = n / max((n * n).sum().squareRoot(), 1e-6)
        }
        return mesh
    }

    /// A round block standing on its end; `top` and `bottom` are how wide it is there.
    static func drum(top: Float, bottom: Float, height: Float, edge: Float) -> Mesh {
        let h = height / 2
        return lathe([SIMD2(0, -h), SIMD2(bottom - edge, -h), SIMD2(bottom, -h + edge),
                      SIMD2(top, h - edge), SIMD2(top - edge, h), SIMD2(0, h)])
    }

    static func ring(_ radius: Float, _ thickness: Float) -> Mesh {
        lathe((0...12).map { i in
            let angle = Float(i) / 12 * 2 * .pi - .pi / 2
            return SIMD2(radius + thickness * cos(angle), thickness * sin(angle))
        })
    }
}

/// Turning around z, then y, then x: the order SceneKit uses.
struct Turn {
    private let x: V3, y: V3, z: V3

    init(_ angles: V3) {
        let (sx, cx, sy, cy, sz, cz) = (sin(angles.x), cos(angles.x), sin(angles.y), cos(angles.y), sin(angles.z), cos(angles.z))
        x = V3(cy * cz, cx * sz + sx * sy * cz, sx * sz - cx * sy * cz)
        y = V3(-cy * sz, cx * cz - sx * sy * sz, sx * cz + cx * sy * sz)
        z = V3(sy, -sx * cy, cx * cy)
    }

    func apply(_ v: V3) -> V3 { x * v.x + y * v.y + z * v.z }
}
