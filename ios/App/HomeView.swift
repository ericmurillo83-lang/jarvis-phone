import SwiftUI

/// The robot, one box to ask in, and whatever came of it.
struct HomeView: View {
    @EnvironmentObject private var jarvis: JarvisController
    @Environment(\.scenePhase) private var phase
    @StateObject private var listener = Listener()
    @State private var text = ""
    @State private var isShowingSettings = false
    @FocusState private var isWriting: Bool

    /// He gets his laptop out for this.
    private var isTyping: Bool { (isWriting || jarvis.demoScreen == "typing" || jarvis.demoScreen == "jump") && !jarvis.isInside }
    private var isTaken: Bool { jarvis.isWorking || jarvis.isBusy || jarvis.isInside }

    var body: some View {
        ScrollView {
            page
        }
        .scrollDismissesKeyboard(.interactively)
        .scrollIndicators(.hidden)
        .background { CityView(isActive: phase == .active) }
        .tint(.cyan)
        .sensoryFeedback(trigger: jarvis.job?.state) { _, state in
            switch state {
            case "done": .success
            case "failed": .warning
            default: nil
            }
        }
        .sheet(isPresented: $isShowingSettings) {
            SettingsView().environmentObject(jarvis).preferredColorScheme(.dark)
        }
        .alert("Link this iPhone to your PC?", isPresented: Binding(get: { jarvis.wantsLink != nil }, set: { if !$0 { jarvis.wantsLink = nil } }),
               presenting: jarvis.wantsLink) { link in
            Button("Link") { Task { await jarvis.accept(link) } }
            Button("Cancel", role: .cancel) {}
        } message: { link in
            Text("\(link.place.host ?? "")\n\nOnly tap Link if Setup on your PC shows this same address right now. That PC will be able to use this iPhone.")
        }
        .onChange(of: jarvis.talk, initial: true) { _, count in if count > 0 { listen() } }
        .onChange(of: phase) { _, now in if now == .background { listener.stop() } }
        .onAppear {
            if ["typing", "jump"].contains(jarvis.demoScreen) { text = "Play Daft Punk on Apple Music" }
            if jarvis.demoScreen == "settings" { isShowingSettings = true }
        }
        // the suggestions follow what was asked last, so look again on every return and after every job
        .task(id: [jarvis.isLinked, phase == .active, jarvis.isWorking]) { if phase == .active { await jarvis.loadSettings() } }
        .task {
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: jarvis.isWorking ? 1_000_000_000 : 3_000_000_000)
                if !jarvis.isBusy, !jarvis.isDiving { await jarvis.refresh() }
            }
        }
    }

    private var page: some View {
        VStack(spacing: 16) {
            hero
            if jarvis.isLinked {
                askBox
                if !isTaken && !listener.isListening { suggestions }
            }
            if let job = jarvis.job, !job.isWorking, !job.needsPhone { result(job) }
            ForEach([jarvis.note, listener.note].filter { !$0.isEmpty }, id: \.self) { note in
                Text(note)
                    .multilineTextAlignment(.center)
                    .foregroundStyle(jarvis.isTrouble || note == listener.note ? Color.orange : .white)
                    .shadow(color: .black, radius: 6)
            }
            powerButton
            if jarvis.isOn && !jarvis.canStop {
                card("Set up the Stop button", "Do this once. Tap Connect, then tap Allow on the message from iCTRL.") {
                    Button("Connect") { Task { await jarvis.connectStop() } }
                        .buttonStyle(.bordered).controlSize(.large).disabled(jarvis.isBusy)
                }
            }
            if !jarvis.isLinked {
                card("Link to your PC", "Run Setup on your PC and follow the last step. After that you can ask for things here.") {
                    EmptyView()
                }
            }
        }
        .padding(.horizontal, 20)
        .padding(.bottom, 24)
        .frame(maxWidth: 560)
        .frame(maxWidth: .infinity)
        .animation(.spring(duration: 0.4), value: isTyping)
    }

    // MARK: The robot

    private var hero: some View {
        let height: CGFloat = isTyping ? 300 : 430
        return VStack(spacing: 2) {
            Color.clear
                .frame(height: height)
                .overlay {                                          // drawn past its own space, so a jump is never cut off
                    BuddyView(mood: mood, text: text, isTyping: isTyping, isInside: jarvis.isInside, isPowered: jarvis.isLinked,
                              saying: saying, isActive: phase == .active)
                        .padding(.vertical, -height * (BuddyStage.room - 1) / 2)
                        .padding(.horizontal, -20)
                }
                .padding(.top, isTyping ? 24 : 40)                  // his antenna stays clear of the buttons
            if !isTyping { status }
        }
        .overlay(alignment: .top) { topBar }
    }

    private var mood: BuddyMood {
        if listener.isListening { return .listening }
        if jarvis.isDiving { return .excited }
        if jarvis.isWorking || jarvis.isAsking { return .thinking }
        if !jarvis.note.isEmpty, jarvis.isTrouble { return .worried }
        guard let job = jarvis.job, jarvis.isJobFresh else { return .neutral }
        if job.choices?.isEmpty == false || job.state == "asking" { return .curious }
        switch job.state {
        case "done": return .happy
        case "failed": return .worried
        default: return .neutral
        }
    }

    private var saying: String {
        guard let job = jarvis.job, !job.isWorking, !job.needsPhone, jarvis.isJobFresh else { return "" }
        return job.answer
    }

    private var status: some View {
        let (title, detail, color) = headline
        return VStack(spacing: 4) {
            HStack(spacing: 10) {
                Circle().fill(color).frame(width: 10, height: 10).shadow(color: color, radius: 6)
                Text(title).font(.title2.bold()).foregroundStyle(.white)
            }
            Text(detail).foregroundStyle(.white.opacity(0.75)).multilineTextAlignment(.center).lineLimit(3)
        }
        .shadow(color: .black.opacity(0.8), radius: 8)
        .contentTransition(.opacity)
        .animation(.easeInOut(duration: 0.2), value: title)
        .accessibilityElement(children: .combine)
    }

    private var headline: (title: String, detail: String, color: Color) {
        let step = jarvis.job?.step ?? ""
        if listener.isListening { return ("I'm listening", listener.words.isEmpty ? "Say what you want done." : listener.words, .cyan) }
        if jarvis.isStopping { return ("Stopping", "Letting go of your phone.", .orange) }
        if jarvis.isDiving { return ("Here I go!", "Jumping into your phone.", .green) }
        if jarvis.isInside { return ("I'm in your phone", step.isEmpty ? "Getting to work." : step, .green) }
        if jarvis.isWorking { return ("On it", step, .green) }
        if jarvis.isAsking { return ("One second", "Working out what you need.", .cyan) }
        if jarvis.isOn { return ("Phone control is on", "Your PC can use this iPhone.", .cyan) }
        return ("Ready when you are", "Phone control is off.", .gray)
    }

    private var topBar: some View {
        HStack {
            ForEach(jarvis.settings?.quick ?? []) { row in
                SettingPicker(row: row)
                    .labelsHidden()
                    .frame(minHeight: 44)
                    .padding(.horizontal, 4)
                    .background(Self.night.opacity(0.75), in: Capsule())
                    .overlay(Capsule().stroke(.cyan.opacity(0.35)))
                    .accessibilityLabel(row.title)
            }
            .disabled(isTaken)
            Spacer()
            if jarvis.isLinked {
                Button { isShowingSettings = true } label: {
                    Image(systemName: "gearshape.fill")
                        .frame(width: 44, height: 44)
                        .background(Self.night.opacity(0.75), in: Circle())
                        .overlay(Circle().stroke(.cyan.opacity(0.35)))
                }
                .accessibilityLabel("Settings")
            }
        }
        .padding(.top, 6)
    }

    // MARK: Asking

    private var askBox: some View {
        HStack(alignment: .bottom, spacing: 8) {
            TextField("What should I do?", text: $text, prompt: Text("What should I do?").foregroundStyle(.white.opacity(0.5)), axis: .vertical)
                .lineLimit(1...4)
                .foregroundStyle(.white)
                .focused($isWriting)
                .submitLabel(.send)
                .onChange(of: text) { old, now in               // a box that grows types a new line instead of sending
                    if now == old + "\n" { send(old) }
                }
                .padding(.vertical, 13)
                .padding(.leading, 18)
            askButton
                .font(.system(size: 20, weight: .semibold))
                .buttonStyle(.plain)
                .padding(5)
                .disabled(isTaken)
        }
        .background(Self.night.opacity(0.85), in: RoundedRectangle(cornerRadius: 25))
        .overlay(RoundedRectangle(cornerRadius: 25).stroke(.cyan.opacity(isTyping || listener.isListening ? 0.9 : 0.4), lineWidth: 1.5))
        .shadow(color: .cyan.opacity(isTyping || listener.isListening ? 0.45 : 0.15), radius: 14)
        .opacity(isTaken ? 0.6 : 1)
    }

    @ViewBuilder private var askButton: some View {
        if listener.isListening {
            Button { listener.finish() } label: { roundLabel("checkmark", .green) }
                .accessibilityLabel("Done talking")
        } else if text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            Button { listen() } label: { roundLabel("mic.fill", .cyan) }
                .accessibilityLabel("Talk")
        } else {
            Button { send(text) } label: { roundLabel("arrow.up", .cyan) }
                .accessibilityLabel("Send")
        }
    }

    private func roundLabel(_ symbol: String, _ color: Color) -> some View {
        Image(systemName: symbol)
            .foregroundStyle(.black)
            .frame(width: 40, height: 40)
            .background(color, in: Circle())
            .contentShape(Circle())
    }

    @ViewBuilder private var suggestions: some View {
        if let ideas = jarvis.settings?.suggestions, !ideas.isEmpty, text.isEmpty {
            ScrollView(.horizontal) {
                HStack(spacing: 8) {
                    ForEach(ideas, id: \.self) { idea in
                        Button(idea) { send(idea) }
                            .font(.subheadline.weight(.medium))
                            .foregroundStyle(.white)
                            .padding(.horizontal, 14)
                            .frame(minHeight: 40)
                            .background(Self.night.opacity(0.75), in: Capsule())
                            .overlay(Capsule().stroke(.white.opacity(0.18)))
                    }
                }
                .padding(.horizontal, 20)
            }
            .scrollIndicators(.hidden)
            .padding(.horizontal, -20)
        }
    }

    private func send(_ words: String) {
        isWriting = false
        listener.stop()
        text = jarvis.ask(words) ? "" : words
    }

    private func listen() {
        guard !isTaken, jarvis.isLinked else { return }
        isWriting = false
        Task { await listener.start(hints: jarvis.settings?.hints ?? []) { send($0) } }
    }

    // MARK: Answers

    private func result(_ job: PC.Job) -> some View {
        let title = job.title ?? (job.state == "done" ? "Done" : job.state == "asking" ? "Quick question" : "Stopped")
        return card(title, job.answer) {
            if let choices = job.choices, !choices.isEmpty {
                VStack(spacing: 8) {
                    ForEach(Array(choices.enumerated()), id: \.offset) { index, choice in
                        Button { send(choice.ask) } label: { Text(choice.title).frame(maxWidth: .infinity, minHeight: 32) }
                            .buttonStyle(.bordered)
                            .tint(index == 0 ? Color.cyan : Color.white)
                    }
                }
                .disabled(isTaken)
            } else if !jarvis.lastAsked.isEmpty {
                Button { send(jarvis.lastAsked) } label: { Label("Ask again", systemImage: "arrow.clockwise") }
                    .buttonStyle(.bordered)
                    .disabled(isTaken)
            }
        }
    }

    private var isStoppable: Bool { jarvis.isOn || jarvis.isWorking || jarvis.isInside }

    private var powerButton: some View {
        Button {
            if isStoppable { Task { await jarvis.turnOff() } } else { jarvis.turnOn() }
        } label: {
            Label(isStoppable ? (jarvis.isWorking ? "Stop" : "Turn off phone control") : "Turn on phone control",
                  systemImage: isStoppable ? "stop.fill" : "power")
                .font(.headline)
                .foregroundStyle(.white)
                .frame(maxWidth: .infinity, minHeight: 52)
                .background(isStoppable ? Color.red : Self.night.opacity(0.75), in: Capsule())
                .overlay(Capsule().stroke(.white.opacity(0.18)))
        }
        .buttonStyle(.plain)
        .disabled(!isStoppable && jarvis.isBusy)                // Stop always works
    }

    private static let night = Color(Tint(0x0B1830))

    private func card<Extra: View>(_ title: String, _ words: String, @ViewBuilder extra: () -> Extra) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(title).font(.headline).foregroundStyle(.white)
            if !words.isEmpty { Text(words).foregroundStyle(.white.opacity(0.85)).textSelection(.enabled) }
            extra()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(18)
        .background(Self.night.opacity(0.88), in: RoundedRectangle(cornerRadius: 22))
        .overlay(RoundedRectangle(cornerRadius: 22).stroke(LinearGradient(colors: [.cyan.opacity(0.6), .purple.opacity(0.35)],
                                                                          startPoint: .topLeading, endPoint: .bottomTrailing)))
    }
}
