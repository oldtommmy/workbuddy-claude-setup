import Cocoa

func workbuddyRoot() -> String? {
    let fm = FileManager.default
    let home = NSHomeDirectory()
    let cfg = home + "/.config/wb-api/root"
    if let raw = try? String(contentsOfFile: cfg, encoding: .utf8) {
        let p = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if !p.isEmpty && fm.isExecutableFile(atPath: p + "/workbuddy") { return p }
    }
    let parent = Bundle.main.bundleURL.deletingLastPathComponent().path
    let candidates = [
        parent + "/workbuddy-native",
        parent + "/wb-api-native",
        parent + "/wb-api",
        home + "/workbuddy-claude-setup/workbuddy-native",
        home + "/wb-api-setup/workbuddy-native",
        home + "/coding/tools/workbuddy-native",
        home + "/Downloads/workbuddy-claude-setup/workbuddy-native",
        home + "/workbuddy-native"
    ]
    for c in candidates where fm.isExecutableFile(atPath: c + "/workbuddy") {
        return c
    }
    return nil
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        DispatchQueue.global(qos: .userInitiated).async {
            guard let root = workbuddyRoot() else {
                DispatchQueue.main.async {
                    let a = NSAlert()
                    a.messageText = "找不到 workbuddy-native"
                    a.informativeText = "请先运行 workbuddy-claude-setup/install-launcher.sh，或把 wb-api.app 放在 workbuddy-native 同一目录下。"
                    a.alertStyle = .warning
                    a.runModal()
                    NSApp.terminate(nil)
                }
                return
            }
            let p = Process()
            p.executableURL = URL(fileURLWithPath: root + "/workbuddy")
            p.arguments = ["start"]
            p.currentDirectoryURL = URL(fileURLWithPath: root)
            var env = ProcessInfo.processInfo.environment
            env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
            p.environment = env
            let pipe = Pipe()
            p.standardOutput = pipe
            p.standardError = pipe
            var output = ""
            var ok = false
            do {
                try p.run()
                let data = pipe.fileHandleForReading.readDataToEndOfFile()
                p.waitUntilExit()
                output = String(data: data, encoding: .utf8) ?? ""
                ok = p.terminationStatus == 0
            } catch {
                output = "无法启动 workbuddy: \(error.localizedDescription)"
            }
            DispatchQueue.main.async {
                if ok {
                    NSWorkspace.shared.open(URL(string: "http://127.0.0.1:7864")!)
                    NSApp.terminate(nil)
                } else {
                    let a = NSAlert()
                    a.messageText = "WorkBuddy 启动失败"
                    a.informativeText = output.isEmpty ? "workbuddy start 返回非 0" : output
                    a.alertStyle = .warning
                    a.runModal()
                    NSApp.terminate(nil)
                }
            }
        }
    }
}

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
