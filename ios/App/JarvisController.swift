import SwiftUI
import UIKit

/// Turns phone control on and off, passes requests to your PC, and keeps the badge truthful:
/// it says "on" only while iCTRL answers.
@MainActor
final class JarvisController: ObservableObject {
    static let shared = JarvisController()

    @Published private(set) var isOn = false
    @Published private(set) var canStop = Runner.isConnected
    @Published private(set) var isLinked = PC.isLinked
    /// A PC that wants to be linked, waiting for a yes.
    @Published var wantsLink: Link?
    @Published private(set) var isBusy = false
    @Published private(set) var note = "" { didSet { isTrouble = false } }
    /// The note is about something that went wrong.
    @Published private(set) var isTrouble = false
    @Published private(set) var job: PC.Job? { didSet { if job != oldValue { jobChanged = Date() } } }
    @Published private(set) var isAsking = false
    @Published private(set) var isStopping = false
    @Published private(set) var lastAsked = ""
    @Published private(set) var settings: PC.Settings?
    @Published private(set) var settingsNote = ""
    /// The robot is on his way into the phone.
    @Published private(set) var isDiving = false
    /// Goes up each time something outside the app asks it to listen.
    @Published private(set) var talk = 0

    /// Demo mode for store screenshots: made-up state; iCTRL, your PC and the badge are never touched.
    let isDemo = UserDefaults.standard.bool(forKey: "Demo")
    private var wantsOn = false
    /// The request your PC is holding until phone control is on.
    @Published private var pending: Int?
    private var jobChanged = Date.distantPast
    private var isTurningOff = false
    /// Goes up with each request and each stop, so an answer that comes too late is dropped.
    private var turn = 0
    private var watch: Task<Void, Never>?

    var isWorking: Bool { job?.isWorking == true }
    /// The robot is in the phone from just before a job takes over the screen until it ends.
    var isInside: Bool { demoScreen == "inside" || pending != nil || (isWorking && !isStopping && job?.phone == true) }
    var isJobFresh: Bool { Date().timeIntervalSince(jobChanged) < 20 }
    let demoScreen: String

    private init() {
        demoScreen = isDemo ? UserDefaults.standard.string(forKey: "startScreen") ?? "on" : ""
        guard isDemo else { return }
        (canStop, isLinked) = (true, true)
        isOn = demoScreen != "off"
        if demoScreen == "off" { job = PC.Job(id: 1, state: "done", step: "", answer: "47 times 12 is 564") }
        if demoScreen == "inside" { job = PC.Job(id: 2, state: "working", step: "Opening Music", answer: "", phone: true) }
        let brains = PC.Row(id: "brain", kind: "choice", title: "Who does the work", value: "gemma", quick: true, options: [
            PC.Option(id: "gemma", title: "Gemma at home"), PC.Option(id: "claude", title: "Claude"), PC.Option(id: "chatgpt", title: "ChatGPT"),
        ])
        settings = PC.Settings(sections: [PC.Section(title: "AI", rows: [brains])], suggestions: ["Check my email", "Play Daft Punk"])
        if demoScreen == "jump" { Task { await playJump() } }
    }

    /// For the recording: he types, jumps in, works for a moment and climbs back out.
    private func playJump() async {
        isOn = false
        try? await Task.sleep(nanoseconds: 5_000_000_000)
        pending = 1
        await jumpIn()
        try? await Task.sleep(nanoseconds: 3_000_000_000)
        (pending, job) = (nil, PC.Job(id: 1, state: "done", step: "", answer: "Playing Discovery by Daft Punk"))
    }

    // MARK: What you can do

    /// iOS opens iCTRL only once this app is in front, so a request made earlier waits for that.
    func turnOn() {
        wantsOn = true
        if UIApplication.shared.applicationState == .active { Task { await cameToFront() } }
    }

