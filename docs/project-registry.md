# ACC-007 · Local project registry

Use Python 3.9+ with SQLite 3.24+ on a POSIX host. Run from the repository
root. No network, server, provider or additional package is needed.
The CLI stores local metadata in the current user's home directory under
`.ai-command-center/projects.sqlite`. It creates a private directory (0700)
and file (0600), and rejects broad permissions and symlinked storage.
The directory must remain local, outside any checkout and cloud sync.
The file is unencrypted. Use a protected user account and local disk.
Do not enter secrets, redirect output to public files or publish list output.

## Try it in an isolated temporary home

The following example uses a synthetic workspace. The subshell discards the
temporary catalog and workspace when it exits. No real project is accessed.

```sh
(
  set -eu
  demo=$(mktemp -d)
  trap 'rm -rf "$demo"' EXIT
  export HOME="$demo"
  mkdir "$demo/sample"
  python3 -m acc.registry create project_sample <<EOF_INPUT
{"name":"Sample","workspace":"$demo/sample","owners":["team"],"repository":"demo/sample","settings":{"color":"#007799"}}
EOF_INPUT
  printf '%s\n' '{"name":"Pilot"}' | python3 -m acc.registry edit project_sample
  python3 -m acc.registry list
  python3 -m acc.registry archive project_sample
  python3 -m acc.registry list --all
  python3 -m acc.registry restore project_sample
)
```

## Lifecycle and limits

- Create accepts an optional stable contract ID. Omit it to generate a
  UUID4-based ID. IDs cannot be reassigned or reused after archival.
  The editable name is independent of the ID. No destructive delete exists.
- Create and edit read a single JSON object from standard input. Edit
  replaces only supplied fields, including the whole settings object.
  Names, owner labels and optional descriptions are printable strings of
  1–120 characters without surrounding whitespace. Owners form a nonempty
  unique list. The repository is a local owner/repository reference, with
  no credentials or remote access check. Settings accept only description
  and a six-digit hexadecimal color prefixed with a hash.
- Workspaces must be existing, readable, searchable absolute directories
  other than the filesystem root. Resolved paths are unique even across
  archived records. Symlinks resolve to their target. A reference grants
  no permission to run commands. Workspaces are never created or modified.
- Archive hides the record even if the workspace disappeared. Restore
  requires the directory to exist again. List includes active projects
  unless given `--all`. Mutations print only the ID. Errors return nonzero.
- This is a local catalog. It does not change the v1 JSONL interchange
  format. See [local storage](local-storage.md) for migrations, backups and history.
  Portfolio and detail views remain separate activities.

Run `python3 -m unittest discover -s tests -p test_registry.py -v` for the
isolated lifecycle, restart, collision and permission tests.

[GitHub mapping](github.md) is a separate read-only check for an active entry with explicit operator approval.
