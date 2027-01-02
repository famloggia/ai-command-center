import AppKit
import SwiftUI
import CryptoKit

enum Phase: String, Codable, CaseIterable {
    case unset = "Da definire", planned = "Da iniziare", active = "In corso"
    case paused = "In pausa", finished = "Completato"
}

enum Priority: String, Codable, CaseIterable {
    case unset = "Da definire", low = "Bassa", normal = "Media", high = "Alta"
}

struct Note: Codable, Equatable {
    static let maxBytes = 4096
    var description = ""
    var phase = Phase.unset
    var priority = Priority.unset
}

struct Draft {
    var saved = Note()
    var edit = Note()
    var revision = 0
    var message = ""
    var dirty: Bool { saved != edit }
}

// Only the app's private directory is opened. Folder names never become paths.
struct NoteStore {
    let path: String
    enum Failure: Error { case unsafe, conflict, unavailable }

    func directory(create: Bool) throws -> Int32? {
        if create && mkdir(path, 0o700) != 0 && errno != EEXIST { throw Failure.unavailable }
        let fd = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW)
        if fd < 0 && errno == ENOENT && !create { return nil }
        guard fd >= 0 else { throw Failure.unavailable }
        var info = stat()
        guard fstat(fd, &info) == 0, info.st_uid == getuid(), info.st_mode & 0o077 == 0 else {
            close(fd)
            throw Failure.unsafe
        }
        return fd
    }

    func key(_ name: String) -> String {
        SHA256.hash(data: Data(name.utf8)).map { String(format: "%02x", $0) }.joined()
    }

    func load(_ name: String) throws -> Draft {
        guard let dir = try directory(create: false) else { return Draft() }
        defer { close(dir) }
        let prefix = key(name)
        var draft = Draft()
        while true {
            let next = draft.revision + 1
            let fd = openat(dir, "\(prefix).\(next)", O_RDONLY | O_NOFOLLOW | O_NONBLOCK)
            if fd < 0 && errno == ENOENT { return draft }
            guard fd >= 0 else { throw Failure.unsafe }
            defer { close(fd) }
            var info = stat()
            guard fstat(fd, &info) == 0, info.st_mode & S_IFMT == S_IFREG,
                  info.st_uid == getuid(), info.st_nlink == 1, info.st_mode & 0o077 == 0,
                  info.st_size > 0, info.st_size <= 32768 else { throw Failure.unsafe }
            let handle = FileHandle(fileDescriptor: fd, closeOnDealloc: false)
            guard let data = try handle.read(upToCount: 32769), data.count == info.st_size
            else { throw Failure.unsafe }
            let note = try JSONDecoder().decode(Note.self, from: data)
            guard note.description.utf8.count <= Note.maxBytes else { throw Failure.unsafe }
            draft = Draft(saved: note, edit: note, revision: next)
        }
    }

    // Exclusive creation preserves earlier revisions and rejects a stale window.
    func save(_ draft: Draft, for name: String) throws -> Draft {
        let data = try JSONEncoder().encode(draft.edit)
        guard draft.edit.description.utf8.count <= Note.maxBytes, data.count <= 32768,
              let dir = try directory(create: true) else { throw Failure.unavailable }
        defer { close(dir) }
        let next = draft.revision + 1
        let fd = openat(dir, "\(key(name)).\(next)", O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0o600)
        guard fd >= 0 else { throw errno == EEXIST ? Failure.conflict : Failure.unavailable }
        defer { close(fd) }
        let file = FileHandle(fileDescriptor: fd, closeOnDealloc: false)
        try file.write(contentsOf: data)
        try file.synchronize()
        return Draft(saved: draft.edit, edit: draft.edit, revision: next, message: "Salvata sul Mac")
    }
}

final class Notebook: ObservableObject {
    let store: NoteStore
    @Published var drafts: [Int: Draft] = [:]
    @Published var unavailable = Set<Int>()

    init(store: NoteStore) { self.store = store }

    func load(_ index: Int, name: String) {
        guard drafts[index] == nil else { return }
        do { drafts[index] = try store.load(name) }
        catch { unavailable.insert(index) }
    }

