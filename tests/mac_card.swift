// Appended only to the isolated program built by scripts.check_mac_card.
func all(_ root: NSView) -> [NSView] {
  [root] + root.subviews.flatMap(all)
}
func later(_ f: @escaping () -> Void) {
  DispatchQueue.main.asyncAfter(deadline: .now() + 0.45, execute: f)
}
let expected = Note(
  description: "Attività di prova", phase: .active, priority: .high, nextAction: "Inviare bozza",
  due: "30/03/2027")
let saving = CommandLine.arguments[2] == "save"
func click(_ point: NSPoint, in target: NSWindow = window) {
  for type in [NSEvent.EventType.leftMouseDown, .leftMouseUp] {
    guard
      let event = NSEvent.mouseEvent(
        with: type, location: point, modifierFlags: [],
        timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: target.windowNumber,
        context: nil, eventNumber: 1, clickCount: 1, pressure: 1)
    else { exit(7) }
    app.postEvent(event, atStart: false)
  }
}

func checkActivityControls(_ root: NSView) {
  func count() -> Int {
    all(root).compactMap { $0 as? NSTableView }.first?.numberOfRows ?? 0
  }
  let top = root.bounds.height
  model.today = Date()
  click(NSPoint(x: root.bounds.width - 145, y: top - 36))
  later {
    guard count() == 5 else { exit(123) }
    click(NSPoint(x: root.bounds.width * 0.25, y: top - 85))
    later {
      guard count() == 1 else { exit(124) }
      let views = all(root)
      let menus = views.compactMap { $0 as? NSPopUpButton }
      guard let period = menus.first(where: { $0.itemTitles.contains("Sempre") }),
        let type = menus.first(where: { $0.itemTitles.contains("Tutti i tipi") }),
        period.title == "Oggi", type.title == "Azione completata"
      else { exit(125) }
      click(NSPoint(x: root.bounds.width * 0.75, y: top - 85))
      later {
        guard count() == 1, period.title == "Ultimi 7 giorni" else { exit(126) }
        for menu in [period, type] {
          menu.selectItem(at: 0)
          menu.menu?.performActionForItem(at: 0)
        }
        later {
          guard count() == 5,
            let search = all(root).compactMap({ $0 as? NSTextField }).first(where: {
              $0.placeholderString == "Cerca per progetto o azione"
            }), window.makeFirstResponder(search),
            let input = search.currentEditor() as? NSTextView
          else { exit(127) }
          input.insertText("Confermare", replacementRange: NSRange(location: 0, length: 0))
          later {
            guard count() == 1 else { exit(128) }
            click(NSPoint(x: root.bounds.width - 60, y: top - 36))
            later {
              guard count() == 2 else { exit(129) }
              print("PASS activity window, counters, filters, search and return")
              window.performClose(nil)
            }
          }
        }
      }
    }
  }
}

func checkQuickButtons(_ root: NSView) {
  let index = 0
  let name = names[index]
  book.drafts[index]?.edit = Note(
    phase: .active, priority: .high, nextAction: "Provare", due: "01/01/2001")
  book.save(index, name: name)
  model.today = Date()
  model.showToday = true
  model.selection = index
  later {
    guard
      let editor = all(root).compactMap({ $0 as? NSTextView }).first(where: { !$0.isFieldEditor })
    else { exit(106) }
    let frame = editor.convert(editor.bounds, to: nil)
    let y = frame.maxY + 43
    click(NSPoint(x: frame.minX + 65, y: y))
    later {
      guard book.drafts[index]?.revision == 2, book.drafts[index]?.saved.nextAction == nil else {
        exit(107)
      }
      click(NSPoint(x: frame.minX + 220, y: y))
      later {
        guard book.drafts[index]?.revision == 3,
          book.drafts[index]?.saved.due == Note().tomorrow(from: Date())
        else { exit(108) }
        click(NSPoint(x: frame.minX + 380, y: y))
        later {
          guard let sheet = window.attachedSheet, let content = sheet.contentView,
            let field = all(content).compactMap({ $0 as? NSTextField }).first(where: {
              $0.placeholderString == "Cosa fare"
            }),
            sheet.makeFirstResponder(field), let input = field.currentEditor() as? NSTextView
          else { exit(109) }
          input.insertText("Confermare", replacementRange: NSRange(location: 0, length: 0))
          sheet.makeFirstResponder(nil)
          later {
            click(NSPoint(x: content.bounds.width - 80, y: 35), in: sheet)
            later {
              guard window.attachedSheet == nil,
                book.drafts[index]?.saved.nextAction == "Confermare",
                let rows = try? store.history(name), rows.count == 4, rows[2].action == "Provare"
              else { exit(110) }
              click(NSPoint(x: frame.maxX - 155, y: frame.maxY + 131))
              later {
                let views = all(root)
                guard model.selection == index,
                  !views.contains(where: { ($0 as? NSTextView)?.isFieldEditor == false }),
                  views.contains(where: { $0 is NSScrollView && abs($0.frame.height - 200) < 2 })
                else { exit(111) }
                print("PASS quick buttons and archived completion")
                window.performClose(nil)
              }
            }
          }
        }
      }
    }
  }
}

