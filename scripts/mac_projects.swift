import AppKit
import SwiftUI
import Combine
import CryptoKit

enum Phase: String, Codable, CaseIterable {
    case unset = "Da definire", planned = "Da iniziare", active = "In corso"
    case paused = "In pausa", finished = "Completato"
}

enum Priority: String, Codable, CaseIterable {
    case unset = "Da definire", low = "Bassa", normal = "Media", high = "Alta"
}

// Treat deadlines as local calendar days. Never subtract fixed 24-hour intervals.
enum Deadline: String {
    case soon = "In scadenza", overdue = "Scaduti"

    static var calendar: Calendar {
        var value = Calendar(identifier: .gregorian)
        value.timeZone = .current
        return value
    }

    static func parse(_ text: String) -> Date? {
        let fields = text.split(separator: "/", omittingEmptySubsequences: false)
        guard text.utf8.count == 10, fields.map(\.count) == [2, 2, 4],
              fields.allSatisfy({ $0.allSatisfy { $0.isNumber } }),
              let day = Int(fields[0]), let month = Int(fields[1]), let year = Int(fields[2]),
              year > 0 else { return nil }
        let components = DateComponents(year: year, month: month, day: day, hour: 12)
        let cal = calendar
        guard components.isValidDate(in: cal) else { return nil }
        return cal.date(from: components)
    }
}

enum ChangeKind: String, Codable, CaseIterable {
    case manual, completed, postponed, planned

    var title: String {
        switch self {
        case .manual: return "Scheda salvata"
        case .completed: return "Azione completata"
        case .postponed: return "Rimanda a domani"
        case .planned: return "Nuova prossima azione"
        }
    }
}

struct Change: Codable, Equatable {
    let kind: ChangeKind
    let time: Date
}

struct HistoryEntry: Identifiable {
    let id: Int
    let change: Change?
    let action: String?
    let due: String?
}

struct Note: Codable, Equatable {
    static let maxBytes = 4096
    static let maxActionBytes = 512
    var description = ""
    var phase = Phase.unset
    var priority = Priority.unset
    // Optional keys allow earlier archived revisions to decode unchanged.
    var nextAction: String?
    var due: String?
    var change: Change?

    var hasAction: Bool {
        !(nextAction ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    func tomorrow(from now: Date) -> String? {
        let calendar = Deadline.calendar
        if let due = due {
            guard let date = Deadline.parse(due),
                  calendar.startOfDay(for: date) <= calendar.startOfDay(for: now) else { return nil }
        }
        guard let date = calendar.date(byAdding: .day, value: 1, to: now) else { return nil }
        return String(format: "%02d/%02d/%04d", calendar.component(.day, from: date),
                      calendar.component(.month, from: date), calendar.component(.year, from: date))
    }


    var actionLabel: String {
        let action = nextAction?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        return action.isEmpty ? "Prossima azione da definire" : action
    }

    var validationError: String? {
        if description.utf8.count > Self.maxBytes { return "Descrizione troppo lunga. Riduci il testo." }
        if (nextAction?.utf8.count ?? 0) > Self.maxActionBytes { return "Prossima azione troppo lunga. Riduci il testo." }
        if let due = due, Deadline.parse(due) == nil { return "Scadenza non valida. Usa gg/mm/aaaa." }
        return nil
    }

    func deadline(on today: Date) -> Deadline? {
        guard phase != .finished, let due = due, let date = Deadline.parse(due) else { return nil }
        let cal = Deadline.calendar
        guard let days = cal.dateComponents([.day], from: cal.startOfDay(for: today),
                                            to: cal.startOfDay(for: date)).day else { return nil }
        if days < 0 { return .overdue }
        return days < 7 ? .soon : nil
    }
}

struct Draft {
    var saved = Note()
    var edit = Note()
    var revision = 0
    var message = ""
    var dirty: Bool { saved != edit }
}

// Only the app's private directory is opened. Folder names never become paths.
struct NoteStore {
    let path: String
    enum Failure: Error { case unsafe, conflict, unavailable }

    func directory(create: Bool) throws -> Int32? {
        if create && mkdir(path, 0o700) != 0 && errno != EEXIST { throw Failure.unavailable }
        let fd = open(path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW)
        if fd < 0 && errno == ENOENT && !create { return nil }
        guard fd >= 0 else { throw Failure.unavailable }
        var info = stat()
        guard fstat(fd, &info) == 0, info.st_uid == getuid(), info.st_mode & 0o077 == 0 else {
            close(fd)
            throw Failure.unsafe
        }
        return fd
    }

    func key(_ name: String) -> String {
        SHA256.hash(data: Data(name.utf8)).map { String(format: "%02x", $0) }.joined()
    }

    // Pin the validated directory for a batch. Enumerate names once, never
    // follow entries, and never allocate according to an untrusted suffix.
    final class Catalog {
        let directory: Int32?
        private(set) var highest = [String: Int]()

        init(_ store: NoteStore, create: Bool = false, job: Progress? = nil) throws {
            directory = try store.directory(create: create)
            guard let dir = directory else { return }
            let fd = openat(dir, ".", O_RDONLY | O_DIRECTORY | O_NOFOLLOW)
            guard fd >= 0 else { throw Failure.unavailable }
            guard let stream = fdopendir(fd) else {
                close(fd)
                throw Failure.unavailable
            }
            defer { closedir(stream) }
            while true {
                if job?.isCancelled == true { throw Failure.unavailable }
                errno = 0
                guard let entry = readdir(stream) else {
                    if errno != 0 { throw Failure.unavailable }
                    break
                }
                let length = Int(entry.pointee.d_namlen)
                guard length >= 66 else { continue }
                withUnsafeBytes(of: &entry.pointee.d_name) { bytes in
                    guard bytes[64] == 46 else { return }
                    let digits = bytes[65..<length]
                    guard digits.first != 48, digits.allSatisfy({ (48...57).contains($0) }) else { return }
                    let prefix = String(decoding: bytes.prefix(64), as: UTF8.self).lowercased()
                    let number = Int(String(decoding: digits, as: UTF8.self)) ?? Int.max
                    highest[prefix] = max(highest[prefix] ?? 0, number)
                }
            }
        }

        deinit { if let dir = directory { close(dir) } }
    }

    func history(_ name: String, job: Progress? = nil, minimum: Int = 0) throws -> [HistoryEntry] {
        var entries: [HistoryEntry] = []
        _ = try load(name, job: job, minimum: minimum) { entries.append($0) }
        return entries.reversed()
    }

    func load(_ name: String, job: Progress? = nil, catalog: Catalog? = nil,
              minimum: Int = 0, original: Draft? = nil, visit: ((HistoryEntry) -> Void)? = nil) throws -> Draft {
        let scan = try catalog ?? Catalog(self, job: job)
        guard let dir = scan.directory else {
            if minimum > 0 { throw ReadProblem.gap(1) }
            return Draft()
        }
        defer { withExtendedLifetime(scan) {} }
        let prefix = key(name)
        var draft = Draft()
        let decoder = JSONDecoder()
        var buffer = [UInt8](repeating: 0, count: 32769)
        while true {
            if job?.isCancelled == true { throw Failure.unavailable }
            let next = draft.revision + 1
            let fd = openat(dir, "\(prefix).\(next)", O_RDONLY | O_NOFOLLOW | O_NONBLOCK)
            if fd < 0 && errno == ENOENT {
                if max(minimum, scan.highest[prefix] ?? 0) >= next { throw ReadProblem.gap(next) }
                return draft
            }
            guard fd >= 0 else { throw Failure.unsafe }
            defer { close(fd) }
            var info = stat()
            guard fstat(fd, &info) == 0, info.st_mode & S_IFMT == S_IFREG,
                  info.st_uid == getuid(), info.st_nlink == 1, info.st_mode & 0o077 == 0,
                  info.st_size > 0, info.st_size <= 32768 else { throw Failure.unsafe }
            // The extra byte detects growth since fstat. Reject short reads too.
            let count = buffer.withUnsafeMutableBytes { Darwin.read(fd, $0.baseAddress, $0.count) }
            guard count == info.st_size else { throw Failure.unsafe }
            var note = try decoder.decode(Note.self, from: Data(buffer.prefix(count)))
            guard note.validationError == nil else { throw ReadProblem.invalid }
            let action = note.change?.kind == .completed ? draft.saved.nextAction : note.nextAction
            visit?(HistoryEntry(id: next, change: note.change, action: action, due: note.due))
            note.change = nil
            if let base = original, next == base.revision, note != base.saved {
                throw ReadProblem.changed
            }
            draft = Draft(saved: note, edit: note, revision: next)
        }
    }

    // Exclusive creation preserves earlier revisions and rejects a stale window.
    func save(_ draft: Draft, for name: String,
              change: Change = Change(kind: .manual, time: Date()), original: Draft? = nil) throws -> Draft {
        var record = draft.edit
        record.change = change
        let data = try JSONEncoder().encode(record)
        guard draft.edit.validationError == nil, data.count <= 32768 else { throw Failure.unavailable }
        // Never reuse a dashboard snapshot for a write. Revalidate the whole
        // chain and the editor's saved base before creating a new revision.
        let scan = try Catalog(self, create: draft.revision == 0)
        defer { withExtendedLifetime(scan) {} }
        let current = try load(name, catalog: scan, minimum: draft.revision, original: original)
        guard current.revision == draft.revision else { throw Failure.conflict }
        guard current.saved == draft.saved else { throw ReadProblem.changed }
        guard let dir = scan.directory else { throw Failure.unavailable }
        let next = draft.revision + 1
        let fd = openat(dir, "\(key(name)).\(next)", O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0o600)
        guard fd >= 0 else { throw errno == EEXIST ? Failure.conflict : Failure.unavailable }
        defer { close(fd) }
        let file = FileHandle(fileDescriptor: fd, closeOnDealloc: false)
        try file.write(contentsOf: data)
        try file.synchronize()
        return Draft(saved: draft.edit, edit: draft.edit, revision: next, message: "Salvata sul Mac")
    }
}

enum ReadProblem: Error, Equatable {
    case gap(Int), invalid, unsafe, inaccessible, changed

    var title: String {
        switch self {
        case .gap(let number): return "Storico incompleto · Manca la revisione \(number)"
        case .invalid: return "Revisione non valida"
        case .unsafe: return "Formato o accesso non sicuro"
        case .inaccessible: return "Lettura non riuscita"
        case .changed: return "Versioni mancanti o cambiate"
        }
    }

    init(_ error: Error) {
        switch error {
        case is DecodingError: self = .invalid
        case let detail as ReadProblem: self = detail
        case NoteStore.Failure.conflict: self = .changed
        case NoteStore.Failure.unsafe: self = .unsafe
        default: self = .inaccessible
        }
    }
}

final class Notebook: ObservableObject {
    let store: NoteStore
    @Published var drafts: [Int: Draft] = [:]
    @Published var problems = [Int: ReadProblem]()
    var unavailable: Set<Int> { Set(problems.keys) }

    // Only reconcile failed cards. The editor may have changed during the read.
    func recover(_ index: Int, from latest: Draft) {
        if let previous = drafts[index] {
            guard latest.revision >= previous.revision else {
                problems[index] = .gap(latest.revision + 1)
                return
            }
            let unchanged = latest.revision == previous.revision && latest.saved == previous.saved
            guard unchanged || (!previous.dirty && latest.revision > previous.revision) else {
                problems[index] = .changed
                return
            }
            if previous.dirty {
                problems[index] = nil
                return
            }
        }
        drafts[index] = latest
        problems[index] = nil
    }

    init(store: NoteStore) { self.store = store }

    func load(_ index: Int, name: String) {
        guard drafts[index] == nil else { return }
        do { drafts[index] = try store.load(name) }
        catch { problems[index] = ReadProblem(error) }
    }

    @Published private(set) var writing: Int?

    func save(_ index: Int, name: String, completion: ((Bool) -> Void)? = nil) {
        guard writing == nil, problems[index] == nil, let draft = drafts[index], draft.dirty,
              draft.edit.validationError == nil else { completion?(false); return }
        persist(draft, at: index, name: name, change: Change(kind: .manual, time: Date()), completion: completion)
    }

    func quick(_ kind: ChangeKind, at index: Int, name: String, action: String = "",
               now: Date = Date(), completion: ((Bool) -> Void)? = nil) {
        guard writing == nil, problems[index] == nil, let original = drafts[index],
              !original.dirty, original.saved.phase != .finished else { completion?(false); return }
        var update = original
        switch kind {
        case .manual: completion?(false); return
        case .completed:
            guard update.saved.hasAction else { completion?(false); return }
            update.edit.nextAction = nil
        case .postponed:
            guard let tomorrow = update.saved.tomorrow(from: now) else { completion?(false); return }
            update.edit.due = tomorrow
        case .planned:
            update.edit.nextAction = action.trimmingCharacters(in: .whitespacesAndNewlines)
            guard update.edit.hasAction else { completion?(false); return }
        }
        guard update.dirty, update.edit.validationError == nil else { completion?(false); return }
        persist(update, at: index, name: name, change: Change(kind: kind, time: now), completion: completion)
    }

    func resolve(_ plan: ConflictPlan, at index: Int, name: String, completion: @escaping (Bool) -> Void) {
        guard writing == nil, problems[index] == .changed, let draft = drafts[index],
              draft.revision == plan.original.revision, draft.saved == plan.original.saved,
              draft.edit == plan.original.edit, let update = plan.proposed,
              update.edit.validationError == nil else { completion(false); return }
        persist(update, at: index, name: name, change: Change(kind: .manual, time: Date()),
                conflictBase: plan.original, completion: completion)
    }

    private func persist(_ update: Draft, at index: Int, name: String, change: Change,
                         conflictBase: Draft? = nil, completion: ((Bool) -> Void)?) {
        let archive = store
        let submitted = drafts[index]?.edit
        let write = { () -> Result<Draft, Error> in
            Result {
                if conflictBase != nil && !update.dirty {
                    // Accepting the saved card still requires a fresh, complete read.
                    var disk = try archive.load(name, minimum: update.revision, original: conflictBase)
                    guard disk.revision == update.revision, disk.saved == update.saved
                    else { throw NoteStore.Failure.conflict }
                    disk.message = "Versione sul Mac confermata"
                    return disk
                }
                return try archive.save(update, for: name, change: change, original: conflictBase)
            }
        }
        func finish(_ result: Result<Draft, Error>) -> Bool {
            switch result {
            case .success(var saved):
                if change.kind != .manual {
                    saved.message = change.kind == .postponed ? "Rimandata a domani" : change.kind.title + " · Salvata"
                }
                if let latest = drafts[index]?.edit, latest != submitted {
                    saved.edit = latest
                    saved.message = "Modifiche successive in bozza."
                }
                drafts[index] = saved
                if conflictBase != nil { problems[index] = nil }
                return true
            case .failure(let error):
                problems[index] = ReadProblem(error)
                drafts[index]?.message = change.kind == .manual ?
                    "Salvataggio non riuscito. Bozza in memoria." :
                    "Azione non salvata. Riapri la finestra e verifica la scheda."
                return false
            }
        }
        // Synchronous probes use the same validation and reconciliation as the UI.
        guard let completion = completion else { _ = finish(write()); return }
        writing = index
        DispatchQueue.global(qos: .userInitiated).async {
            let result = write()
            DispatchQueue.main.async {
                let success = finish(result)
                self.writing = nil
                completion(success)
            }
        }
    }
}

struct NoteEditor: View {
    @Binding var note: Note
    let dirty: Bool
    let message: String
    var canSave = true
    let save: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Descrizione").font(.headline)
            TextEditor(text: $note.description)
                .disableAutocorrection(true)
                .accessibilityLabel("Descrizione")
                .frame(height: 56)
                .overlay(RoundedRectangle(cornerRadius: 5).stroke(Color.secondary.opacity(0.35)))
            HStack {
                Text("Prossima azione")
                TextField("Cosa fare", text: Binding(
                    get: { note.nextAction ?? "" },
                    set: { note.nextAction = $0.isEmpty ? nil : $0 }
                )).disableAutocorrection(true)
                Text("Scadenza")
                TextField("gg/mm/aaaa", text: Binding(
                    get: { note.due ?? "" },
                    set: { note.due = $0.isEmpty ? nil : $0 }
                )).frame(width: 110).accessibilityLabel("Scadenza, giorno mese anno")
            }
            HStack {
                Picker("Stato", selection: $note.phase) {
                    ForEach(Phase.allCases, id: \.self) { Text(verbatim: $0.rawValue) }
                }
                Picker("Priorità", selection: $note.priority) {
                    ForEach(Priority.allCases, id: \.self) { Text(verbatim: $0.rawValue) }
                }
            }
            HStack {
                if let error = note.validationError {
                    Text(verbatim: error).foregroundColor(.red)
                } else {
                    Text(verbatim: message.isEmpty && dirty ? "Modifiche da salvare" : message)
                        .foregroundColor(.secondary)
                }
                Spacer()
                Button("Salva sul Mac", action: save)
                    .disabled(!canSave || !dirty || note.validationError != nil)
            }
        }
    }
}

