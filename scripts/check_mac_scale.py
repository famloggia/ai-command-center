"""Run the actual Mac views against a new, private synthetic archive."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    modes = ([], ["--mixed"], ["--saves"], ["--windows"], ["--compare"], ["--voiceover"],
             ["--resolve"], ["--repeated"], ["--differences"], ["--events"], ["--voiceover-events"])
    if sys.platform != "darwin" or sys.argv[1:] not in modes:
        return 2
    root = Path(__file__).resolve().parents[1]
    source = (root / "scripts/mac_projects.swift").read_text()
    window = source[source.index("let app ="):source.index("let store: NoteStore\nif check")]
    mount = source[source.index("let book = Notebook(store: store)"):
                   source.index("if check {\n    DispatchQueue")]
    mode = sys.argv[1][2:] if len(sys.argv) > 1 else "scale"
    repeated = mode == "repeated"
    if repeated:
        mode = "resolve"
    events = mode in ("events", "voiceover-events")
    fixture = "voiceover" if events else mode
    test = (root / f"tests/mac_{fixture}.swift").read_text()
    controls = (root / "tests/mac_archive_controls.swift").read_text()
    title = "ACC · Archivi disomogenei simulati" if mode == "mixed" else "ACC · 10 000 attività simulate"
    if mode == "resolve":
        title = "ACC · Conflitto simulato"
    if mode == "differences":
        title = "ACC · Differenze simulate"
    if mode == "voiceover":
        title = "ACC · Prova VoiceOver"
    if events:
        title = "ACC · Prova aggiornamenti VoiceOver"
        # Drive only the synthetic copy. Keep the actual refresh, validation
        # and announcement code in the path under test.
        scenario = (root / "tests/mac_events.swift").read_text()
        seed = controls[controls.index("func seed("):]
        test = (test[:test.index("func finish()")] + seed + "\n" + scenario +
                test[test.index("struct ListeningProbe:"):])
        for anchor, injection in [
            ("let recovering = problem != nil", "if manual { advanceFixture() }"),
            ("// Only announce explicit refreshes", "if manual { checkResult(message, comparison, problem) }"),
            ("NSAccessibility.post(element: target", "recordAnnouncement()"),
        ]:
            if source.count(anchor) != 1:
                raise SystemExit("STOP comparison refresh changed")
            source = source.replace(anchor, injection + "\n            " + anchor)
    if mode == "compare":
        title = "ACC · Confronto simulato"
        # Observe rendered SwiftUI rows in the isolated copy only.
        for anchor, action in [
            ('.accessibilityAddTraits(.isHeader)', 'observe(field)'),
            ('Text(verbatim: error.title).foregroundColor(.red)', 'failure = error'),
        ]:
            if source.count(anchor) != 1:
                raise SystemExit("STOP comparison view changed")
            source = source.replace(anchor, anchor + ".onAppear { " + action + " }")
    if mode == "windows":
        title = "ACC · Finestre simulate"
        # Synchronize only the generated copy, after both full validations.
        create = r'        let fd = openat(dir, "\(key(name)).\(next)", O_WRONLY | O_CREAT | O_EXCL'
        if source.count(create) != 1:
            raise SystemExit("STOP exclusive creation point changed")
        source = source.replace(create, "        beforeCreate(name)\n" + create)
    program = "\n".join([
        source[:source.index("let check =")],
        window.replace("AI Command Center · Personale", title),
        test.replace("// MOUNT", mount + "\n" + controls),
    ])
    if any(token in program for token in ("getpwuid(", ".ai-command-center-cards", "standardInput")):
        raise SystemExit("STOP unexpected personal setup")
    work = Path(tempfile.mkdtemp(prefix="acc-scale-"))
    script = work / "scale.swift"
    script.write_text(program)

    if mode in ("voiceover", "voiceover-events"):
        # A listener controls the screen reader and dismisses the sheet.
        return subprocess.run(["/usr/bin/swift", str(script), str(work / "notes"), "listen"],
                              stdin=subprocess.DEVNULL).returncode

    def launch(archive, index):
        result = subprocess.run(["/usr/bin/swift", str(script), str(archive), str(index)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True,
                                timeout=180 if mode == "resolve" and index >= 4 else 90)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        if "reentrant operation" in result.stderr:
            raise SystemExit("STOP reentrant table update")
        print(result.stdout, flush=True)
        if result.returncode or not result.stdout.endswith(f"PASS {mode}\n"):
            raise SystemExit(f"STOP {mode} instance {index} ({result.returncode})")
        return result.stdout

    if events:
        launch(work / "notes", "automatic")
        return 0

    runs = range(7) if mode == "resolve" else range(3)
    for run in (runs[4:] if repeated else runs):
        archive = work / (f"notes-{run}" if mode != "scale" else "notes")
        if mode == "windows":
            with ThreadPoolExecutor(max_workers=2) as pool:
                output = "".join(pool.map(lambda side: launch(archive, side), (0, 1)))
            for marker in ("PASS exclusive winner", "PASS conflict", "PASS stale completion"):
                if output.count(marker) != 1:
                    raise SystemExit(f"STOP unexpected result for {marker}")
        else:
            launch(archive, run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
