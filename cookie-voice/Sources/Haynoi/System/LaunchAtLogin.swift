import ServiceManagement

enum LaunchAtLogin {
    static func set(enabled: Bool) {
        do {
            if enabled {
                try SMAppService.mainApp.register()
                NSLog("[Cookie Voice] Launch at login enabled")
            } else {
                try SMAppService.mainApp.unregister()
                NSLog("[Cookie Voice] Launch at login disabled")
            }
        } catch {
            NSLog("[Cookie Voice] Launch at login error: %@", error.localizedDescription)
        }
    }
}
