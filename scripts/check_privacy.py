"""Offline publication checks. Only fixed labels and counts may leave this process."""
import argparse
import re
import subprocess
import sys
from collections import Counter

RULES = {
    "credential": re.compile(
        r"(?:gh[pousr]_|github_pat_|sk-)[A-Za-z0-9_-]{16,}"
        r"|AKIA[A-Z0-9]{16}|eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}"
        r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
        r"|(?i:bearer\s+[^\s]{8,}|https?://[^/\s]+:[^/\s]+@)"
        r"|(?i:\b(?:password|passwd|secret|access_token|refresh_token|api[_-]?key|token)"
        r"""["']?\s*[:=]\s*["']?[^\s"',}]{4,})"""
    ),
    "local-path": re.compile(r"(?i)(?:(?<![\w.])/(?:Users|home)/|[a-z]:[\\/]Users[\\/])[^\s/\\]+"),
    "private-record": re.compile(
        r"""(?i)["'](?:input_tokens|output_tokens|total_tokens|usedPercent|session_token|"""
        r"""prompt|messages|transcript|command_args|raw_output|conversation_id)["']\s*:"""
    ),
}
EMAIL = re.compile(r"[\w.+%-]+@([\w.-]+\.[a-zA-Z]{2,})")
PUBLIC_DOMAINS = {"users.noreply.github.com", "noreply.github.com",
                  "ai-command-center.invalid", "example.invalid"}
PRIVATE_FILE = re.compile(
    r"(?i)(?:^|/)(?:\.env(?:\..*)?|\.acc/.*|\.ssh/.*|id_(?:rsa|ed25519)|"
    r"credentials(?:\.json)?|auth\.json|.*\.(?:pem|key|p12|log|db|sqlite.*))$"
)


def inspect_text(text):
    flags = {label for label, pattern in RULES.items() if pattern.search(text)}
    if any(domain.lower().rstrip(".") not in PUBLIC_DOMAINS for domain in EMAIL.findall(text)):
        flags.add("email")
    return flags


def git(*args):
    return subprocess.check_output(["git", *args], stderr=subprocess.DEVNULL)


def scan_tree(entries, seen, findings):
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        meta, raw_path = entry.split(b"\t", 1)
        mode, middle, last = meta.decode("ascii").split()
        oid = last if middle in ("blob", "commit") else middle
        if middle not in ("blob", "commit") and last != "0":
            raise ValueError("unmerged index")
        path = raw_path.decode("utf-8")
        findings.update(inspect_text(path))
        if PRIVATE_FILE.search(path):
            findings["private-file"] += 1
        if mode not in ("100644", "100755"):
            findings["unsupported-entry"] += 1
            continue
        if oid in seen:
            continue
        seen.add(oid)
        data = git("cat-file", "blob", oid)
        try:
            if b"\0" in data or data.startswith(b"version https://git-lfs.github.com/spec/"):
                findings["opaque"] += 1
            else:
                findings.update(inspect_text(data.decode("utf-8")))
        except UnicodeDecodeError:
            findings["opaque"] += 1


def collect(scope):
    metadata_flags = set()
    seen, findings = set(), Counter()
    if scope == "index":
        scan_tree(git("ls-files", "--stage", "-z", "--full-name"), seen, findings)
    else:
        if scope == "history":
            if git("rev-parse", "--is-shallow-repository").strip() != b"false":
                raise ValueError("incomplete history")
            revisions = git("rev-list", "--all", "HEAD").decode().splitlines()
        else:
            revisions = ["HEAD"]
        for rev in revisions:
            metadata = git("show", "-s", "--format=%an <%ae>%n%cn <%ce>%n%B", rev)
            for flag in inspect_text(metadata.decode("utf-8")):
                metadata_flags.add((rev, flag))
                findings["metadata-" + flag] += 1
            scan_tree(git("ls-tree", "-rz", "--full-tree", rev), seen, findings)
    if not seen and not findings:
        raise ValueError("empty scan")
    return len(seen), findings, metadata_flags


def scan(scope):
    count, findings, _ = collect(scope)
    print(f"{scope}: blobs={count} findings={sum(findings.values())}")
    for label, count in sorted(findings.items()):
        print(f"{label}={count}")
    return int(bool(findings))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=("index", "head", "history"))
    try:
        sys.exit(scan(parser.parse_args().scope))
    except (OSError, ValueError, subprocess.CalledProcessError):
        sys.exit(2)
