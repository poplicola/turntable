// Native launcher. Run the embedded, isolated Python directly, with no login shell.
import AppKit
import Foundation

let application = NSApplication.shared
application.setActivationPolicy(.regular)
let bundle = Bundle.main
let version = bundle.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? ""
let resources = bundle.bundleURL.appendingPathComponent("Contents/Resources")
let home =
  ProcessInfo.processInfo.environment["HOME"].map { URL(fileURLWithPath: $0) }
  ?? FileManager.default.homeDirectoryForCurrentUser
let receipt = home.appendingPathComponent(
  "Library/Application Support/Turntable/Codex/receipt.json")
let existing = FileManager.default.fileExists(atPath: receipt.path)
let prompt =
  "Use $turntable to make a Game Boy Color adventure about a dark lighthouse. Start with a slow orbit, zoom in, then let me glide to the tower. Build the ROM and test the ending."

func panel(_ title: String, _ detail: String, _ buttons: [String]) -> NSAlert {
  let dialog = NSAlert()
  dialog.messageText = title
  dialog.informativeText = detail
  if let icon = NSImage(contentsOf: resources.appendingPathComponent("Turntable.icns")) {
    dialog.icon = icon
  }
  for label in buttons {
    let button = dialog.addButton(withTitle: label)
    if label == "Cancel" { button.keyEquivalent = "\u{1b}" }
    if label == "Remove" { button.hasDestructiveAction = true }
  }
  return dialog
}

func show(_ dialog: NSAlert) -> NSApplication.ModalResponse {
  #if DIALOG_TEST
    return capture(dialog)
  #else
    application.activate(ignoringOtherApps: true)
    return dialog.runModal()
  #endif
}

func requestAction() -> String? {
  let summary = """
    Add the Turntable skill and game tools to Codex. The tools run on this Mac.

    New games go in “Turntable Games” in your home folder. Setup backs up existing Codex settings before changing them.
    """
  let choices = existing ? ["Install again", "Remove", "Cancel"] : ["Install", "Cancel"]
  let response = show(panel("Turntable \(version) for Codex", summary, choices))
  if response == .alertFirstButtonReturn { return "install" }
  if existing && response == .alertSecondButtonReturn {
    let confirm = panel(
      "Remove Turntable from Codex?",
      "This removes the installed skill, local server and its Codex entry. Your games stay where they are.",
      ["Cancel", "Remove"])
    if show(confirm) == .alertSecondButtonReturn { return "remove" }
  }
  return nil
}

func run(_ action: String) throws -> (Int32, String) {
  let process = Process()
  let pipe = Pipe()
  process.executableURL = resources.appendingPathComponent("runtime/bin/python3.12")
  process.arguments = ["-I", "-B", resources.appendingPathComponent("configure.py").path, action]
  process.currentDirectoryURL = resources
  process.standardOutput = pipe
  process.standardError = pipe
  let progress = panel(
    action == "install" ? "Setting up Turntable…" : "Removing Turntable…",
    action == "install"
      ? "Checking the game engine and connecting the tools." : "Checking the files you installed.",
    [])
  let indicator = NSProgressIndicator(frame: NSRect(x: 0, y: 0, width: 280, height: 20))
  indicator.isIndeterminate = true
  indicator.startAnimation(nil)
  progress.accessoryView = indicator
  #if !DIALOG_TEST
    progress.layout()
    progress.buttons.forEach { $0.isHidden = true }
    progress.window.center()
    progress.window.makeKeyAndOrderFront(nil)
  #endif
  defer { progress.window.orderOut(nil) }
  try process.run()
  while process.isRunning {
    RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.08))
  }
  let data = pipe.fileHandleForReading.readDataToEndOfFile()
  return (process.terminationStatus, String(decoding: data, as: UTF8.self))
}

func setup() throws {
  guard let action = requestAction() else { return }
  let (status, output) = try run(action)
  if status != 0 {
    let error = output.components(separatedBy: "Turntable Setup failed. ").last ?? output
    _ = show(panel("Turntable couldn't finish", String(error.suffix(700)), ["Close"]))
    exit(1)
  }
  if action == "remove" {
    _ = show(
      panel(
        "Turntable was removed",
        "Restart Codex to finish. Your games are still in your home folder.", ["Done"]))
  } else {
    let success = panel(
      "Turntable is ready",
      "The local tools passed their startup check. Restart Codex, open a fresh chat and paste this starter prompt.\n\n“\(prompt)”",
      ["Copy prompt", "Done"])
    if show(success) == .alertFirstButtonReturn {
      NSPasteboard.general.clearContents()
      NSPasteboard.general.setString(prompt, forType: .string)
    }
  }
}

do {
  try setup()
} catch {
  _ = show(panel("Turntable couldn't start", error.localizedDescription, ["Close"]))
  exit(1)
}
