import Foundation

/// The robot's life, moment by moment. Only numbers: BuddyView shows them.
final class BuddyLife {
    typealias Joint = BuddyParts.Joint

    struct JointPose {
        var turn = V3(0, 0, 0)          // radians
        var move = V3(0, 0, 0)
        var scale = V3(1, 1, 1)
    }

    /// Little signs that float around him.
    struct Puff {
        enum Kind: String, CaseIterable { case heart, spark, drop, z, question, exclaim }
        var kind: Kind
        var place: V3
        var drift: SIMD2<Float>
        var life: Float
        var size: Float
        var age: Float = 0
        var alpha: Float { sin(.pi * min(1, age / life * 1.05)) * 0.95 }
    }

    /// Standing in front of you, or in the phone, moving things around.
    enum Spot: Equatable { case outside, divingIn(Float), inside, climbingOut(Float) }
    static let diveTime: Float = 1.45
    private static let climbTime: Float = 0.95

    // MARK: What he is told

    var mood = BuddyMood.neutral { didSet { if mood != oldValue { quietSince = now } } }
    /// 0 to 1: how loud he is talking.
    var talking: Float = 0
    /// You are writing to him: he pulls up a laptop and writes along.
    var isTyping = false { didSet { if isTyping != oldValue { quietSince = now } } }
    /// Where a finger is, from -1 to 1 each way.
    var finger: SIMD2<Float>? { didSet { if finger != nil { (fingerAt, quietSince) = (now, now) } } }
    /// Turned by hand.
    var drag: SIMD2<Float>?
    /// Reduce Motion is on.
    var isStill = false
    /// Off, his lights burn low.
    var isPowered = true

    func pressedKey() {
        (keyAt, quietSince) = (now, now)
        usesLeftHand.toggle()
    }

    func tapped() {
        quietSince = now
        guard !isStill, spot == .outside, !isTyping else { return }
        let isTwirl = Bool.random()
        act = (isTwirl ? .twirl : .wave, 0)
        kick = 3
        if isTwirl { spin = 12 }
        for x: Float in [-0.5, 0.1, 0.6] {
            puffs.append(Puff(kind: .heart, place: V3(x, 1.5, 0.6), drift: SIMD2(x * 0.2, 0.7), life: 1.5, size: 0.3))
        }
    }

    /// Into the phone, or back out of it. Without `animated` he is simply there.
    func go(inside: Bool, animated: Bool = true) {
        switch (inside, spot) {
        case (true, .outside), (true, .climbingOut): spot = animated && !isStill ? .divingIn(0) : .inside
        case (false, .inside), (false, .divingIn): spot = animated && !isStill ? .climbingOut(0) : .outside
        default: return
        }
        (act, spin, spun, quietSince) = (nil, 0, 0, now)
    }

    // MARK: What he shows

    private(set) var spot = Spot.outside
    private(set) var joints: [Joint: JointPose] = [:]
    private(set) var face = Dials<BuddyLook>(BuddyLook.resting)
    private(set) var glow = BuddyMood.neutral.glow
    private(set) var lights = 1.0
    private(set) var reactor = 1.0
    private(set) var dots: Float = 0
    private(set) var dotAngle: Float = 0
    private(set) var blink: Float = 1
    private(set) var mouthOpen: Float = 0
    private(set) var tear: Float = 0
    private(set) var puffs: [Puff] = []
    /// 0 to 1: the ring of light that spreads as he goes through the glass.
    private(set) var splash: Float = 0
    private(set) var isDeskOut = false
    var isPhoneOut: Bool { spot != .outside }
    var isRobotOut: Bool {
        switch spot {
        case .outside: true
        case .inside: false
        case .divingIn(let time): time < 1.08
        case .climbingOut(let time): time > 0.2
        }
    }

    private(set) var now: Float = 0
    private var faceGoal = Dials<BuddyLook>(BuddyLook.resting)
    private var stance = Dials<BuddyStance>(BuddyStance.resting)
    private var stanceGoal = Dials<BuddyStance>(BuddyStance.resting)
    private var shown = BuddyMood.neutral
    private var eyes = SIMD2<Float>(0, 0), glance = SIMD2<Float>(0, 0), hand = SIMD2<Float>(0, 0)
    private var nextGlance: Float = 0, nextBlink: Float = 2.5, blinkTime: Float = -1, blinksTwice = false
    private enum Act: CaseIterable { case hop, wave, tilt, twirl }
    private var nextAct: Float = 7, act: (kind: Act, time: Float)? = (.wave, 0)      // he says hello
    private var kick: Float = 0, spin: Float = 0, spun: Float = 0
    private var antenna: Float = 0, antennaSpeed: Float = 0, lastHeight: Float = 0
    private var fingerAt: Float = -99, quietSince: Float = 0, nextPuff: Float = 0, smile: Float = 1
    private var desk: Float = 0, keyAt: Float = -99, usesLeftHand = false
    private var nudge = SIMD2<Float>(0, 0), nextNudge: Float = 0