    /// False when it can't be taken now, so the words stay in the box.
    @discardableResult
    func ask(_ text: String) -> Bool {
        let text = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, !isDemo, !isWorking, !isBusy else { return false }
        guard isLinked else {
            fail(PC.Failure.notLinked)
            return false
        }
        (pending, job, note, lastAsked) = (nil, nil, "", text)
        (isBusy, isAsking) = (true, true)
        turn += 1
        let turn = turn
        Task {
            do {
                let taken = try await PC.ask(text)
                guard turn == self.turn else {          // stopped while your PC was answering
                    await PC.stopped()
                    return
                }
                (job, isBusy, isAsking) = (taken, false, false)
                if taken.needsPhone {
                    pending = taken.id
                    await jumpIn()
                    if pending == taken.id { turnOn() }
                }
            } catch {
                guard turn == self.turn else { return }
                (isBusy, isAsking) = (false, false)
                isLinked = PC.isLinked
                fail(error)
            }
        }
        return true
    }

    private func fail(_ error: Error) { fail(error.localizedDescription) }

    private func fail(_ words: String) {
        note = words
        isTrouble = true
    }

    /// He jumps into the phone before the screen starts moving. Nothing to wait for when nobody can see it.
    private func jumpIn() async {
        guard UIApplication.shared.applicationState == .active, !UIAccessibility.isReduceMotionEnabled else { return }
        isDiving = true
        UIImpactFeedbackGenerator(style: .soft).impactOccurred()
        try? await Task.sleep(nanoseconds: 1_050_000_000)
        UIImpactFeedbackGenerator(style: .heavy).impactOccurred()       // through the glass
        try? await Task.sleep(nanoseconds: 550_000_000)
        isDiving = false
    }

    func loadSettings() async {
        guard !isDemo, isLinked else { return }
        do {
            settings = try await PC.settings()
            settingsNote = ""
        } catch {
            if settings == nil { settingsNote = error.localizedDescription }
        }
    }

    func change(_ id: String, to value: String) async {
        guard !isDemo else { return }
        do {
            settings = try await PC.change(id, to: value)
            settingsNote = ""
        } catch {
            settingsNote = error.localizedDescription
        }
    }

    func turnOff() async {
        guard !isDemo, !isTurningOff else { return }        // a request on its way never holds this up
        (isTurningOff, isBusy, isAsking, wantsOn) = (true, true, false, false)
        defer { (isTurningOff, isBusy) = (false, false) }
        turn += 1
        if job?.needsPhone == true { job = nil }
        pending = nil
        do {
            try await Runner.turnOff()
            (note, isOn) = ("", false)
            await Badge.remove()
            if isWorking { isStopping = true }
            Task { await PC.stopped() }
        } catch {
            fail(error)
        }
        canStop = Runner.isConnected
        await refresh()
    }

    func connectStop() async {
        guard !isDemo, !isBusy else { return }
        isBusy = true
        defer { isBusy = false }
        note = "Tap Allow on the message from iCTRL."
        do {
            try await Runner.connect()
            note = "Done. Stop now works from the badge."
        } catch {
            fail(error)
        }
        canStop = Runner.isConnected
    }

    // MARK: Staying truthful

    func refresh() async {
        guard !isDemo else { return }
        if isWorking { await checkJob() }
        isOn = await Runner.isOn()
        if !isOn {
            await Badge.remove()
        } else if isWorking {
            await Badge.show(.working, job?.step ?? "")
        } else {
            await Badge.show()
        }
    }

    private func checkJob() async {
        guard let latest = try? await PC.job() else { return }
        if latest != job { job = latest }
        if !latest.isWorking { isStopping = false }
    }

    /// Your PC says the job is over, perhaps while this app was asleep. Phone control can take a moment to go off.
    func jobEnded() async {
        for _ in 0..<8 {
            await refresh()
            if !isOn { return }
            try? await Task.sleep(nanoseconds: 1_000_000_000)
        }
        if let job, isWorking { JobWaiter.shared.wait(for: job.id) }        // a very long one: keep waiting
    }