enum ProjectOrder: String, CaseIterable {
    case name = "Nome A–Z", reverse = "Nome Z–A", priority = "Priorità", phase = "Stato"
}

enum SummaryFilter: Hashable {
    case total, phase(Phase), high, deadline(Deadline)

    static let tiles: [SummaryFilter] = [
        .total, .phase(.planned), .phase(.active), .phase(.paused),
        .phase(.finished), .phase(.unset), .high, .deadline(.soon), .deadline(.overdue)
    ]

    var title: String {
        switch self {
        case .total: return "Totale"
        case .phase(.finished): return "Completati"
        case .phase(let phase): return phase.rawValue
        case .high: return "Alta priorità"
        case .deadline(let group): return group.rawValue
        }
    }

    var deadlineFilter: Deadline? {
        if case .deadline(let group) = self { return group }
        return nil
    }

    var hint: String {
        switch self {
        case .deadline(.soon): return "Da oggi ai prossimi sei giorni, esclusi i completati"
        case .deadline(.overdue): return "Prima di oggi, esclusi i completati"
        default: return "Mostra il gruppo al posto della ricerca e dei filtri attuali"
        }
    }

    var phaseFilter: String {
        if case .phase(let phase) = self { return phase.rawValue }
        return ProjectList.allPhases
    }

    var priorityFilter: String {
        self == .high ? Priority.high.rawValue : ProjectList.allPriorities
    }
}

// IDs stay tied to the initial alphabetical snapshot, including after sorting.
final class ProjectList: ObservableObject {
    let names: [String]
    let book: Notebook
    static let allPhases = "Tutti gli stati"
    static let allPriorities = "Tutte le priorità"
    @Published var query = "" { didSet { reconcile() } }
    @Published var phase = allPhases { didSet { reconcile() } }
    @Published var priority = allPriorities { didSet { reconcile() } }
    @Published var today = Date() { didSet { reconcile() } }
    @Published var deadline: Deadline? { didSet { reconcile() } }
    @Published var showToday = false { didSet { reconcile() } }
    @Published var order = ProjectOrder.name
    @Published var selection: Int?

    init(names: [String], book: Notebook, preload: Bool = true) {
        self.names = names
        self.book = book
        guard preload else { return }
        for index in names.indices { book.load(index, name: names[index]) }
    }

    // Global counts stay stable during searches. A high priority can overlap any phase.
    var counts: [SummaryFilter: Int] {
        var totals: [SummaryFilter: Int] = [.total: names.count]
        for index in names.indices {
            guard let saved = book.drafts[index]?.saved else { continue }
            totals[.phase(saved.phase), default: 0] += 1
            if let group = saved.deadline(on: today) { totals[.deadline(group), default: 0] += 1 }
            if saved.priority == .high { totals[.high, default: 0] += 1 }
        }
        return totals
    }

    func show(_ filter: SummaryFilter) {
        query = ""
        phase = filter.phaseFilter
        priority = filter.priorityFilter
        deadline = filter.deadlineFilter
    }

    func isShowing(_ filter: SummaryFilter) -> Bool {
        if let deadline = deadline { return filter.deadlineFilter == deadline }
        return filter.deadlineFilter == nil && query.isEmpty && phase == filter.phaseFilter && priority == filter.priorityFilter
    }

    func reset() {
        show(.total)
        order = .name
    }

    func reconcile() {
        if selection != nil && selectedName == nil { selection = nil }
    }

    // Editing a draft must not move or hide its own row.
    private func matches(_ index: Int) -> Bool {
        if showToday { return agendaItem(index) != nil }
        let saved = book.drafts[index]?.saved
        if let deadline = deadline, saved?.deadline(on: today) != deadline { return false }
        return (query.isEmpty || names[index].localizedCaseInsensitiveContains(query))
            && (phase == Self.allPhases || saved?.phase.rawValue == phase)
            && (priority == Self.allPriorities || saved?.priority.rawValue == priority)
    }

    // Build one list from the original indices, even when urgency criteria overlap.
    private func agendaItem(_ index: Int) -> (undated: Int, date: Date, priority: Int, index: Int)? {
        guard let note = book.drafts[index]?.saved, note.phase != .finished,
              note.priority == .high || note.deadline(on: today) != nil else { return nil }
        return (note.due == nil ? 1 : 0, note.due.flatMap(Deadline.parse) ?? .distantFuture, priorityRank(note.priority), index)
    }

    private func priorityRank(_ value: Priority) -> Int {
        switch value {
        case .high: return 0
        case .normal: return 1
        case .low: return 2
        case .unset: return 3
        }
    }

