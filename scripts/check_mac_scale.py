"""Run the actual Mac views against a new, private synthetic archive."""
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    if sys.platform != "darwin" or sys.argv[1:] not in ([], ["--mixed"]):
        return 2
    root = Path(__file__).resolve().parents[1]
    source = (root / "scripts/mac_projects.swift").read_text()
    window = source[source.index("let app ="):source.index("let store: NoteStore\nif check")]
    mount = source[source.index("let book = Notebook(store: store)"):
                   source.index("if check {\n    DispatchQueue")]
    mixed = sys.argv[1:] == ["--mixed"]
    test = (root / ("tests/mac_mixed.swift" if mixed else "tests/mac_scale.swift")).read_text()
    controls = (root / "tests/mac_archive_controls.swift").read_text()
    title = "ACC · Archivi disomogenei simulati" if mixed else "ACC · 10 000 attività simulate"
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
    for run in range(3):
        archive = work / (f"mixed-{run}" if mixed else "notes")
        result = subprocess.run(["/usr/bin/swift", str(script), str(archive), str(run)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=90)
        if result.stderr:
            print(result.stderr, file=sys.stderr)
        if "reentrant operation" in result.stderr:
            raise SystemExit("STOP reentrant table update")
        print(result.stdout, flush=True)
        if result.returncode or not result.stdout.endswith("PASS mixed\n" if mixed else "PASS scale\n"):
            raise SystemExit(f"STOP scale run {run + 1} ({result.returncode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
