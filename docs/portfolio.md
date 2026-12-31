# ACC-008 · Local portfolio

Run `python3 -m acc.portfolio --demo` from the repository root and open
the printed loopback address. Stop with Ctrl+C. The seven synthetic projects
are in memory and never touch a catalog. Search names or repository labels,
filter by lifecycle or data availability and sort by name, progress, active
agent count or most recent observation. Reset clears an empty search.

## Local data

Run `python3 -m acc.portfolio` for the [local registry](project-registry.md).
Use `--store` to select a private directory and `--port 0` for an available
loopback port. First use migrates an existing ACC-007 catalog. Read
[storage precautions](local-storage.md) beforehand. Only the local browser
should access this unauthenticated view. Do not expose or forward the port.
The page includes project names and repository labels, never workspace paths
or owner lists. The HTTP interface serves only a read-only page.

There is no live GitHub or provider synchronization. A trusted operator
can supply a complete snapshot on stdin. The following synthetic example
assumes a disposable registry containing project_sample. Never mix fixtures
into real data.

    python3 -m acc.portfolio --store "$PRIVATE/demo" --observe project_sample <<'END'
    {"observed":"2026-01-01T10:00:00Z","release":"R1","agents":2,
     "items":[{"id":1,"eligible":true,"release":"R1","state":"VERIFY"}]}
    END

Use UTC seconds and a unique time per project. Future samples are rejected.
Set agents or items to null when unavailable. See [progress](progress.md)
for eligibility, acceptance and release semantics. Snapshots are project
scoped and stored with the catalog. Only the newest two by observation
time determine the latest figures and changes in scope.

Reload to read additional observations. Age updates every minute.
The summary uses active projects only, excludes observations at least
24 hours old, and displays how many projects supplied each metric.
Search and filters affect the list only. Old observations remain labelled
in the list. An empty scope shows 0/0 without a percentage. A dash means
unavailable. Zero agents is an explicit observation. A project's active
lifecycle says nothing about whether an agent is currently running.
