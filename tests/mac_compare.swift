let names = ["Confronto", "Altro"]
let store = NoteStore(path: CommandLine.arguments[1])
let name = names[0]
let base = try store.save(Draft(edit: Note(description: "Inizio")), for: name)
let stress = CommandLine.arguments[2] == "1"
let longText = String(repeating: "Caffè 👩🏽‍💻 · Riga di prova con accenti e caratteri speciali.\n", count: 48) + "Fine"
let local = Note(description: stress ? longText : "Modifica locale", phase: .active, priority: .high,
                 nextAction: "Testo locale", due: "10/04/2027")
let remote = Note(description: "Modifica esterna", phase: .paused, priority: .low,
                  nextAction: stress ? String(repeating: "W", count: 512) : "Testo esterno", due: "11/04/2027")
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
func key(_ target: NSWindow, _ code: UInt16, _ chars: String, _ flags: NSEvent.ModifierFlags = []) {
    for type in [NSEvent.EventType.keyDown, .keyUp] {
        let event = NSEvent.keyEvent(with: type, location: .zero, modifierFlags: flags,
            timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: target.windowNumber,
            context: nil, characters: chars, charactersIgnoringModifiers: chars, isARepeat: false,
            keyCode: code)!
        app.postEvent(event, atStart: false)
    }
}
func navigate(_ sheet: NSWindow, content: NSView, done: @escaping () -> Void) {
    guard let scroll = views(content).compactMap({ $0 as? NSScrollView }).first,
          let doc = scroll.documentView, content.bounds.width <= root.bounds.width,
          content.bounds.height <= root.bounds.height,
          doc.bounds.width <= scroll.documentVisibleRect.width + 1,
          doc.bounds.height > 3 * scroll.documentVisibleRect.height else { exit(61) }
    // Check native selectable text, including the ends of unbroken values.
    let cells = views(content).compactMap { $0 as? NSTextField }
    guard cells.count == 10, cells.allSatisfy({ $0.isSelectable && !$0.isEditable }) else { exit(66) }
    for pair in shown.values {
        guard let left = cells.first(where: { $0.stringValue == pair[0] }),
              let right = cells.first(where: { $0.stringValue == pair[1] }) else { exit(67) }
        let a = left.convert(left.bounds, to: content)
        let b = right.convert(right.bounds, to: content)
        guard a.minX >= 0, a.maxX < b.minX, b.maxX <= content.bounds.width,
              abs(a.minY - b.minY) < 1 else { exit(68) }
    }
    let bottom = doc.bounds.height - scroll.documentVisibleRect.height
    let steps: [(UInt16, String, (CGFloat) -> Bool)] = [
        (121, "\u{F72D}", { $0 > 0 && $0 < bottom }),
        (116, "\u{F72C}", { $0 < 1 }),
        (119, "\u{F72B}", { abs($0 - bottom) < 1 }),
        (115, "\u{F729}", { $0 < 1 })
    ]
    func step(_ i: Int) {
        guard i < steps.count else { done(); return }
        let (code, chars, check) = steps[i]
        key(sheet, code, chars, [.function, .numericPad])
        later {
            guard check(scroll.documentVisibleRect.minY) else { exit(Int32(62 + i)) }
            step(i + 1)
        }
    }
    step(0)
}

func start() {
    if stress { window.setContentSize(NSSize(width: 620, height: 660)) }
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
        if stress { key(window, 2, "d", [.command, .shift]) }
        else { clickAt(frame.maxX - 240, root.bounds.height - frame.maxY - 103) }
        later {
            guard let sheet = window.attachedSheet, let content = sheet.contentView,
                  shown == ["Descrizione": [local.description, "Modifica esterna"],
                            "Stato": ["In corso", "In pausa"], "Priorità": ["Alta", "Bassa"],
                            "Prossima azione": ["Testo locale", remote.nextAction!],
                            "Scadenza": ["10/04/2027", "11/04/2027"]],
                  (try? contents()) == initial else { exit(55) }
            let gap = CommandLine.arguments[2] == "2"
            latest.edit.description = "Successiva"
            latest.edit.nextAction = nil
            do {
                if gap {
                    _ = try seed(latest, for: name, change: Change(kind: .manual, time: Date()), at: 4)
                } else { _ = try store.save(latest, for: name) }
            } catch { exit(56) }
            guard let before = try? contents() else { exit(57) }
            func refresh() {
                shown.removeAll()
                if stress { key(sheet, 15, "r", .command) }
                else { select(sheet, x: 65) }
                later(verify)
            }
            func verify() {
                if gap {
                    guard failure == .gap(3), shown.isEmpty else { exit(58) }
                } else {
                    guard shown["Descrizione"] == [local.description, "Successiva"],
                          shown["Prossima azione"] == ["Testo locale", ""] else { exit(59) }
                }
                if stress { key(sheet, 53, "\u{1B}") }
                else { select(sheet, x: content.bounds.width - 90) }
                later {
                    guard window.attachedSheet == nil, book.drafts[0]?.edit == local,
                          book.drafts[0]?.saved == base.saved, book.drafts[0]?.revision == 1,
                          book.drafts[0]?.dirty == true, book.problems[0] == .changed,
                          (try? contents()) == before else { exit(60) }
                    print("PASS compare")
                    exit(0)
                }
            }
            if stress { navigate(sheet, content: content, done: refresh) }
            else { refresh() }
        }
    }
}
later(start)
app.run()
