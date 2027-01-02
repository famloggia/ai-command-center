// Supervised listening only. Use the actual comparison sheet and a private
// synthetic store. Never enable VoiceOver, record audio or inspect other apps.
let store = NoteStore(path: CommandLine.arguments[1])
let name = "Prova accessibilità"
let original = try store.save(Draft(edit: Note(description: "Base")), for: name)
var draft = original
draft.edit = Note(description: "Luna", phase: .active, priority: .high,
                  nextAction: "Telefonare", due: nil)
var other = original
other.edit = Note(description: "Sole", phase: .paused, priority: .low,
                  nextAction: nil, due: "10/04/2027")
let latest = try store.save(other, for: name)
func snapshot() throws -> [String: Data] {
    let dir = URL(fileURLWithPath: store.path)
    let files = try FileManager.default.contentsOfDirectory(atPath: store.path)
    return try Dictionary(uniqueKeysWithValues: files.map {
        ($0, try Data(contentsOf: dir.appendingPathComponent($0)))
    })
}
let before = try snapshot()
var observed = false
let initialState = NSWorkspace.shared.isVoiceOverEnabled
func finish() {
    guard (try? snapshot()) == before, draft.dirty, draft.saved == original.saved,
          (try? store.load(name))?.saved == latest.saved else { exit(71) }
    print("Archive unchanged. VoiceOver active in focused sheet:", observed)
    print("VoiceOver matches initial state:", NSWorkspace.shared.isVoiceOverEnabled == initialState)
    print("Speech and reading order require listener confirmation.")
    exit(0)
}
struct ListeningProbe: View {
    @State private var visible = false
    var body: some View {
        Text("Prova con dati simulati · Nessuna registrazione")
            .onAppear { visible = true }
            .sheet(isPresented: $visible, onDismiss: finish) {
                CompareSheet(store: store, name: name, draft: draft) { visible = false }
            }
    }
}
window.contentView = NSHostingView(rootView: ListeningProbe())
window.center()
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
let monitor = Timer.scheduledTimer(withTimeInterval: 0.25, repeats: true) { _ in
    if window.attachedSheet?.isKeyWindow == true, NSWorkspace.shared.isVoiceOverEnabled {
        if !observed { print("VoiceOver detected in comparison"); fflush(stdout) }
        observed = true
    }
}
DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
    guard window.attachedSheet != nil else { exit(72) }
    print("Synthetic comparison ready. Initial VoiceOver:", initialState)
    fflush(stdout)
}
app.run()
