# ACC-011 · Local storage

Run from the repository root. The first registry access opens a write transaction
and upgrades the unversioned ACC-007 catalog to SQLite user version 1. Before
upgrading a real catalog, stop writers and retain a private offline copy.
A baseline row preserves each existing project as found. Earlier activity
cannot be reconstructed. Every subsequent change appends its resulting state
and UTC timestamp in the same transaction. SQLite rolls back interrupted writes.
Newer versions are rejected. No automatic purge or workspace cleanup occurs.

Use an owner-only directory outside any repository, for example a private
directory created with `mktemp -d`. Set `PRIVATE` to that directory.

    python3 -m acc.registry history project_sample
    python3 -m acc.registry backup "$PRIVATE/catalog.sqlite"
    python3 -m acc.registry export "$PRIVATE/catalog.json"
    python3 -m acc.registry --store "$PRIVATE/recovered" recover "$PRIVATE/catalog.sqlite"
    python3 -m acc.registry --store "$PRIVATE/recovered" list --all

Backup is a consistent SQLite snapshot. Export is private JSON for inspection,
distinct from the domain interchange format. Both include workspace references,
history and observations. Neither includes actual workspace files. Files are
unencrypted. Keep them private and remove obsolete copies after review.
Restore only trusted backups. Recovery checks version, integrity, foreign keys
and current history consistency. It also checks each observation payload
and timestamp before writing a new directory. Existing files
and catalogs are never overwritten. Inspect the recovered catalog before
selecting it with `--store`. On errors retain the original and investigate.
For legacy rollback use the offline copy with the prior code.

See the [isolated recovery drills](resilience.md) for failure cases.

Run `python3 -m unittest discover -s tests -p test_storage.py -v`. Fixtures
use disposable synthetic directories only, including the forced exit test.
