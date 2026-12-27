import Cocoa
import WebKit
#if DISTRIBUTION
import Sparkle
#endif

final class Job {
    let process = Process()
    let input = Pipe()
    let output = Pipe()
    var buffer = Data()
    var downloading = false
    let stream = DispatchQueue(label: "desk.pipe")
    func write(_ bytes: Data) {
        stream.async { [weak self] in
            do { try self?.input.fileHandleForWriting.write(contentsOf: bytes) } catch {}
        }
    }
    func finish() {
        stream.async { [weak self] in try? self?.input.fileHandleForWriting.close() }
    }
}

final class Desk: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate, NSWindowDelegate {
    var win: NSWindow!
    var web: WKWebView!
    var editorDirty = false
    var activeAgents = false
    #if DISTRIBUTION
    var updater: SPUStandardUpdaterController?
    #endif
    var python: URL {
        #if DISTRIBUTION
        return src.appendingPathComponent("Runtime/bin/python3")
        #else
        return URL(fileURLWithPath:"/usr/bin/python3")
        #endif
    }
    let scheduler = Job()
    var jobs = [String:Job]()
    let src = Bundle.main.resourceURL!
    let test = CommandLine.arguments.contains("--self-test")
    func applicationDidFinishLaunching(_ notification: Notification) {
        // Tailscale's macOS binary selects its command interface when TERM is set.
        setenv("TERM", "xterm-256color", 1)
        let home = NSHomeDirectory()
        setenv("PATH", "/opt/homebrew/bin:/usr/local/bin:\(home)/.local/bin:\(home)/.opencode/bin:/usr/bin:/bin:/usr/sbin:/sbin", 1)
        #if DISTRIBUTION
        if !test && offerInstall() { return }
        #endif
        let menu = NSMenu()
        let main = NSMenu()
        main.addItem(withTitle:"About OpenCode Desk",action:#selector(NSApplication.orderFrontStandardAboutPanel(_:)),keyEquivalent:"")
        main.addItem(withTitle:"Set up Desk…",action:#selector(setup),keyEquivalent:",").target=self
        #if DISTRIBUTION
        if !test {
            updater = SPUStandardUpdaterController(startingUpdater:true,updaterDelegate:nil,userDriverDelegate:nil)
            main.addItem(withTitle:"Check for Updates…",action:#selector(SPUStandardUpdaterController.checkForUpdates(_:)),keyEquivalent:"").target=updater
            main.addItem(withTitle:"Update Settings…",action:#selector(updateOptions),keyEquivalent:"").target=self
        }
        #endif
        main.addItem(.separator())
        main.addItem(withTitle:"Hide OpenCode Desk",action:#selector(NSApplication.hide(_:)),keyEquivalent:"h")
        main.addItem(withTitle:"Quit OpenCode Desk",action:#selector(NSApplication.terminate(_:)),keyEquivalent:"q")
        menu.addItem(withTitle:"OpenCode Desk",action:nil,keyEquivalent:"").submenu=main
        let edit=NSMenu(title:"Edit")
        for (name,act,key) in [("Undo","undo:","z"),("Cut","cut:","x"),("Copy","copy:","c"),("Paste","paste:","v"),("Select All","selectAll:","a")] {
            edit.addItem(withTitle:name, action:Selector(act),keyEquivalent:key)
        }
        menu.addItem(withTitle:"Edit",action:nil,keyEquivalent:"").submenu=edit
        let windowMenu=NSMenu(title:"Window")
        windowMenu.addItem(withTitle:"Minimize",action:#selector(NSWindow.performMiniaturize(_:)),keyEquivalent:"m")
        windowMenu.addItem(withTitle:"Close",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        menu.addItem(withTitle:"Window",action:nil,keyEquivalent:"").submenu=windowMenu
        let help = NSMenu(title:"Help")
        help.addItem(withTitle:"Show setup guides",action:#selector(showGuides),keyEquivalent:"?").target=self
        menu.addItem(withTitle:"Help",action:nil,keyEquivalent:"").submenu=help
        NSApp.mainMenu=menu
        let conf=WKWebViewConfiguration()
        conf.websiteDataStore = .nonPersistent()
        conf.userContentController.add(self,name:"desk")
        conf.preferences.javaScriptCanOpenWindowsAutomatically=false
        web=WKWebView(frame:.zero,configuration:conf)
        web.navigationDelegate=self
        web.setValue(false,forKey:"drawsBackground")
        let frame=NSScreen.main?.visibleFrame ?? NSRect(x:0,y:0,width:1300,height:900)
        let rect=NSRect(x:0,y:0,width:min(1320,frame.width-44),height:min(880,frame.height-64))
        win=NSWindow(contentRect:rect,styleMask:[.titled,.closable,.miniaturizable,.resizable],backing:.buffered,defer:false)
        win.title="OpenCode Desk"
        win.appearance=NSAppearance(named:.darkAqua)
        win.backgroundColor=NSColor(calibratedWhite:0.07,alpha:1)
        win.minSize=NSSize(width:860,height:570)
        win.isReleasedWhenClosed=false
        win.contentView=web
        win.delegate=self
        win.center()
        if !test {win.setFrameAutosaveName("opencodeDeskMain");win.makeKeyAndOrderFront(nil);NSApp.activate(ignoringOtherApps:true)}
        if !test {
            let p = scheduler.process
            p.executableURL=python
            p.currentDirectoryURL=src
            p.arguments=["-EsBu",src.appendingPathComponent("tracks.py").path]
            p.standardInput=scheduler.input
            p.standardOutput=FileHandle.nullDevice
            p.standardError=FileHandle.nullDevice
            try? p.run()
        }
        web.loadFileURL(src.appendingPathComponent("index.html"),allowingReadAccessTo:src)
    }
    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        let u=navigationAction.request.url
        decisionHandler((u?.standardizedFileURL==src.appendingPathComponent("index.html").standardizedFileURL && navigationAction.targetFrame?.isMainFrame==true) ? .allow : .cancel)
    }
    func webView(_ webView:WKWebView,didFinish navigation:WKNavigation!) {
        guard test else {return}
        DispatchQueue.main.asyncAfter(deadline:.now()+6){[self] in
            web.evaluateJavaScript("window.stationHealth()"){result,error in
                print(result ?? "UI unavailable")
                if error != nil {print("Failed to read UI status")}
                NSApp.terminate(nil)
            }
        }
    }
    #if DISTRIBUTION
    func offerInstall() -> Bool {
        let app = Bundle.main.bundleURL
        let homeApps = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Applications")
        if app.path.hasPrefix("/Applications/") || app.deletingLastPathComponent().path == homeApps.path { return false }
        let prompt=NSAlert()
        prompt.messageText="Install OpenCode Desk?"
        prompt.informativeText="Copy Desk to your Applications folder so you can open it anytime and receive updates."
        prompt.addButton(withTitle:"Install and Open")
        prompt.addButton(withTitle:"Quit")
        if prompt.runModal() != .alertFirstButtonReturn { NSApp.terminate(nil);return true }
        do {
            try FileManager.default.createDirectory(at:homeApps,withIntermediateDirectories:true)
            let dest=homeApps.appendingPathComponent("OpenCode Desk Community.app")
            if FileManager.default.fileExists(atPath:dest.path) {
                prompt.messageText="Desk is already in your Applications folder."
                prompt.informativeText="Quit Desk, then drag the new app onto the old copy in Finder and select Replace."
                prompt.buttons[0].title="Show in Finder"
                if prompt.runModal() == .alertFirstButtonReturn {NSWorkspace.shared.activateFileViewerSelecting([dest])}
                NSApp.terminate(nil);return true
            }
            try FileManager.default.copyItem(at:app,to:dest)
            let config=NSWorkspace.OpenConfiguration()
            config.createsNewApplicationInstance=true
            NSWorkspace.shared.openApplication(at:dest,configuration:config){_,error in
                DispatchQueue.main.async {
                    if let e=error { NSAlert(error:e).runModal() }
                    NSApp.terminate(nil)
                }
            }
        } catch { NSAlert(error:error).runModal();NSApp.terminate(nil) }
        return true
    }
    @objc func updateOptions(){
        guard let u=updater?.updater else {return}
        let a=NSAlert()
        a.messageText="Update OpenCode Desk"
        a.informativeText="Desk checks GitHub for signed releases. Current setting: " + (u.automaticallyChecksForUpdates ? (u.automaticallyDownloadsUpdates ? "Automatic" : "Notify me") : "Manual")
        a.addButton(withTitle:"Notify me");a.addButton(withTitle:"Automatic");a.addButton(withTitle:"Manual");a.addButton(withTitle:"Cancel")
        switch a.runModal() {
        case .alertFirstButtonReturn: u.automaticallyChecksForUpdates=true; u.automaticallyDownloadsUpdates=false
        case .alertSecondButtonReturn: u.automaticallyChecksForUpdates=true; u.automaticallyDownloadsUpdates=true
        case .alertThirdButtonReturn: u.automaticallyDownloadsUpdates=false; u.automaticallyChecksForUpdates=false
        default: break
        }
    }
    #endif
    @objc func setup(){web.evaluateJavaScript("window.openSetup?.()")}
    func resource(_ key:String) {
        if key=="guide" {
            NSWorkspace.shared.open(src.appendingPathComponent("Guides/Headless Mac setup.txt"))
            return
        }
        let apps=["client":"OpenCode","ollama":"Ollama","tailscale":"Tailscale"]
        let links=["client":"https://opencode.ai/download","ollama":"https://ollama.com/download/mac","tailscale":"https://tailscale.com/download/mac",
                   "battery":"x-apple.systempreferences:com.apple.Battery-Settings.extension",
                   "sharing":"x-apple.systempreferences:com.apple.Sharing-Settings.extension",
                   "models":"https://ollama.com/library/qwen3",
                   "accounts":"https://opencode.ai/docs/providers/"]
        if let name=apps[key] {
            let url=URL(fileURLWithPath:"/Applications/"+name+".app")
            if FileManager.default.fileExists(atPath:url.path) {NSWorkspace.shared.open(url);return}
        }
        if let link=links[key], let url=URL(string:link) {NSWorkspace.shared.open(url)}
    }
    @objc func showGuides() {
        NSWorkspace.shared.open(src.appendingPathComponent("Guides"))
    }
    func send(_ name:String,_ line:String) {
        web.callAsyncJavaScript("window.deliver(job, JSON.parse(line))",arguments:["job":name,"line":line],in:nil,in:.page,completionHandler:nil)
    }
    func userContentController(_ controller:WKUserContentController,didReceive message:WKScriptMessage) {
        guard message.frameInfo.isMainFrame, message.webView===web, message.frameInfo.request.url?.standardizedFileURL==src.appendingPathComponent("index.html").standardizedFileURL,
              let q=message.body as? [String:Any],let name=q["job"] as? String, name.count<128,
              let op=q["op"] as? String, var bytes=try? JSONSerialization.data(withJSONObject:q) else {return}
        if op=="editorDirty" {editorDirty=q["dirty"] as? Bool ?? false;return}
        if op=="agentStatus" {activeAgents=q["active"] as? Bool ?? false;return}
        if op=="resource" { resource(q["key"] as? String ?? "");return }
        if op=="setup", let action=q["action"] as? String, ["key","authorize"].contains(action) {
            let a=NSAlert()
            a.messageText=action=="key" ? "Create a dedicated SSH key?" : "Allow this controller to run commands?"
            a.informativeText=action=="key" ? "Desk will store a key without a passphrase in your private .ssh folder for unattended work. Protect this Mac with FileVault. Share only the public line." : "This grants shell access to your files and programs as this user. Only approve the exact public line copied from your own Mac.\n\n"+String((q["line"] as? String ?? "").prefix(240))
            a.addButton(withTitle:"Cancel"); a.addButton(withTitle:action=="key" ? "Create key" : "Allow access")
            if test || a.runModal() != .alertSecondButtonReturn {send(name,"{\"error\":\"Cancelled.\"}");send(name,"{\"closed\":true}");return}
        }
        if op=="stopDownload" {
            if let j=jobs[name],j.downloading,j.process.isRunning {j.process.terminate()}
            return
        }
        bytes.append(10)
        if ["size","type","stop"].contains(op) {jobs[name]?.write(bytes);return}
        if op=="copy" {
            if let value=q["value"] as? String, value.utf8.count<2048 {
                NSPasteboard.general.clearContents()
                NSPasteboard.general.setString(value, forType:.string)
            }
            return
        }
        guard ["setup","list","preview","open","observatory","research","providers","folders","project","editor","tracks","workers","capabilities","recommend"].contains(op),jobs[name]==nil else {return}
        if jobs.count>=38 {send(name,"{\"error\":\"Desk is busy. Retry after closing a terminal.\",\"closed\":true}");return}
        let j=Job()
        j.downloading = op=="setup" && q["action"] as? String == "pull"
        jobs[name]=j
        let p=j.process
        p.executableURL=python
        p.currentDirectoryURL=src
        p.arguments=["-EsBu",src.appendingPathComponent("bridge.py").path]
        p.standardInput=j.input
        p.standardOutput=j.output
        p.standardError=FileHandle.nullDevice
        do {try p.run()} catch {jobs.removeValue(forKey:name); send(name,"{\"error\":\"Cannot start the local reader.\"}");return}
        j.write(bytes)
        DispatchQueue.global(qos:.userInitiated).async { [self,j] in
            while true {
                let part=j.output.fileHandleForReading.availableData
                if part.isEmpty {break}
                j.buffer.append(part)
                while let i=j.buffer.firstIndex(of:10) {
                    if let s=String(data:j.buffer[..<i],encoding:.utf8) {
                        DispatchQueue.main.async {self.send(name,s)}
                    }
                    j.buffer.removeSubrange(...i)
                }
            }
            p.waitUntilExit()
            DispatchQueue.main.async {
                self.jobs.removeValue(forKey:name)
                self.send(name,"{\"closed\":true,\"code\":\(p.terminationStatus)}")
            }
        }
    }
    func windowShouldClose(_ sender:NSWindow)->Bool {NSApp.terminate(nil);return false}
    func applicationShouldTerminate(_ sender:NSApplication)->NSApplication.TerminateReply {
        let hasTerminals=jobs.keys.contains(where:{$0.hasPrefix("live-")})
        if !test && (editorDirty || activeAgents || hasTerminals) {
            let prompt=NSAlert()
            prompt.messageText="Quit OpenCode Desk?"
            prompt.informativeText=[editorDirty ? "Unsaved file edits will be lost." : "",activeAgents ? "Running agents will be interrupted. Pending tasks stay queued for next launch." : "",hasTerminals ? "Live terminals will disconnect." : ""].filter{!$0.isEmpty}.joined(separator:" ")
            prompt.addButton(withTitle:"Keep open");prompt.addButton(withTitle:"Quit Desk")
            if prompt.runModal() != .alertSecondButtonReturn {return .terminateCancel}
        }
        scheduler.finish()
        for job in jobs.values {job.finish()}
        return .terminateNow
    }
    func applicationShouldHandleReopen(_ sender:NSApplication, hasVisibleWindows flag:Bool)->Bool {
        win.makeKeyAndOrderFront(nil);return true
    }
}
signal(SIGPIPE,SIG_IGN)
let app=NSApplication.shared
let controller=Desk()
app.delegate=controller
app.setActivationPolicy(.regular)
app.run()
