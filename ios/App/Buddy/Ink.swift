import Foundation

struct Tint: Equatable {
    var r: Double, g: Double, b: Double
    init(_ r: Double, _ g: Double, _ b: Double) { (self.r, self.g, self.b) = (r, g, b) }
    init(_ hex: Int) { self.init(Double(hex >> 16 & 255) / 255, Double(hex >> 8 & 255) / 255, Double(hex & 255) / 255) }

    func dimmed(_ light: Double) -> Tint { Tint(r * light, g * light, b * light) }

    func mixed(with other: Tint, _ amount: Double) -> Tint {
        Tint(r + (other.r - r) * amount, g + (other.g - g) * amount, b + (other.b - b) * amount)
    }
}

/// One drawn mark: an outline to fill, or a line when it has a width. The robot's face and the city are lists of these.
struct Ink {
    enum Step {
        case move(Double, Double), line(Double, Double)
        case quad(Double, Double, Double, Double)                       // bend x, bend y, x, y
        case curve(Double, Double, Double, Double, Double, Double)
        case oval(Double, Double, Double, Double)                       // middle x, middle y, half width, half height
        case box(Double, Double, Double, Double)                        // left, top, width, height
        case tile(Double, Double, Double, Double, Double)               // the same with round corners: radius
        case arc(Double, Double, Double, Double, Double)                // middle x, middle y, radius, from, to
        case close
    }
    /// Fades from the top of the mark down (`round` false), or from its middle out, through these colours.
    struct Fade {
        var stops: [(at: Double, tint: Tint, alpha: Double)]
        var from: (x: Double, y: Double)
        var to: (x: Double, y: Double)
        var round = false
    }

    var steps: [Step]
    var tint = Tint(1, 1, 1)
    var alpha = 1.0
    var width: Double?
    var glow = 0.0
    var fade: Fade?

    /// The same mark, smaller or larger and somewhere else.
    func placed(_ x: Double, _ y: Double, scale: Double) -> Ink {
        var ink = self
        ink.steps = steps.map { step in
            switch step {
            case let .move(a, b): .move(x + a * scale, y + b * scale)
            case let .line(a, b): .line(x + a * scale, y + b * scale)
            case let .quad(a, b, c, d): .quad(x + a * scale, y + b * scale, x + c * scale, y + d * scale)
            case let .curve(a, b, c, d, e, f):
                .curve(x + a * scale, y + b * scale, x + c * scale, y + d * scale, x + e * scale, y + f * scale)
            case let .oval(a, b, c, d): .oval(x + a * scale, y + b * scale, c * scale, d * scale)
            case let .box(a, b, c, d): .box(x + a * scale, y + b * scale, c * scale, d * scale)
            case let .tile(a, b, c, d, e): .tile(x + a * scale, y + b * scale, c * scale, d * scale, e * scale)
            case let .arc(a, b, c, d, e): .arc(x + a * scale, y + b * scale, c * scale, d, e)
            case .close: .close
            }
        }
        ink.width = width.map { $0 * scale }
        ink.glow = glow * scale
        return ink
    }
}
