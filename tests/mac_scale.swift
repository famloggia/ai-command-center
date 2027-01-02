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
func search(_ placeholder: String) {
    guard let field = views(root).compactMap({ $0 as? NSTextField }).first(where: {
        $0.placeholderString == placeholder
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
var samples = [String: Set<Int64>]()
var stopped: Progress?
var indicators = [String: Set<Double>]()
let steps: [(String, Int, () -> Void)] = [
    ("dashboard", 1, {}),
    ("clearStartup", 100, { model.query = "" }),
    ("dashboardEnd", 100, jump),
    ("filter", 1, { model.query = "099" }),
    ("reset", 100, { model.query = "" }),
    ("cancel", 100, { clickAt(root.bounds.width - 145, 36) }),
    ("activity", 120, { clickAt(root.bounds.width - 145, 36) }),
    ("lastPage", 40, { lastPage(84) }),
    ("activityEnd", 40, jump),
    ("search", 100, { search("Cerca per progetto o azione") }),
    ("today", 120, { clickAt(root.bounds.width * 0.25, 85) }),
    ("todayLast", 20, { lastPage(5) }),
    ("week", 120, { clickAt(root.bounds.width * 0.75, 85) }),
    ("weekLast", 20, { lastPage(30) }),
    ("refresh", 20, { clickAt(root.bounds.width - 160, 36) }),
    ("return", 100, { clickAt(root.bounds.width - 60, 36) }),
]
func measure(_ index: Int, since: Double) {
    let (label, expected, _) = steps[index]
    let table = views(root).compactMap { $0 as? NSTableView }.first
    guard clockMS() - since < 10000 else { print("timeout", label, table?.numberOfRows ?? -1); exit(6) }
    if let job = reader.current {
        let n = job.completedUnitCount
        if n > 0 && n < 100 { samples[label, default: []].insert(n) }
        if let bar = views(root).compactMap({ $0 as? NSProgressIndicator }).first,
           !bar.isHiddenOrHasHiddenAncestor, !bar.isIndeterminate, bar.doubleValue > bar.minValue,
           bar.doubleValue < bar.maxValue {
            indicators[label, default: []].insert(bar.doubleValue)
        }
        if label == "refresh", table?.numberOfRows != 20 { exit(11) }
        if label == "dashboard", indicators[label] != nil, model.query.isEmpty {
            search("Cerca per nome")
        }
        if label == "cancel", n >= 30, indicators[label] != nil, stopped == nil {
            stopped = job
            clickAt(root.bounds.width - 60, 36)
        }
    }
    let row = label.hasSuffix("End") ? expected - 1 : 0
    let observed = !["refresh", "cancel"].contains(label) || samples[label] != nil
    if observed, reader.current == nil, let t = table, t.numberOfRows == expected,
       NSLocationInRange(row, t.rows(in: t.visibleRect)),
       t.rowView(atRow: row, makeIfNecessary: false) != nil {
        print(label, Int((clockMS() - since).rounded()))
        if index + 1 == steps.count {
            guard book.unavailable.isEmpty, book.drafts.count == 100,
                  book.drafts.values.allSatisfy({ $0.revision == 100 }) else { exit(5) }
            for key in ["dashboard", "cancel", "activity", "refresh"] {
                print(key, "samples", samples[key]?.count ?? 0, "bar", indicators[key]?.count ?? 0)
                guard (samples[key]?.count ?? 0) >= 2,
                      (indicators[key]?.count ?? 0) >= (key == "cancel" ? 1 : 2) else { exit(12) }
            }
            guard stopped?.isCancelled == true else { exit(13) }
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
