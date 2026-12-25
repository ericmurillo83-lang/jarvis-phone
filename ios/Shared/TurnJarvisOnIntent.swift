import AppIntents
import Foundation

extension Notification.Name {
    static let jarvisTurnOn = Notification.Name("jarvis.turnOn")
}

/// For Control Center, the Action button, Shortcuts and Siri. iOS opens the app and runs this inside it.
struct TurnJarvisOnIntent: AppIntent {
    static var title: LocalizedStringResource = "Turn Jarvis On"
    static var description = IntentDescription("Starts phone control and shows the badge.")
    static var openAppWhenRun = true

    /// Kept until the app is on screen, in case this runs before it has drawn anything.
    @MainActor static var waiting = false

    @MainActor
    func perform() async throws -> some IntentResult {
        Self.waiting = true
        NotificationCenter.default.post(name: .jarvisTurnOn, object: nil)
        return .result()
    }
}
