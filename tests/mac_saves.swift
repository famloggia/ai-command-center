// Compare end-to-end completion and main queue responsiveness. Use a fresh
// private archive per run. Neither seeding nor verification is timed.
let names = ["Archivio", "Secondario"]
let store = NoteStore(path: CommandLine.arguments[1])
let change = Change(kind: .manual, time: Date())
for name in names {
    var draft = Draft()
    for i in 1...5000 {
        draft.edit = Note(description: "Revisione \(i)", phase: .active, priority: .high,
                          nextAction: "Valutare documenti \(i)")
        draft = try seed(draft, for: name, change: change)
    }
}
// MOUNT
func ms() -> Double { ProcessInfo.processInfo.systemUptime * 1000 }
let start = ms()
var last = 0.0
var longest = 0.0
var began = 0.0
var finished: Double?
var beats = 0
func tick() {
    let now = ms()
    longest = max(longest, now - last)
    last = now
    if let end = finished {
        print(phase, "elapsed_ms", Int((end - began).rounded()), "max_gap_ms", Int(longest.rounded()), "ticks", beats)
        guard beats > 0, let saved = try? store.load(names[0]), saved.revision == 5001 + phase,
              saved.edit == book.drafts[0]?.saved, book.drafts[0]?.dirty == false,
              saved.edit.description == "Prova salvataggio",
              saved.edit.nextAction == (phase == 0 ? "Valutare documenti 5000" : nil)
        else { exit(42) }
        if phase == 1 {
            checkProtection()
            return
        }
        phase += 1
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { measure() }
        return
    }
    guard now - began < 15000 else { exit(43) }
    beats += 1
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.01) { tick() }
}
var phase = 0
func measure() {
    finished = nil
    beats = 0
    longest = 0
    began = ms()
    last = began
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.01) { tick() }
    let done: (Bool) -> Void = { ok in
        guard ok, Thread.isMainThread, book.writing == nil else { exit(44) }
        finished = ms()
    }
    if phase == 0 { book.save(0, name: names[0], completion: done) }
    else { book.quick(.completed, at: 0, name: names[0], completion: done) }
    var rejected = false
    book.quick(.completed, at: 1, name: names[1]) { rejected = !$0 }
    guard rejected, book.writing == 0, !delegate.windowShouldClose(window),
          delegate.applicationShouldTerminate(app) == .terminateCancel else { exit(45) }
}

func checkProtection() {
    book.drafts[1]?.edit.description = "Prima"
    book.save(1, name: names[1]) { ok in
        guard ok, let current = book.drafts[1], current.saved.description == "Prima",
              current.edit.description == "Dopo", current.dirty else { exit(46) }
        // Leave a hole after the known base. No existing file is touched.
        do { _ = try seed(current, for: names[1], change: change, at: 5003) }
        catch { exit(47) }
        book.save(1, name: names[1]) { success in
            guard !success, book.problems[1] == .gap(5002), book.writing == nil,
                  book.drafts[1]?.edit == current.edit else { exit(48) }
            do { _ = try store.load(names[1]); exit(49) }
            catch ReadProblem.gap(5002) { print("PASS saves"); exit(0) }
            catch { exit(50) }
        }
    }
    book.drafts[1]?.edit.description = "Dopo"
}
func ready() {
    guard ms() - start < 15000 else { exit(40) }
    if reader.current != nil {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.02) { ready() }
        return
    }
    guard book.drafts[0]?.revision == 5000, book.drafts[1]?.revision == 5000 else { exit(41) }
    model.selection = 0
    book.drafts[0]?.edit.description = "Prova salvataggio"
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.4) { measure() }
}
DispatchQueue.main.async { ready() }
app.run()
