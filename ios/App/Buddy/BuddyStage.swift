import Metal
import SceneKit
import UIKit
import UIKit.UIGestureRecognizerSubclass

/// Puts the robot on screen: his shapes, his lights and his face, moved along by BuddyLife.
@MainActor
final class BuddyStage: NSObject, UIGestureRecognizerDelegate {
    typealias Joint = BuddyParts.Joint

    /// How much taller the picture is than the space he stands in: room above and below for the jump.
    static let room: CGFloat = 1.4

    let view = StageView()
    let life = BuddyLife()

    var isActive = false {
        didSet {
            guard isActive != oldValue else { return }
            link?.isPaused = !isActive
            last = 0
        }
    }
    var text = "" { didSet { if text != oldValue, life.isTyping { life.pressedKey() } } }
    /// Words he has just been given to say: his mouth moves for about as long as it takes to read them.
    var saying = "" {
        didSet { if saying != oldValue, !saying.isEmpty { talksUntil = CACurrentMediaTime() + min(5, 0.8 + 0.045 * Double(saying.count)) } }
    }

    private var link: CADisplayLink?
    private var last: CFTimeInterval = 0
    private var talksUntil: CFTimeInterval = 0
    private var nodes: [Joint: SCNNode] = [:]
    private let light = BuddyStage.plain(), reactor = BuddyStage.plain()
    private let face = LivePicture(BuddyLife.faceSize), phone = LivePicture(BuddyLife.phoneSize, scale: 2)
    private let rim = SCNLight()
    private var glows: [(node: SCNNode, strength: Double, beats: Bool)] = []
    private var rings: [(node: SCNNode, speed: Float, strength: Double)] = []
    private var dots: [SCNNode] = []
    private var puffs: [SCNNode] = []
    private var signs: [BuddyLife.Puff.Kind: UIImage] = [:]
    private let shadow = SCNNode(), splash = SCNNode(), flash = SCNNode()
    private let watcher = FingerWatcher()