func checkToday(_ root: NSView) {
  let button = NSPoint(x: root.bounds.width - 55, y: root.bounds.height - 36)
  model.query = "Prova A"
  later {
    click(button)
    later {
      guard model.showToday, model.results == [1],
        let list = all(root).compactMap({ $0 as? NSTableView }).first, list.numberOfRows == 1
      else { exit(97) }
      list.selectRowIndexes(IndexSet(integer: 0), byExtendingSelection: false)
      later {
        let fields = all(root).compactMap { $0 as? NSTextField }
        guard model.selection == 1,
          fields.contains(where: { $0.stringValue == expected.nextAction })
        else { exit(98) }
        click(button)
        later {
          guard !model.showToday, model.results == [0], model.query == "Prova A",
            model.selection == nil
          else { exit(99) }
          print("PASS today entry, project selection, action and previous search")
          window.performClose(nil)
        }
      }
    }
  }
}

// Click every summary control in the isolated window, including zero-count states.
func checkSummary(_ root: NSView, step: Int = 0) {
  let cases: [(SummaryFilter, [Int])] = [
    (.phase(.planned), []), (.phase(.active), [1]), (.phase(.paused), []),
    (.phase(.finished), []), (.phase(.unset), [0]), (.high, [1]), (.deadline(.soon), [1]),
    (.deadline(.overdue), []), (.total, [0, 1]),
  ]
  if step == cases.count {
    print("PASS all summary buttons and visible rows")
    checkToday(root)
    return
  }
  let (filter, rows) = cases[step]
  guard let position = SummaryFilter.tiles.firstIndex(of: filter) else { exit(19) }
  let width = (root.bounds.width - 40) / CGFloat(cases.count)
  click(NSPoint(x: 20 + width * (CGFloat(position) + 0.5), y: root.bounds.height - 87))
  later {
    let list = all(root).compactMap { $0 as? NSTableView }.first
    guard model.isShowing(filter), model.results == rows,
      model.counts[filter, default: 0] == rows.count, (list?.numberOfRows ?? 0) == rows.count
    else { exit(Int32(60 + step)) }
    checkSummary(root, step: step + 1)
  }
}

func checkControls(_ root: NSView, _ list: NSTableView, then next: @escaping () -> Void) {
  let popup = all(root).compactMap { $0 as? NSPopUpButton }
  func choose(_ label: String, _ option: String) {
    guard let button = popup.first(where: { $0.itemTitles.first == label }),
      let menu = button.menu, button.itemTitles.contains(option)
    else { exit(16) }
    button.selectItem(withTitle: option)
    menu.performActionForItem(at: button.indexOfSelectedItem)
  }
  choose("Nome A–Z", "Priorità")
  later {
    guard model.results == [1, 0] else { exit(17) }
    choose("Tutti gli stati", "In corso")
    choose("Tutte le priorità", "Alta")
    later {
      guard list.numberOfRows == 1, model.results == [1], model.phase == "In corso",
        model.priority == "Alta"
      else { exit(18) }
      print("PASS dashboard controls after relaunch")
      next()
    }
  }
}

func testAlert(_ editor: NSTextView) {
  editor.insertText(
    " bozza", replacementRange: NSRange(location: editor.string.utf16.count, length: 0))
  guard book.drafts[1]?.dirty == true else { exit(11) }
  let timer = Timer(timeInterval: 0.4, repeats: false) { _ in
    guard let panel = app.modalWindow, let root = panel.contentView else { exit(12) }
    let buttons = all(root).compactMap { $0 as? NSButton }
    guard buttons.contains(where: { $0.title == "Esci senza salvare" }),
      let back = buttons.first(where: { $0.title == "Torna alle schede" })
    else { exit(13) }
    back.performClick(nil)
  }
  RunLoop.main.add(timer, forMode: .modalPanel)
  window.performClose(nil)
  guard window.isVisible, book.drafts[1]?.dirty == true,
    editor.string == expected.description + " bozza",
    (try? store.load(names[1]))?.edit == expected
  else { exit(14) }
  print("PASS draft warning, return, saved version unchanged")
  exit(0)
}
// Hold the obsolete worker until its replacement has published on the main queue.
func checkSupersededRead() {
  let gate = DispatchSemaphore(value: 0)
  let finished = DispatchSemaphore(value: 0)
  reader.start(total: 1, read: { job in
    guard !Thread.isMainThread, gate.wait(timeout: .now() + 5) == .success,
          job.isCancelled else { exit(130) }
    finished.signal()
    return "obsolete"
  }) { _ in exit(131) }
  reader.start(total: 1, read: { _ in
    guard !Thread.isMainThread else { exit(132) }
    return "current"
  }) { value in
    guard Thread.isMainThread, value == "current" else { exit(133) }
    gate.signal()
    later {
      guard finished.wait(timeout: .now()) == .success, reader.current == nil else { exit(134) }
      print("PASS superseded worker ignored and replacement applied on main thread")
      window.performClose(nil)
    }
  }
}

