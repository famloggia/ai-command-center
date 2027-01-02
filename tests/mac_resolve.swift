let repeated = ["4", "5", "6"].contains(CommandLine.arguments[2])
let names = repeated ? ["Conflitto", "Confronto", "Terzo"] : ["Conflitto"]
let name = names[0]
let store = NoteStore(path: CommandLine.arguments[1])
let mode = CommandLine.arguments[2]
let first = repeated ? Note(description: "Base", phase: .active, priority: .high) : Note(description: "Base")
let base = try store.save(Draft(edit: first), for: name)
for other in names.dropFirst() { _ = try store.save(Draft(edit: first), for: other) }
func longValue(_ suffix: String) -> String {
    let unit = mode == "5" ? "W" : "Caffè 🌙\n"
    let bytes = Note.maxBytes - suffix.utf8.count
    return String(repeating: unit, count: bytes / unit.utf8.count)
        + String(repeating: "x", count: bytes % unit.utf8.count) + suffix
}
var local = base
local.edit = Note(description: "Luna", phase: .active, priority: .high, nextAction: "Chiamare")
var external = base
external.edit = Note(description: "Sole", phase: .paused, priority: .high, nextAction: "Chiamare")
if repeated {
    local.edit = Note(description: longValue("V1"), phase: mode == "6" ? .paused : .active,
                      priority: .high, nextAction: String(repeating: "è", count: 256))
    external.edit = local.edit
    external.edit.description = longValue("V2")
}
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
// The same draft must survive two competing revisions before the final choice.
var competing = latest
var baseline = initial
func verifyFilters(_ finished: Bool = false) {
    let hidden = finished && mode == "6"
    guard model.query == "conf", model.phase == Phase.active.rawValue,
          model.priority == Priority.high.rawValue, model.order == .reverse,
          model.results == (hidden ? [1] : [1, 0]),
          model.selection == (hidden ? nil : 0) else { exit(70) }
    if !finished {
        guard book.drafts[0]?.edit == local.edit, book.drafts[0]?.saved == base.saved,
              book.drafts[0]?.revision == 1, book.problems[0] == .changed,
              (try? files()) == baseline else { exit(71) }
    }
}

func repeatConflict() {
    verifyFilters()
    openResolution()
    later {
        guard let sheet = window.attachedSheet else { exit(72) }
        preview(sheet, disk: false)
    }
}

func preview(_ sheet: NSWindow, disk: Bool) {
    guard window.attachedSheet === sheet, let content = sheet.contentView,
          views(content).contains(where: { ($0 as? NSTextField)?.stringValue == local.edit.nextAction })
    else { exit(79) }
    click(sheet, disk ? 335 : 60, sheet.contentView!.bounds.height - 152)
    later {
        click(sheet, 520, 32)
        later {
            verifyFilters()
            let values = views(sheet.contentView!).compactMap { ($0 as? NSTextField)?.stringValue }
            let expected = disk ? competing.saved : local.edit
            guard values.contains(expected.description), values.contains(expected.nextAction!),
                  !values.contains(disk ? local.edit.description : competing.saved.description)
            else { print("preview mismatch", mode, competing.revision, disk, values.map { $0.utf8.count }); exit(73) }
            if !disk {
                click(sheet, 385, 32) // Indietro
                later { preview(sheet, disk: true) }
            } else if competing.revision < 4 {
                var other = competing
                other.edit.description = longValue("V\(other.revision + 1)")
                do {
                    competing = try store.save(other, for: name)
                    let next = try files()
                    guard next.count == baseline.count + 1, baseline.allSatisfy(next.contains) else { exit(74) }
                    baseline = next
                } catch { exit(75) }
                click(sheet, 510, 32)
                later {
                    verifyFilters()
                    guard window.attachedSheet === sheet, book.writing == nil,
                          book.drafts[0]?.message.isEmpty == false else { exit(76) }
                    click(sheet, 55, 32)
                    later {
                        guard window.attachedSheet == nil else { exit(80) }
                        later(repeatConflict)
                    }
                }
            } else if mode == "4" {
                click(sheet, 300, 32) // Indietro from disk-only confirmation
                later {
                    click(sheet, 60, sheet.contentView!.bounds.height - 152)
                    later {
                        click(sheet, 520, 32)
                        later { finishRepeated(sheet, expected: local.edit, revision: 5) }
                    }
                }
            } else { finishRepeated(sheet, expected: competing.saved, revision: 4) }
        }
    }
}

func finishRepeated(_ sheet: NSWindow, expected: Note, revision: Int) {
    verifyFilters()
    guard let content = sheet.contentView,
          views(content).contains(where: { ($0 as? NSTextField)?.stringValue == expected.description })
    else { exit(77) }
    click(sheet, 510, 32)
    later {
        verifyFilters(true)
        guard window.attachedSheet == nil, book.problems[0] == nil,
              book.drafts[0]?.dirty == false, book.drafts[0]?.saved == expected,
              let saved = try? store.load(name), saved.saved == expected, saved.revision == revision,
              let after = try? files(), after.count == revision + 2, baseline.allSatisfy(after.contains)
        else { exit(78) }
        print("PASS repeated conflicts and filters", mode)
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
    if repeated {
        model.query = "conf"
        model.phase = Phase.active.rawValue
        model.priority = Priority.high.rawValue
        model.order = .reverse
        book.drafts[0]?.message = ""
        later(repeatConflict)
        return
    }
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