    func cameToFront() async {
        watch?.cancel()
        if TurnJarvisOnIntent.waiting {
            TurnJarvisOnIntent.waiting = false
            wantsOn = true
        }
        if TalkToJarvisIntent.waiting {
            TalkToJarvisIntent.waiting = false
            talk += 1
        }
        await refresh()
        guard wantsOn, !isDemo else { return }
        wantsOn = false
        if isOn {
            await startPending()
            return
        }
        var link = URLComponents()
        link.scheme = "ictrl"
        link.host = "start"
        link.queryItems = [URLQueryItem(name: "callback", value: "jarvis-phone://started")]
        guard let url = link.url, await UIApplication.shared.open(url) else {
            giveUp()
            fail("iCTRL isn't installed on this iPhone.")
            return
        }
    }

    /// Phone control didn't come on, so the request your PC is holding is dropped.
    private func giveUp() {
        pending = nil
        if job?.needsPhone == true { job = nil }
        Task { await PC.stopped() }
    }

    private func startPending() async {
        guard let id = pending else { return }
        do {
            let started = try await PC.go(id)
            (job, pending) = (started, nil)
            await Badge.show(.working, started.step)
            JobWaiter.shared.wait(for: id)
        } catch {
            isLinked = PC.isLinked
            await turnOff()
            fail(error)
        }
    }

    /// iOS lets the app run for about 25 seconds after it leaves the screen: long enough to show most jobs' steps.
    func wentToBackground() {
        guard !isDemo else { return }
        watch?.cancel()
        let time = UIApplication.shared.beginBackgroundTask(withName: "Jarvis") { [weak self] in
            self?.watch?.cancel()
        }
        watch = Task {
            let end = Date().addingTimeInterval(22)
            while Date() < end {
                try? await Task.sleep(nanoseconds: 1_500_000_000)
                if Task.isCancelled { break }
                await refresh()
                if !isOn { break }
            }
            UIApplication.shared.endBackgroundTask(time)
        }
    }

    struct Link: Equatable {
        var code: String
        var place: URL
    }

    func accept(_ link: Link) async {
        do {
            try await PC.link(code: link.code, at: link.place)
            note = "Linked to your PC. Ask away."
        } catch {
            fail(error)
        }
        isLinked = PC.isLinked
    }

    /// jarvis-phone://started comes from iCTRL; ://stop from the badge; ://working, ://done and ://link from your PC. Any app
    /// could open these links, so apart from switching off they only choose the wording: whether Jarvis is on always comes from iCTRL,
    /// and a link needs a yes from whoever holds this iPhone.
    func open(_ url: URL) async {
        guard !isDemo, url.scheme == "jarvis-phone" else { return }
        if url.host == "stop" {             // a tap on the badge: nothing goes before switching off, not even a look at your PC
            await turnOff()
            return
        }
        let query = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []
        await refresh()
        switch url.host {
        case "started":
            for _ in 0..<5 where !isOn {
                try? await Task.sleep(nanoseconds: 700_000_000)
                await refresh()
            }
            guard isOn else {
                giveUp()
                fail(query.first { $0.name == "status" }?.value == "failed"
                    ? "iCTRL couldn't start. Connect this iPhone to your PC once, then try again."
                    : "iCTRL opened but isn't answering. If this iPhone was restarted, connect it to your PC once, then try again.")
                return
            }
            note = Badge.isAllowed ? "" : "Turn on Live Activities for Jarvis in Settings to see the badge."
            await Badge.show(.on, "Ready")
            if pending == nil { await PC.turnedOn() } else { await startPending() }
        case "working" where isOn:
            await Badge.show(.working, "On this iPhone")
        case "done" where isOn:
            await Badge.show(.on, "Finishing up")
        case "link":
            guard let code = query.first(where: { $0.name == "code" })?.value,
                  let place = query.first(where: { $0.name == "pc" })?.value.flatMap(PC.place) else { return }
            wantsLink = Link(code: code, place: place)          // any app can open a link, so its owner says yes first
        default:
            break
        }
    }
}