    private func rank(_ index: Int) -> Int {
        guard let saved = book.drafts[index]?.saved else { return 99 }
        switch order {
        case .priority:
            return priorityRank(saved.priority)
        case .phase:
            switch saved.phase {
            case .active: return 0
            case .planned: return 1
            case .paused: return 2
            case .finished: return 3
            case .unset: return 4
            }
        default: return 0
        }
    }

    var results: [Int] {
        if showToday {
            return names.indices.compactMap(agendaItem).sorted { $0 < $1 }.map { $0.index }
        }
        let rows = names.indices.filter(matches)
        switch order {
        case .name: return rows
        case .reverse: return rows.reversed()
        case .priority, .phase:
            return rows.sorted { (rank($0), $0) < (rank($1), $1) }
        }
    }

    var selectedName: String? {
        guard let index = selection, names.indices.contains(index), matches(index) else { return nil }
        return names[index]
    }
}

struct DashboardSummary: View {
    @ObservedObject var model: ProjectList
    let counts: [SummaryFilter: Int]

    var body: some View {
        HStack(spacing: 6) {
            ForEach(SummaryFilter.tiles, id: \.self) { filter in
                let selected = model.isShowing(filter)
                let count = counts[filter, default: 0]
                Button(action: { model.show(filter) }) {
                    VStack(spacing: 2) {
                        HStack(spacing: 4) {
                            if filter == .high {
                                Image(systemName: "flag.fill").font(.caption).foregroundColor(.orange)
                            }
                            Text(String(count)).font(.title2).bold().monospacedDigit()
                        }
                        Text(verbatim: filter.title).font(.caption).lineLimit(1).minimumScaleFactor(0.8)
                    }
                    .frame(maxWidth: .infinity).padding(.vertical, 6)
                    .background(selected ? Color.accentColor.opacity(0.15) : Color.secondary.opacity(0.08))
                    .cornerRadius(8)
                    .overlay(RoundedRectangle(cornerRadius: 8)
                        .stroke(selected ? Color.accentColor : Color.clear, lineWidth: 1.5))
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(Text(verbatim: "\(filter.title), \(count)"))
                .accessibilityAddTraits(selected ? .isSelected : [])
                .help(filter.hint)
            }
        }
    }
}

struct DashboardFilters: View {
    @ObservedObject var model: ProjectList

    var body: some View {
        HStack(spacing: 10) {
            Picker("Filtra per stato", selection: $model.phase) {
                ForEach([ProjectList.allPhases] + Phase.allCases.map(\.rawValue), id: \.self) {
                    Text(verbatim: $0)
                }
            }.labelsHidden().help("Filtra per stato")
            Picker("Filtra per priorità", selection: $model.priority) {
                ForEach([ProjectList.allPriorities] + Priority.allCases.map(\.rawValue), id: \.self) {
                    Text(verbatim: $0)
                }
            }.labelsHidden().help("Filtra per priorità")
            Picker("Ordina", selection: $model.order) {
                ForEach(ProjectOrder.allCases, id: \.self) { Text(verbatim: $0.rawValue) }
            }
            Button("Reimposta") { model.reset() }
        }
    }
}

struct SavedValues: View {
    let saved: Note?
    var body: some View {
        if let note = saved {
            Text(verbatim: note.phase.rawValue)
                .font(.callout).frame(width: 105, alignment: .leading)
            HStack(spacing: 5) {
                Image(systemName: note.priority == .high ? "flag.fill" : "flag")
                    .foregroundColor(note.priority == .high ? .orange : .secondary)
                Text(verbatim: note.priority.rawValue)
            }.font(.callout).frame(width: 110, alignment: .leading)
        } else {
            Label("Scheda non disponibile", systemImage: "exclamationmark.triangle")
                .foregroundColor(.secondary)
        }
    }
}

struct LocalHistory: View {
    let rows: [HistoryEntry]?

    var body: some View {
        if let rows = rows {
            if rows.isEmpty {
                Text("Nessuna versione salvata.")
            } else {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 8) {
                        ForEach(rows) { row in
                            HStack {
                                Text(verbatim: row.change?.kind.title ?? "Versione precedente").bold()
                                Spacer()
                                if let change = row.change {
                                    Text(verbatim: DateFormatter.localizedString(
                                        from: change.time, dateStyle: .short, timeStyle: .medium))
                                }
                                Text("v\(row.id)").foregroundColor(.secondary)
                            }
                            Text(verbatim: row.action ?? "Nessuna azione")
                                .fixedSize(horizontal: false, vertical: true)
                            if let due = row.due {
                                Text(verbatim: "Scadenza · " + due).foregroundColor(.secondary)
                            }
                            Divider()
                        }
                    }.frame(maxWidth: .infinity, alignment: .leading).padding(.trailing, 10)
                }.frame(height: 200)
            }
        } else {
            Text("Storico non disponibile. Le versioni salvate restano sul Mac.")
        }
    }
}

struct QuickActions: View {
    @ObservedObject var book: Notebook
    let index: Int
    let name: String
    let draft: Draft
    let today: Date
    @State private var planning = false
    @State private var failed = false
    @State private var text = ""

    var body: some View {
        HStack {
            Button("Azione completata") { book.quick(.completed, at: index, name: name) { _ in } }
                .disabled(!draft.saved.hasAction)
                .help("Registra l’azione nello storico. Stato e scadenza del progetto restano invariati.")
            Button("Rimanda a domani") { book.quick(.postponed, at: index, name: name) { _ in } }
                .disabled(draft.saved.tomorrow(from: today) == nil)
                .help("Imposta domani senza anticipare una data futura.")
            Button("Nuova prossima azione") { failed = false; planning = true }
        }
        .disabled(draft.dirty || book.writing != nil)
        .sheet(isPresented: $planning) {
            VStack(alignment: .leading, spacing: 14) {
                Text("Nuova prossima azione").font(.headline)
                Text(verbatim: name).lineLimit(2)
                TextField("Cosa fare", text: $text).disableAutocorrection(true)
                let value = text.trimmingCharacters(in: .whitespacesAndNewlines)
                Text(value.utf8.count > Note.maxActionBytes ? "Testo troppo lungo. Riducilo a 512 byte." :
                    "La versione precedente resta nello storico. La scadenza non cambia.")
                    .font(.callout)
                HStack {
                    Spacer()
                    Button("Annulla") { text = ""; planning = false }
                    Button("Salva azione") {
                        book.quick(.planned, at: index, name: name, action: value) { success in
                            if success { text = ""; planning = false }
                            else { failed = true }
                        }
                    }.disabled(value.isEmpty || value.utf8.count > Note.maxActionBytes || value == draft.saved.nextAction)
                }
                if failed, let message = book.drafts[index]?.message {
                    Text(verbatim: message).foregroundColor(.red)
                }
            }.disabled(book.writing != nil).padding(24).frame(width: 460)
        }
    }
}

// Value snapshots only. No binding to the editor or recovery path.
struct CardComparison {
    struct Field: Identifiable {
        let id: String
        let local: String
        let disk: String
        let takeLocal: (inout Note) -> Void
        var differs: Bool { local != disk }
    }

    let revision: Int
    let fields: [Field]

    init(_ draft: Draft, latest: Draft) {
        revision = latest.revision
        let left = draft.edit, right = latest.saved
        fields = [
            Field(id: "Descrizione", local: left.description, disk: right.description) { $0.description = left.description },
            Field(id: "Stato", local: left.phase.rawValue, disk: right.phase.rawValue) { $0.phase = left.phase },
            Field(id: "Priorità", local: left.priority.rawValue, disk: right.priority.rawValue) { $0.priority = left.priority },
            Field(id: "Prossima azione", local: left.nextAction ?? "", disk: right.nextAction ?? "") { $0.nextAction = left.nextAction },
            Field(id: "Scadenza", local: left.due ?? "", disk: right.due ?? "") { $0.due = left.due }
        ]
    }
}

// Route navigation to the comparison's own scroll view, without global event hooks.
private struct ComparisonKeys: NSViewRepresentable {
    final class Target: NSView {
        override var acceptsFirstResponder: Bool { true }
        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            DispatchQueue.main.async { [weak self] in
                guard let self = self, let sheet = self.window, sheet.firstResponder === sheet else { return }
                sheet.makeFirstResponder(self)
            }
        }

        override func keyDown(with event: NSEvent) {
            guard event.modifierFlags.intersection([.command, .control, .option, .shift]).isEmpty
            else { super.keyDown(with: event); return }
            guard let scroll = enclosingScrollView else { super.keyDown(with: event); return }
            switch event.keyCode {
            case 121: scroll.pageDown(nil) // Page Down
            case 116: scroll.pageUp(nil) // Page Up
            case 119, 115: // End, Home
                guard let document = scroll.documentView else { return }
                let end = max(0, document.bounds.height - scroll.documentVisibleRect.height)
                document.scroll(NSPoint(x: 0, y: event.keyCode == 119 ? end : 0))
            default: super.keyDown(with: event)
            }
        }
    }
    func makeNSView(context: Context) -> Target { Target() }
    func updateNSView(_ view: Target, context: Context) {}
}

// Character offsets keep composed accents and emoji intact on both sides.
struct TextChange {
    struct Excerpt {
        let before, changed, after: String
        let line: Int

        init(_ text: [Character], _ range: Range<Int>, line: Int) {
            self.line = line
            let start = max(0, range.lowerBound - 20)
            let end = min(text.count, range.upperBound + 20)
            before = (start > 0 ? "…" : "") + String(text[start..<range.lowerBound])
            changed = String(text[range])
            after = String(text[range.upperBound..<end]) + (end < text.count ? "…" : "")
        }

        var highlighted: AttributedString {
            var mark = AttributedString(changed.isEmpty ? "⟨vuoto⟩" : changed)
            mark.backgroundColor = Color.yellow
            mark.foregroundColor = Color.black
            mark.underlineStyle = .single
            return AttributedString(before) + mark + AttributedString(after)
        }
    }

    let field: String
    let local, disk: Excerpt

    static func changes(_ field: CardComparison.Field) -> [TextChange] {
        let a = Array(field.local), b = Array(field.disk)
        // Avoid quadratic work for an unvalidated, oversized draft.
        if field.local.utf8.count > Note.maxBytes || field.disk.utf8.count > Note.maxBytes {
            return [TextChange(field: field.id, local: Excerpt(a, a.indices, line: 1),
                               disk: Excerpt(b, b.indices, line: 1))]
        }
        var removed = Set<Int>(), inserted = Set<Int>()
        for change in b.difference(from: a) {
            switch change {
            case .remove(let offset, _, _): removed.insert(offset)
            case .insert(let offset, _, _): inserted.insert(offset)
            }
        }
        var result = [TextChange]()
        var i = 0, j = 0, leftLine = 1, rightLine = 1
        while i < a.count || j < b.count {
            let left = i, right = j, l = leftLine, r = rightLine
            while removed.contains(i) {
                if a[i].isNewline { leftLine += 1 }
                i += 1
            }
            while inserted.contains(j) {
                if b[j].isNewline { rightLine += 1 }
                j += 1
            }
            if left != i || right != j {
                result.append(TextChange(field: field.id, local: Excerpt(a, left..<i, line: l),
                                         disk: Excerpt(b, right..<j, line: r)))
            }
            if i < a.count && j < b.count {
                if a[i].isNewline { leftLine += 1; rightLine += 1 }
                i += 1
                j += 1
            }
        }
        return result
    }
}

