"""Run the actual Mac views against a new, private synthetic archive."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    modes = ([], ["--mixed"], ["--saves"], ["--windows"], ["--compare"], ["--voiceover"])
    if sys.platform != "darwin" or sys.argv[1:] not in modes:
        return 2
    root = Path(__file__).resolve().parents[1]
    source = (root / "scripts/mac_projects.swift").read_text()
    window = source[source.index("let app ="):source.index("let store: NoteStore\nif check")]
    mount = source[source.index("let book = Notebook(store: store)"):
                   source.index("if check {\n    DispatchQueue")]
    mode = sys.argv[1][2:] if len(sys.argv) > 1 else "scale"
    test = (root / f"tests/mac_{mode}.swift").read_text()
    controls = (root / "tests/mac_archive_controls.swift").read_text()
    title = "ACC · Archivi disomogenei simulati" if mode == "mixed" else "ACC · 10 000 attività simulate"
    if mode == "voiceover":
        title = "ACC · Prova VoiceOver"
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

    if mode == "voiceover":
        # A listener controls the screen reader and dismisses the sheet.
        return subprocess.run(["/usr/bin/swift", str(script), str(work / "notes")],
                              stdin=subprocess.DEVNULL).returncode

    def launch(archive, index):
        result = subprocess.run(["/usr/bin/swift", str(script), str(archive), str(index)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=90)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        if "reentrant operation" in result.stderr:
            raise SystemExit("STOP reentrant table update")
        print(result.stdout, flush=True)
        if result.returncode or not result.stdout.endswith(f"PASS {mode}\n"):
            raise SystemExit(f"STOP {mode} instance {index} ({result.returncode})")
        return result.stdout

    for run in range(3):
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
