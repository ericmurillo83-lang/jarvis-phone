import ActivityKit
import Foundation

/// The badge itself: one Live Activity, shown only while iCTRL answers.
@MainActor
enum Badge {
    /// After this long without a check the badge turns grey rather than keep claiming Jarvis is on.
    private static let trustFor: TimeInterval = 15 * 60

    static var isAllowed: Bool { ActivityAuthorizationInfo().areActivitiesEnabled }

    private static var live: [Activity<JarvisPhoneAttributes>] {
        Activity<JarvisPhoneAttributes>.activities.filter { $0.activityState == .active || $0.activityState == .stale }
    }

    /// Shows or updates the badge. Leave `phase` out to keep what it says and just mark it as checked.
    /// A new badge can only appear while the app is in front (Apple's rule).
    static func show(_ phase: JarvisPhoneAttributes.Phase? = nil, _ detail: String = "") async {
        let badges = live
        let state = phase.map { JarvisPhoneAttributes.ContentState(phase: $0, detail: detail) }
            ?? badges.first?.content.state
            ?? JarvisPhoneAttributes.ContentState(phase: .on, detail: "Ready")
        let content = ActivityContent(state: state, staleDate: Date().addingTimeInterval(trustFor))
        if let badge = badges.first {
            await badge.update(content)
            for extra in badges.dropFirst() { await extra.end(nil, dismissalPolicy: .immediate) }
        } else {
            _ = try? Activity.request(attributes: JarvisPhoneAttributes(startedAt: Date()), content: content)
        }
    }

    static func remove() async {
        for badge in Activity<JarvisPhoneAttributes>.activities {
            await badge.end(nil, dismissalPolicy: .immediate)
        }
    }
}
