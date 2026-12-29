import Foundation

// MARK: - PersonalBackend
//
// Personal build: no haynoi-server, no sign-in, no quota. The app calls an
// OpenAI-compatible API directly with the user's own key (kept in Keychain).
//
// Provider is chosen when the key is pasted (UserDefaults "apiProvider"):
//   kyma   → kymaapi.com — same models the original Haynoi uses (default)
//   openai → api.openai.com
//   groq   → api.groq.com (cheap, fast Whisper)
//
// Every model name can be overridden without rebuilding, e.g.:
//   defaults write com.trananhson.cookievoice sttModelQuality gpt-transcribe
enum PersonalBackend {
    enum Provider: String, CaseIterable { case kyma, openai, groq }

    static let providerDefaultsKey = "apiProvider"

    static var provider: Provider {
        if let raw = UserDefaults.standard.string(forKey: providerDefaultsKey),
           let p = Provider(rawValue: raw) { return p }
        return (HaynoiAuth.currentToken ?? "").hasPrefix("gsk_") ? .groq : .kyma
    }

    static func displayName(_ p: Provider) -> String {
        switch p {
        case .kyma:   return "Kyma"
        case .openai: return "OpenAI"
        case .groq:   return "Groq"
        }
    }

    static var providerName: String { displayName(provider) }

    static var baseURL: String {
        switch provider {
        case .kyma:   return "https://kymaapi.com/v1"
        case .openai: return "https://api.openai.com/v1"
        case .groq:   return "https://api.groq.com/openai/v1"
        }
    }

    static var transcribeURL: String { "\(baseURL)/audio/transcriptions" }
    static var chatURL: String { "\(baseURL)/chat/completions" }

    private static func override(_ key: String) -> String? {
        let v = UserDefaults.standard.string(forKey: key)?
            .trimmingCharacters(in: .whitespacesAndNewlines)
        return (v?.isEmpty ?? true) ? nil : v
    }

    /// Maps Haynoi's internal tier alias ("transcribe-quality" / "transcribe")
    /// to a real model name for the active provider.
    static func sttModel(forAlias alias: String) -> String {
        let quality = alias == "transcribe-quality"
        if let o = override(quality ? "sttModelQuality" : "sttModelFast") { return o }
        switch provider {
        case .kyma:   return quality ? "gpt-transcribe" : "whisper-v3-turbo"
        case .openai: return "gpt-4o-mini-transcribe"
        case .groq:   return quality ? "whisper-large-v3" : "whisper-large-v3-turbo"
        }
    }

    /// The gpt-4o transcribe family follows instruction prompts and returns
    /// per-token logprobs; Whisper treats the prompt as context only.
    static func isInstructionModel(_ model: String) -> Bool {
        model.contains("transcribe")
    }

    /// Logprobs are only known to work on the gpt-4o transcribe family; asking
    /// other models for them risks a 400 that would fail the dictation.
    static func supportsLogprobs(model: String) -> Bool {
        provider != .groq && model.hasPrefix("gpt-4o")
    }

    static var chatModel: String {
        if let o = override("chatModel") { return o }
        switch provider {
        case .kyma:   return "gemini-3.5-flash-lite"
        case .openai: return "gpt-4.1-mini"
        case .groq:   return "llama-3.3-70b-versatile"
        }
    }
}
