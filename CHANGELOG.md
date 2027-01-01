# AI Command Center · Unreleased

Draft for [ACC-048](https://github.com/famloggia/ai-command-center/issues/48).
[Reviewed DEV baseline](https://github.com/famloggia/ai-command-center/commit/f820e9b657c24ca30d492bcbbdb500b1da0493a0).
The owner chose [personal use without a license for now](docs/iteration-068.md).
No version, tag, publication or deployment has been approved.

## Local portfolio kit

- Browse the synthetic Aurora and Beacon portfolio on loopback. Inspect
  team plans, approvals, console history and usage views.
- Keep an optional private catalog outside the installation. Private access
  requires an interactive passphrase. Use a trusted local browser and host.
- Build the Python archive from a locked file list. Check the installation,
  retire it into a separate directory and reinstall without moving the catalog.
- Usage accounting now supports matching confirmed tasks to receipts. The
  old Ubuntu test covers the previous archive only.

## Scope and known limitations

The [installation guide](docs/distribution.md) covers POSIX hosts with
Python 3.9+ and SQLite 3.24+. The current kit was checked locally on macOS
arm64. No upgrade from a previous real catalog was tested. Preserve backups
and do not forward the port. A local viewer can see the selected catalog.

Maintenance scripts and the subscription pilot require the source checkout.
The [accepted pilot](docs/iteration-067.md) used two synthetic tasks in
sequence and separate local recovery drills. Live outage recovery, concurrent
team operation and independent QA are outside the verified scope.
See the [readiness review](docs/release-readiness.md) before distribution.
