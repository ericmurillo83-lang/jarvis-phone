import Foundation
import Security

enum RunnerError: LocalizedError, Equatable {
    case notConnected, denied, busy, keyRejected, unreachable, stillOn
    case invalidResponse(String)

    var errorDescription: String? {
        switch self {
        case .notConnected: "Connect the Off button first."
        case .denied: "The request wasn't allowed. Tap Connect to try again."
        case .busy: "Another request is waiting. Try again in a minute."
        case .keyRejected: "The connection expired. Tap Connect again."
        case .unreachable: "Phone control isn't running."
        case .stillOn: "It didn't turn off. Try again, or hold both volume buttons."
        case .invalidResponse: "Phone control gave an answer I couldn't read."
        }
    }
}

/// iCTRL, the app that does the tapping, reached on this same iPhone only (127.0.0.1). No network is involved.
enum Runner {
    private static let base = URL(string: "http://127.0.0.1:8200")!

    private static let session: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.connectionProxyDictionary = [:]
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        return URLSession(configuration: configuration)
    }()

    static var isConnected: Bool { KeyStore.runner.load() != nil }

    /// True only when iCTRL itself answers.
    static func isOn() async -> Bool {
        let request = URLRequest(url: base.appendingPathComponent("whoami"), timeoutInterval: 2)
        guard let (data, response) = try? await session.data(for: request),
              (response as? HTTPURLResponse)?.statusCode == 200,
              let info = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any] else { return false }
        return info["device_id"] != nil
    }

    /// Asks iCTRL for this app's own key. iCTRL shows Allow / Deny and waits up to a minute.
    static func connect() async throws {
        let (status, body) = try await post("pair", ["client_name": "Jarvis", "plain": true], timeout: 90)
        switch status {
        case 200: break
        case 403: throw RunnerError.denied
        case 429: throw RunnerError.busy
        default: throw RunnerError.invalidResponse("pair HTTP \(status)")
        }
        guard let reply = (try? JSONSerialization.jsonObject(with: body)) as? [String: Any],
              let hex = reply["token"] as? String, let key = Data(hexString: hex), key.count == 32 else {
            throw RunnerError.invalidResponse("pair")
        }
        guard KeyStore.runner.save(key) else { throw RunnerError.invalidResponse("keychain") }
    }

    /// Turns iCTRL off and checks that it really stopped.
    static func turnOff() async throws {
        guard await isOn() else { return }
        guard let key = KeyStore.runner.load() else { throw RunnerError.notConnected }
        let call: [String: Any] = ["jsonrpc": "2.0", "method": "config", "params": ["stop_server": true], "id": 1]
        let nonce = Envelope.makeNonce()
        let sealed = Envelope.seal(try JSONSerialization.data(withJSONObject: call), key: key, nonce: nonce,
                                   timestamp: Int(Date().timeIntervalSince1970))
        let (status, body) = try await post("rpc", ["v": sealed.v, "tok": sealed.tok, "ts": sealed.ts, "nonce": sealed.nonce,
                                                    "ct": sealed.ct, "tag": sealed.tag], timeout: 10)
        if status == 401 {
            KeyStore.runner.clear()
            throw RunnerError.keyRejected
        }
        guard status == 200, let reply = try? JSONDecoder().decode(Envelope.Reply.self, from: body) else {
            throw RunnerError.invalidResponse("rpc HTTP \(status)")
        }
        let plain = try Envelope.open(reply, key: key, nonce: nonce)
        guard let answer = (try? JSONSerialization.jsonObject(with: plain)) as? [String: Any], answer["error"] == nil else {
            throw RunnerError.invalidResponse("stop refused")
        }
        for _ in 0..<12 {
            try? await Task.sleep(nanoseconds: 500_000_000)
            if await !isOn() { return }
        }
        throw RunnerError.stillOn
    }

    private static func post(_ path: String, _ json: [String: Any], timeout: TimeInterval) async throws -> (Int, Data) {
        var request = URLRequest(url: base.appendingPathComponent(path), timeoutInterval: timeout)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: json)
        do {
            let (data, response) = try await session.data(for: request)
            return ((response as? HTTPURLResponse)?.statusCode ?? 0, data)
        } catch is URLError {
            throw RunnerError.unreachable
        }
    }
}
