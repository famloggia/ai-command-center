"""Rehearse isolated assignments in a fresh, synthetic Git repository."""
import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from contracts.v1 import require, unique_fields


def git(folder, *args, stdin=""):
    # Prevent a caller's active repository or index from redirecting fixture writes.
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_NAMESPACE",
                "GIT_PREFIX", "GIT_QUARANTINE_PATH", "GIT_SHALLOW_FILE"):
        env.pop(key, None)
    env.update(GIT_AUTHOR_NAME="AI Command Center Developer",
               GIT_AUTHOR_EMAIL="developer@ai-command-center.invalid",
               GIT_COMMITTER_NAME="AI Command Center Developer",
               GIT_COMMITTER_EMAIL="developer@ai-command-center.invalid")
    return subprocess.run(["git", *args], cwd=folder, env=env, input=stdin, text=True,
                          capture_output=True, check=True).stdout.strip()


@dataclass(frozen=True)
class Candidate:
    slot: int
    base: str
    head: str
    tree: str


class Lab:
    """Single coordinator, fixed one-file scopes. Never opens an existing project."""

    def __init__(self, directory, scopes):
        require(type(scopes) is tuple and scopes and all(
            type(name) is str and re.fullmatch(r"[a-z][a-z0-9-]{0,30}\.json", name)
            for name in scopes), "invalid scopes")
        self.root = Path(directory).absolute()
        self.root.mkdir(mode=0o700)
        self.repo = self.root / "fixture.git"
        git(self.root, "init", "--bare", "-b", "main", "fixture.git")
        empty = git(self.repo, "mktree")
        self.seed = git(self.repo, "commit-tree", empty, "-m", "Synthetic baseline")
        git(self.repo, "update-ref", "refs/heads/main", self.seed, "")
        self.scopes = dict(enumerate(scopes, 1))
        for slot in self.scopes:
            git(self.repo, "worktree", "add", "-b", f"slot-{slot}", f"../slot-{slot}", self.seed)

    def workspace(self, slot):
        require(type(slot) is int and slot in self.scopes, "unknown slot")
        folder = self.root / f"slot-{slot}"
        require(not folder.is_symlink() and not (folder / ".git").is_symlink(), "invalid workspace")
        common = git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir")
        require(Path(common) == self.repo.resolve() and
                git(folder, "symbolic-ref", "HEAD") == f"refs/heads/slot-{slot}", "wrong binding")
        require(not git(folder, "status", "--porcelain", "--ignored", "-uall"), "dirty workspace")
        return folder

    def submit(self, slot, name, value):
        folder = self.workspace(slot)
        require(type(name) is str and name == self.scopes[slot] and type(value) is int, "outside assignment")
        require(git(folder, "rev-parse", "HEAD") == self.seed, "already submitted")
        with (folder / name).open("x", encoding="utf-8") as file:
            file.write(json.dumps(dict(slot=slot, value=value)) + "\n")
        git(folder, "add", "--", name)
        git(folder, "diff", "--cached", "--check")
        git(folder, "commit", "-m", f"Synthetic assignment {slot}", "--", name)
        return git(folder, "rev-parse", "HEAD")

    def main(self):
        return git(self.repo, "rev-parse", "refs/heads/main")

    def inspect(self, slot):
        folder = self.workspace(slot)
        head = git(folder, "rev-parse", "HEAD")
        base = self.main()
        name = self.scopes[slot]
        require(git(self.repo, "show", "-s", "--format=%P", head) == self.seed, "unexpected history")
        require(git(self.repo, "ls-tree", "--name-only", head) == name and
                git(self.repo, "ls-tree", head).startswith("100644 blob "), "outside assignment")
        require(name not in git(self.repo, "ls-tree", "--name-only", base).splitlines(), "path conflict")
        tree = git(self.repo, "merge-tree", "--write-tree", base, head)
        require(git(self.repo, "diff", "--name-status", base, tree) == "A\t" + name, "unsafe merge")
        # Run fixed data checks on the combined tree. Never execute submitted code.
        for path in git(self.repo, "ls-tree", "--name-only", tree).splitlines():
            record = json.loads(git(self.repo, "show", f"{tree}:{path}"), object_pairs_hook=unique_fields)
            require(type(record) is dict and set(record) == {"slot", "value"} and
                    type(record["slot"]) is int and self.scopes.get(record["slot"]) == path and
                    (path != name or record["slot"] == slot) and
                    type(record["value"]) is int and record["value"] > 0, "fixture test failed")
        return Candidate(slot, base, head, tree)

    def integrate(self, reviewed, *, approved):
        require(type(reviewed) is Candidate and approved is True, "review required")
        require(self.inspect(reviewed.slot) == reviewed, "stale review")
        commit = git(self.repo, "commit-tree", reviewed.tree, "-p", reviewed.base, "-p",
                     reviewed.head, "-m", f"Integrate synthetic slot {reviewed.slot}")
        # Publish only if the target and reviewed branch still match in one transaction.
        commands = (f"verify refs/heads/slot-{reviewed.slot} {reviewed.head}\n"
                    f"update refs/heads/main {commit} {reviewed.base}\n")
        git(self.repo, "update-ref", "--stdin", stdin=commands)
        return commit


def demo(directory):
    lab = Lab(directory, ("alpha.json", "beta.json", "alpha.json"))
    heads = [lab.submit(n, name, n) for n, name in lab.scopes.items()]
    first, second = lab.inspect(1), lab.inspect(2)
    accepted = []
    blocked = []

    def expect(reason, operation):
        try:
            operation()
        except ValueError as exc:
            if str(exc) == reason:
                blocked.append(reason)
                return
            raise
        raise RuntimeError("expected rejection")

    expect("review required", lambda: lab.integrate(first, approved=False))
    accepted.append(lab.integrate(first, approved=True))
    expect("stale review", lambda: lab.integrate(second, approved=True))
    expect("path conflict", lambda: lab.inspect(3))
    second = lab.inspect(2)
    accepted.append(lab.integrate(second, approved=True))
    require(lab.main() == accepted[-1] and all(
        git(lab.workspace(n), "rev-parse", "HEAD") == head for n, head in enumerate(heads, 1)),
        "changed worktree")
    return dict(mode="synthetic", review="simulated", branches=heads, blocked=blocked,
                checked=[asdict(first), asdict(second)], merges=accepted, preserved=3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    args = parser.parse_args()
    try:
        require(re.fullmatch(r"[a-z][a-z0-9-]{0,48}", args.name), "invalid run name")
        root = Path(__file__).resolve().parents[1] / ".acc"
        require(not root.is_symlink(), "invalid root")
        root.mkdir(exist_ok=True)
        print(json.dumps(demo(root / args.name), indent=2))
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError):
        sys.exit("STOP check Git support and choose a fresh local rehearsal name.")
