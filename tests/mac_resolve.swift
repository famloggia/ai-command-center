let names = ["Conflitto"]
let name = names[0]
let store = NoteStore(path: CommandLine.arguments[1])
let mode = CommandLine.arguments[2]
let base = try store.save(Draft(edit: Note(description: "Base")), for: name)
var local = base
local.edit = Note(description: "Luna", phase: .active, priority: .high, nextAction: "Chiamare")
var external = base
external.edit = Note(description: "Sole", phase: .paused, priority: .high, nextAction: "Chiamare")
let latest = try store.save(external, for: name)
func files() throws -> [Data] {
    let dir = URL(fileURLWithPath: store.path)
    return try FileManager.default.contentsOfDirectory(atPath: store.path).sorted().map {
        try Data(contentsOf: dir.appendingPathComponent($0))
    }
}
let initial = try files()
// MOUNT
func later(_ action: @escaping () -> Void) {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6, execute: action)
}
func click(_ sheet: NSWindow, _ x: CGFloat, _ y: CGFloat) {
    for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
        let event = NSEvent.mouseEvent(with: type, location: NSPoint(x: x, y: y),
            modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime,
            windowNumber: sheet.windowNumber, context: nil, eventNumber: 1, clickCount: 1, pressure: 1)!
        app.postEvent(event, atStart: false)
    }
}
func openResolution() {
    guard let editor = views(root).compactMap({ $0 as? NSTextView }).first(where: { !$0.isFieldEditor })
    else { exit(51) }
    let frame = editor.convert(editor.bounds, to: nil)
    click(window, frame.maxX - 328, frame.maxY + 103)
}
func checkChoices() {
    var altered = local
    altered.saved.description = "Base diversa"
    do { _ = try store.load(name, minimum: 1, original: altered); exit(68) }
    catch ReadProblem.changed {} catch { exit(69) }
    var a = local, b = latest
    a.edit.due = "15/05/2027"
    b.saved.priority = .low
    b.saved.nextAction = nil
    b.edit = b.saved
    guard var plan = ConflictPlan(a, latest: b), plan.proposed == nil,
          ConflictPlan(a, latest: base) == nil else { exit(55) }
    for mask in 0..<32 {
        for (i, field) in plan.fields.enumerated() {
            plan.choices[field.id] = mask & (1 << i) == 0 ? .disk : .local
        }
        let expected = Note(description: mask & 1 == 0 ? "Sole" : "Luna",
                            phase: mask & 2 == 0 ? .paused : .active,
                            priority: mask & 4 == 0 ? .low : .high,
                            nextAction: mask & 8 == 0 ? nil : "Chiamare",
                            due: mask & 16 == 0 ? nil : "15/05/2027")
        guard plan.proposed?.edit == expected else { exit(56) }
    }
    a.edit.due = "31/02/2027"
    guard var invalid = ConflictPlan(a, latest: latest) else { exit(57) }
    for field in invalid.fields { invalid.choices[field.id] = .local }
    book.drafts[0] = a
    var blocked = false
    book.resolve(invalid, at: 0, name: name) { blocked = !$0 }
    guard blocked, book.writing == nil else { exit(58) }
    book.drafts[0] = local
}

func unchanged() -> Bool {
    book.drafts[0]?.edit == local.edit && book.drafts[0]?.saved == base.saved &&
    book.drafts[0]?.revision == 1 && book.problems[0] == .changed && (try? files()) == initial
}
func choose(_ sheet: NSWindow, cancel: Bool) {
    let h = sheet.contentView!.bounds.height
    click(sheet, mode == "2" ? 335 : 60, h - 152)
    later {
        click(sheet, 335, h - 238)
        later {
            click(sheet, 520, 32)
            later {
                guard unchanged(), let content = sheet.contentView else { exit(59) }
                let values = views(content).compactMap { ($0 as? NSTextField)?.stringValue }
                guard values.contains(mode == "2" ? "Sole" : "Luna"), values.contains("In pausa"),
                      values.contains("Alta"), values.contains("Chiamare"),
                      values.contains("Campo vuoto") else { print(values); exit(60) }
                if cancel {
                    click(sheet, 50, 32)
                    later {
                        guard unchanged(), window.attachedSheet == nil else { exit(61) }
                        openResolution()
                        later {
                            guard let reopened = window.attachedSheet else { exit(62) }
                            choose(reopened, cancel: false)
                        }
                    }
                } else { confirm(sheet) }
            }
        }
    }
}
func confirm(_ sheet: NSWindow) {
    var other = latest
    other.edit.description = "Successiva"
    do {
        if mode == "1" { _ = try store.save(other, for: name) }
        if mode == "3" { _ = try seed(other, for: name, change: Change(kind: .manual, time: Date()), at: 4) }
    } catch { exit(63) }
    guard let before = try? files() else { exit(64) }
    click(sheet, 510, 32)
    later {
        guard book.writing == nil, let after = try? files(), after.starts(with: before) else { exit(65) }
        if mode == "1" || mode == "3" {
            guard after == before, book.drafts[0]?.edit == local.edit,
                  book.drafts[0]?.revision == 1, book.drafts[0]?.dirty == true,
                  book.problems[0] == (mode == "1" ? .changed : .gap(3)),
                  window.attachedSheet != nil, book.drafts[0]?.message.isEmpty == false
            else { exit(66) }
        } else {
            var expected = latest.saved
            if mode == "0" { expected.description = "Luna" }
            guard window.attachedSheet == nil, book.problems[0] == nil,
                  book.drafts[0]?.dirty == false, book.drafts[0]?.saved == expected,
                  after.count == (mode == "0" ? 3 : 2),
                  let disk = try? store.load(name), disk.saved == expected,
                  disk.revision == after.count, book.drafts[0]?.revision == disk.revision else { exit(67) }
        }
        print("PASS resolve")
        exit(0)
    }
}
func start() {
    guard reader.current == nil, book.drafts[0]?.revision == 2 else { exit(52) }
    book.drafts[0] = local
    model.selection = 0
    book.save(0, name: name)
    guard book.problems[0] == .changed else { exit(53) }
    checkChoices()
    book.drafts[0]?.message = ""
    later {
        openResolution()
        later {
            guard let sheet = window.attachedSheet else { exit(54) }
            choose(sheet, cancel: mode == "0")
        }
    }
}
later(start)
app.run()
