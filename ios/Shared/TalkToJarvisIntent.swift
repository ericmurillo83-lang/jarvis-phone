import AppIntents
import Foundation

extension Notification.Name {
    static let jarvisTalk = Notification.Name("jarvis.talk")
}

/// Opens the app already listening. This is what a "Hey Jarvis" phrase, the Action button or Control Center runs.
struct TalkToJarvisIntent: AppIntent {
    static var title: LocalizedStringResource = "Talk to Jarvis"
    static var description = IntentDescription("Opens Jarvis and listens for what to do.")
    static var openAppWhenRun = true

    /// Kept until the app is on screen, in case this runs before it has drawn anything.
    @MainActor static var waiting = false

    @MainActor
    func perform() async throws -> some IntentResult {
        Self.waiting = true
        NotificationCenter.default.post(name: .jarvisTalk, object: nil)
        return .result()
    }
}