    static func glide(_ from: Float, _ to: Float, _ speed: Float, _ dt: Float) -> Float { from + (to - from) * (1 - exp(-speed * dt)) }
    private static func part(_ time: Float, _ from: Float, _ to: Float) -> Float { min(max((time - from) / (to - from), 0), 1) }
    private static func soft(_ u: Float) -> Float { u * u * (3 - 2 * u) }
    private static func mix(_ a: V3, _ b: V3, _ u: Float) -> V3 { a + (b - a) * u }

    // MARK: One moment

    func step(_ elapsed: Float) {
        let dt = min(0.1, max(0, elapsed))
        now += dt
        let motion: Float = isStill ? 0 : 1
        let isCalm = mood == .neutral || mood == .content
        show(isCalm && now - quietSince > 90 && !isTyping && spot == .outside ? .sleepy : mood)
        if isStill { (act, spin, spun, kick) = (nil, 0, 0, 0) }

        moveEyes(dt)
        face.glide(to: faceGoal, 9, dt)
        stance.glide(to: stanceGoal, 6, dt)
        (face[.x], face[.y]) = (eyes.x, eyes.y)
        if shown == .neutral {                                  // his resting smile, with open eyes now and then
            let open = now - fingerAt < 3 || isTyping || (!isStill && now.truncatingRemainder(dividingBy: 6.4) > 4.9)
            smile = Self.glide(smile, open ? 0 : 1, 11, dt)
            (faceGoal[.arcL], faceGoal[.arcR]) = (smile, smile)
            (faceGoal[.curve], faceGoal[.mouth]) = (0.45 + 0.52 * smile, 38 + smile * 6)
        }
        glow = glow.mixed(with: shown.glow, Double(1 - exp(-8 * dt)))
        blinkEyes(dt)
        mouthOpen = Self.glide(mouthOpen, talking > 0 ? min(1, talking * (0.6 + 0.4 * abs(sin(now * 11)))) : 0, 18, dt)
        if !isStill { tear = (tear + dt * 0.45).truncatingRemainder(dividingBy: 1) }
        dots = Self.glide(dots, shown == .thinking && spot == .outside && !isTyping ? 1 : 0, 6, dt)
        dotAngle += dt * 2.4 * motion
        desk = isStill ? (isTyping ? 1 : 0) : Self.glide(desk, isTyping && spot == .outside ? 1 : 0, 9, dt)
        isDeskOut = desk > 0.03
        moveBody(dt, motion)
        moveThroughGlass(dt, motion)
        shine(motion)
        floatPuffs(dt)
    }

    private func show(_ mood: BuddyMood) {
        guard mood != shown else { return }
        shown = mood
        faceGoal = Dials(BuddyLook.resting, BuddyLook.faces[mood] ?? [])
        stanceGoal = Dials(BuddyStance.resting, BuddyStance.stances[mood] ?? [])
        guard !isStill, spot == .outside else { return }
        switch mood {
        case .surprised: kick = 5.2
        case .excited: kick = 4.6
        case .happy, .love, .playful: kick = 3.2
        case .sad: kick = -1.6
        default: break
        }
    }

    private func moveEyes(_ dt: Float) {
        var goal = SIMD2<Float>(0, 0)
        if isStill {
            // looks straight at you
        } else if isTyping {                                    // along the lines on his laptop
            goal = SIMD2(0.45 * sin(now * 2.6), 0.75)
        } else if let finger, now - fingerAt < 4 {
            goal = finger
        } else if shown == .thinking {
            goal = SIMD2(-0.6 + 0.2 * sin(now * 0.9), -0.9)
        } else if shown == .curious {
            goal = SIMD2(0.5, 0)
        } else if shown == .sad || shown == .worried {
            goal = SIMD2(0.1, 0.9)
        } else if shown == .neutral {
            if now > nextGlance {
                glance = Float.random(in: 0...1) < 0.25 ? SIMD2(0, 0) : SIMD2(.random(in: -0.8...0.8), .random(in: -0.4...0.5))
                nextGlance = now + .random(in: 1.6...4.2)
            }
            goal = glance
        }
        if spot != .outside { goal = SIMD2(0.8 * sin(now * 2.1), 0.5 * sin(now * 1.3)) }     // following what he moves
        if isStill { goal = SIMD2(0, 0) }
        eyes = SIMD2(Self.glide(eyes.x, goal.x, 7, dt), Self.glide(eyes.y, goal.y, 7, dt))
    }

