// App Cookie Edit: bật máy chủ (nếu chưa chạy), mở cửa sổ, nằm ở Dock. Mở thẳng một video: open "cookieedit://dji-0048"
// Phải là file chạy thật (không phải script) thì macOS mới xin quyền thư mục Tài liệu đúng tên Cookie Edit.
// Dựng lại: bash app/dung-app.sh  (dựng lại xong macOS có thể hỏi quyền thêm một lần)
import AppKit
let G = Bundle.main.object(forInfoDictionaryKey: "ThuMucDuAn") as? String ?? NSHomeDirectory() + "/cookie-edit"   // do dung-app.sh ghi vào
let cong = ProcessInfo.processInfo.environment["COOKIE_CONG"] ?? "8791", U = "http://127.0.0.1:" + cong
let LOG = NSHomeDirectory() + "/Library/Logs/cookie-edit.log"
final class App: NSObject, NSApplicationDelegate {
    var mayChu: Process?, ten = "", dangMo = false
    func song() -> Bool {
        var r = URLRequest(url: URL(string: U + "/api/ds")!); r.timeoutInterval = 2
        let s = DispatchSemaphore(value: 0); var ok = false
        URLSession.shared.dataTask(with: r) { _, p, _ in ok = (p as? HTTPURLResponse)?.statusCode == 200; s.signal() }.resume()
        s.wait(); return ok
    }
    func bao(_ t: String, _ m: String) { DispatchQueue.main.async { let a = NSAlert(); a.messageText = t; a.informativeText = m; NSApp.activate(ignoringOtherApps: true); a.runModal() } }
    func mo() {
        if dangMo { return }; dangMo = true
        DispatchQueue.global().async { defer { DispatchQueue.main.async { self.dangMo = false } }
            if !self.song() {
                // đọc thử: lần đầu macOS hỏi quyền và chờ anh bấm
                guard (try? Data(contentsOf: URL(fileURLWithPath: G + "/app/server.py"))) != nil else {
                    self.bao("Cookie Edit chưa được đọc thư mục Tài liệu", "Vào Cài đặt hệ thống > Quyền riêng tư & Bảo mật > Tệp và thư mục, bật Tài liệu cho Cookie Edit, rồi mở lại app."); return }
                FileManager.default.createFile(atPath: LOG, contents: nil)
                let p = Process(), h = FileHandle(forWritingAtPath: LOG)
                p.executableURL = URL(fileURLWithPath: G + "/.venv/bin/python"); p.arguments = ["app/server.py"]; p.currentDirectoryURL = URL(fileURLWithPath: G)
                p.standardOutput = h; p.standardError = h; p.standardInput = FileHandle.nullDevice
                do { try p.run() } catch { self.bao("Cookie Edit chưa mở được", error.localizedDescription); return }
                self.mayChu = p; var ok = false
                for _ in 0..<60 { if self.song() { ok = true; break }; if !p.isRunning { break }; usleep(400_000) }
                if !ok { self.bao("Cookie Edit chưa mở được", "Nhắn Claude: xem file ~/Library/Logs/cookie-edit.log"); return }
            }
            DispatchQueue.main.async { self.cuaSo() }
        }
    }
    func cuaSo() {
        let u = U + (ten.isEmpty ? "" : "/?ten=" + ten); ten = ""
        if FileManager.default.fileExists(atPath: "/Applications/Google Chrome.app") {
            let p = Process(); p.executableURL = URL(fileURLWithPath: "/usr/bin/open"); p.arguments = ["-na", "Google Chrome", "--args", "--app=" + u]; try? p.run()
        } else { NSWorkspace.shared.open(URL(string: u)!) }
    }
    func application(_ a: NSApplication, open L: [URL]) {
        if let t = L.first?.host, t.range(of: "^[A-Za-z0-9_][A-Za-z0-9_.-]*$", options: .regularExpression) != nil { ten = t }
        mo()
    }
    func applicationDidFinishLaunching(_ n: Notification) { DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { self.mo() } }
    func applicationShouldHandleReopen(_ a: NSApplication, hasVisibleWindows f: Bool) -> Bool { mo(); return false }
    func applicationShouldTerminate(_ a: NSApplication) -> NSApplication.TerminateReply {
        guard let p = mayChu, p.isRunning else { return .terminateNow }
        let c = Process(); c.executableURL = URL(fileURLWithPath: "/usr/bin/pgrep"); c.arguments = ["-P", String(p.processIdentifier)]; c.standardOutput = FileHandle.nullDevice
        try? c.run(); c.waitUntilExit()
        if c.terminationStatus == 0 {
            let q = NSAlert(); q.messageText = "Đang xuất hoặc cắt video"; q.informativeText = "Thoát bây giờ sẽ mất phần đang làm."
            q.addButton(withTitle: "Chờ làm xong"); q.addButton(withTitle: "Vẫn thoát"); if q.runModal() == .alertFirstButtonReturn { return .terminateCancel }
        }
        p.terminate(); return .terminateNow
    }
}
let app = NSApplication.shared, d = App(); app.delegate = d; app.setActivationPolicy(.regular)
let bar = NSMenu(), i = NSMenuItem(), m = NSMenu(); bar.addItem(i); i.submenu = m
m.addItem(withTitle: "Thoát Cookie Edit", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q"); app.mainMenu = bar
app.run()
