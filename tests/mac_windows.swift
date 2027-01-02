// Two independent app processes share a fresh fixture. Barriers live outside
// the archive. No window can read the other's in-memory state.
let side = Int(CommandLine.arguments[2])!
let names = ["Conflitto", "Azione", "Uno", "Due"]
let store = NoteStore(path: CommandLine.arguments[1])
let base = Note(description: "Originale", phase: .active, priority: .high, nextAction: "Prima")
let deadline = Date().addingTimeInterval(45)
func marker(_ stage: String, _ id: Int) -> String { "\(store.path)-\(stage)-\(id)" }

func signal(_ stage: String) {
    guard mkdir(marker(stage, side), 0o700) == 0 else { exit(20) }
}
func seen(_ stage: String) -> Bool {
    FileManager.default.fileExists(atPath: marker(stage, 1 - side))
}
func waitOutsideUI(_ stage: String) {
    while !seen(stage) {
        guard Date() < deadline else { exit(21) }
        usleep(1000)
    }
}

// Injected in the generated test copy just before exclusive creation.
// Both validations must succeed before either worker can create revision 2.
func beforeCreate(_ name: String) {
    if name == names[0] {
        guard !Thread.isMainThread else { exit(22) }
        signal("validated")
        waitOutsideUI("validated")
    }
}
if side == 0 {
    for name in names {
        _ = try seed(Draft(edit: base), for: name, change: Change(kind: .manual, time: Date()))
    }
    signal("seeded")
} else { waitOutsideUI("seeded") }

func bytes(_ name: String, _ revision: Int) throws -> Data {
    try Data(contentsOf: URL(fileURLWithPath: "\(store.path)/\(store.key(name)).\(revision)"))
}
let originals = try names.map { try bytes($0, 1) }
// MOUNT

func when(_ ready: @escaping () -> Bool, _ action: @escaping () throws -> Void) {
    guard Date() < deadline else { exit(23) }
    if ready() {
        do { try action() } catch { print(error); exit(24) }
    } else {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.02) { when(ready, action) }
    }
}

var lostRace = false
func race() {
    guard window.isVisible, book.problems.isEmpty, book.drafts.count == names.count,
          book.drafts.values.allSatisfy({ $0.revision == 1 && $0.saved == base }) else { exit(25) }
    model.selection = 0
    book.drafts[0]?.edit.description = "Bozza \(side)"
    book.save(0, name: names[0]) { won in
        guard Thread.isMainThread, book.writing == nil else { exit(26) }
        signal("finished")
        when({ seen("finished") }) {
            let latest = try store.load(names[0])
            let winner = won ? side : 1 - side
            var expected = base
            expected.description = "Bozza \(winner)"
            guard latest.revision == 2, latest.saved == expected else { exit(27) }
            if won {
                guard book.drafts[0]?.dirty == false, book.problems[0] == nil else { exit(28) }
                print("PASS exclusive winner")
            } else {
                lostRace = true
                guard book.problems[0] == .changed else { exit(29) }
                let committed = try bytes(names[0], 2)
                book.recover(0, from: latest)
                var refused = false
                book.save(0, name: names[0]) { refused = !$0 }
                guard refused, book.problems[0] == .changed,
                      book.drafts[0]?.edit.description == "Bozza \(side)",
                      book.drafts[0]?.saved == base, book.drafts[0]?.dirty == true,
                      try bytes(names[0], 2) == committed else { exit(30) }
                print("PASS conflict, retry and draft preservation")
            }
            staleAction()
        }
    }
    guard book.writing == 0, !delegate.windowShouldClose(window) else { exit(31) }
}

func staleAction() {
    model.selection = 1
    if side == 0 {
        book.drafts[1]?.edit.nextAction = "Nuova"
        book.save(1, name: names[1]) { ok in
            guard ok else { exit(32) }
            signal("updated")
            when({ seen("recovered") }, independent)
        }
    } else {
        when({ seen("updated") }) {
            book.quick(.completed, at: 1, name: names[1]) { ok in
                guard !ok, book.problems[1] == .changed,
                      book.drafts[1]?.edit == base, let latest = try? store.load(names[1]),
                      latest.revision == 2, latest.saved.nextAction == "Nuova" else { exit(33) }
                book.recover(1, from: latest)
                guard book.problems[1] == nil, book.drafts[1]?.edit == latest.saved else { exit(34) }
                print("PASS stale completion blocked and clean card refreshed")
                signal("recovered")
                independent()
            }
        }
    }
}

func independent() {
    let index = 2 + side
    model.selection = index
    book.drafts[index]?.edit.description = names[index]
    signal("ready")
    when({ seen("ready") }) {
        book.save(index, name: names[index]) { ok in
            guard ok else { exit(35) }
            signal("saved")
            when({ seen("saved") }) {
                for (i, name) in names.enumerated() {
                    let disk = try store.load(name)
                    guard disk.revision == 2, try bytes(name, 1) == originals[i],
                          i < 2 || disk.saved.description == name else { exit(36) }
                }
                if lostRace {
                    guard book.problems[0] == .changed, book.drafts[0]?.dirty == true,
                          book.drafts[0]?.edit.description == "Bozza \(side)" else { exit(37) }
                }
                print("PASS windows")
                exit(0)
            }
        }
    }
}
DispatchQueue.main.async { when({ reader.current == nil }, race) }
app.run()
