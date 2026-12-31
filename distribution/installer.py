"""Offline local installer. Run the built archive with Python -I -S -B."""
import argparse
import hashlib
import json
import os
import sqlite3
import stat
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

APP = "ai-command-center"
LOCK = "runtime.lock.json"


def check(ok):
    if not ok:
        raise ValueError("distribution check failed")


def validate(lock):
    check(lock["format"] == 1 and lock["packages"] == []
          and lock["python_min"] == [3, 9] and lock["sqlite_min"] == [3, 24, 0]
          and sys.version_info[:2] >= tuple(lock["python_min"])
          and sqlite3.sqlite_version_info >= tuple(lock["sqlite_min"]) and os.name == "posix")
    files = lock["files"]
    check("run.py" in files and "settings.example.json" in files)
    for name in files:
        path = PurePosixPath(name)
        check(path.as_posix() == name and not path.is_absolute() and ".." not in path.parts
              and name not in (LOCK, "__main__.py", "."))
    return files


def payload(archive):
    raw = archive.read(LOCK)
    files = validate(json.loads(raw))
    check(sorted(archive.namelist()) == sorted([*files, LOCK, "__main__.py"]))
    result = {LOCK: raw}
    for name, digest in files.items():
        data = archive.read(name)
        check(hashlib.sha256(data).hexdigest() == digest)
        result[name] = data
    return result


def private(path, directory):
    info = path.lstat()
    check(info.st_uid == os.getuid() and not info.st_mode & 0o077)
    if directory:
        check(stat.S_ISDIR(info.st_mode))
    else:
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)


def verify(root, files):
    private(root, True)
    folders = {parent for name in files for parent in Path(name).parents}
    entries = set(map(Path, files)) | folders
    for folder in sorted(folders, key=lambda p: len(p.parts)):
        private(root / folder, True)
        expected = {p.name for p in entries if p != Path(".") and p.parent == folder}
        check({p.name for p in (root / folder).iterdir()} == expected)
    for name, data in files.items():
        private(root / name, False)
        check((root / name).read_bytes() == data)


def manage(base, action, files):
    check(base.is_absolute() and base.resolve(strict=True) == base)
    private(base, True)
    root = base / APP
    if action == "install":
        root.mkdir(mode=0o700)
        for name, data in files.items():
            dest = root / name
            for parent in reversed(dest.relative_to(root).parents):
                if parent != Path("."):
                    (root / parent).mkdir(mode=0o700, exist_ok=True)
            with os.fdopen(os.open(dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as out:
                out.write(data)
    verify(root, files)
    if action == "uninstall":
        # Retire only the exact installed tree. Never recursively delete a path.
        saved = Path(tempfile.mkdtemp(prefix="retired-", dir=base))
        root.rename(saved / APP)
        return saved.name
    return APP


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("install", "verify", "uninstall"))
    parser.add_argument("base", type=Path)
    args = parser.parse_args()
    with zipfile.ZipFile(sys.argv[0]) as archive:
        files = payload(archive)
    print("OK", args.action, manage(args.base, args.action, files))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, TypeError, KeyError, zipfile.BadZipFile):
        sys.exit("STOP check archive, runtime, private directory and installed files. Preserve existing files.")