    private func blinkEyes(_ dt: Float) {
        guard !isStill, faceGoal[.closed] < 0.5 else {
            blink = 1
            return
        }
        if blinkTime < 0, now > nextBlink { (blinkTime, blinksTwice) = (0, Float.random(in: 0...1) < 0.18) }
        guard blinkTime >= 0 else { return }
        blinkTime += dt
        let u = blinkTime / 0.14
        blink = u < 0.5 ? 1 - u * 1.9 : min(1, 0.05 + (u - 0.5) * 1.9)
        if u >= 1 { (blink, blinkTime, nextBlink) = (1, -1, now + (blinksTwice ? 0.18 : .random(in: 2.4...6))) }
    }

    private func moveBody(_ dt: Float, _ motion: Float) {
        // Now and then he does something by himself.
        if !isStill, shown == .neutral, talking == 0, !isTyping, spot == .outside, act == nil, now > nextAct {
            let kind = Act.allCases.randomElement() ?? .hop
            act = (kind, 0)
            nextAct = now + .random(in: 9...18)
            if kind == .hop { kick = 2.6 }
            if kind == .twirl { (spin, kick) = (12, 2.2) }
        }
        var wave: Float = 0, rollMore: Float = 0
        if var doing = act {
            doing.time += dt
            let u = doing.time / (doing.kind == .wave || doing.kind == .tilt ? 1.8 : 0.8)
            if doing.kind == .wave, u < 1 { wave = sin(min(1, u * 4, (1 - u) * 4) * .pi / 2) * (1 - desk) }
            if doing.kind == .tilt, u < 1 { rollMore = sin(u * .pi) * 0.28 }
            act = u < 1 ? doing : nil
        }

        kick = Self.glide(kick, 0, 3.4, dt)
        spun += spin * dt
        spin = Self.glide(spin, 0, 2.6, dt)
        if spin < 0.4 { spun = Self.glide(spun, (spun / (2 * .pi)).rounded() * 2 * .pi, 3.5, dt) }
        hand = drag ?? SIMD2(Self.glide(hand.x, 0, 4, dt), Self.glide(hand.y, 0, 5, dt))

        let height = (stance[.hover] * 0.45 + sin(now * stance[.speed]) * stance[.bob] * 0.5 * motion + max(kick, -1) * 0.07 * motion) * (1 - 0.8 * desk)
        let flail = sin(now * 15) * stance[.flail] * motion
        let shiver = sin(now * 55) * 0.012 * stance[.shiver] * motion
        let sway = sin(now * stance[.speed] * 0.5) * 0.035 * motion

        var pose: [Joint: JointPose] = [:]
        let sideways = 0.24 + (0.62 - 0.24) * desk              // turned a little more at his desk, so you see his hands
        pose[.root] = JointPose(turn: V3(hand.y, sideways + hand.x + spun + (talking > 0 ? sin(now * 1.6) * 0.05 * motion : 0), 0))
        pose[.body] = JointPose(turn: V3(stance[.lean] + 0.05 * desk, 0, stance[.tilt] + sin(now * 0.9) * 0.015 * motion), move: V3(shiver, height, 0))
        pose[.torso] = JointPose(scale: V3(1, 1 + 0.018 * sin(now * (shown == .sleepy ? 1.1 : 1.8)) * motion, 1))
        pose[.head] = JointPose(turn: V3(stance[.pitch] + min(max(eyes.y * 0.14, -0.14), 0.16) + 0.06 * desk,
                                         min(max(eyes.x * 0.32, -0.4), 0.4) * (1 - 0.6 * desk) - 0.22 * desk, stance[.roll] + rollMore))
        // At the laptop: elbows bent, and the hands go down in turn, one press for each key you press.
        let press = max(0, 1 - (now - keyAt) / 0.16) * motion
        func arm(_ isLeft: Bool, _ turn: V3, _ fore: V3) {
            let side: Float = isLeft ? 1 : -1, hit = usesLeftHand == isLeft ? press : 0
            let drift = 0.03 * sin(now * 3.1 + side) * motion
            pose[isLeft ? .armL : .armR] = JointPose(turn: Self.mix(turn, V3(-0.62, 0, 0.1 * side), desk))
            pose[isLeft ? .foreL : .foreR] = JointPose(turn: Self.mix(fore, V3(-0.86 + drift + 0.2 * hit, 0, (0.3 + 0.12 * sin(now * 1.7 + side) * motion) * side), desk))
        }
        let ahead = -stance[.armsAhead] + stance[.droop] * 0.15
        arm(true, V3(ahead - 0.29 * wave, 0, -(stance[.armsOut] + flail) - 1.9 * wave), V3(0, 0, -wave * (0.55 + 0.4 * sin(16 * now))))
        arm(false, V3(ahead, 0, stance[.armsOut] - flail), V3(0, 0, 0))
        // His boots stay under him: the legs lean against the body.
        pose[.legL] = JointPose(turn: V3(-stance[.lean] * 0.9, 0, -stance[.tilt] * 0.9 + sway + flail * 0.15))
        pose[.legR] = JointPose(turn: V3(-stance[.lean] * 0.9, 0, -stance[.tilt] * 0.9 - sway - flail * 0.15))
        // The antenna trails behind on a spring.
        antennaSpeed += (-(height - lastHeight) * 60 - antenna * 40 - antennaSpeed * 6 + press * 1.2) * dt
        antenna += antennaSpeed * dt
        lastHeight = height
        pose[.antenna] = JointPose(turn: V3(sin(now * 1.7) * 0.05 * motion, 0, min(max(antenna, -0.5), 0.5) + sin(now * 2.2) * 0.04 * motion))
        let perk = 1 + 0.04 * sin(now * 4) * (shown == .listening ? motion : 0)
        pose[.earL] = JointPose(scale: V3(perk, perk, perk))
        pose[.earR] = pose[.earL]
        let rise = Self.soft(desk)
        pose[.desk] = JointPose(move: V3(0, -1.2 * (1 - rise), 0), scale: V3(max(rise, 0.01), max(rise, 0.01), max(rise, 0.01)))
        joints = pose
    }

