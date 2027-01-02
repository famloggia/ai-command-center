import AppKit
import SwiftUI

// IDs always refer to the original snapshot, even when the list is filtered.
final class ProjectList: ObservableObject {
    let names: [String]
    @Published var query = "" {
        didSet {
            if selection != nil && selectedName == nil { selection = nil }
        }
    }
    @Published var selection: Int?

    init(names: [String]) { self.names = names }

    private func matches(_ index: Int) -> Bool {
        query.isEmpty || names[index].localizedCaseInsensitiveContains(query)
    }

    var results: [Int] { names.indices.filter(matches) }

    var selectedName: String? {
        guard let index = selection, names.indices.contains(index), matches(index) else { return nil }
        return names[index]
    }
}

struct ProjectCard: View {
    let name: String
    let close: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Label("Scheda progetto", systemImage: "folder.fill").foregroundColor(.accentColor)
                Spacer()
                Button("Chiudi scheda", action: close)
            }
            ScrollView {
                Text(verbatim: name).font(.title2).bold()
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }.frame(maxHeight: 76)
            Text("Cartella locale in ~/Projects · Solo nome, nessun file aperto.")
                .font(.callout).foregroundColor(.secondary)
        }.padding(14).background(Color.accentColor.opacity(0.08))
            .cornerRadius(12)
    }
}

struct Projects: View {
    @ObservedObject var model: ProjectList

    var body: some View {
        let results = model.results
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("I miei progetti").font(.largeTitle).bold()
                Spacer()
                Label("Solo lettura", systemImage: "lock.fill").foregroundColor(.secondary)
            }
            Text("Cartelle in ~/Projects · Elenco locale all’apertura").foregroundColor(.secondary)
            HStack {
                Image(systemName: "magnifyingglass")
                TextField("Cerca per nome", text: $model.query)
                Text("\(results.count) di \(model.names.count)").monospacedDigit()
            }
            if results.isEmpty {
                Spacer()
                Text(model.names.isEmpty ? "Nessuna cartella visibile in Projects." : "Nessun risultato. Prova un altro nome.")
                    .frame(maxWidth: .infinity)
                Spacer()
            } else {
                List(results, id: \.self, selection: $model.selection) { index in
                    HStack(spacing: 12) {
                        Image(systemName: "folder.fill").foregroundColor(.accentColor)
                        Text(verbatim: model.names[index]).lineLimit(2).help(model.names[index])
                    }.padding(.vertical, 6)
                }.listStyle(.inset).frame(minHeight: 100)
                if let name = model.selectedName {
                    ProjectCard(name: name) { model.selection = nil }
                } else {
                    Text("Seleziona un progetto per vedere la scheda.").foregroundColor(.secondary)
                }
            }
            Text("Per aggiornare l’elenco, chiudi e riapri la finestra.").font(.callout).foregroundColor(.secondary)
        }.padding(24).frame(minWidth: 480, minHeight: 460)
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
let model = ProjectList(names: names)
let view = Projects(model: model)
window.contentView = NSHostingView(rootView: view)
window.center()
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
if check {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) {
        guard window.isVisible, window.contentView?.window === window,
              model.results == [0, 1, 2], model.selectedName == nil else { exit(2) }
        func table(_ root: NSView) -> NSTableView? {
            if let list = root as? NSTableView { return list }
            for child in root.subviews {
                if let list = table(child) { return list }
            }
            return nil
        }
        guard let list = table(window.contentView!), list.numberOfRows == 3 else { exit(9) }
        list.selectRowIndexes(IndexSet(integer: 1), byExtendingSelection: false)
        guard model.selectedName == "Beta sintetico" else { exit(10) }
        print("PASS native selection")
        model.query = "BETA"
        guard model.results == [1], model.selectedName == "Beta sintetico" else { exit(3) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) {
            guard model.selectedName == "Beta sintetico", list.selectedRow == 0 else { exit(11) }
            model.query = "Alfa"
            guard model.selection == nil, model.selectedName == nil else { exit(4) }
            model.query = ""
            guard model.selectedName == nil else { exit(5) }
            model.selection = 2
            guard model.selectedName == "Prova locale" else { exit(6) }
            model.selection = nil
            guard model.selectedName == nil else { exit(7) }
            model.query = "missing"
            guard model.results.isEmpty else { exit(8) }
            print("PASS synthetic window, search, selection and dismissal")
            window.performClose(nil)
        }
    }
}
app.run()
