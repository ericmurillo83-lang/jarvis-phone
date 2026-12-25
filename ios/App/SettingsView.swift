import SwiftUI

/// Shows whatever settings your PC sends, so new ones need no new version of this app.
struct SettingsView: View {
    @EnvironmentObject private var jarvis: JarvisController
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                if !jarvis.settingsNote.isEmpty {
                    Text(jarvis.settingsNote).foregroundStyle(.orange)
                }
                ForEach(Array((jarvis.settings?.sections ?? []).enumerated()), id: \.offset) { _, section in
                    Section {
                        ForEach(section.rows) { SettingRow(row: $0) }
                    } header: {
                        if let title = section.title { Text(title) }
                    } footer: {
                        if let footer = section.footer { Text(footer) }
                    }
                }
            }
            .overlay {
                if jarvis.settings == nil && jarvis.settingsNote.isEmpty { ProgressView() }
            }
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
        }
        .task { await jarvis.loadSettings() }
    }
}

private struct SettingRow: View {
    @EnvironmentObject private var jarvis: JarvisController
    let row: PC.Row
    @State private var typed = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            control
            if let detail = row.detail {
                Text(detail).font(.footnote).foregroundStyle(.secondary)
            }
        }
    }

    @ViewBuilder private var control: some View {
        switch row.kind {
        case "choice": SettingPicker(row: row)
        case "switch":
            Toggle(row.title, isOn: Binding(get: { row.value == "on" }, set: { save($0 ? "on" : "off") }))
        case "secret":
            // Your PC never sends a saved key back; the value only says that there is one.
            if row.value == "saved" {
                HStack {
                    Text(row.title)
                    Spacer()
                    Button("Remove", role: .destructive) { save("") }.buttonStyle(.borderless)
                }
            } else {
                HStack {
                    SecureField(row.title, text: $typed)
                        .textInputAutocapitalization(.never).autocorrectionDisabled()
                    Button("Save") { saveTyped() }.buttonStyle(.borderless).disabled(typed.isEmpty)
                }
            }
        case "text", "number":
            HStack {
                Text(row.title)
                TextField(row.title, text: $typed)
                    .keyboardType(row.kind == "number" ? .decimalPad : .default)
                    .multilineTextAlignment(.trailing)
                    .onAppear { typed = row.value ?? "" }
                if typed != (row.value ?? "") {
                    Button("Save") { save(typed) }.buttonStyle(.borderless)
                }
            }
        case "button": Button(row.title) { save("") }
        default: LabeledContent(row.title, value: row.value ?? "")
        }
    }

    private func save(_ value: String) { Task { await jarvis.change(row.id, to: value) } }

    private func saveTyped() {
        let value = typed
        typed = ""
        save(value.trimmingCharacters(in: .whitespacesAndNewlines))
    }
}

/// One choice, for the settings screen and the main screen.
struct SettingPicker: View {
    @EnvironmentObject private var jarvis: JarvisController
    let row: PC.Row

    var body: some View {
        Picker(row.title, selection: Binding(get: { row.value ?? "" }, set: { pick($0) })) {
            ForEach(row.options ?? []) { Text($0.title).tag($0.id) }
        }
        .pickerStyle(.menu)
    }

    private func pick(_ id: String) { Task { await jarvis.change(row.id, to: id) } }
}