    func save(_ index: Int, name: String) {
        guard var draft = drafts[index], draft.dirty else { return }
        do { draft = try store.save(draft, for: name) }
        catch NoteStore.Failure.conflict {
            draft.message = "Altra versione presente. Copia la bozza prima di riaprire."
        } catch { draft.message = "Salvataggio non riuscito. Bozza in memoria." }
        drafts[index] = draft
    }
}

struct NoteEditor: View {
    @Binding var note: Note
    let dirty: Bool
    let message: String
    let save: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Descrizione").font(.headline)
            TextEditor(text: $note.description)
                .disableAutocorrection(true)
                .accessibilityLabel("Descrizione")
                .frame(height: 72)
                .overlay(RoundedRectangle(cornerRadius: 5).stroke(Color.secondary.opacity(0.35)))
            HStack {
                Picker("Stato", selection: $note.phase) {
                    ForEach(Phase.allCases, id: \.self) { Text(verbatim: $0.rawValue) }
                }
                Picker("Priorità", selection: $note.priority) {
                    ForEach(Priority.allCases, id: \.self) { Text(verbatim: $0.rawValue) }
                }
            }
            HStack {
                if note.description.utf8.count > Note.maxBytes {
                    Text("Descrizione troppo lunga. Riduci il testo.").foregroundColor(.red)
                } else {
                    Text(verbatim: message.isEmpty && dirty ? "Modifiche da salvare" : message)
                        .foregroundColor(.secondary)
                }
                Spacer()
                Button("Salva sul Mac", action: save)
                    .disabled(!dirty || note.description.utf8.count > Note.maxBytes)
            }
        }
    }
}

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
    let index: Int
    @ObservedObject var book: Notebook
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
            if let draft = book.drafts[index] {
                NoteEditor(note: Binding(
                    get: { book.drafts[index]?.edit ?? draft.edit },
                    set: { value in
                        var updated = book.drafts[index] ?? draft
                        updated.edit = value
                        updated.message = ""
                        book.drafts[index] = updated
                    }
                ), dirty: draft.dirty, message: draft.message) {
                    book.save(index, name: name)
                }
            } else if book.unavailable.contains(index) {
                Text("Archivio non disponibile. Scheda protetta da modifiche.").foregroundColor(.red)
            }
            Text("Dati manuali sul Mac · Nessun file del progetto aperto")
                .font(.callout).foregroundColor(.secondary)
        }.padding(14).background(Color.accentColor.opacity(0.08))
            .cornerRadius(12)
            .onAppear { book.load(index, name: name) }
    }
}

struct Projects: View {
    @ObservedObject var model: ProjectList
    @ObservedObject var book: Notebook

    var body: some View {
        let results = model.results
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("I miei progetti").font(.largeTitle).bold()
                Spacer()
                Label("Cartelle in sola lettura", systemImage: "lock.fill").foregroundColor(.secondary)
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
                        if book.drafts[index]?.dirty == true {
                            Image(systemName: "pencil.circle.fill").foregroundColor(.orange)
                                .accessibilityLabel("Bozza non salvata")
                        } else {
                            Image(systemName: "folder.fill").foregroundColor(.accentColor)
                        }
                        Text(verbatim: model.names[index]).lineLimit(2).help(model.names[index])
                    }.padding(.vertical, 6)
                }.listStyle(.inset).frame(minHeight: 100)
                if let name = model.selectedName, let index = model.selection {
                    ProjectCard(name: name, index: index, book: book) { model.selection = nil }.id(index)
                } else {
                    Text("Seleziona un progetto per vedere la scheda.").foregroundColor(.secondary)
                }
            }
            Text(book.drafts.values.contains(where: { $0.dirty }) ?
                "Bozze non salvate. Cerca le righe con la matita." :
                "Per aggiornare l’elenco, chiudi e riapri la finestra.").font(.callout).foregroundColor(.secondary)
        }.padding(24).frame(minWidth: 570, minHeight: 650)
    }
}