    // MARK: Into the phone and out again

    /// Where the phone lies when he jumps, and where it stands while he is in it.
    private static let lying = JointPose(turn: V3(-1.05, 0, 0), move: V3(0, -1.75, 1.0), scale: V3(0.8, 0.8, 0.8))
    private static let standing = JointPose(turn: V3(0, 0.2, 0), move: V3(0, -0.45, 0.4), scale: V3(1.32, 1.32, 1.32))

    private func moveThroughGlass(_ dt: Float, _ motion: Float) {
        splash = 0
        switch spot {
        case .outside:
            return
        case .divingIn(let time):
            let t = time + dt
            leap(crouch: sin(.pi * Self.part(t, 0.05, 0.42)), jump: sin(Self.part(t, 0.34, 0.72) * .pi / 2),
                 sink: Self.part(t, 0.72, 1.1), turns: Self.part(t, 0.62, 1.1))
            var phone = Self.lying
            let grow = Self.part(t, 0, 0.3), stand = Self.soft(Self.part(t, 1.12, Self.diveTime))
            phone.scale *= max(0.01, 1 + 2.2 * (grow - 1) * (grow - 1) * (grow - 1) + 1.2 * (grow - 1) * (grow - 1))     // pops up, a little too far, then settles
            let dip = sin(.pi * Self.part(t, 1.02, 1.2)) * 0.18
            joints[.phone] = JointPose(turn: Self.mix(phone.turn, Self.standing.turn, stand),
                                       move: Self.mix(phone.move, Self.standing.move, stand) - V3(0, dip, 0),
                                       scale: Self.mix(phone.scale, Self.standing.scale, stand))
            splash = Self.part(t, 1.0, 1.4)
            spot = t < Self.diveTime ? .divingIn(t) : .inside
        case .inside:
            // Little shoves from the inside: he is moving things around in there.
            if now > nextNudge, !isStill {
                nudge = SIMD2(.random(in: -0.2...0.2), .random(in: -0.09...0.09))
                nextNudge = now + .random(in: 0.35...1.1)
            }
            nudge = SIMD2(Self.glide(nudge.x, 0, 5, dt), Self.glide(nudge.y, 0, 5, dt))
            var phone = Self.standing
            phone.turn += V3(nudge.y * 0.6, 0.12 * sin(now * 0.9) * motion + nudge.x, nudge.y)
            phone.move.y += 0.04 * sin(now * 1.8) * motion
            joints[.phone] = phone
        case .climbingOut(let time):
            let t = time + dt
            let out = Self.part(t, 0.18, 0.5)
            leap(crouch: sin(.pi * Self.part(t, 0.7, Self.climbTime)), jump: cos(Self.part(t, 0.45, 0.75) * .pi / 2), sink: 1 - out, turns: 1 - out)
            let lie = Self.soft(Self.part(t, 0, 0.22)), gone = 1 - Self.soft(Self.part(t, 0.55, 0.85))
            joints[.phone] = JointPose(turn: Self.mix(Self.standing.turn, Self.lying.turn, lie), move: Self.mix(Self.standing.move, Self.lying.move, lie),
                                       scale: Self.mix(Self.standing.scale, Self.lying.scale, lie) * max(gone, 0.01))
            splash = Self.part(t, 0.16, 0.55)
            spot = t < Self.climbTime ? .climbingOut(t) : .outside
        }
    }