struct DifferenceButton: View {
    let fields: [CardComparison.Field]
    @Binding var selection: [CardComparison.Field]?

    var body: some View {
        let changed = fields.filter { $0.differs && ($0.id == "Descrizione" || $0.id == "Prossima azione") }
        if !changed.isEmpty {
            Button("Differenze") { selection = changed }
        }
    }
}

struct DifferencePanel: View {
    let fields: [CardComparison.Field]
    let close: () -> Void
    @State private var changes = [TextChange]()
    @State private var index = 0
    @State private var number = "1"

    private func jump(_ value: Int) {
        guard changes.indices.contains(value) else { return }
        index = value
        number = String(value + 1)
    }

    private func column(_ label: String, _ excerpt: TextChange.Excerpt) -> some View {
        VStack(alignment: .leading) {
            Text("\(label) · Riga \(excerpt.line)").font(.headline)
            Text(excerpt.highlighted).textSelection(.enabled)
                .fixedSize(horizontal: false, vertical: true)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if changes.indices.contains(index) {
                let item = changes[index]
                Text("\(item.field) · Differenza \(index + 1) di \(changes.count)").font(.headline)
                HStack {
                    Button("Precedente") { jump(index - 1) }.disabled(index == 0)
                    Button("Successiva") { jump(index + 1) }.disabled(index + 1 == changes.count)
                    Spacer()
                    let target = Int(number) ?? 0
                    let valid = target > 0 && target <= changes.count
                    TextField("N.", text: $number).frame(width: 56).accessibilityLabel("Numero differenza")
                        .onSubmit { if valid { jump(target - 1) } }
                    Button("Vai") { if valid { jump(target - 1) } }.disabled(!valid)
                }
                Divider()
                ScrollView {
                    HStack(alignment: .top, spacing: 16) {
                        column("Bozza", item.local)
                        column("Sul Mac", item.disk)
                    }.padding(.trailing, 10)
                }.id(index)
            } else {
                ProgressView("Confronto dei testi…")
                Spacer()
            }
            HStack {
                Text("⟨vuoto⟩ indica testo assente in quel punto.").font(.caption)
                Spacer()
                Button("Chiudi", action: close).keyboardShortcut(.cancelAction)
            }
        }
            .onAppear {
                let input = fields
                DispatchQueue.global(qos: .userInitiated).async {
                    let result = input.flatMap(TextChange.changes)
                    DispatchQueue.main.async { changes = result }
                }
            }
    }
}

struct CompareSheet: View {
    let store: NoteStore
    let name: String
    let draft: Draft
    let close: () -> Void
    @StateObject private var reader = ArchiveReader()
    @State private var comparison: CardComparison?
    @State private var problem: ReadProblem?
    @State private var highest = 0

    private func refresh(manual: Bool = false) {
        let archive = store, project = name, snapshot = draft
        let minimum = max(highest, snapshot.revision)
        let recovering = problem != nil
        let target = NSApp.keyWindow
        comparison = nil
        problem = nil
        reader.start(total: 1, read: { job in
            Result { try archive.load(project, job: job, minimum: minimum) }
        }) { [weak target] result in
            let message: String
            switch result {
            case .success(let latest):
                highest = latest.revision
                comparison = CardComparison(snapshot, latest: latest)
                let status = recovering ? "Confronto ripristinato." : "Confronto aggiornato."
                let version = latest.revision == 0 ? "Nessuna versione salvata." : "Versione \(latest.revision)."
                message = "\(status) \(version) Bozza invariata."
            case .failure(let error):
                let issue = ReadProblem(error)
                problem = issue
                message = "\(issue.title). Bozza invariata."
            }
            // Only announce explicit refreshes in the same foreground sheet.
            // Never speak project names or field contents in notifications.
            guard manual, let target = target, target.isKeyWindow,
                  NSWorkspace.shared.isVoiceOverEnabled else { return }
            NSAccessibility.post(element: target, notification: .announcementRequested,
                userInfo: [.announcement: message, .priority: NSAccessibilityPriorityLevel.high.rawValue])
        }
    }

    private func value(_ text: String, field: String, column: String) -> some View {
        Text(verbatim: text.isEmpty ? "Campo vuoto" : text)
            .italic(text.isEmpty)
            .accessibilityLabel(Text(verbatim: "\(field), \(column), \(text.isEmpty ? "campo vuoto" : text)"))
            .textSelection(.enabled)
            .fixedSize(horizontal: false, vertical: true)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    @State private var inspection: [CardComparison.Field]?

    private var overview: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Confronta · Solo lettura").font(.title2).bold()
                Spacer()
                if let data = comparison { DifferenceButton(fields: data.fields, selection: $inspection) }
            }
            Text(verbatim: name).lineLimit(2).help(name)
            if let data = comparison {
                HStack(spacing: 20) {
                    Text("Bozza locale").frame(maxWidth: .infinity, alignment: .leading)
                    Text(data.revision == 0 ? "Nessuna versione salvata" : "Sul Mac · Versione \(data.revision)")
                        .frame(maxWidth: .infinity, alignment: .leading)
                }.font(.headline).padding(.trailing, 10)
                ScrollView {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(data.fields) { field in
                            Divider()
                            Text(verbatim: field.id + (field.differs ? " · Valori diversi" : ""))
                                .font(.headline).foregroundColor(.primary)
                                .accessibilityAddTraits(.isHeader)
                            HStack(alignment: .top, spacing: 20) {
                                value(field.local, field: field.id, column: "bozza locale")
                                value(field.disk, field: field.id, column: "versione salvata")
                            }
                        }
                    }.padding(.trailing, 10).background(ComparisonKeys())
                }
            } else if let error = problem {
                Text(verbatim: error.title).foregroundColor(.red)
                Text("Confronto non disponibile. La bozza resta nella scheda.")
                Spacer()
            } else {
                ProgressView("Lettura della versione salvata")
                Spacer()
            }
            Text("⌘R aggiorna la versione sul Mac. Esc torna alla scheda. La bozza resta in memoria.")
                .font(.callout)
            HStack {
                Button("Aggiorna") { refresh(manual: true) }
                    .keyboardShortcut("r", modifiers: .command)
                    .disabled(reader.current != nil)
                Spacer()
                Button("Torna alla scheda", action: close).keyboardShortcut(.cancelAction)
            }
        }
    }

    var body: some View {
        ZStack {
            if let fields = inspection {
                DifferencePanel(fields: fields) { inspection = nil }
            } else { overview }
        }.padding(20).frame(width: 580, height: 460)
            .onAppear { refresh() }
            .onDisappear { reader.cancel() }
    }
}

struct ConflictPlan {
    enum Source { case local, disk }
    let original: Draft
    let latest: Draft
    let fields: [CardComparison.Field]
    var choices: [String: Source] = [:]

    init?(_ draft: Draft, latest: Draft) {
        guard draft.dirty, latest.revision > draft.revision, !latest.dirty else { return nil }
        original = draft
        self.latest = latest
        fields = CardComparison(draft, latest: latest).fields
    }

    var proposed: Draft? {
        var result = latest
        for field in fields where field.differs {
            guard let source = choices[field.id] else { return nil }
            if source == .local { field.takeLocal(&result.edit) }
        }
        return result
    }
}

struct ResolutionSheet: View {
    @ObservedObject var book: Notebook
    let index: Int
    let name: String
    let original: Draft
    let close: () -> Void
    @StateObject private var reader = ArchiveReader()
    @State private var plan: ConflictPlan?
    @State private var preview = false
    @State private var failure: String?

    private func load() {
        let archive = book.store, project = name, snapshot = original
        reader.start(total: 1, read: { job in
            Result { try archive.load(project, job: job, minimum: snapshot.revision, original: snapshot) }
        }) { result in
            switch result {
            case .success(let latest):
                plan = ConflictPlan(snapshot, latest: latest)
                if plan == nil { failure = "Non c’è una versione più recente verificabile." }
            case .failure(let error):
                failure = ReadProblem(error).title
            }
        }
    }

    private func option(_ field: CardComparison.Field, _ source: ConflictPlan.Source) -> some View {
        let text = source == .local ? field.local : field.disk
        let label = source == .local ? "Bozza" : "Sul Mac"
        let selected = plan?.choices[field.id] == source
        return VStack(alignment: .leading, spacing: 5) {
            Button {
                plan?.choices[field.id] = source
            } label: {
                Label(label, systemImage: selected ? "checkmark.circle.fill" : "circle")
            }
            .accessibilityLabel(Text(verbatim: "\(field.id), \(label)"))
            .accessibilityAddTraits(selected ? .isSelected : [])
            Text(verbatim: text.isEmpty ? "Campo vuoto" : text)
                .fixedSize(horizontal: false, vertical: true)
        }.frame(maxWidth: .infinity, alignment: .leading)
    }

    private func content(_ current: ConflictPlan) -> some View {
        let proposed = current.proposed
        let rows = preview ? (proposed.map { CardComparison($0, latest: current.latest).fields }
                              ?? current.fields) : current.fields
        return VStack(alignment: .leading, spacing: 10) {
            Text(preview ? "Controlla tutti i campi prima di confermare." :
                "Scegli per ogni differenza tra la bozza e la versione \(current.latest.revision) sul Mac.")
            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    ForEach(rows) { field in
                        Divider()
                        Text(verbatim: field.id).font(.headline)
                        if !preview && field.differs {
                            HStack(alignment: .top, spacing: 14) {
                                option(field, .local)
                                option(field, .disk)
                            }
                        } else {
                            Text(verbatim: field.local.isEmpty ? "Campo vuoto" : field.local)
                                .textSelection(.enabled)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                }.frame(maxWidth: .infinity, alignment: .leading).padding(.trailing, 10)
            }.id(preview)
            if let error = proposed?.edit.validationError {
                Text(verbatim: error).foregroundColor(.red)
            } else if preview, let candidate = proposed {
                Text(candidate.dirty ?
                    "Salverai una nuova versione. Le versioni precedenti resteranno nello storico." :
                    "La scheda sul Mac sostituirà la bozza in memoria. Nessuna nuova versione.")
            } else {
                Text("Le scelte restano provvisorie fino alla conferma.")
            }
        }
    }

    @State private var inspection: [CardComparison.Field]?

