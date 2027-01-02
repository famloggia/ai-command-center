let names = ["Confronto", "Altro"]
let store = NoteStore(path: CommandLine.arguments[1])
let name = names[0]
let base = try store.save(Draft(edit: Note(description: "Inizio")), for: name)
let local = Note(description: "Modifica locale", phase: .active, priority: .high,
                 nextAction: "Testo locale", due: "10/04/2027")
let remote = Note(description: "Modifica esterna", phase: .paused, priority: .low,
                  nextAction: "Testo esterno", due: "11/04/2027")
// MOUNT
func later(_ action: @escaping () -> Void) {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6, execute: action)
}
// The generated test view reports visible field rows and read failures.
var shown = [String: [String]]()
var failure: ReadProblem?
func observe(_ field: CardComparison.Field) {
    shown[field.id] = [field.local, field.disk]
}
func select(_ sheet: NSWindow, x: CGFloat) {
    for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
        let event = NSEvent.mouseEvent(with: type, location: NSPoint(x: x, y: 30),
            modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
            windowNumber: sheet.windowNumber, context: nil, eventNumber: 1, clickCount: 1, pressure: 1)!
        app.postEvent(event, atStart: false)
    }
}
func contents() throws -> [Data] {
    let dir = URL(fileURLWithPath: store.path)
    return try FileManager.default.contentsOfDirectory(atPath: store.path).sorted().map {
        try Data(contentsOf: dir.appendingPathComponent($0))
    }
}
func start() {
    guard reader.current == nil, var draft = book.drafts[0] else { exit(51) }
    draft.edit = local
    book.drafts[0] = draft
    model.selection = 0
    var external = base
    external.edit = remote
    guard var latest = try? store.save(external, for: name) else { exit(52) }
    book.save(0, name: name)
    guard book.problems[0] == .changed, let initial = try? contents() else { exit(53) }
    later {
        guard let editor = views(root).compactMap({ $0 as? NSTextView }).first(where: { !$0.isFieldEditor })
        else { exit(54) }
        let frame = editor.convert(editor.bounds, to: nil)
        clickAt(frame.maxX - 240, root.bounds.height - frame.maxY - 103)
        later {
            guard let sheet = window.attachedSheet, let content = sheet.contentView,
                  shown == ["Descrizione": ["Modifica locale", "Modifica esterna"],
                            "Stato": ["In corso", "In pausa"], "Priorità": ["Alta", "Bassa"],
                            "Prossima azione": ["Testo locale", "Testo esterno"],
                            "Scadenza": ["10/04/2027", "11/04/2027"]],
                  (try? contents()) == initial else { print(shown); exit(55) }
            let gap = CommandLine.arguments[2] == "2"
            latest.edit.description = "Successiva"
            latest.edit.nextAction = nil
            do {
                if gap {
                    _ = try seed(latest, for: name, change: Change(kind: .manual, time: Date()), at: 4)
                } else { _ = try store.save(latest, for: name) }
            } catch { exit(56) }
            guard let before = try? contents() else { exit(57) }
            shown.removeAll()
            select(sheet, x: 65)
            later {
                if gap {
                    guard failure == .gap(3), shown.isEmpty else { exit(58) }
                } else {
                    guard shown["Descrizione"] == ["Modifica locale", "Successiva"],
                          shown["Prossima azione"] == ["Testo locale", ""] else { print(shown); exit(59) }
                }
                select(sheet, x: content.bounds.width - 90)
                later {
                    guard window.attachedSheet == nil, book.drafts[0]?.edit == local,
                          book.drafts[0]?.saved == base.saved, book.drafts[0]?.revision == 1,
                          book.drafts[0]?.dirty == true, book.problems[0] == .changed,
                          (try? contents()) == before else { exit(60) }
                    print("PASS compare")
                    exit(0)
                }
            }
        }
    }
}
later(start)
app.run()
