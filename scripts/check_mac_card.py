"""Run native Mac checks against one fresh synthetic archive."""
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    if sys.platform != "darwin" or len(sys.argv) != 1:
        return 2
    root = Path(__file__).resolve().parents[1]
    source = (root / "scripts/mac_projects.swift").read_text()
    # Use the actual views and delegates. Exclude both personal input and store setup.
    views = source[:source.index("let check =")]
    window = source[source.index("let app ="):source.index("let store: NoteStore\nif check")]
    mount = source[source.index("let book = Notebook(store: store)"):
                   source.index("if check {\n    DispatchQueue")]
    test = (root / "tests/mac_card.swift").read_text()
    program = "\n".join([
        views, 'let names = ["Prova A", "Prova B"]',
        window.replace("AI Command Center · Personale", "ACC · Prova scheda"),
        "let store = NoteStore(path: CommandLine.arguments[1])", mount, test,
    ])
    if any(token in program for token in ("getpwuid(", ".ai-command-center-cards", "standardInput")):
        raise SystemExit("STOP unexpected personal setup")
    # Keep both the source and the synthetic archive in a private temporary directory.
    work = Path(tempfile.mkdtemp(prefix="acc-card-"))
    script = work / "card.swift"
    script.write_text(program)
    checks = {
        "save": ["PASS editor, both menus and save click"],
        "summary": ["PASS all summary buttons and visible rows",
                    "PASS today entry, project selection, action and previous search"],
        "reload": ["PASS dashboard controls after relaunch", "PASS fields after relaunch",
                   "PASS draft warning, return, saved version unchanged"],
        "quick": ["PASS quick buttons and archived completion"],
        "superseded": ["PASS superseded worker ignored and replacement applied on main thread"],
        "activity": ["PASS activity window, counters, filters, search and return"],
    }
    for phase, expected in checks.items():
        result = subprocess.run(["/usr/bin/swift", str(script), str(work / "notes"), phase],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True, timeout=30)
        if result.returncode or result.stdout.splitlines() != expected:
            raise SystemExit(f"STOP {phase} ({result.returncode})")
        print(result.stdout, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