    private var overview: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text(preview ? "Anteprima" : "Risolvi conflitto").font(.title2).bold()
                Spacer()
                if failure == nil, book.writing == nil, let data = plan { DifferenceButton(fields: data.fields, selection: $inspection) }
            }
            Text(verbatim: name).lineLimit(2).help(name)
            if let error = failure {
                Text(verbatim: error).foregroundColor(.red)
                Text("Bozza conservata. Torna alla scheda e verifica di nuovo lo storico.")
                Spacer()
            } else if let current = plan {
                content(current)
            } else {
                ProgressView("Verifica dello storico")
                Spacer()
            }
            HStack {
                Button(failure == nil ? "Annulla" : "Torna alla scheda", action: close)
                    .keyboardShortcut(.cancelAction)
                Spacer()
                if book.writing != nil {
                    Text("Verifica in corso…")
                } else if failure == nil, let current = plan {
                    if preview, let candidate = current.proposed {
                        Button("Indietro") { preview = false }
                        Button(candidate.dirty ? "Conferma e salva" : "Conferma versione sul Mac") {
                            book.resolve(current, at: index, name: name) { ok in
                                if ok { close() }
                                else { failure = book.problems[index]?.title ?? "Conferma non riuscita." }
                            }
                        }
                    } else {
                        Button("Anteprima") { preview = true }
                            .disabled(current.proposed == nil || current.proposed?.edit.validationError != nil)
                    }
                }
            }.disabled(book.writing != nil)
        }
    }

    var body: some View {
        ZStack {
            if let fields = inspection {
                DifferencePanel(fields: fields) { inspection = nil }
            } else { overview }
        }.padding(20).frame(width: 580, height: 530)
            .onAppear(perform: load)
            .onDisappear { reader.cancel() }
    }
}


struct ProjectCard: View {
    @State private var resolving = false
    @State private var comparing = false
    let today: Date?
    @StateObject private var historyReader = ArchiveReader()
    @State private var historyVisible = false
    @State private var rows: [HistoryEntry]?
    let name: String
    let index: Int
    @ObservedObject var book: Notebook
    let close: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack {
                Label("Scheda progetto", systemImage: "folder.fill").foregroundColor(.accentColor)
                Spacer()
                if !historyVisible, let draft = book.drafts[index], draft.dirty {
                    if book.problems[index] == .changed {
                        Button("Risolvi") { resolving = true }
                            .disabled(book.writing != nil)
                    }
                    Button("Confronta") { comparing = true }
                        .keyboardShortcut("d", modifiers: [.command, .shift])
                        .disabled(book.writing != nil)
                        .sheet(isPresented: $comparing) {
                            CompareSheet(store: book.store, name: name, draft: draft) { comparing = false }
                        }
                }
                Button(historyVisible ? "Torna alla scheda" : "Storico") {
                    historyVisible.toggle()
                    if historyVisible {
                        let store = book.store
                        let project = name
                        let minimum = book.drafts[index]?.revision ?? 0
                        rows = nil
                        historyReader.start(total: 1, read: { job in
                            Result { try store.history(project, job: job, minimum: minimum) }
                        }) { result in
                            switch result {
                            case .success(let entries): rows = entries
                            case .failure(let error): book.problems[index] = ReadProblem(error)
                            }
                        }
                    } else { historyReader.cancel() }
                }.disabled(book.writing != nil)
                Button("Chiudi scheda") { historyReader.cancel(); close() }
            }.sheet(isPresented: $resolving) {
                if let original = book.drafts[index] {
                    ResolutionSheet(book: book, index: index, name: name, original: original) { resolving = false }
                }
            }
            ScrollView {
                Text(verbatim: name).font(.title2).bold()
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }.frame(height: 54)
            if historyVisible {
                if historyReader.current != nil {
                    ProgressView("Caricamento storico").frame(height: 200)
                } else { LocalHistory(rows: rows) }
            } else if let draft = book.drafts[index] {
                if let today = today {
                    QuickActions(book: book, index: index, name: name, draft: draft, today: today)
                        .disabled(book.problems[index] != nil)
                }
                NoteEditor(note: Binding(
                    get: { book.drafts[index]?.edit ?? draft.edit },
                    set: { value in
                        var updated = book.drafts[index] ?? draft
                        updated.edit = value
                        updated.message = ""
                        book.drafts[index] = updated
                    }
                ), dirty: draft.dirty, message: book.problems[index] == nil ? draft.message : "Copia le modifiche prima di riaprire.",
                   canSave: book.problems[index] == nil && book.writing == nil) {
                    book.save(index, name: name) { _ in }
                }.disabled(book.writing == index)
            } else if book.unavailable.contains(index) {
                Text("Archivio non disponibile. Scheda protetta da modifiche.").foregroundColor(.red)
            }
            Text(today != nil && book.drafts[index]?.dirty == true ?
                 "Salva la bozza prima di usare le azioni rapide." :
                 "Dati manuali sul Mac · Nessun file del progetto aperto")
                .font(.callout).foregroundColor(.secondary)
        }.padding(14).background(Color.accentColor.opacity(0.08))
            .cornerRadius(12)
            .onReceive(book.$problems.dropFirst()) { issues in
                if issues[index] == nil && rows == nil && historyReader.current == nil { historyVisible = false }
            }
            .onDisappear { historyReader.cancel() }
    }
}

struct AgendaRow: View {
    let name: String
    let note: Note
    let today: Date

    private var reason: String {
        switch note.deadline(on: today) {
        case .overdue: return "Scaduto"
        case .soon:
            if let date = note.due.flatMap(Deadline.parse), Deadline.calendar.isDate(date, inSameDayAs: today) {
                return "Scade oggi"
            }
            return "In scadenza"
        case nil: return "Alta priorità"
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text(verbatim: name).lineLimit(1).help(name)
                Spacer()
                Text(verbatim: [reason, note.due].compactMap { $0 }.joined(separator: " · "))
                    .lineLimit(1).layoutPriority(1)
                    .font(.callout).foregroundColor(note.deadline(on: today) == .overdue ? .red : .secondary)
            }
            Label {
                Text(verbatim: note.actionLabel).font(.headline).lineLimit(2).help(note.actionLabel)
            } icon: {
                Image(systemName: "arrow.right.circle.fill").foregroundColor(.accentColor)
            }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

enum ActivityPeriod: String, CaseIterable {
    case all = "Sempre", today = "Oggi", week = "Ultimi 7 giorni", undated = "Senza data"

    // Resolve local midnight boundaries once per filter, including DST changes.
    func predicate(today: Date) -> (Date?) -> Bool {
        switch self {
        case .all: return { _ in true }
        case .undated: return { $0 == nil }
        case .today, .week:
            let cal = Deadline.calendar
            let start = cal.startOfDay(for: today)
            guard let lower = cal.date(byAdding: .day, value: self == .today ? 0 : -6, to: start),
                  let upper = cal.date(byAdding: .day, value: 1, to: start)
            else { return { _ in false } }
            return { time in
                guard let time = time else { return false }
                return lower <= time && time < upper
            }
        }
    }
}

struct ActivityItem: Identifiable {
    let project: String
    let row: HistoryEntry
    var id: String { "\(row.id)/\(project)" }
    var title: String { row.change?.kind.title ?? "Versione precedente" }
}

struct ActivityLog {
    static let allTypes = "Tutti i tipi"
    private(set) var items: [ActivityItem] = []
    private(set) var problems = [Int: ReadProblem]()
    private(set) var latest = [Int: Draft]()
    var unavailable: Int { problems.count }

    private let minimum: [Int: Int]

    init(names: [String], store: NoteStore, job: Progress? = nil, minimum: [Int: Int] = [:]) {
        self.minimum = minimum
        let scan = Result { try NoteStore.Catalog(store, job: job) }
        for (index, name) in names.enumerated() {
            if job?.isCancelled == true { return }
            read(index, name: name, store: store, job: job, scan: scan)
            job?.completedUnitCount += 1
        }
        if job?.isCancelled != true { sortItems() }
    }

    private mutating func read(_ index: Int, name: String, store: NoteStore, job: Progress?,
                               scan: Result<NoteStore.Catalog, Error>? = nil) {
        do {
            var rows = [ActivityItem]()
            latest[index] = try store.load(name, job: job, catalog: scan?.get(), minimum: minimum[index] ?? 0) {
                rows.append(ActivityItem(project: name, row: $0))
            }
            items.append(contentsOf: rows)
            problems[index] = nil
        } catch { problems[index] = ReadProblem(error) }
    }

    func retry(_ index: Int, name: String, store: NoteStore, job: Progress) -> Self {
        guard problems[index] != nil else { return self }
        var copy = self
        copy.read(index, name: name, store: store, job: job)
        if !job.isCancelled && copy.problems[index] == nil { copy.sortItems() }
        return copy
    }

    private mutating func sortItems() {
        items.sort { a, b in
            switch (a.row.change?.time, b.row.change?.time) {
            case let (x?, y?) where x != y: return x > y
            case (_?, nil): return true
            case (nil, _?): return false
            default: return a.project == b.project ? a.row.id > b.row.id : a.project < b.project
            }
        }
    }

    func completed(_ period: ActivityPeriod, today: Date) -> Int {
        let includes = period.predicate(today: today)
        return items.reduce(into: 0) { count, item in
            if let change = item.row.change, change.kind == .completed, includes(change.time) { count += 1 }
        }
    }

    func matches(_ query: String, period: ActivityPeriod, type: String, today: Date) -> [ActivityItem] {
        let term = query.trimmingCharacters(in: .whitespacesAndNewlines)
        let includes = period.predicate(today: today)
        return items.filter { item in
            (type == Self.allTypes || item.title == type)
                && includes(item.row.change?.time)
                && (term.isEmpty || item.project.localizedCaseInsensitiveContains(term)
                    || item.row.action?.localizedCaseInsensitiveContains(term) == true)
        }
    }
}

struct ReadDiagnostics: View {
    let names: [String]
    let problems: [Int: ReadProblem]
    let busy: Bool
    let retry: (Int) -> Void
    @State private var selected = -1
    @State private var attempted: Int?

    var body: some View {
        let keys = problems.keys.sorted()
        if let index = problems[selected] == nil ? keys.first : selected,
           let issue = problems[index] {
            HStack(spacing: 10) {
                Image(systemName: "exclamationmark.triangle.fill").foregroundColor(.orange)
                Picker("Progetti con errori (\(keys.count))", selection: Binding(
                    get: { index }, set: { selected = $0 }
                )) {
                    ForEach(keys, id: \.self) { Text(verbatim: names[$0]) }
                }.labelsHidden().frame(maxWidth: 280).help(names[index]).disabled(busy)
                Spacer(minLength: 0)
                VStack(alignment: .leading, spacing: 2) {
                    Text(attempted == index && !busy ? "Problema persistente" : "Lettura parziale · \(keys.count)")
                        .font(.caption).foregroundColor(.secondary)
                    Text(verbatim: issue.title).font(.callout).layoutPriority(1)
                }
                Button(busy ? "Lettura…" : "Riprova") {
                    attempted = index
                    retry(index)
                }.disabled(busy).fixedSize()
            }.padding(7).background(Color.orange.opacity(0.09)).cornerRadius(8)
        }
    }
}

struct ActivityView: View {
    let names: [String]
    let busy: Bool
    let retry: (Int) -> Void
    let log: ActivityLog
    let today: Date
    @State private var query = ""
    @State private var period = ActivityPeriod.all
    @State private var type = ActivityLog.allTypes
    @State private var page = 0
    private let pageSize = 120

    private func resetting<T>(_ filter: Binding<T>) -> Binding<T> {
        Binding(get: { filter.wrappedValue }, set: { value in
            page = 0
            filter.wrappedValue = value
        })
    }

    private func counter(_ range: ActivityPeriod) -> some View {
        Button(action: {
            page = 0
            query = ""
            period = range
            type = ChangeKind.completed.title
        }) {
            HStack {
                Image(systemName: "checkmark.circle.fill").foregroundColor(.green)
                Text(range == .today ? "Completate oggi" : "Completate negli ultimi 7 giorni")
                Spacer()
                Text(String(log.completed(range, today: today))).font(.title2).bold().monospacedDigit()
            }.padding(12).background(Color.accentColor.opacity(0.09)).cornerRadius(8)
                .contentShape(Rectangle())
        }.buttonStyle(.plain)
    }

    var body: some View {
        let rows = log.matches(query, period: period, type: type, today: today)
        let last = max(0, rows.count - 1) / pageSize
        let offset = min(page, last) * pageSize
        let visible = Array(rows.dropFirst(offset).prefix(pageSize))
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                counter(.today)
                counter(.week)
            }
            if log.unavailable > 0 {
                ReadDiagnostics(names: names, problems: log.problems, busy: busy, retry: retry)
            }
            HStack {
                TextField("Cerca per progetto o azione", text: resetting($query))
                Text("\(rows.count) di \(log.items.count)").monospacedDigit()
            }
            HStack {
                Picker("Periodo", selection: resetting($period)) {
                    ForEach(ActivityPeriod.allCases, id: \.self) { Text(verbatim: $0.rawValue) }
                }
                Picker("Tipo", selection: resetting($type)) {
                    ForEach([ActivityLog.allTypes] + ChangeKind.allCases.map(\.title) + ["Versione precedente"], id: \.self) {
                        Text(verbatim: $0)
                    }
                }
                Button("Reimposta") {
                    page = 0
                    query = ""
                    period = .all
                    type = ActivityLog.allTypes
                }
            }
            if rows.isEmpty {
                Text(log.items.isEmpty ? "Nessuna attività disponibile." : "Nessuna attività corrisponde ai filtri.")
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
            } else {
                if last > 0 {
                    HStack {
                        Button("Precedente") { page = min(page, last) - 1 }.disabled(page == 0)
                        Picker("Pagina", selection: Binding(get: { min(page, last) }, set: { page = $0 })) {
                            ForEach(0...last, id: \.self) { i in
                                Text("\(i + 1) · \(i * pageSize + 1)–\(min(rows.count, (i + 1) * pageSize))")
                            }
                        }
                        Button("Successiva") { page += 1 }.disabled(page >= last)
                    }
                }
                List(visible) { item in
                    VStack(alignment: .leading, spacing: 5) {
                        HStack {
                            Text(verbatim: item.project).bold().lineLimit(1).help(item.project)
                            Spacer()
                            if let change = item.row.change {
                                Text(verbatim: DateFormatter.localizedString(
                                    from: change.time, dateStyle: .short, timeStyle: .medium))
                            } else { Text("Senza data") }
                            Text("v\(item.row.id)").foregroundColor(.secondary)
                        }
                        Text(verbatim: item.title).font(.callout).foregroundColor(.secondary)
                        if let action = item.row.action {
                            Text(verbatim: action).fixedSize(horizontal: false, vertical: true)
                        }
                        if let due = item.row.due {
                            Text(verbatim: "Scadenza · " + due).font(.caption)
                        }
                    }.padding(.vertical, 6)
                }.listStyle(.inset)
                    // A fresh table avoids reentrant AppKit updates when a filter expands the list.
                    .id(visible.map(\.id))
            }
        }
    }
}

