// Only mounted by check_mac_scale --mixed, with a fresh private directory per run.
let names = ["A Vuoto", "B Gruppo", "C Guasto", "D Grande", "E Gruppo", "F Finale"]
let sizes = [0, 1, 7, 5000, 126, 3]
let store = NoteStore(path: CommandLine.arguments[1])
let now = Date()
for (i, size) in sizes.enumerated() {
    var draft = Draft()
    for revision in 0..<size {
        draft.edit = Note(phase: .active, priority: .high,
                          nextAction: i == 1 ? "Altro" : "Verifica documento")
        let kind: ChangeKind = i == 3 ? .manual : .planned
        // The last project has two matching records and one outside today's filter.
        let time = (i == 5 && revision == 0) ? now.addingTimeInterval(-172800) : now
        draft = try store.save(draft, for: names[i], change: Change(kind: kind, time: time))
    }
}
func nextPath(_ i: Int) -> String {
    store.path + "/" + store.key(names[i]) + "." + String(sizes[i] + 1)
}
// Invalid JSON after valid revisions, without overwriting an existing file.
let fd = open(nextPath(2), O_CREAT | O_EXCL | O_WRONLY, 0o600)
guard fd >= 0, write(fd, "{", 1) == 1 else { exit(20) }
close(fd)
let initial = ActivityLog(names: names, store: store)
guard initial.unavailable == 1, initial.items.count == 5130 else { exit(21) }
// Keep only synthetic contents in this in-memory comparison.
func snapshot() throws -> [String: Data] {
    var files = [String: Data]()
    for entry in try FileManager.default.contentsOfDirectory(atPath: store.path) {
        let path = store.path + "/" + entry
        if path != nextPath(4) { files[entry] = try Data(contentsOf: URL(fileURLWithPath: path)) }
    }
    return files
}
let before = try snapshot()
// MOUNT
func tableCount() -> Int {
    views(root).compactMap { $0 as? NSTableView }.first?.numberOfRows ?? -1
}
func menu(_ title: String) -> NSPopUpButton {
    guard let button = views(root).compactMap({ $0 as? NSPopUpButton })
        .first(where: { $0.itemTitles.contains(title) }) else { exit(22) }
    return button
}
func choose(_ title: String) {
    let button = menu(title)
    let index = button.indexOfItem(withTitle: title)
    button.selectItem(at: index)
    button.menu?.performActionForItem(at: index)
}
func checkFilters() {
    guard menu("Sempre").title == "Oggi",
          menu("Tutti i tipi").title == ChangeKind.planned.title,
          views(root).compactMap({ $0 as? NSTextField }).contains(where: {
              $0.placeholderString == "Cerca per progetto o azione" && $0.stringValue == "Verifica"
          }) else { exit(23) }
}

let edited = Note(description: "Bozza locale", phase: .paused, priority: .normal,
                  nextAction: "Da rivedere", due: "10/10/2030")
