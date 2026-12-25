import AVFoundation
import Speech

/// The talk button: listens until you stop speaking, then hands over the words. On this iPhone only, when it can.
@MainActor
final class Listener: ObservableObject {
    @Published private(set) var isListening = false
    @Published private(set) var words = ""
    @Published private(set) var note = ""

    private let engine = AVAudioEngine()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var quiet: Task<Void, Never>?
    private var finished: ((String) -> Void)?
    private var turn = 0

    func start(hints: [String], finished: @escaping (String) -> Void) async {
        guard !isListening else { return }
        (isListening, words, note) = (true, "", "")
        turn += 1
        let turn = turn
        guard await Self.mayListen() else {
            isListening = false
            note = "Allow the microphone and speech recognition for Jarvis in Settings."
            return
        }
        guard isListening, turn == self.turn else { return }        // stopped while iOS was asking
        guard let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US")), recognizer.isAvailable else {
            isListening = false
            note = "Speech recognition isn't available right now."
            return
        }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        request.requiresOnDeviceRecognition = recognizer.supportsOnDeviceRecognition
        request.contextualStrings = hints
        request.taskHint = .dictation
        do {
            let audio = AVAudioSession.sharedInstance()
            try audio.setCategory(.record, mode: .measurement, options: .duckOthers)
            try audio.setActive(true, options: .notifyOthersOnDeactivation)
            guard Self.feed(engine.inputNode, into: request) else { throw CocoaError(.featureUnsupported) }
            engine.prepare()
            try engine.start()
        } catch {
            stop()
            note = "The microphone is busy. Try again."
            return
        }
        self.request = request
        self.finished = finished
        task = Self.recognize(recognizer, request) { [weak self] text, ended in
            Task { @MainActor in self?.heard(text, ended, turn) }
        }
        finish(after: 8)
    }

    /// Done talking: use what was heard.
    func finish() {
        guard isListening else { return }
        let said = words.trimmingCharacters(in: .whitespacesAndNewlines)
        let tell = finished
        stop()
        if !said.isEmpty { tell?(said) }
    }

    /// Forget what was heard.
    func stop() {
        guard isListening else { return }
        quiet?.cancel()
        engine.stop()
        engine.inputNode.removeTap(onBus: 0)
        request?.endAudio()
        task?.cancel()
        (request, task, quiet, finished) = (nil, nil, nil, nil)
        isListening = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }

    private func heard(_ text: String, _ ended: Bool, _ turn: Int) {
        guard isListening, turn == self.turn else { return }
        if !text.isEmpty, text != words {
            words = text
            finish(after: 1.6)
        }
        if ended { finish() }
    }

    private func finish(after seconds: Double) {
        quiet?.cancel()
        quiet = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(seconds * 1_000_000_000))
            if !Task.isCancelled { self?.finish() }
        }
    }

    // These hand closures to audio and speech threads, so they stay off the main actor.

    nonisolated private static func mayListen() async -> Bool {
        let speech = await withCheckedContinuation { (answer: CheckedContinuation<Bool, Never>) in
            SFSpeechRecognizer.requestAuthorization { answer.resume(returning: $0 == .authorized) }
        }
        guard speech else { return false }
        return await AVAudioApplication.requestRecordPermission()
    }

    nonisolated private static func feed(_ input: AVAudioInputNode, into request: SFSpeechAudioBufferRecognitionRequest) -> Bool {
        let format = input.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else { return false }
        input.removeTap(onBus: 0)
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in request.append(buffer) }
        return true
    }

    nonisolated private static func recognize(_ recognizer: SFSpeechRecognizer, _ request: SFSpeechAudioBufferRecognitionRequest,
                                              heard: @escaping @Sendable (String, Bool) -> Void) -> SFSpeechRecognitionTask {
        recognizer.recognitionTask(with: request) { result, error in
            heard(result?.bestTranscription.formattedString ?? "", error != nil || result?.isFinal == true)
        }
    }
}
