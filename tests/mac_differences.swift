let names = ["Differenze"]
let name = names[0]
let store = NoteStore(path: CommandLine.arguments[1])
let mode = CommandLine.arguments[2]
let base = try store.save(Draft(edit: Note(description: "Base")), for: name)
let shared = mode == "0" ? String(repeating: "W", count: 4050) : String(repeating: "Caffè 🌙\n", count: 320)
var local = base, other = base
local.edit = Note(description: "👩🏽‍💻" + shared + "X", nextAction: "Fatto")
other.edit = Note(description: "🌕" + shared + "Y", nextAction: "Fatto!")
if mode == "2" {
    local.edit.description += "Fatto"
    other.edit.description += "Fatto!"
    other.edit.nextAction = local.edit.nextAction
}
let latest = try store.save(other, for: name)
let fields = CardComparison(local, latest: latest).fields
let changes = fields.flatMap(TextChange.changes)
guard changes.count == 3, changes[0].local.changed == "👩🏽‍💻",
      changes[0].disk.changed == "🌕", changes[1].local.changed == "X",
      changes[1].local.line == (mode == "0" ? 1 : 321),
      changes[2].local.changed.isEmpty, changes[2].disk.changed == "!",
      changes[2].field == (mode == "2" ? "Descrizione" : "Prossima azione") else { exit(81) }
func edits(_ a: String, _ b: String) -> [TextChange] {
    TextChange.changes(CardComparison.Field(id: "Descrizione", local: a, disk: b, takeLocal: { _ in }))
}
guard edits("", "").isEmpty, edits("è", "e\u{300}").isEmpty,
      edits("a\nb", "ab").first?.local.changed == "\n",
      edits("abc", "").first?.disk.changed == "",
      edits("", "abc").first?.disk.changed == "abc",
      edits(String(repeating: "x", count: 4097), "y").count == 1 else { exit(82) }
// MOUNT
func later(_ action: @escaping () -> Void) {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.8, execute: action)
}
func click(_ sheet: NSWindow, _ x: CGFloat, _ top: CGFloat) {
    for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
        let point = NSPoint(x: x, y: sheet.contentView!.bounds.height - top)
        app.postEvent(NSEvent.mouseEvent(with: type, location: point, modifierFlags: [],
            timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: sheet.windowNumber,
            context: nil, eventNumber: 1, clickCount: 1, pressure: 1)!, atStart: false)
    }
}
func inspect(_ sheet: NSWindow, _ step: Int) {
    guard let content = sheet.contentView else { exit(83) }
    let cells = views(content).compactMap { $0 as? NSTextField }
    let index = [0, 1, 0, 2][step]
    let pair = changes[index]
    for excerpt in [pair.local, pair.disk] {
        let text = String(excerpt.highlighted.characters)
        guard let cell = cells.first(where: { $0.stringValue == text }),
              !cell.isEditable, cell.isSelectable,
              cell.attributedStringValue.attribute(.backgroundColor,
                at: excerpt.before.utf16.count, effectiveRange: nil) != nil
        else { print("missing highlight", step, cells.map { $0.stringValue.utf8.count }); exit(84) }
    }
    if step == 0 { click(sheet, 175, 56) }
    if step == 1 { click(sheet, 65, 56) }
    if step == 2 {
        guard let input = cells.first(where: { $0.isEditable }), sheet.makeFirstResponder(input),
              let editor = input.currentEditor() as? NSTextView else { exit(85) }
        editor.insertText("3", replacementRange: NSRange(location: 0, length: editor.string.utf16.count))
        later { click(sheet, 540, 56); later { inspect(sheet, 3) } }
        return
    }
    if step == 3 {
        click(sheet, 520, content.bounds.height - 32)
        later {
            guard window.attachedSheet === sheet, book.drafts[0]?.edit == local.edit,
                  book.problems[0] == .changed, (try? store.load(name))?.revision == 2,
                  !views(content).contains(where: { ($0 as? NSTextField)?.isEditable == true })
            else { exit(86) }
            if mode == "2" {
                guard views(content).contains(where: {
                    ($0 as? NSTextField)?.stringValue == local.edit.description
                }) else { exit(90) }
            }
            print("PASS differences")
            exit(0)
        }
    } else { later { inspect(sheet, step + 1) } }
}
later {
    guard reader.current == nil else { exit(87) }
    book.drafts[0] = local
    model.selection = 0
    book.save(0, name: name)
    later {
        guard let editor = views(root).compactMap({ $0 as? NSTextView }).first(where: { !$0.isFieldEditor })
        else { exit(88) }
        let frame = editor.convert(editor.bounds, to: nil)
        clickAt(frame.maxX - (mode == "0" ? 240 : 328), root.bounds.height - frame.maxY - 103)
        later {
            guard let sheet = window.attachedSheet else { exit(89) }
            func openPanel() {
                click(sheet, 510, 31)
                later { inspect(sheet, 0) }
            }
            if mode == "2" {
                click(sheet, 60, 152)
                later {
                    click(sheet, 520, sheet.contentView!.bounds.height - 32)
                    later(openPanel)
                }
            } else { openPanel() }
        }
    }
}
app.run()
