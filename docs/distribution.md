# ACC-046 · Local portfolio kit

Use a trusted POSIX computer with Python 3.9+ including SQLite 3.24+
and a browser. The tested host was macOS arm64 with Python 3.9.6
and SQLite 3.51.0. No administrator access, package manager, Git login,
subscription or network download is needed. The installer targets a
private directory owned by the current user. Use a location outside
repositories and cloud sync. No global command or service is registered.

## Personal use from source

From the repository root on a trusted host, run the first command for an
offline startup check. It uses synthetic data in memory and exits without
starting a server. The optional second command opens the same demo on
loopback. Open the printed local address and stop with Ctrl+C.

    python3 -B -m acc.portfolio --demo --check
    python3 -B -m acc.portfolio --demo --port 0

Keep `--demo` for this path. Without it, a check can access a real catalog.
The source file `distribution/run.py` expects the installed layout with
`contracts` and `acc` next to it. Use the module above in a checkout and
the installed launcher below only after installation. No account, inference
or release is needed. Keep any local builds outside tracked files.

## Build and install

From the reviewed checkout, choose an unused output name. Retain the kit
for verification and uninstall. Commands assume one shell session.

    mkdir -m 700 "$HOME/ACC-local"
    base=$(cd "$HOME/ACC-local" && pwd -P)
    kit="$base/ai-command-center.pyz"
    python3 -I -S -B distribution/build.py "$kit"
    python3 -I -S -B -c 'from pathlib import Path; import hashlib,sys; print(hashlib.sha256(Path(sys.argv[1]).read_bytes()).hexdigest())' "$kit"

Compare only with evidence for the exact revision. The [067 local digest](evidence/067.json)
covers main f820e9b. The [050 digest](evidence/050.json) and hosted 052
result predate the change to usage accounting. Neither verifies the new kit.
Trust the source before executing a Python archive. Internal checks detect
changes to the payload but cannot authenticate the installer itself.

    python3 -I -S -B "$kit" install "$base"
    python3 -I -S -B "$kit" verify "$base"
    app="$base/ai-command-center"
    python3 -I -S -B "$app/run.py" --check
    python3 -I -S -B "$app/run.py"

If directory creation fails, stop and choose a new location. Expect
`OK install`, `OK verify`, then a successful demo check and a loopback
URL. Open the printed address locally. Stop with Ctrl+C. The package
serves the portfolio and its dashboard, console, team and approvals pages.
Repository maintenance, live pilots and release tooling stay in the checkout.

## Configuration

Default [settings](../distribution/settings.example.json) select a free
port. To choose another port create a separate private file, for example
`$base/settings.json` containing the following object.

    {"version": 1, "port": 8765}

    python3 -I -S -B "$app/run.py" --config "$base/settings.json"

Only these two integer fields are accepted. Ports range from 0 to 65535.
No credentials or host settings belong here. The default is always demo.
Before using `--private-store` read [storage](local-storage.md) and
[private access](hardening.md). Supply an absolute external catalog
directory. Even a private check may create or migrate a catalog. Other
journals retain their [separate local scope](console.md). Never forward
the port. Synthetic installation tests do not require private user data.

## Reversible uninstall

Stop the server. Keep the matching archive and external catalog.

    python3 -I -S -B "$kit" verify "$base"
    python3 -I -S -B "$kit" uninstall "$base"

The active installation moves into a fresh private `retired-*` directory
under the base. The command prints its name. No files are deleted. Retain
that directory for rollback. To reinstall, repeat install and verify with
the same base. Settings and catalog files remain outside the application.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Build stops | Check the reviewed revision, lock and unused output path. Never ignore a changed digest. |
| Install stops | Check Python, SQLite, exact physical path and owner-only directory. Preserve partial or existing trees and retry in a fresh base. |
| Verification or removal stops | Check for extra files, modified bytes, links, changed ownership or permissions and a mismatched kit. Preserve the tree for inspection. |
| No page | Use port zero, the printed numeric address and a trusted local browser. Check terminal startup output. |
| Invalid configuration | Use the example unchanged, without comments, duplicate keys or unknown fields. |
| Private access fails | Use an interactive terminal and the private access guide. Stop on storage errors and preserve the original. |

## Repeat the installation check

    python3 -I -S -B scripts/check_install.py
    python3 -m unittest discover -s tests -p test_distribution.py

The checker builds twice, compares bytes and uses a fresh Python environment
without pip. It starts with empty working and home directories, no inherited
tool path and site packages disabled. It checks eight loopback routes, a
temporary synthetic catalog, verification, retirement and reinstall.
Only the checker's temporary fixtures are cleaned up.

For a separate clean OS, copy only the reviewed archive and
[checker](../scripts/check_install.py) to that host. Use the reviewed
digest from the matching build, supplied independently of the archive.

    python3 -I -S -B check_install.py ai-command-center.pyz REVIEWED_SHA256

The checker needs the standard venv module. Record OS, architecture, Python,
SQLite, archive digest and result separately. The checker cannot attest OS
freshness. Its fresh_os flag stays false. The portable check skips rebuilding.
The current host drill does not establish a fresh OS installation.

## Dependency lock

[The lock](../distribution/runtime.lock.json) records zero third-party
packages, minimum system runtime versions and exact SHA-256 values for the
bundled files. The interpreter and SQLite are supplied by the host. The
builder reads an explicit file list. To review a deliberate runtime change,
generate a candidate with `python3 -I -S -B distribution/build.py --write-lock candidate.json`,
inspect differences against the current lock, then update the tracked
lock in the same reviewed change and repeat installation tests.

## Fresh hosted machine check

[Iteration 052](https://github.com/famloggia/ai-command-center/actions/runs/53124015228)
ran the [pinned check](../.github/workflows/clean-machine.yml) on a new
standard Ubuntu 24.04 GitHub-hosted VM. It fetches a fixed public revision
without credentials, builds the locked kit and checks the independently
reviewed digest before running the standalone check from a temporary
directory. The installer uses only the archive. The runner image provides
Python and SQLite. No checkout action, uploaded artifacts or write
permissions are required. The narrow push trigger applies only to workflow
file changes on the verification branch in the public repository.

The machine evidence comes from the hosted job, separate from the
checker's conservative fresh_os flag. The hosted image has preinstalled
tools. This does not certify every OS, architecture or Python version.