func startWhenReady(until deadline: DispatchTime) {
  guard reader.current == nil, let root = window.contentView,
        let list = all(root).compactMap({ $0 as? NSTableView }).first,
        list.numberOfRows == names.count else {
    guard DispatchTime.now() < deadline else { exit(2) }
    DispatchQueue.main.asyncAfter(deadline: .now() + 0.05) { startWhenReady(until: deadline) }
    return
  }
  model.today = Deadline.parse("28/03/2027")!
  if CommandLine.arguments[2] == "superseded" {
    checkSupersededRead()
    return
  }
  if CommandLine.arguments[2] == "activity" {
    checkActivityControls(root)
    return
  }
  if CommandLine.arguments[2] == "quick" {
    checkQuickButtons(root)
    return
  }
  if CommandLine.arguments[2] == "summary" {
    checkSummary(root)
    return
  }
  func selectProject() {
    list.selectRowIndexes(IndexSet(integer: saving ? 1 : 0), byExtendingSelection: false)
    later {
      let views = all(root)
      let menus = views.compactMap { $0 as? NSPopUpButton }.filter {
        $0.itemTitles.first == "Da definire"
      }
      guard
        let editor = views.compactMap({ $0 as? NSTextView }).first(where: { !$0.isFieldEditor }),
        let phase = menus.first(where: { $0.itemTitles.contains(expected.phase.rawValue) }),
        let priority = menus.first(where: { $0.itemTitles.contains(expected.priority.rawValue) })
      else { exit(3) }
      // The name viewport previously collapsed when the form appeared.
      let scrolls = views.compactMap { $0 as? NSScrollView }
      guard
        scrolls.contains(where: {
          $0.frame.height >= 28
            && $0.convert($0.bounds, to: nil).minY > editor.convert(editor.bounds, to: nil).maxY
            && !($0.documentView is NSTableView)
        })
      else { exit(15) }
      let fields = views.compactMap { $0 as? NSTextField }
      guard let action = fields.first(where: { $0.placeholderString == "Cosa fare" }),
        let due = fields.first(where: { $0.placeholderString == "gg/mm/aaaa" })
      else { exit(75) }
      if !saving {
        guard action.stringValue == expected.nextAction, due.stringValue == expected.due else {
          exit(76)
        }
        guard phase.title == expected.phase.rawValue, priority.title == expected.priority.rawValue,
          editor.string == expected.description, book.drafts[1]?.dirty == false
        else { exit(4) }
        print("PASS fields after relaunch")
        testAlert(editor)
        return
      }
      editor.insertText(expected.description, replacementRange: NSRange(location: 0, length: 0))
      for (field, value) in [(action, expected.nextAction!), (due, expected.due!)] {
        guard window.makeFirstResponder(field), let input = field.currentEditor() as? NSTextView
        else { exit(77) }
        input.insertText(value, replacementRange: NSRange(location: 0, length: 0))
        window.makeFirstResponder(nil)
      }
      for (menu, title) in [
        (phase, expected.phase.rawValue), (priority, expected.priority.rawValue),
      ] {
        menu.selectItem(withTitle: title)
        guard let choices = menu.menu else { exit(5) }
        choices.performActionForItem(at: menu.indexOfSelectedItem)
      }
      guard book.drafts[1]?.edit == expected else { exit(6) }
      later {
        // Save is a SwiftUI control. Send the click only to this test window.
        let frame = editor.convert(editor.bounds, to: nil)
        let point = NSPoint(x: frame.maxX - 55, y: phase.convert(phase.bounds, to: nil).minY - 20)
        click(point)
        later {
          guard book.drafts[1]?.dirty == false, book.drafts[1]?.revision == 1,
            (try? store.load(names[1]))?.edit == expected
          else { exit(8) }
          print("PASS editor, both menus and save click")
          window.performClose(nil)
        }
      }
    }
  }
  if saving { selectProject() } else { checkControls(root, list, then: selectProject) }
}
later { startWhenReady(until: .now() + 5) }
app.run()
