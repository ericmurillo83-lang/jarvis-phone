import Foundation
import Security

/// The app's two keys. They stay in this iPhone's Keychain and are never backed up to another device.
struct KeyStore {
    /// For iCTRL on this iPhone.
    static let runner = KeyStore(account: "ictrl")
    /// For your PC, the PC.
    static let pc = KeyStore(account: "pc")

    let account: String

    private var query: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword,
         kSecAttrService as String: "phone.jarvis.app",
         kSecAttrAccount as String: account]
    }

    func load() -> Data? {
        var find = query
        find[kSecReturnData as String] = true
        var found: CFTypeRef?
        guard SecItemCopyMatching(find as CFDictionary, &found) == errSecSuccess else { return nil }
        return found as? Data
    }

    func save(_ key: Data) -> Bool {
        clear()
        var item = query
        item[kSecValueData as String] = key
        item[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        return SecItemAdd(item as CFDictionary, nil) == errSecSuccess
    }

    func clear() {
        SecItemDelete(query as CFDictionary)
    }
}