final class Delegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var book: Notebook?
    func windowShouldClose(_ sender: NSWindow) -> Bool {
        guard book?.drafts.values.contains(where: { $0.dirty }) == true else { return true }
        let alert = NSAlert()
        alert.messageText = "Ci sono modifiche non salvate."
        alert.informativeText = "Se esci ora, perderai le bozze. Le versioni salvate restano sul Mac."
        alert.addButton(withTitle: "Torna alle schede")
        alert.addButton(withTitle: "Esci senza salvare")
        return alert.runModal() == .alertSecondButtonReturn
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let current = sender.windows.first(where: { $0.isVisible && $0.delegate === self })
        else { return .terminateNow }
        return windowShouldClose(current) ? .terminateNow : .terminateCancel
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

func checkNotes(_ store: NoteStore) throws {
    let name = "Scheda sintetica"
    var draft = try store.load(name)
    guard draft.revision == 0, !FileManager.default.fileExists(atPath: store.path) else { exit(20) }
    draft.edit = Note(description: "Attività\n🌱", phase: .active, priority: .high)
    let first = try store.save(draft, for: name)
    let reopened = NoteStore(path: store.path)
    guard try reopened.load(name).edit == draft.edit,
          try reopened.load("Scheda diversa").revision == 0 else { exit(21) }
    do { _ = try reopened.save(draft, for: name); exit(22) }
    catch NoteStore.Failure.conflict {}
    var second = first
    second.edit.phase = .paused
    _ = try reopened.save(second, for: name)
    guard try store.load(name).edit == second.edit,
          FileManager.default.fileExists(atPath: store.path + "/" + store.key(name) + ".1")
    else { exit(23) }
    second.edit.description = String(repeating: "a", count: 4097)
    do { _ = try store.save(second, for: "Lungo"); exit(24) }
    catch NoteStore.Failure.unavailable {}
    let link = store.path + "-link"
    guard symlink(store.path, link) == 0 else { exit(25) }
    do { _ = try NoteStore(path: link).load(name); exit(26) }
    catch {}
    let alias = store.path + "/" + store.key("Alias") + ".1"
    guard symlink(store.path + "/" + store.key(name) + ".1", alias) == 0 else { exit(32) }
    do { _ = try store.load("Alias"); exit(33) }
    catch {}
    let bad = store.path + "/" + store.key("Corrotto") + ".1"
    let fd = open(bad, O_CREAT | O_EXCL | O_WRONLY, 0o600)
    guard fd >= 0 else { exit(27) }
    close(fd)
    do { _ = try store.load("Corrotto"); exit(28) }
    catch {}
    print("PASS private revisions, isolation, conflict, size, link and corruption")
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
let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 700, height: 710),
                      styleMask: [.titled, .closable, .miniaturizable, .resizable],
                      backing: .buffered, defer: false)
window.isReleasedWhenClosed = false
window.isRestorable = false
window.sharingType = .none
window.title = "AI Command Center · Personale"
let model = ProjectList(names: names)
let store: NoteStore
if check {
    store = NoteStore(path: NSTemporaryDirectory() + "acc-test-" + UUID().uuidString)
    do { try checkNotes(store) } catch { exit(29) }
} else {
    guard let home = getpwuid(getuid())?.pointee.pw_dir else { exit(1) }
    store = NoteStore(path: String(cString: home) + "/.ai-command-center-cards")
}
let book = Notebook(store: store)
delegate.book = book
window.delegate = delegate
let view = Projects(model: model, book: book)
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
            guard book.drafts[1]?.revision == 0 else { exit(30) }
            func editor(_ root: NSView) -> NSTextView? {
                if let text = root as? NSTextView, !text.isFieldEditor { return text }
                for child in root.subviews {
                    if let text = editor(child) { return text }
                }
                return nil
            }
            guard let text = editor(window.contentView!) else { exit(35) }
            text.insertText("Bozza", replacementRange: NSRange(location: 0, length: 0))
            guard book.drafts[1]?.edit.description == "Bozza" else { exit(36) }
            print("PASS native editor")
            book.drafts[1]?.edit.phase = .planned
            book.drafts[1]?.edit.priority = .normal
            let unsaved = book.drafts[1]?.edit
            book.load(0, name: names[0])
            guard book.drafts[0]?.edit == Note(), book.drafts[1]?.dirty == true else { exit(34) }
            book.save(1, name: names[1])
            let fresh = Notebook(store: store)
            fresh.load(1, name: names[1])
            guard book.drafts[1]?.revision == 1, fresh.drafts[1]?.edit == unsaved,
                  fresh.drafts[1]?.dirty == false
            else { exit(31) }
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
