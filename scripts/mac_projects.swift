import AppKit
import SwiftUI

struct Projects: View {
    let names: [String]
    @State private var query = ""

    func filtered(_ query: String) -> [String] {
        query.isEmpty ? names : names.filter { $0.localizedCaseInsensitiveContains(query) }
    }

    var body: some View {
        let results = filtered(query)
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("I miei progetti").font(.largeTitle).bold()
                Spacer()
                Label("Solo lettura", systemImage: "lock.fill").foregroundColor(.secondary)
            }
            Text("Cartelle in ~/Projects · Elenco locale all’apertura").foregroundColor(.secondary)
            HStack {
                Image(systemName: "magnifyingglass")
                TextField("Cerca per nome", text: $query)
                Text("\(results.count) di \(names.count)").monospacedDigit()
            }
            if results.isEmpty {
                Spacer()
                Text(names.isEmpty ? "Nessuna cartella visibile in Projects." : "Nessun risultato. Prova un altro nome.")
                    .frame(maxWidth: .infinity)
                Spacer()
            } else {
                List(Array(results.enumerated()), id: \.offset) { row in
                    HStack(spacing: 12) {
                        Image(systemName: "folder.fill").foregroundColor(.accentColor)
                        Text(verbatim: row.element).lineLimit(2).help(row.element)
                    }.padding(.vertical, 6)
                }.listStyle(.inset)
            }
            Text("Per aggiornare l’elenco, chiudi e riapri la finestra.").font(.callout).foregroundColor(.secondary)
        }.padding(24).frame(minWidth: 480, minHeight: 340)
    }
}

final class Delegate: NSObject, NSApplicationDelegate {
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

let check = Array(CommandLine.arguments.dropFirst()) == ["--check-ui"]
let names: [String]
if check {
    names = ["Alfa sintetico", "Beta sintetico", "Prova locale"]
} else {
    guard CommandLine.arguments.count == 1,
          let input = try? JSONDecoder().decode([String].self, from: FileHandle.standardInput.readDataToEndOfFile())
    else { exit(1) }
    names = input
}
let app = NSApplication.shared
let delegate = Delegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 640, height: 510),
                      styleMask: [.titled, .closable, .miniaturizable, .resizable],
                      backing: .buffered, defer: false)
window.isReleasedWhenClosed = false
window.isRestorable = false
window.sharingType = .none
window.title = "AI Command Center · Personale"
let view = Projects(names: names)
window.contentView = NSHostingView(rootView: view)
window.center()
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
if check {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) {
        guard window.isVisible, window.contentView?.window === window,
              view.filtered("").count == 3,
              view.filtered("BETA") == ["Beta sintetico"],
              view.filtered("missing").isEmpty else { exit(2) }
        print("PASS synthetic window and search")
        window.performClose(nil)
    }
}
app.run()