    /// Down on his knees, up in the air, then small and spinning into the glass.
    private func leap(crouch: Float, jump: Float, sink: Float, turns: Float) {
        let fall = sink * sink
        var root = joints[.root] ?? JointPose()
        root.move = Self.mix(V3(0, 0.42 * jump - 0.2 * crouch, 0.2 * jump), Self.lying.move, fall)
        root.scale *= (1 - 0.94 * fall) * (1 - 0.12 * jump)
        root.turn += V3(0.35 * jump * (1 - sink), turns * turns * 4 * .pi, 0)
        joints[.root] = root
        joints[.body]?.turn.x += 0.3 * crouch
        let up = max(jump, sink > 0 ? 1 : 0)
        for (arm, leg, side) in [(Joint.armL, Joint.legL, Float(-1)), (.armR, .legR, 1)] {
            joints[arm]?.turn.z += 2.3 * up * side
            joints[arm]?.turn.x += 0.7 * crouch
            joints[leg]?.turn.x += -0.55 * crouch + 0.35 * up
            joints[leg]?.move.y = 0.2 * crouch              // knees fold: the boots stay down as the body drops
        }
    }

    // MARK: Lights and little signs

    private func shine(_ motion: Float) {
        let low = shown == .sleepy || !isPowered ? 0.45 : 1
        lights = low * (0.92 + 0.08 * Double(sin(now * (shown == .thinking ? 7 : 2.6)) * motion))
        // A heartbeat: two quick beats, then a rest.
        let rate: Float = switch shown {
        case .excited, .surprised: 1.9
        case .thinking: 1.4
        case .sleepy: 0.5
        default: 0.9
        }
        let beat = (now * rate).truncatingRemainder(dividingBy: 1)
        func bump(_ at: Float) -> Float { exp(-((beat - at) / 0.06) * ((beat - at) / 0.06)) }
        let pulse = isStill ? 0.8 : min(1, bump(0.08) + 0.6 * bump(0.3))
        reactor = low * Double(0.5 + 0.5 * pulse)
    }

    private func floatPuffs(_ dt: Float) {
        if !isStill, spot == .outside, now > nextPuff {
            func any(_ low: Float, _ high: Float) -> Float { .random(in: low...high) }
            func put(_ kind: Puff.Kind, _ place: V3, _ drift: SIMD2<Float>, life: Float, size: Float, next: Float) {
                puffs.append(Puff(kind: kind, place: place, drift: drift, life: life, size: size))
                nextPuff = now + next
            }
            switch shown {
            case .excited: put(.spark, V3(any(-1.2, 1.2), any(1, 2), 0.7), SIMD2(0, any(0.1, 0.4)), life: 0.9, size: any(0.22, 0.4), next: 0.12)
            case .love: put(.heart, V3(any(-0.7, 0.7), 1.6, 0.6), SIMD2(any(-0.1, 0.1), any(0.5, 0.8)), life: 1.7, size: any(0.22, 0.36), next: 0.34)
            case .sleepy: put(.z, V3(0.95, 1.5, 0.3), SIMD2(0.06, 0.3), life: 2.4, size: 0.32, next: 1.3)
            case .worried: put(.drop, V3(0.98, 1.4, 0.5), SIMD2(0.03, -0.2), life: 1.4, size: 0.24, next: 1.8)
            case .curious: put(.question, V3(1, 1.6, 0.3), SIMD2(0, 0.08), life: 2.2, size: 0.5, next: 2)
            case .surprised: put(.exclaim, V3(1, 1.6, 0.3), SIMD2(0, 0.08), life: 1.6, size: 0.5, next: 1.5)
            default: nextPuff = now + 0.3
            }
        }
        for i in puffs.indices {
            puffs[i].age += dt
            puffs[i].place.x += puffs[i].drift.x * dt
            puffs[i].place.y += puffs[i].drift.y * dt
        }
        puffs.removeAll { $0.age >= $0.life }
        if puffs.count > 12 { puffs.removeFirst(puffs.count - 12) }
    }
}
