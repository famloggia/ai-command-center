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
func search(_ placeholder: String, term: String = "099") {
    guard let field = views(root).compactMap({ $0 as? NSTextField }).first(where: {
        $0.placeholderString == placeholder
    }), window.makeFirstResponder(field), let input = field.currentEditor() as? NSTextView
    else { exit(4) }
    input.insertText(term, replacementRange: NSRange(location: 0, length: 0))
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

// Generate scale fixtures in linear time. Production saves validate the
// existing chain, so using save repeatedly here would time fixture setup.
func seed(_ draft: Draft, for name: String, change: Change, at number: Int? = nil,
          in archive: NoteStore = store) throws -> Draft {
    let revision = number ?? draft.revision + 1
    var record = draft.edit
    record.change = change
    guard let dir = try archive.directory(create: true) else { throw NoteStore.Failure.unavailable }
    defer { close(dir) }
    let fd = openat(dir, archive.key(name) + "." + String(revision),
                    O_CREAT | O_EXCL | O_WRONLY | O_NOFOLLOW, 0o600)
    guard fd >= 0 else { throw NoteStore.Failure.conflict }
    defer { close(fd) }
    let file = FileHandle(fileDescriptor: fd, closeOnDealloc: false)
    try file.write(contentsOf: JSONEncoder().encode(record))
    return Draft(saved: draft.edit, edit: draft.edit, revision: revision)
}
