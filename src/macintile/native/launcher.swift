// Macintile.app's executable, built by `macintile service enable`.
//
// It runs the command written in $XDG_STATE_HOME/macintile/command (one
// argument per line; ~/.local/state by default) as a child process and
// waits for it. Running it as a child, not exec'ing it, makes macOS
// attribute the child's Accessibility use to this app, so the permission
// is granted to "Macintile" rather than to Python. SIGINT, SIGTERM and
// SIGHUP are passed on to the child, which restores windows on the way
// out; the launcher exits with the child's status.
//
// The command lives outside the bundle so that reinstalling never changes
// the app, which would make macOS forget its permission.

import Foundation

func fail(_ message: String) -> Never {
    FileHandle.standardError.write(Data("macintile launcher: \(message)\n".utf8))
    exit(0)  // 0: launchd must not restart a launcher that cannot work
}

let env = ProcessInfo.processInfo.environment
let home = FileManager.default.homeDirectoryForCurrentUser.path
let stateDir = env["XDG_STATE_HOME"] ?? "\(home)/.local/state"
let commandFile = "\(stateDir)/macintile/command"

guard let text = try? String(contentsOfFile: commandFile, encoding: .utf8) else {
    fail("cannot read \(commandFile); run `macintile service enable`")
}
let argv = text.split(separator: "\n").map(String.init).filter { !$0.isEmpty }
guard let exe = argv.first, FileManager.default.isExecutableFile(atPath: exe) else {
    fail("\(argv.first ?? "(empty)") is not executable; run `macintile service enable` again")
}

let child = Process()
child.executableURL = URL(fileURLWithPath: exe)
child.arguments = Array(argv.dropFirst())

var signalSources: [DispatchSourceSignal] = []
for sig in [SIGINT, SIGTERM, SIGHUP] {
    signal(sig, SIG_IGN)
    let source = DispatchSource.makeSignalSource(signal: sig, queue: .main)
    source.setEventHandler {
        if child.isRunning { kill(child.processIdentifier, sig) }
    }
    source.resume()
    signalSources.append(source)
}

child.terminationHandler = { process in
    exit(process.terminationReason == .uncaughtSignal ? 1 : process.terminationStatus)
}
do {
    try child.run()
} catch {
    fail("cannot start \(exe): \(error)")
}
dispatchMain()