// The main thread owns the job identity. A worker only sees immutable inputs
// and its own thread-safe Progress. A cancelled result can never be applied.
final class ArchiveReader: ObservableObject {
    @Published private(set) var current: Progress?

    func cancel() {
        dispatchPrecondition(condition: .onQueue(.main))
        current?.cancel()
        current = nil
    }

    func start<T>(total: Int, read: @escaping (Progress) -> T, apply: @escaping (T) -> Void) {
        cancel()
        let job = Progress(totalUnitCount: Int64(total))
        current = job
        DispatchQueue.global(qos: .userInitiated).async {
            let result = read(job)
            DispatchQueue.main.async { [weak self] in
                guard let self = self, self.current === job, !job.isCancelled else { return }
                self.current = nil
                apply(result)
            }
        }
    }

    func dashboard(names: [String], book: Notebook) {
        let store = book.store
        start(total: names.count, read: { job in
            let scan = Result { try NoteStore.Catalog(store, job: job) }
            var drafts = [Int: Draft]()
            var problems = [Int: ReadProblem]()
            for (index, name) in names.enumerated() {
                if job.isCancelled { break }
                do { drafts[index] = try store.load(name, job: job, catalog: scan.get()) }
                catch { problems[index] = ReadProblem(error) }
                job.completedUnitCount += 1
            }
            return (drafts, problems)
        }) { result in
            book.drafts = result.0
            book.problems = result.1
        }
    }
}

struct ReadIndicator: View {
    let title: String
    let job: Progress
    @State private var count: Int64 = 0

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(title).bold()
                Spacer()
                Text("\(count) di \(job.totalUnitCount) progetti").monospacedDigit()
            }
            ProgressView(value: Double(count), total: Double(max(1, job.totalUnitCount)))
                .accessibilityLabel(title)
        }
        .onAppear { count = job.completedUnitCount }
        .onReceive(Timer.publish(every: 0.08, on: .main, in: .common).autoconnect()) { _ in
            count = job.completedUnitCount
        }
    }
}

struct Projects: View {
    @ObservedObject var reader: ArchiveReader
    @State private var browsing = false

    @StateObject private var dashboardRetry = ArchiveReader()
    @State private var retrying = false

    private func retryCard(_ index: Int) {
        let name = model.names[index]
        let store = book.store
        dashboardRetry.start(total: 1, read: { job in
            Result { try store.load(name, job: job) }
        }) { result in
            switch result {
            case .success(let draft): book.recover(index, from: draft)
            case .failure(let error): book.problems[index] = ReadProblem(error)
            }
        }
    }

    private func retryHistory(_ index: Int) {
        guard let log = activity else { return }
        let name = model.names[index]
        let store = book.store
        retrying = true
        reader.start(total: 1, read: { job in
            log.retry(index, name: name, store: store, job: job)
        }) { updated in
            retrying = false
            activity = updated
            if let draft = updated.latest[index] { book.recover(index, from: draft) }
            else { book.problems[index] = updated.problems[index] }
        }
    }

    private func openActivity() {
        let names = model.names
        let store = book.store
        let minimum = book.drafts.mapValues { $0.revision }
        browsing = true
        reader.start(total: names.count, read: { job in
            ActivityLog(names: names, store: store, job: job, minimum: minimum)
        }) { updated in
            activity = updated
            for index in book.unavailable {
                if let draft = updated.latest[index] { book.recover(index, from: draft) }
            }
            book.problems.merge(updated.problems) { _, latest in latest }
        }
    }

    @State private var activity: ActivityLog?
    @ObservedObject var model: ProjectList
    @ObservedObject var book: Notebook

    var body: some View {
        let results = model.results
        VStack(alignment: .leading, spacing: 9) {
            if browsing {
                HStack {
                    Text("Attività").font(.largeTitle).bold()
                    Spacer()
                    Button("Aggiorna", action: openActivity).disabled(reader.current != nil)
                    Button(model.showToday ? "Torna a Oggi" : "Dashboard") {
                        reader.cancel()
                        retrying = false
                        browsing = false
                        activity = nil
                    }
                }
                if let job = reader.current, !retrying {
                    ReadIndicator(title: activity == nil ? "Caricamento attività" :
                        "Aggiornamento · dati precedenti visibili", job: job)
                }
                if let log = activity {
                    ActivityView(names: model.names, busy: reader.current != nil, retry: retryHistory,
                                 log: log, today: model.today)
                } else { Spacer() }
            } else if let job = reader.current {
                Text("I miei progetti").font(.largeTitle).bold()
                ReadIndicator(title: "Caricamento schede", job: job)
                TextField("Cerca per nome", text: $model.query)
                Text("\(results.count) cartelle · Le schede saranno disponibili a lettura conclusa.")
                Spacer()
            } else {
                dashboard(results)
            }
        }.padding(20).frame(minWidth: 620, minHeight: 660)
            .onReceive(NotificationCenter.default.publisher(for: .NSCalendarDayChanged)) { _ in model.today = Date() }
            .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in model.today = Date() }
            .onReceive(NotificationCenter.default.publisher(for: .NSSystemTimeZoneDidChange)) { _ in model.today = Date() }
            .onChange(of: results) { _ in model.reconcile() }
    }

    private func dashboard(_ results: [Int]) -> some View {
        Group {
            HStack {
                Text(model.showToday ? "Oggi" : "I miei progetti").font(.largeTitle).bold()
                Spacer()
                Label("Cartelle in sola lettura", systemImage: "lock.fill").foregroundColor(.secondary)
                Button(action: openActivity) {
                    Label("Attività", systemImage: "clock")
                }.disabled(dashboardRetry.current != nil || book.writing != nil)
                Button(action: { model.showToday.toggle() }) {
                    Label(model.showToday ? "Dashboard" : "Oggi",
                          systemImage: model.showToday ? "list.bullet" : "calendar")
                }
            }
            if !book.problems.isEmpty {
                ReadDiagnostics(names: model.names, problems: book.problems,
                                busy: dashboardRetry.current != nil || book.writing != nil, retry: retryCard)
            }
            if model.showToday {
                HStack {
                    Text("Scaduti, in scadenza e ad alta priorità")
                    Spacer()
                    Text(results.count == 1 ? "1 progetto" : "\(results.count) progetti").monospacedDigit()
                }.foregroundColor(.secondary)
            } else {
                DashboardSummary(model: model, counts: model.counts)
                HStack {
                    Image(systemName: "magnifyingglass")
                    TextField("Cerca per nome", text: $model.query)
                    Text("\(results.count) di \(model.names.count)").monospacedDigit()
                }
                DashboardFilters(model: model)
            }
            if results.isEmpty {
                Spacer()
                Text(model.showToday ? "Nessun progetto urgente tra le schede disponibili." :
                     model.names.isEmpty ? "Nessuna cartella visibile in Projects." :
                     "Nessun risultato. Premi Reimposta per rivedere tutto.")
                    .frame(maxWidth: .infinity)
                Spacer()
            } else {
                HStack(spacing: 12) {
                    Text(model.showToday ? "Progetto e prossima azione" : "Progetto")
                    Spacer()
                    Text("Stato").frame(width: 105, alignment: .leading)
                    Text("Priorità").frame(width: 110, alignment: .leading)
                }.font(.caption).foregroundColor(.secondary).padding(.horizontal, 12)
                List(results, id: \.self, selection: $model.selection) { index in
                    HStack(spacing: 12) {
                        if book.drafts[index]?.dirty == true {
                            Image(systemName: "pencil.circle.fill").foregroundColor(.orange)
                                .accessibilityLabel("Bozza non salvata")
                        } else {
                            Image(systemName: "folder.fill").foregroundColor(.accentColor)
                        }
                        if model.showToday, let saved = book.drafts[index]?.saved {
                            AgendaRow(name: model.names[index], note: saved, today: model.today)
                        } else {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(verbatim: model.names[index]).lineLimit(2).help(model.names[index])
                                if let saved = book.drafts[index]?.saved {
                                    let detail = [saved.due, saved.nextAction].compactMap { $0 }.joined(separator: " · ")
                                    if !detail.isEmpty {
                                        Text(verbatim: detail).lineLimit(1).font(.caption)
                                            .foregroundColor(.secondary).help(detail)
                                    }
                                }
                            }
                            Spacer(minLength: 0)
                        }
                        SavedValues(saved: book.drafts[index]?.saved)
                    }.padding(.vertical, 5)
                }.listStyle(.inset).frame(minHeight: 100)
                if let name = model.selectedName, let index = model.selection {
                    ProjectCard(today: model.showToday ? model.today : nil, name: name, index: index, book: book) { model.selection = nil }.id(index)
                } else {
                    Text("Seleziona un progetto per vedere la scheda.").foregroundColor(.secondary)
                }
            }
            Text(book.writing != nil ? "Salvataggio in corso…" : book.drafts.values.contains(where: { $0.dirty }) ?
                "Bozze non salvate. Cerca le righe con la matita." :
                "Per aggiornare l’elenco, chiudi e riapri la finestra.").font(.callout).foregroundColor(.secondary)
        }
    }
}

