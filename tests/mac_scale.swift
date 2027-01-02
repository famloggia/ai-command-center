// Synthetic desktop benchmark. Only the runner supplies the window and mount.
let names = (0..<100).map { String(format: "Simulazione %03d", $0) }
let store = NoteStore(path: CommandLine.arguments[1])
if CommandLine.arguments[2] == "0" {
    let now = Date()
    for name in names {
        var draft = Draft()
        for revision in 1...100 {
            let done = revision.isMultiple(of: 2)
            draft.edit.nextAction = done ? nil : "Preparare documento \(revision)"
            draft.edit.phase = .active
            draft.edit.priority = .high
            let time = Deadline.calendar.date(byAdding: .day, value: -((100 - revision) / 10), to: now)!
            draft = try store.save(draft, for: name, change: Change(kind: done ? .completed : .planned, time: time))
        }
    }
}

func clockMS() -> Double { ProcessInfo.processInfo.systemUptime * 1000 }
let start = clockMS()
// MOUNT
let root = window.contentView!
func views(_ v: NSView) -> [NSView] { [v] + v.subviews.flatMap(views) }
func clickAt(_ x: CGFloat, _ top: CGFloat) {
    for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
        let point = NSPoint(x: x, y: root.bounds.height - top)
        let event = NSEvent.mouseEvent(with: type, location: point, modifierFlags: [],
            timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: window.windowNumber,
            context: nil, eventNumber: 1, clickCount: 1, pressure: 1)!
        app.postEvent(event, atStart: false)
    }
}
func search() {
    guard let field = views(root).compactMap({ $0 as? NSTextField }).first(where: {
        $0.placeholderString == "Cerca per progetto o azione"
    }), window.makeFirstResponder(field), let input = field.currentEditor() as? NSTextView
    else { exit(4) }
    input.insertText("099", replacementRange: NSRange(location: 0, length: 0))
}
func jump() {
    let table = views(root).compactMap { $0 as? NSTableView }.first!
    table.scrollRowToVisible(table.numberOfRows - 1)
}
func pages(_ count: Int) -> NSPopUpButton? {
    views(root).compactMap { $0 as? NSPopUpButton }.first { $0.numberOfItems == count }
}
func lastPage(_ count: Int) {
    guard let menu = pages(count) else { exit(7) }
    menu.selectItem(at: count - 1)
    menu.menu?.performActionForItem(at: count - 1)
}
let steps: [(String, Int, () -> Void)] = [
    ("dashboard", 100, {}),
    ("dashboardEnd", 100, jump),
    ("filter", 1, { model.query = "099" }),
    ("reset", 100, { model.query = "" }),
    ("activity", 120, { clickAt(root.bounds.width - 145, 36) }),
    ("lastPage", 40, { lastPage(84) }),
    ("activityEnd", 40, jump),
    ("search", 100, search),
    ("today", 120, { clickAt(root.bounds.width * 0.25, 85) }),
    ("todayLast", 20, { lastPage(5) }),
    ("week", 120, { clickAt(root.bounds.width * 0.75, 85) }),
    ("weekLast", 20, { lastPage(30) }),
    ("return", 100, { clickAt(root.bounds.width - 60, 36) }),
]
func measure(_ index: Int, since: Double) {
    let (label, expected, _) = steps[index]
    let table = views(root).compactMap { $0 as? NSTableView }.first
    guard clockMS() - since < 10000 else { print("timeout", label, table?.numberOfRows ?? -1); exit(6) }
    let row = label.hasSuffix("End") ? expected - 1 : 0
    if let t = table, t.numberOfRows == expected,
       NSLocationInRange(row, t.rows(in: t.visibleRect)),
       t.rowView(atRow: row, makeIfNecessary: false) != nil {
        print(label, Int((clockMS() - since).rounded()))
        if index + 1 == steps.count {
            guard book.unavailable.isEmpty, book.drafts.count == 100,
                  book.drafts.values.allSatisfy({ $0.revision == 100 }) else { exit(5) }
            print("PASS scale")
            exit(0)
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
            let next = clockMS()
            steps[index + 1].2()
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.005) { measure(index + 1, since: next) }
        }
    } else {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.005) { measure(index, since: since) }
    }
}
DispatchQueue.main.async { measure(0, since: start) }
app.run()
