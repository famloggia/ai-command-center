// Only the generated probe can add fixture revisions. Stop at version 5.
let automatic = CommandLine.arguments[2] == "automatic"
let expectedMessages = [
    "Confronto aggiornato. Versione 3. Bozza invariata.",
    "Storico incompleto · Manca la revisione 4. Bozza invariata.",
    "Confronto ripristinato. Versione 5. Bozza invariata."
]
var expectedBytes = before
var step = 0
var completed = 0
var posted = Set<Int>()
let initialDraft = draft

func recordAnnouncement() {
    posted.insert(step)
    print("Requesting VoiceOver announcement", step)
    fflush(stdout)
}

func advanceFixture() {
    guard step == completed, (try? snapshot()) == expectedBytes else { exit(73) }
    guard step < 3 else { return }
    let number = [3, 5, 4][step]
    var update = latest
    update.edit.description = [3: "Stella", 5: "Terra", 4: "Marte"][number]!
    do {
        _ = try seed(update, for: name, change: Change(kind: .manual, time: Date()), at: number)
        let newBytes = try snapshot()
        guard newBytes.count == expectedBytes.count + 1,
              expectedBytes.allSatisfy({ newBytes[$0.key] == $0.value }) else { exit(74) }
        expectedBytes = newBytes
        step += 1
    } catch { exit(75) }
}

func checkResult(_ message: String, _ comparison: CardComparison?, _ issue: ReadProblem?) {
    guard (try? snapshot()) == expectedBytes else { exit(76) }
    if completed == 3 { return }
    guard step == completed + 1, message == expectedMessages[completed] else { exit(77) }
    if step == 2 {
        guard comparison == nil, issue == .gap(4) else { exit(78) }
    } else {
        guard issue == nil, comparison?.revision == (step == 1 ? 3 : 5),
              comparison?.fields.first?.local == "Luna",
              comparison?.fields.first?.disk == (step == 1 ? "Stella" : "Terra") else { exit(79) }
    }
    completed = step
    print("Validated stage", step)
    fflush(stdout)
    if automatic { scheduleKey() }
}

func scheduleKey() {
    DispatchQueue.main.asyncAfter(deadline: .now() + 1.6) {
        guard let sheet = window.attachedSheet, sheet.isKeyWindow else { exit(80) }
        let done = completed == 3
        let chars = done ? "\u{1B}" : "r"
        for type in [NSEvent.EventType.keyDown, .keyUp] {
            let event = NSEvent.keyEvent(with: type, location: .zero,
                modifierFlags: done ? [] : .command, timestamp: ProcessInfo.processInfo.systemUptime,
                windowNumber: sheet.windowNumber, context: nil, characters: chars,
                charactersIgnoringModifiers: chars, isARepeat: false, keyCode: done ? 53 : 15)!
            app.postEvent(event, atStart: false)
        }
    }
}

func finish() {
    guard completed == 3, (try? snapshot()) == expectedBytes, draft.edit == initialDraft.edit,
          draft.saved == initialDraft.saved, draft.dirty, draft.revision == initialDraft.revision,
          let final = try? store.load(name), final.revision == 5,
          final.saved.description == "Terra" else { exit(81) }
    print("Only fixture writes. VoiceOver announcements requested at stages", posted.sorted())
    print("VoiceOver matches initial state:", NSWorkspace.shared.isVoiceOverEnabled == initialState)
    print("PASS events")
    exit(0)
}

if automatic { scheduleKey() }
