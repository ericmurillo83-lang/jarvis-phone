import ActivityKit
import AppIntents
import SwiftUI
import WidgetKit

@main
struct JarvisPhoneWidgetBundle: WidgetBundle {
    var body: some Widget {
        JarvisPhone()
        JarvisControl()
        JarvisTalkControl()
    }
}

/// The button for Control Center, the Lock Screen and the Action button.
struct JarvisControl: ControlWidget {
    var body: some ControlWidgetConfiguration {
        StaticControlConfiguration(kind: "phone.jarvis.app.on") {
            ControlWidgetButton(action: TurnJarvisOnIntent()) {
                Label("Jarvis", systemImage: "circle.circle.fill")
            }
        }
        .displayName("Turn Jarvis On")
        .description("Lets your PC use this device.")
    }
}

struct JarvisTalkControl: ControlWidget {
    var body: some ControlWidgetConfiguration {
        StaticControlConfiguration(kind: "phone.jarvis.app.talk") {
            ControlWidgetButton(action: TalkToJarvisIntent()) {
                Label("Talk to Jarvis", systemImage: "mic.fill")
            }
        }
        .displayName("Talk to Jarvis")
        .description("Opens Jarvis, already listening.")
    }
}

struct JarvisPhone: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: JarvisPhoneAttributes.self) { context in
            HStack(spacing: 12) {
                Glyph(look: Look(context.state, stale: context.isStale)).font(.title2)
                Words(look: Look(context.state, stale: context.isStale))
                Spacer()
                StopButton()
            }
            .padding(16)
            .activityBackgroundTint(.black.opacity(0.85))
            .activitySystemActionForegroundColor(.white)
            .widgetURL(URL(string: "jarvis-phone://stop"))
        } dynamicIsland: { context in
            let look = Look(context.state, stale: context.isStale)
            return DynamicIsland {
                DynamicIslandExpandedRegion(.leading) {
                    Glyph(look: look).font(.title2).padding(.leading, 6)
                }
                DynamicIslandExpandedRegion(.center) {
                    Words(look: look)
                }
                DynamicIslandExpandedRegion(.bottom) {
                    StopButton(isWide: true)
                }
            } compactLeading: {
                Glyph(look: look)
            } compactTrailing: {
                Text("Jarvis").font(.caption.weight(.bold)).foregroundStyle(look.color)
            } minimal: {
                Glyph(look: look)
            }
            .keylineTint(look.color)
            .widgetURL(URL(string: "jarvis-phone://stop"))          // one tap on the badge switches phone control off
        }
    }
}

private struct Look {
    let color: Color
    let symbol: String
    let title: String
    let detail: String

    init(_ state: JarvisPhoneAttributes.ContentState, stale: Bool) {
        if stale {
            (color, symbol, title, detail) = (.gray, "questionmark.circle.fill", "Jarvis", "Not checked lately. Tap to turn off.")
            return
        }
        switch state.phase {
        case .on: (color, symbol, title, detail) = (.cyan, "circle.circle.fill", "Jarvis is on", state.detail)
        case .working: (color, symbol, title, detail) = (.green, "hand.tap.fill", "Jarvis is working", state.detail)
        case .problem: (color, symbol, title, detail) = (.orange, "exclamationmark.circle.fill", "Jarvis is still on", state.detail)
        }
    }
}

private struct Glyph: View {
    let look: Look
    var body: some View {
        Image(systemName: look.symbol).foregroundStyle(look.color).accessibilityLabel(look.title)
    }
}

private struct Words: View {
    let look: Look
    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(look.title).font(.headline).foregroundStyle(.white).lineLimit(1)
            if !look.detail.isEmpty {
                Text(look.detail).font(.subheadline).foregroundStyle(.white.opacity(0.7)).lineLimit(1)
            }
        }
    }
}

private struct StopButton: View {
    var isWide = false
    var body: some View {
        Button(intent: StopJarvisIntent()) {
            Label("Stop", systemImage: "stop.fill")
                .font(.subheadline.weight(.semibold))
                .lineLimit(1)
                .fixedSize()
                .frame(maxWidth: isWide ? .infinity : nil)
        }
        .tint(.red)
    }
}
