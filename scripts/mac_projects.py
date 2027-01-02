"""One local snapshot. No catalog, browser, provider or Git access."""
import json
import os
import pwd
import stat
import subprocess
import sys
import unicodedata
from pathlib import Path


def folders(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if os.fstat(fd).st_uid != os.getuid():
            raise PermissionError
        names = []
        for name in os.listdir(fd):
            if name.startswith(".") or any(unicodedata.category(c) in
                                           ("Cc", "Cf", "Cs", "Zl", "Zp") for c in name):
                continue
            try:
                entry = os.stat(name, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            if stat.S_ISDIR(entry.st_mode) and not getattr(entry, "st_flags", 0) & getattr(stat, "UF_HIDDEN", 0):
                names.append(name)
        return sorted(names, key=str.casefold)
    finally:
        os.close(fd)


def main():
    if len(sys.argv) != 1 or sys.platform != "darwin":
        return 2
    try:
        root = Path(pwd.getpwuid(os.getuid()).pw_dir) / "Projects"
        names = folders(root)
    except (OSError, KeyError):
        print("Impossibile leggere Projects nella cartella utente. Consulta GUIDA-MAC.md.")
        return 1
    try:
        # Keep names out of the command line, terminal and any saved report.
        subprocess.run(["/usr/bin/swift", str(Path(__file__).with_suffix(".swift"))],
                       input=json.dumps(names).encode(), check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        print("Finestra non disponibile. Verifica Swift e consulta GUIDA-MAC.md.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