final class Delegate: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var book: Notebook?
    func windowShouldClose(_ sender: NSWindow) -> Bool {
        guard book?.writing == nil else { return false }
        guard book?.drafts.values.contains(where: { $0.dirty }) == true else { return true }
        let alert = NSAlert()
        alert.messageText = "Ci sono modifiche non salvate."
        alert.informativeText = "Se esci ora, perderai le bozze. Le versioni salvate restano sul Mac."
        alert.addButton(withTitle: "Torna alle schede")
        alert.addButton(withTitle: "Esci senza salvare")
        return alert.runModal() == .alertSecondButtonReturn
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard book?.writing == nil else { return .terminateCancel }
        guard let current = sender.windows.first(where: { $0.isVisible && $0.delegate === self })
        else { return .terminateNow }
        return windowShouldClose(current) ? .terminateNow : .terminateCancel
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

func checkNotes(_ store: NoteStore) throws {
    let name = "Scheda sintetica"
    var draft = try store.load(name)
    guard draft.revision == 0, !FileManager.default.fileExists(atPath: store.path) else { exit(20) }
    draft.edit = Note(description: "Attività\n🌱", phase: .active, priority: .high)
    let first = try store.save(draft, for: name)
    let reopened = NoteStore(path: store.path)
    guard try reopened.load(name).edit == draft.edit,
          try reopened.load("Scheda diversa").revision == 0 else { exit(21) }
    do { _ = try reopened.save(draft, for: name); exit(22) }
    catch NoteStore.Failure.conflict {}
    var second = first
    second.edit.phase = .paused
    _ = try reopened.save(second, for: name)
    guard try store.load(name).edit == second.edit,
          FileManager.default.fileExists(atPath: store.path + "/" + store.key(name) + ".1")
    else { exit(23) }
    second.edit.description = String(repeating: "a", count: 4097)
    do { _ = try store.save(second, for: "Lungo"); exit(24) }
    catch NoteStore.Failure.unavailable {}
    let link = store.path + "-link"
    guard symlink(store.path, link) == 0 else { exit(25) }
    do { _ = try NoteStore(path: link).load(name); exit(26) }
    catch {}
    let alias = store.path + "/" + store.key("Alias") + ".1"
    guard symlink(store.path + "/" + store.key(name) + ".1", alias) == 0 else { exit(32) }
    do { _ = try store.load("Alias"); exit(33) }
    catch {}
    let bad = store.path + "/" + store.key("Corrotto") + ".1"
    let fd = open(bad, O_CREAT | O_EXCL | O_WRONLY, 0o600)
    guard fd >= 0 else { exit(27) }
    close(fd)
    do { _ = try store.load("Corrotto"); exit(28) }
    catch {}
    print("PASS private revisions, isolation, conflict, size, link and corruption")
}

func checkDeadlines(_ store: NoteStore) throws {
    let legacy = Data(#"{"description":"Prima","phase":"In corso","priority":"Alta"}"#.utf8)
    let old = try JSONDecoder().decode(Note.self, from: legacy)
    guard old.nextAction == nil, old.due == nil, old.validationError == nil,
          old.phase == .active, old.priority == .high, old.description == "Prima" else { exit(80) }

    let today = Deadline.parse("27/03/2027")!
    guard Deadline.parse("29/02/2028") != nil else { exit(81) }
    for invalid in ["31/04/2027", "29/02/2027", "1/1/2027", "00/12/2027", "2027-01-01"] {
        let draft = Draft(edit: Note(due: invalid))
        guard draft.edit.validationError != nil else { exit(82) }
        do { _ = try store.save(draft, for: "Non valida"); exit(83) }
        catch NoteStore.Failure.unavailable {}
    }
    guard try store.load("Non valida").revision == 0,
          Note(nextAction: String(repeating: "à", count: 257)).validationError != nil else { exit(84) }

    let records = Notebook(store: store)
    let dates: [String?] = ["26/03/2027", "27/03/2027", "02/04/2027", "03/04/2027",
                            "25/03/2027", "27/03/2027", nil]
    let dashboard = ProjectList(names: dates.indices.map { "Data \($0)" }, book: records)
    dashboard.today = today
    for (index, date) in dates.enumerated() {
        records.drafts[index]?.edit = Note(phase: [4, 5].contains(index) ? .finished : .active, due: date)
        records.save(index, name: dashboard.names[index])
    }
    dashboard.show(.deadline(.soon))
    guard dashboard.results == [1, 2], dashboard.counts[.deadline(.soon)] == 2,
          dashboard.counts[.deadline(.overdue)] == 1 else { exit(85) }
    dashboard.selection = 1
    dashboard.today = Deadline.parse("28/03/2027")!
    guard dashboard.selection == nil, dashboard.results == [2, 3] else { exit(86) }
    dashboard.show(.deadline(.overdue))
    guard dashboard.results == [0, 1] else { exit(87) }
    dashboard.query = "Data 1"
    records.drafts[1]?.edit.due = nil
    guard dashboard.results == [1], dashboard.counts[.deadline(.overdue)] == 2 else { exit(88) }
    records.save(1, name: dashboard.names[1])
    guard dashboard.results.isEmpty, dashboard.counts[.deadline(.overdue)] == 1 else { exit(89) }
    dashboard.reset()
    guard dashboard.results.count == dates.count else { exit(90) }
    print("PASS legacy note, invalid inputs, date boundaries, rollover and saved deadlines")
}

func checkActivity(_ store: NoteStore) throws {
    let names = ["Quercia", "Olmo", "Corrotto", "Senza data"]
    let today = Deadline.parse("30/03/2027")!
    let empty = ActivityLog(names: [], store: store)
    guard empty.items.isEmpty, empty.completed(.week, today: today) == 0 else {exit(120)}
    // Encode an untagged revision in the original format inside the synthetic archive.
    let legacy = Note(nextAction: "Archiviata")
    let path = store.path + "/" + store.key(names[3]) + ".1"
    let fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0o600)
    guard fd >= 0 else {exit(121)}
    let file = FileHandle(fileDescriptor: fd, closeOnDealloc: false)
    try file.write(contentsOf: JSONEncoder().encode(legacy))
    close(fd)
    let records = Notebook(store: store)
    let events = [(0,"23/03/2027"), (0,"24/03/2027"), (1,"30/03/2027"), (0,"30/03/2027")]
    for (index, date) in events {
        records.load(index, name: names[index])
        let time = Deadline.parse(date)!
        records.quick(.planned, at: index, name: names[index], action: "Inviare \(date)", now: time)
        records.quick(.completed, at: index, name: names[index], now: time)
    }
    records.quick(.postponed, at: 0, name: names[0], now: today)
    let log = ActivityLog(names: names, store: store)
    let all = ActivityLog.allTypes
    guard log.items.count == 10, Set(log.items.map(\.id)).count == 10, log.unavailable == 1,
          log.items.last?.row.change == nil, log.completed(.today, today: today) == 2,
          log.completed(.week, today: today) == 3, log.completed(.all, today: today) == 4,
          log.completed(.week, today: Deadline.parse("29/03/2027")!) == 2,
          log.matches("olMO", period: .today, type: all, today: today).count == 2,
          log.matches(" InViAre ", period: .week, type: ChangeKind.completed.title, today: today).count == 3,
          log.matches("", period: .undated, type: all, today: today).count == 1,
          log.matches("Archiviata", period: .week, type: all, today: today).isEmpty,
          log.matches("", period: .today, type: ChangeKind.postponed.title, today: today).count == 1,
          log.matches("assente", period: .all, type: all, today: today).isEmpty else {exit(122)}
    print("PASS global history, legacy, partial archive, search, filters and calendar counts")
}

func checkQuickActions(_ store: NoteStore) throws {
    let name = "Rapide"
    let original = Note(description: "Prova", phase: .active, priority: .high,
                        nextAction: "Verificare", due: "30/12/2027")
    let now = Deadline.parse("31/12/2027")!
    let testBook = Notebook(store: store)
    testBook.load(0, name: name)
    testBook.drafts[0]?.edit = original
    testBook.save(0, name: name)
    let stale = Notebook(store: store)
    stale.load(0, name: name)
    testBook.drafts[0]?.edit.description = "Bozza"
    testBook.quick(.completed, at: 0, name: name, now: now)
    guard testBook.drafts[0]?.edit.description == "Bozza", testBook.drafts[0]?.revision == 1 else { exit(101) }
    testBook.drafts[0]?.edit = original
    testBook.quick(.completed, at: 0, name: name, now: now)
    testBook.quick(.completed, at: 0, name: name, now: now)
    stale.quick(.postponed, at: 0, name: name, now: now)
    guard stale.drafts[0]?.saved == original, stale.drafts[0]?.revision == 1,
          testBook.drafts[0]?.saved.nextAction == nil, testBook.drafts[0]?.saved.phase == .active,
          testBook.drafts[0]?.saved.due == original.due, testBook.drafts[0]?.revision == 2 else { exit(102) }
    testBook.quick(.postponed, at: 0, name: name, now: now)
    testBook.quick(.postponed, at: 0, name: name, now: now)
    for action in [" ", String(repeating: "à", count: 257), "  Inviare  ", "Inviare"] {
        testBook.quick(.planned, at: 0, name: name, action: action, now: now)
    }
    let fresh = NoteStore(path: store.path)
    let loaded = try fresh.load(name)
    let rows = try fresh.history(name)
    guard loaded.revision == 4, loaded.saved.due == "01/01/2028", loaded.saved.nextAction == "Inviare",
          rows.map({ $0.change?.kind }) == [.planned, .postponed, .completed, .manual],
          rows[2].action == original.nextAction, rows[2].change?.time == now,
          rows[3].due == original.due, try fresh.history("Separato").isEmpty else { exit(103) }
    guard Note().tomorrow(from: Deadline.parse("28/02/2028")!) == "29/02/2028",
          Note(due: "03/01/2028").tomorrow(from: now) == nil else { exit(104) }
    print("PASS quick actions, history, stale window, drafts, rollover and duplicate prevention")
}

func checkAgenda(_ store: NoteStore) {
    let records = Notebook(store: store)
    let list = ProjectList(names: (0..<11).map { "Agenda \($0)" }, book: records)
    list.today = Deadline.parse("27/03/2027")!
    list.showToday = true
    guard list.results.isEmpty else { exit(100) }
    list.showToday = false
    let samples: [(String?, Priority)] = [
        (nil, .high), ("27/03/2027", .low), ("20/03/2027", .low),
        ("02/04/2027", .normal), ("27/03/2027", .high), ("26/03/2027", .high),
        ("03/04/2027", .high), ("03/04/2027", .normal), (nil, .normal),
        ("22/03/2027", .high), ("27/03/2027", .high)
    ]
    for (i, sample) in samples.enumerated() {
        records.drafts[i]?.edit = Note(phase: i == 9 ? .finished : .active, priority: sample.1,
                                      nextAction: i == 2 ? "Telefonare" : nil, due: sample.0)
        records.save(i, name: list.names[i])
    }
    list.show(.deadline(.overdue))
    list.order = .reverse
    list.query = "Agenda 5"
    list.selection = 5
    list.showToday = true
    guard list.results == [2, 5, 4, 10, 1, 3, 6, 0], list.selection == 5,
          records.drafts[2]?.saved.actionLabel == "Telefonare",
          Note(nextAction: "  ").actionLabel == "Prossima azione da definire" else { exit(92) }
    records.drafts[5]?.edit.phase = .finished
    guard list.results.contains(5) else { exit(93) }
    records.save(5, name: list.names[5])
    list.reconcile()
    guard !list.results.contains(5), list.selection == nil else { exit(94) }
    list.today = Deadline.parse("28/03/2027")!
    guard list.results.contains(7) else { exit(95) }
    list.showToday = false
    guard list.results.isEmpty, list.query == "Agenda 5", list.order == .reverse,
          list.deadline == .overdue else { exit(96) }
    print("PASS today order, overlap, exclusions, drafts, rollover, action and return")
}

func checkDashboard(_ store: NoteStore) {
    let records = Notebook(store: store)
    let dashboard = ProjectList(names: ["Abete", "Acero", "Betulla", "Cedro", "Corrotto"], book: records)
    guard records.unavailable.contains(4), dashboard.results == [0, 1, 2, 3, 4] else { exit(40) }
    for (index, phase, priority) in [(0, Phase.paused, Priority.low), (1, .active, .high), (2, .active, .high)] {
        records.drafts[index]?.edit = Note(phase: phase, priority: priority)
        records.save(index, name: dashboard.names[index])
    }
    let initial: [SummaryFilter: [Int]] = [
        .deadline(.soon): [], .deadline(.overdue): [],
        .total: [0, 1, 2, 3, 4], .phase(.planned): [], .phase(.active): [1, 2],
        .phase(.paused): [0], .phase(.finished): [], .phase(.unset): [3], .high: [1, 2]
    ]
    for filter in SummaryFilter.tiles {
        dashboard.query = "nessun progetto"
        dashboard.show(filter)
        guard dashboard.results == initial[filter], dashboard.isShowing(filter),
              dashboard.counts[filter, default: 0] == dashboard.results.count else { exit(50) }
    }
    dashboard.reset()
    dashboard.selection = 2
    dashboard.order = .priority
    guard dashboard.results == [1, 2, 0, 3, 4], dashboard.selectedName == "Betulla" else { exit(41) }
    dashboard.order = .reverse
    guard dashboard.results == [4, 3, 2, 1, 0] else { exit(42) }
    dashboard.phase = Phase.active.rawValue
    dashboard.priority = Priority.high.rawValue
    dashboard.query = "ACER"
    guard dashboard.results == [1], dashboard.selection == nil else { exit(43) }
    dashboard.selection = 1
    records.drafts[1]?.edit.priority = .normal
    guard dashboard.counts[.high] == 2, dashboard.results == [1], dashboard.selectedName == "Acero" else { exit(44) }
    records.save(1, name: dashboard.names[1])
    dashboard.reconcile()
    guard dashboard.counts[.high] == 1, dashboard.results.isEmpty, dashboard.selection == nil else { exit(45) }
    dashboard.show(.high)
    guard dashboard.order == .reverse, dashboard.results == [2] else { exit(51) }
    dashboard.reset()
    dashboard.order = .priority
    guard dashboard.results == [2, 1, 0, 3, 4] else { exit(46) }
    dashboard.order = .phase
    guard dashboard.results == [1, 2, 0, 3, 4] else { exit(47) }
    dashboard.phase = Phase.unset.rawValue
    guard dashboard.results == [3] else { exit(48) }
    dashboard.reset()
    guard dashboard.results == [0, 1, 2, 3, 4] else { exit(49) }
    let empty = ProjectList(names: [], book: Notebook(store: store))
    guard SummaryFilter.tiles.allSatisfy({ empty.counts[$0, default: 0] == 0 }) else { exit(52) }
    dashboard.selection = 3
    records.drafts[3]?.edit.phase = .finished
    dashboard.show(.phase(.finished))
    guard dashboard.selection == nil, dashboard.results.isEmpty, records.drafts[3]?.dirty == true else { exit(53) }
    records.save(3, name: dashboard.names[3])
    guard dashboard.results == [3], dashboard.counts[.phase(.finished)] == 1 else { exit(54) }
    print("PASS summary counts, shortcuts, overlaps, drafts and empty list")
    print("PASS saved filters, sort, ties, isolation, draft, reset and unavailable card")
}

let check = Array(CommandLine.arguments.dropFirst()) == ["--check-ui"]
let names: [String]
if check {
    names = ["Alfa sintetico", "Beta sintetico", "Prova locale"]
} else {
    guard CommandLine.arguments.count == 1,
          let input = try? JSONDecoder().decode([String].self, from: FileHandle.standardInput.readDataToEndOfFile())
    else { exit(1) }
    names = input
}
let app = NSApplication.shared
let delegate = Delegate()
app.delegate = delegate
app.setActivationPolicy(.regular)
let window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 780, height: 740),
                      styleMask: [.titled, .closable, .miniaturizable, .resizable],
                      backing: .buffered, defer: false)
