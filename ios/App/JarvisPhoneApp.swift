import AppIntents
import SwiftUI

@main
struct JarvisPhoneApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @StateObject private var jarvis = JarvisController.shared
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            HomeView()
                .environmentObject(jarvis)
                .preferredColorScheme(.dark)
                .onReceive(NotificationCenter.default.publisher(for: .jarvisTurnOn)) { _ in jarvis.turnOn() }
                .onReceive(NotificationCenter.default.publisher(for: .jarvisTalk)) { _ in
                    if phase == .active { Task { await jarvis.cameToFront() } }
                }
                .onOpenURL { url in Task { await jarvis.open(url) } }
                .onChange(of: phase, initial: true) { _, now in
                    if now == .active { Task { await jarvis.cameToFront() } }
                    if now == .background { jarvis.wentToBackground() }
                }
        }
    }
}

/// "Hey Siri, ask Jarvis": Siri asks what to do, then the app takes over.
struct AskJarvisIntent: AppIntent {
    static var title: LocalizedStringResource = "Ask Jarvis"
    static var description = IntentDescription("Gives your PC one small job to do.")
    static var openAppWhenRun = true

    @Parameter(title: "Request", requestValueDialog: "What should I do?")
    var request: String

    @MainActor
    func perform() async throws -> some IntentResult {
        JarvisController.shared.ask(request)
        return .result()
    }
}

struct JarvisShortcuts: AppShortcutsProvider {
    static var appShortcuts: [AppShortcut] {
        AppShortcut(intent: AskJarvisIntent(), phrases: ["Ask \(.applicationName)", "Tell \(.applicationName) to do something"],
                    shortTitle: "Ask", systemImageName: "text.bubble")
        AppShortcut(intent: TalkToJarvisIntent(), phrases: ["Talk to \(.applicationName)"],
                    shortTitle: "Talk", systemImageName: "mic.fill")
        AppShortcut(intent: TurnJarvisOnIntent(), phrases: ["Turn on \(.applicationName)", "Start \(.applicationName)"],
                    shortTitle: "Turn On", systemImageName: "power")
        AppShortcut(intent: StopJarvisIntent(), phrases: ["Turn off \(.applicationName)", "Stop \(.applicationName)"],
                    shortTitle: "Turn Off", systemImageName: "stop.fill")
    }
}
