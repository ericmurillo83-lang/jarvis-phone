import Foundation

/// The PC. Reached only over the household's private Tailscale network, with this phone's own key.
enum PC {
    struct Job: Decodable, Equatable {
        var id: Int
        /// "working", "needs_phone" (your PC is holding it until phone control is on), "asking", "done", "failed" or "stopped"
        var state: String
        var step: String
        var answer: String
        /// The heading for the answer, when your PC has a better one than "Done".
        var title: String?
        /// Buttons to answer with.
        var choices: [Choice]?
        /// It uses the screen of this iPhone.
        var phone: Bool?

        var isWorking: Bool { state == "working" }
        var needsPhone: Bool { state == "needs_phone" }
    }

    struct Choice: Decodable, Equatable {
        var title: String
        /// What tapping it says to your PC.
        var ask: String
    }

    struct Settings: Decodable, Equatable {
        var sections: [Section]
        var suggestions: [String]?
        /// Names your PC knows, so the talk button spells them right.
        var hints: [String]?

        /// The ones that belong on the main screen.
        var quick: [Row] { sections.flatMap(\.rows).filter { $0.quick == true } }
    }

    struct Section: Decodable, Equatable {
        var title: String?
        var rows: [Row]
        var footer: String?
    }

    struct Row: Decodable, Equatable, Identifiable {
        var id: String
        /// "choice", "switch", "secret", "text", "number", "button" or anything else for plain words
        var kind: String
        var title: String
        var value: String?
        var detail: String?
        var quick: Bool?
        var options: [Option]?
    }

    struct Option: Decodable, Equatable, Identifiable {
        var id: String
        var title: String
    }

    enum Failure: LocalizedError {
        case notLinked, away, busy, other
        case said(String)

        var errorDescription: String? {
            switch self {
            case .notLinked: "This iPhone isn't linked to your PC yet."
            case .away: "Can't reach your PC. Check that Tailscale is on."
            case .busy: "Your PC is still working on the last one."
            case .other: "Your PC couldn't take that. Try saying it another way."
            case let .said(words): words
            }
        }
    }

    /// Where your PC answers, on your own Tailscale network. The setup window sends it along with the link code.
    private static var base: URL? { UserDefaults.standard.string(forKey: "pc").flatMap(place) }

    /// Only an address on a private Tailscale network counts: nothing else can become "your PC".
    static func place(_ address: String) -> URL? {
        guard let parts = URLComponents(string: address), parts.scheme == "https", let host = parts.host, host.hasSuffix(".ts.net"),
              parts.user == nil, parts.password == nil, parts.path.isEmpty, parts.query == nil, parts.fragment == nil else { return nil }
        return parts.url
    }

    private static let session: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.requestCachePolicy = .reloadIgnoringLocalCacheData
        return URLSession(configuration: configuration)
    }()

    static var isLinked: Bool { base != nil && KeyStore.pc.load() != nil }

    static func link(code: String, at address: URL) async throws {
        struct Reply: Decodable { var key: String }
        let reply: Reply = try decode(await send("link", ["code": code], signed: false, to: address))
        guard KeyStore.pc.save(Data(reply.key.utf8)) else { throw Failure.other }
        UserDefaults.standard.set(address.absoluteString, forKey: "pc")
    }

    /// Your PC decides whether it needs this iPhone's screen. If it does, the job waits for `go`.
    static func ask(_ text: String) async throws -> Job { try decode(await send("ask", ["text": text, "app": "2"], timeout: 30)) }
    static func go(_ id: Int) async throws -> Job { try decode(await send("go", ["id": String(id)])) }
    static func job() async throws -> Job { try decode(await send("job", nil)) }
    static func settings() async throws -> Settings { try decode(await send("settings", nil)) }
    static func change(_ id: String, to value: String) async throws -> Settings {
        try decode(await send("settings", ["id": id, "value": value], timeout: 30))
    }

    /// Your PC turns phone control off by itself after ten quiet minutes.
    static func turnedOn() async { _ = try? await send("on", [:]) }
    static func stopped() async { _ = try? await send("stop", [:]) }

    /// Answered when this job is over and phone control is off again. For JobWaiter.
    static func waitRequest(_ id: Int) -> URLRequest? {
        guard let base, let key = KeyStore.pc.load() else { return nil }
        let place = base.appendingPathComponent("wait").appending(queryItems: [URLQueryItem(name: "id", value: String(id))])
        var request = URLRequest(url: place, timeoutInterval: 300)
        sign(&request, key)
        return request
    }

    private static func sign(_ request: inout URLRequest, _ key: Data) {
        request.setValue("Bearer " + String(decoding: key, as: UTF8.self), forHTTPHeaderField: "Authorization")
    }

    private static func decode<Reply: Decodable>(_ data: Data) throws -> Reply {
        guard let reply = try? JSONDecoder().decode(Reply.self, from: data) else { throw Failure.other }
        return reply
    }

    private static func send(_ path: String, _ json: [String: String]?, signed: Bool = true, to address: URL? = nil,
                             timeout: TimeInterval = 12) async throws -> Data {
        guard let base = address ?? base else { throw Failure.notLinked }
        var request = URLRequest(url: base.appendingPathComponent(path), timeoutInterval: timeout)
        if let json {
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONEncoder().encode(json)
        }
        if signed {
            guard let key = KeyStore.pc.load() else { throw Failure.notLinked }
            sign(&request, key)
        }
        guard let (data, response) = try? await session.data(for: request) else { throw Failure.away }
        switch (response as? HTTPURLResponse)?.statusCode ?? 0 {
        case 200: return data
        case 401, 403:
            if signed { KeyStore.pc.clear() }
            throw Failure.notLinked
        case 409: throw Failure.busy
        case 502, 503, 504: throw Failure.away
        default:
            struct Reply: Decodable { var say: String }
            if let reply: Reply = try? decode(data) { throw Failure.said(reply.say) }
            throw Failure.other
        }
    }
}