window.isReleasedWhenClosed = false
window.isRestorable = false
window.sharingType = .none
window.title = "AI Command Center · Personale"
let store: NoteStore
if check {
    store = NoteStore(path: NSTemporaryDirectory() + "acc-test-" + UUID().uuidString)
    do { try checkNotes(store) } catch { exit(29) }
    checkDashboard(store)
    checkAgenda(store)
    do { try checkActivity(store) } catch {exit(130)}
    do { try checkQuickActions(store) } catch { exit(105) }
    do { try checkDeadlines(store) } catch { exit(91) }
} else {
    guard let home = getpwuid(getuid())?.pointee.pw_dir else { exit(1) }
    store = NoteStore(path: String(cString: home) + "/.ai-command-center-cards")
}
let book = Notebook(store: store)
let model = ProjectList(names: names, book: book, preload: false)
let reader = ArchiveReader()
reader.dashboard(names: names, book: book)
delegate.book = book
window.delegate = delegate
let view = Projects(reader: reader, model: model, book: book)
window.contentView = NSHostingView(rootView: view)
window.center()
window.makeKeyAndOrderFront(nil)
app.activate(ignoringOtherApps: true)
if check {
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) {
        guard window.isVisible, window.contentView?.window === window,
              model.results == [0, 1, 2], model.selectedName == nil else { exit(2) }
        func table(_ root: NSView) -> NSTableView? {
            if let list = root as? NSTableView { return list }
            for child in root.subviews {
                if let list = table(child) { return list }
            }
            return nil
        }
        guard let list = table(window.contentView!), list.numberOfRows == 3 else { exit(9) }
        list.selectRowIndexes(IndexSet(integer: 1), byExtendingSelection: false)
        guard model.selectedName == "Beta sintetico" else { exit(10) }
        print("PASS native selection")
        model.query = "BETA"
        guard model.results == [1], model.selectedName == "Beta sintetico" else { exit(3) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) {
            guard model.selectedName == "Beta sintetico", list.selectedRow == 0 else { exit(11) }
            guard book.drafts[1]?.revision == 0 else { exit(30) }
            func editor(_ root: NSView) -> NSTextView? {
                if let text = root as? NSTextView, !text.isFieldEditor { return text }
                for child in root.subviews {
                    if let text = editor(child) { return text }
                }
                return nil
            }
            guard let text = editor(window.contentView!) else { exit(35) }
            text.insertText("Bozza", replacementRange: NSRange(location: 0, length: 0))
            guard book.drafts[1]?.edit.description == "Bozza" else { exit(36) }
            print("PASS native editor")
            book.drafts[1]?.edit.phase = .planned
            book.drafts[1]?.edit.priority = .normal
            let unsaved = book.drafts[1]?.edit
            book.load(0, name: names[0])
            guard book.drafts[0]?.edit == Note(), book.drafts[1]?.dirty == true else { exit(34) }
            book.save(1, name: names[1])
            let fresh = Notebook(store: store)
            fresh.load(1, name: names[1])
            guard book.drafts[1]?.revision == 1, fresh.drafts[1]?.edit == unsaved,
                  fresh.drafts[1]?.dirty == false
            else { exit(31) }
            model.query = "Alfa"
            guard model.selection == nil, model.selectedName == nil else { exit(4) }
            model.query = ""
            guard model.selectedName == nil else { exit(5) }
            model.selection = 2
            guard model.selectedName == "Prova locale" else { exit(6) }
            model.selection = nil
            guard model.selectedName == nil else { exit(7) }
            model.query = "missing"
            guard model.results.isEmpty else { exit(8) }
            print("PASS synthetic window, search, selection and dismissal")
            window.performClose(nil)
        }
    }
}
app.run()