func checkDrafts() {
    for i in [1, 4] {
        guard let draft = book.drafts[i], draft.dirty, draft.edit == edited,
              draft.revision == sizes[i], draft.saved.phase == .active else { exit(24) }
    }
}
// Only the fixture writer completes an interrupted synthetic write. The UI
// never modifies the archive. Compare all bytes again after clicking retry.
let fromDashboard = CommandLine.arguments[2] == "1"
var expectedFiles = before
func completeFixture() {
    guard (try? snapshot()) == before else { exit(31) }
    let note = Note(description: "Ripristinata", phase: .active, priority: .high)
    guard let data = try? JSONEncoder().encode(note), data.first == 123 else { exit(32) }
    let file = open(nextPath(2), O_WRONLY | O_APPEND | O_NOFOLLOW)
    guard file >= 0 else { exit(33) }
    let handle = FileHandle(fileDescriptor: file, closeOnDealloc: false)
    do { try handle.write(contentsOf: data.dropFirst()) } catch { exit(39) }
    close(file)
    expectedFiles[store.key(names[2]) + ".8"] = data
}
func retry(_ index: Int) {
    let control = menu(names[index])
    guard control.title == names[index] else { exit(34) }
    let frame = control.convert(control.bounds, to: nil)
    clickAt(root.bounds.width - 60, root.bounds.height - frame.midY)
}
var notices = 0
let observation = book.$problems.sink { _ in notices += 1 }
var previousNotices = 0
let steps: [(String, Int, () -> Void)] = [
    ("startup", 6, {}),
    ("filtered dashboard", 2, {
        guard book.unavailable == [2], book.drafts[2] == nil, book.drafts[0]?.revision == 0,
              book.drafts[3]?.revision == 5000, book.drafts[5]?.revision == 3,
              model.counts[.high] == 4 else { exit(25) }
        model.query = "Gruppo"
        model.phase = Phase.active.rawValue
        model.priority = Priority.high.rawValue
        model.order = .reverse
        model.selection = 4
        for i in [1, 4] { book.drafts[i]?.edit = edited }
    }),
    ("activity", 120, { checkDrafts(); clickAt(root.bounds.width - 145, 36) }),
    ("filtered history", 120, {
        choose("Oggi")
        choose(ChangeKind.planned.title)
        search("Cerca per progetto o azione", term: "Verifica")
    }),
    ("last page", 8, { checkFilters(); lastPage(2) }),
    ("partial refresh", 2, {
        // A non-regular next revision makes this project's full history unavailable.
        guard mkdir(nextPath(4), 0o700) == 0 else { exit(26) }
        clickAt(root.bounds.width - 160, 36)
    }),
    ("select fault", 2, {
        guard book.problems == [2: .invalid, 4: .unsafe] else { exit(35) }
        choose(names[4])
    }),
    ("persistent fault", 2, {
        previousNotices = notices
        retry(4)
    }),
    ("select interrupted write", 2, {
        guard notices > previousNotices, book.problems[4] == .unsafe else { exit(36) }
        checkDrafts()
        checkFilters()
        choose(names[2])
    }),
    ("recover history or defer", fromDashboard ? 2 : 9, {
        if !fromDashboard { completeFixture(); retry(2) }
    }),
    ("return", 2, {
        checkFilters()
        checkDrafts()
        clickAt(root.bounds.width - 60, 36)
    }),
    ("dashboard retry", 2, {
        if fromDashboard { completeFixture(); retry(2) }
    })
]
func waitForStep(_ index: Int, until: Date) {
    let (label, count, _) = steps[index]
    guard Date() < until else { print("timeout", label, tableCount()); exit(27) }
    if reader.current != nil || tableCount() != count ||
       (label == "dashboard retry" && book.problems[2] != nil) ||
       (label == "filtered history" && pages(2) == nil) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.02) { waitForStep(index, until: until) }
        return
    }
    print(label, count)
    if index + 1 < steps.count {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) {
            steps[index + 1].2()
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) {
                waitForStep(index + 1, until: Date().addingTimeInterval(10))
            }
        }
        return
    }
    checkDrafts()
    guard views(root).compactMap({ $0 as? NSTextView }).contains(where: {
              !$0.isFieldEditor && $0.string == edited.description
          }), model.query == "Gruppo", model.phase == Phase.active.rawValue,
          model.priority == Priority.high.rawValue, model.order == .reverse,
          model.results == [4, 1], model.selection == 4,
          (try? store.load(names[1]))?.saved == book.drafts[1]?.saved,
          (try? store.load(names[4])) == nil else { exit(28) }
    let final = ActivityLog(names: names, store: store)
    guard book.problems == [4: .unsafe], book.drafts[2]?.revision == 8,
          final.unavailable == 1, final.items.count == 5012,
          final.matches("Verifica", period: .today, type: ChangeKind.planned.title,
                        today: now).count == 9 else { exit(29) }
    guard (try? snapshot()) == expectedFiles else { exit(30) }
    guard let saved = book.drafts[4] else { exit(40) }
    book.recover(4, from: Draft(saved: saved.saved, edit: saved.saved, revision: saved.revision + 1))
    guard book.problems[4] == .changed else { exit(37) }
    checkDrafts()
    book.recover(4, from: Draft(saved: saved.saved, edit: saved.saved, revision: saved.revision))
    guard book.problems[4] == nil else { exit(38) }
    checkDrafts()
    print("PASS targeted retry, persistent error, conflict and unchanged drafts")
    print("PASS mixed")
    exit(0)
}
DispatchQueue.main.async { waitForStep(0, until: Date().addingTimeInterval(10)) }
app.run()
