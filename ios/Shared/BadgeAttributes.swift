import ActivityKit
import Foundation

/// What the Dynamic Island and Lock Screen show while Jarvis can control this iPhone.
struct JarvisPhoneAttributes: ActivityAttributes {
    enum Phase: String, Codable, Hashable {
        case on, working, problem
    }

    struct ContentState: Codable, Hashable {
        var phase: Phase
        var detail: String
    }

    var startedAt: Date
}
