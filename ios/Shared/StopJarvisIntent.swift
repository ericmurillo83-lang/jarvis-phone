import AppIntents

/// The Stop button on the badge. iOS runs it inside the Jarvis app without opening it.
struct StopJarvisIntent: LiveActivityIntent {
    static var title: LocalizedStringResource = "Turn Jarvis Off"
    static var description = IntentDescription("Stops phone control.")

    func perform() async throws -> some IntentResult {
        do {
            try await Runner.turnOff()
            await Badge.remove()
        } catch {
            await Badge.show(.problem, "Didn't turn off. Tap to try again.")
        }
        return .result()
    }
}