    override init() {
        super.init()
        view.backgroundColor = .clear
        view.isOpaque = false
        view.antialiasingMode = .multisampling4X
        view.preferredFramesPerSecond = 60
        view.isAccessibilityElement = true
        view.accessibilityLabel = "Jarvis the robot"
        view.scene = makeScene()
        let tap = UITapGestureRecognizer(target: self, action: #selector(tapped))
        let pan = UIPanGestureRecognizer(target: self, action: #selector(panned))
        pan.delegate = self
        view.addGestureRecognizer(tap)
        view.addGestureRecognizer(pan)
        watcher.delegate = self
        watcher.seen = { [weak self] place in self?.look(at: place) }
        view.movedToWindow = { [weak self] window in
            guard let self else { return }
            watcher.view?.removeGestureRecognizer(watcher)
            window?.addGestureRecognizer(watcher)
        }
        show()
        let link = CADisplayLink(target: self, selector: #selector(tick))
        link.isPaused = true
        link.add(to: .main, forMode: .common)
        self.link = link
    }

    func close() {
        link?.invalidate()
        watcher.view?.removeGestureRecognizer(watcher)
    }

    @objc private func tick(_ link: CADisplayLink) {
        let elapsed = last == 0 ? 1.0 / 30 : link.timestamp - last
        let isMoving = life.spot != .outside && life.spot != .inside
        guard isMoving || last == 0 || elapsed > 1.0 / 32 else { return }       // about 30 pictures a second; 60 for the jump
        last = link.timestamp
        life.talking = CACurrentMediaTime() < talksUntil ? 0.7 : 0
        life.step(Float(elapsed))
        show()
    }

    // MARK: Touch

    @objc private func tapped() {
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
        life.tapped()
    }

    @objc private func panned(_ pan: UIPanGestureRecognizer) {
        let moved = pan.translation(in: view)
        switch pan.state {
        case .began, .changed:
            life.drag = SIMD2(min(max(Float(moved.x) * 0.012, -3.2), 3.2), min(max(Float(moved.y) * 0.004, -0.25), 0.25))
        default: life.drag = nil
        }
    }

    /// Sideways turns him; up and down still scrolls the page.
    func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool {
        guard let pan = gesture as? UIPanGestureRecognizer else { return true }
        let speed = pan.velocity(in: view)
        return abs(speed.x) > abs(speed.y)
    }

    func gestureRecognizer(_ gesture: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        gesture === watcher
    }

    private func look(at place: CGPoint) {
        guard let window = view.window else { return }
        let eyes = view.convert(CGPoint(x: view.bounds.midX, y: view.bounds.height * (0.5 - 0.18 / Self.room)), to: window)
        life.finger = SIMD2(min(max(Float((place.x - eyes.x) / (window.bounds.width * 0.45)), -1), 1),
                            min(max(Float((place.y - eyes.y) / (window.bounds.height * 0.45)), -1), 1))
    }

    // MARK: Building him

    private func makeScene() -> SCNScene {
        let scene = SCNScene()
        scene.background.contents = UIColor.clear
        scene.lightingEnvironment.contents = Self.studio
        scene.lightingEnvironment.intensity = 1.25
        for joint in Joint.allCases {                       // parents come first in the list
            let node = SCNNode()
            node.simdPosition = joint.place - (joint.parent?.place ?? V3(0, 0, 0))
            nodes[joint] = node
            (joint.parent.flatMap { nodes[$0] } ?? scene.rootNode).addChildNode(node)
        }
        var paints: [BuddyParts.Paint: SCNMaterial] = [.light: light, .reactor: reactor]
        for piece in BuddyParts.pieces {
            let material = paints[piece.paint] ?? Self.metal(piece.paint)
            paints[piece.paint] = material
            let geometry = SCNGeometry(sources: [SCNGeometrySource(vertices: piece.mesh.points.map { SCNVector3($0) }),
                                                 SCNGeometrySource(normals: piece.mesh.normals.map { SCNVector3($0) })],
                                       elements: [SCNGeometryElement(indices: piece.mesh.triangles, primitiveType: .triangles)])
            geometry.materials = [material]
            nodes[piece.joint]?.addChildNode(SCNNode(geometry: geometry))
        }
        func put(_ node: SCNNode, on joint: Joint, _ place: V3) {
            node.simdPosition = place - joint.place
            nodes[joint]?.addChildNode(node)
        }

        put(Self.sheet(BuddyParts.screen.size, face.material, corner: 0.2), on: .head, BuddyParts.screen.place)
        let name = Self.sheet(BuddyParts.name.size, Self.plain(Self.nameplate))
        name.eulerAngles.x = BuddyParts.name.tilt * .pi / 180
        put(name, on: .torso, BuddyParts.name.place)
        put(Self.sheet(BuddyParts.phoneScreen.size, phone.material, corner: 0.15), on: .phone, V3(0, 0, BuddyParts.phoneScreen.depth + 0.002))

        // Soft light around the bulb and the reactor
        for (joint, place, size, strength, beats) in [(Joint.antenna, BuddyParts.bulb, Float(0.75), 0.6, false), (.torso, BuddyParts.chest, 0.9, 0.5, true)] {
            let glow = Self.sheet(SIMD2(size, size), Self.shining(Self.softLight))
            glow.constraints = [SCNBillboardConstraint()]
            put(glow, on: joint, place)
            glows.append((glow, strength, beats))
        }
        // The rings that turn behind him
        for (i, strength) in [0.9, 0.62, 0.62].enumerated() {
            let ring = Self.sheet(SIMD2(5.3, 5.3), Self.shining(Self.picture(512, 512, scale: 2) { cg in
                BuddyLife.rings[i].forEach { $0.draw(in: cg) }
            }))
            ring.simdPosition = V3(0, 0.2, -2.2 - 0.1 * Float(i))
            scene.rootNode.addChildNode(ring)
            rings.append((ring, [0, -0.07, 0.16][i], strength))
        }
        for _ in 0..<3 {
            let dot = SCNNode(geometry: SCNSphere(radius: 0.06))
            dot.geometry?.materials = [light]
            nodes[.head]?.addChildNode(dot)
            dots.append(dot)
        }
        for _ in 0..<12 {
            let puff = Self.sheet(SIMD2(1, 1), Self.plain())
            puff.geometry?.firstMaterial?.writesToDepthBuffer = false
            puff.constraints = [SCNBillboardConstraint()]
            puff.isHidden = true
            scene.rootNode.addChildNode(puff)
            puffs.append(puff)
        }
        for kind in BuddyLife.Puff.Kind.allCases {
            signs[kind] = Self.picture(64, 64, scale: 2) { cg in BuddyLife.sign(kind).forEach { $0.draw(in: cg) } }
        }

        shadow.geometry = Self.sheet(SIMD2(2.7, 2.7), Self.plain(Self.softShadow)).geometry
        shadow.geometry?.firstMaterial?.writesToDepthBuffer = false
        shadow.eulerAngles.x = -.pi / 2
        shadow.simdPosition = V3(0, BuddyParts.floor - 0.01, 0.1)
        scene.rootNode.addChildNode(shadow)
        splash.geometry = Self.sheet(SIMD2(1, 1), Self.shining(Self.picture(256, 256) { cg in
            Ink(steps: [.oval(128, 128, 116, 116)], width: 14, glow: 8).draw(in: cg)
        })).geometry
        splash.eulerAngles.x = -1.05
        splash.simdPosition = V3(0, -1.7, 1.1)
        flash.geometry = Self.sheet(SIMD2(2.8, 2.8), Self.shining(Self.softLight)).geometry
        flash.simdPosition = V3(0, -1.6, 1.2)
        for node in [splash, flash] { scene.rootNode.addChildNode(node) }

        func shine(_ light: SCNLight, _ kind: SCNLight.LightType, _ color: Int, _ strength: CGFloat, from place: V3) {
            light.type = kind
            light.color = UIColor(Tint(color))
            light.intensity = strength
            let node = SCNNode()
            node.light = light
            node.simdPosition = place
            node.look(at: SCNVector3Zero)
            scene.rootNode.addChildNode(node)
        }
        shine(SCNLight(), .ambient, 0xCFE2FF, 130, from: V3(0, 5, 0.1))
        shine(SCNLight(), .directional, 0xFFFFFF, 720, from: V3(-2.5, 3.5, 4))
        shine(SCNLight(), .directional, 0xFFD1A5, 560, from: V3(-4, 2, -3))
        shine(rim, .directional, 0x5CE1E6, 520, from: V3(3, 1.5, -2.4))

        let eye = SCNNode()
        let camera = SCNCamera()
        camera.fieldOfView = 2 * atan(tan(15.5 * .pi / 180) * Self.room) * 180 / .pi
        camera.zNear = 0.1
        camera.zFar = 50
        eye.camera = camera
        eye.simdPosition = V3(0, 0.05, 8.72)
        eye.look(at: SCNVector3(0, -0.2, 0))
        scene.rootNode.addChildNode(eye)
        view.pointOfView = eye
        return scene
    }

    // MARK: Showing one moment

    private func show() {
        SCNTransaction.begin()
        SCNTransaction.animationDuration = 0
        defer { SCNTransaction.commit() }

        for joint in Joint.allCases {
            guard let node = nodes[joint] else { continue }
            let pose = life.joints[joint] ?? BuddyLife.JointPose()
            node.simdPosition = joint.place - (joint.parent?.place ?? V3(0, 0, 0)) + pose.move
            node.simdEulerAngles = pose.turn
            node.simdScale = pose.scale
        }
        nodes[.body]?.isHidden = !life.isRobotOut
        nodes[.desk]?.isHidden = !life.isDeskOut
        nodes[.phone]?.isHidden = !life.isPhoneOut

        let glow = life.glow
        light.diffuse.contents = UIColor(glow.dimmed(life.lights))
        reactor.diffuse.contents = UIColor(glow.dimmed(life.reactor))
        rim.color = UIColor(glow)
        for (node, strength, beats) in glows {
            node.geometry?.firstMaterial?.multiply.contents = UIColor(glow)
            node.opacity = strength * (beats ? life.reactor : life.lights)
        }
        for (node, speed, strength) in rings {
            node.geometry?.firstMaterial?.multiply.contents = UIColor(glow)
            node.eulerAngles.z = life.isStill ? 0 : speed * life.now
            node.opacity = strength * life.lights
        }
        if life.isRobotOut { face.draw([Self.night] + life.faceInk) }
        if life.isPhoneOut { phone.draw(life.phoneInk) }
        for (i, dot) in dots.enumerated() {
            let angle = life.dotAngle + Float(i) / 3 * 2 * .pi
            dot.simdPosition = V3(cos(angle) * 0.55, 1.55 + sin(life.now * 3 + Float(i)) * 0.05, sin(angle) * 0.55)
            dot.opacity = CGFloat(life.dots)
            dot.isHidden = life.dots < 0.02
        }
        for (i, node) in puffs.enumerated() {
            guard i < life.puffs.count else {
                node.isHidden = true
                continue
            }
            let puff = life.puffs[i]
            node.isHidden = false
            node.simdPosition = puff.place
            node.simdScale = V3(1, 1, 1) * puff.size * (0.7 + 0.5 * puff.age / puff.life)
            node.opacity = CGFloat(max(0, puff.alpha))
            node.geometry?.firstMaterial?.diffuse.contents = signs[puff.kind]
        }
        let isSplashing = life.splash > 0 && life.splash < 1
        for node in [splash, flash] {
            node.isHidden = !isSplashing
            node.opacity = CGFloat(1 - life.splash)
            node.geometry?.firstMaterial?.multiply.contents = UIColor(glow)
        }
        splash.simdScale = V3(1, 1, 1) * (0.3 + 3 * life.splash)
    }
}

// MARK: Paint and pictures, all made in code

private extension BuddyStage {
    static func metal(_ paint: BuddyParts.Paint) -> SCNMaterial {
        let (color, metal, rough): (Int, Double, Double) = switch paint {
        case .silver: (0xA69F96, 0.72, 0.38)
        case .black: (0x0B0D11, 0.4, 0.5)
        case .steel: (0x3A4C64, 0.7, 0.3)
        case .orange: (0xD57A20, 0.5, 0.4)
        default: (0x2B323D, 0.75, 0.36)
        }
        let material = SCNMaterial()
        material.lightingModel = .physicallyBased
        material.diffuse.contents = UIColor(Tint(color))
        material.metalness.contents = NSNumber(value: metal)
        material.roughness.contents = NSNumber(value: rough)
        return material
    }

    /// Shown just as it is, whatever the light.
    static func plain(_ picture: UIImage? = nil) -> SCNMaterial {
        let material = SCNMaterial()
        material.lightingModel = .constant
        material.diffuse.contents = picture
        return material
    }

    static func shining(_ picture: UIImage) -> SCNMaterial {
        let material = plain(picture)
        material.blendMode = .add
        material.writesToDepthBuffer = false
        return material
    }

    static func sheet(_ size: SIMD2<Float>, _ material: SCNMaterial, corner: CGFloat = 0) -> SCNNode {
        let plane = SCNPlane(width: CGFloat(size.x), height: CGFloat(size.y))
        plane.cornerRadius = corner
        plane.materials = [material]
        return SCNNode(geometry: plane)
    }

    static func picture(_ width: Double, _ height: Double, scale: CGFloat = 1, isOpaque: Bool = false, _ draw: (CGContext) -> Void) -> UIImage {
        let format = UIGraphicsImageRendererFormat()
        format.scale = scale
        format.opaque = isOpaque
        format.preferredRange = .standard
        return UIGraphicsImageRenderer(size: CGSize(width: width, height: height), format: format).image { draw($0.cgContext) }
    }

    static let night = Ink(steps: [.box(0, 0, BuddyLife.faceSize.width, BuddyLife.faceSize.height)],
                           fade: Ink.Fade(stops: [(0, Tint(0x050D16), 1), (1, Tint(0x08141F), 1)], from: (0, 0), to: (0, BuddyLife.faceSize.height)))

    static func soft(_ tint: Tint, _ stops: [(Double, Double)]) -> UIImage {
        picture(128, 128) { cg in
            Ink(steps: [.box(0, 0, 128, 128)], fade: Ink.Fade(stops: stops.map { ($0.0, tint, $0.1) }, from: (64, 64), to: (128, 64), round: true)).draw(in: cg)
        }
    }
    static let softLight = soft(Tint(1, 1, 1), [(0, 0.9), (0.4, 0.25), (1, 0)])
    static let softShadow = soft(Tint(0, 0, 0), [(0, 0.6), (1, 0)])

    /// A small picture of a studio for the metal to reflect.
    static let studio = picture(256, 128, isOpaque: true) { cg in
        Ink(steps: [.box(0, 0, 256, 128)], fade: Ink.Fade(stops: [(0, Tint(0x9FB8D8), 1), (0.5, Tint(0x3A4A5E), 1), (1, Tint(0x0C1118), 1)],
                                                        from: (0, 0), to: (0, 128))).draw(in: cg)
        Ink(steps: [.box(30, 18, 60, 22)], alpha: 0.9).draw(in: cg)
        Ink(steps: [.box(170, 30, 40, 16)], tint: Tint(0xBEDCFF), alpha: 0.7).draw(in: cg)
        Ink(steps: [.box(110, 52, 34, 10)], tint: Tint(0xFFD6AA), alpha: 0.5).draw(in: cg)
    }

    static let nameplate = picture(256, 64, scale: 2) { _ in
        let words = NSAttributedString(string: "JARVIS", attributes: [.font: UIFont.systemFont(ofSize: 44, weight: .heavy), .kern: 5,
                                                                      .foregroundColor: UIColor(Tint(0xDBD9D1))])
        let size = words.size()
        words.draw(at: CGPoint(x: 128 - size.width / 2, y: 32 - size.height / 2))
    }
}

/// A picture that is drawn again and again, straight into the graphics chip's memory. Two take turns, so the one being
/// shown is never the one being drawn.
@MainActor
private final class LivePicture {
    let material = SCNMaterial()
    private let context: CGContext?
    private var textures: [MTLTexture] = []

    init(_ size: (width: Double, height: Double), scale: Double = 1) {
        let (width, height) = (Int(size.width * scale), Int(size.height * scale))
        context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
                            space: CGColorSpace(name: CGColorSpace.sRGB) ?? CGColorSpaceCreateDeviceRGB(),
                            bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
        context?.translateBy(x: 0, y: Double(height))           // measured from the top, like everything else here
        context?.scaleBy(x: scale, y: -scale)
        let kind = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .bgra8Unorm_srgb, width: width, height: height, mipmapped: false)
        if let chip = MTLCreateSystemDefaultDevice() { textures = (0..<2).compactMap { _ in chip.makeTexture(descriptor: kind) } }
        material.lightingModel = .constant
    }

    func draw(_ ink: [Ink]) {
        guard let context, textures.count == 2 else { return }
        ink.forEach { $0.draw(in: context) }
        guard let pixels = context.data else { return }
        textures.swapAt(0, 1)
        textures[0].replace(region: MTLRegionMake2D(0, 0, context.width, context.height), mipmapLevel: 0,
                            withBytes: pixels, bytesPerRow: context.bytesPerRow)
        material.diffuse.contents = textures[0]
    }
}

final class StageView: SCNView {
    var movedToWindow: ((UIWindow?) -> Void)?

    override func didMoveToWindow() {
        super.didMoveToWindow()
        movedToWindow?(window)
    }
}

/// Only watches where a finger is, so he can look at it. Every touch still goes where it was going.
private final class FingerWatcher: UIGestureRecognizer {
    var seen: ((CGPoint) -> Void)?

    init() {
        super.init(target: nil, action: nil)
        cancelsTouchesInView = false
        delaysTouchesEnded = false
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) { tell(touches) }
    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent) { tell(touches) }
    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent) { state = .failed }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent) { state = .failed }

    private func tell(_ touches: Set<UITouch>) {
        if let touch = touches.first { seen?(touch.location(in: nil)) }
    }
}
