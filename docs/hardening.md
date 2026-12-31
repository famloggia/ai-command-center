# ACC-043 · Private local access

## Operator steps

The synthetic portfolio still runs with `python3 -m acc.portfolio --demo --port 0`.
Use a trusted computer and browser. Do not forward the port.

For a real catalog, read [storage precautions](local-storage.md) first.
Use an interactive terminal and run `python3 -m acc.portfolio --port 0`.
Choose a fresh random passphrase at the hidden prompt (16–128 printable
ASCII characters without spaces). Never reuse an account credential.
Do not place it in a command, URL, file, chat, screenshot or report.
Startup stops if hidden input is unavailable. Check and import modes
do not start HTTP and retain their original CLI behavior.

Type the printed 127.0.0.1 address directly into a private browser window.
Use the username `acc` and that temporary passphrase for this run.
Decline browser storage. Stop with Ctrl+C and close the private window.
Restart with a new passphrase. If access fails, check the exact address,
port and terminal. A link from another site may be refused. A 503 may
indicate the catalog changed on disk. Inspect its ownership, permissions
and identity locally before restarting. Preserve existing files.

## Boundaries and limitations

- The private server checks every GET including health before loading page
  data. It requires the exact loopback host and rejects ambiguous headers
  and foreign origins. Top-level launcher navigation from another site
  is permitted only for the synthetic home page without a foreign Origin.
  Data routes also require their respective view headers.
- [HTTP Basic](https://www.rfc-editor.org/rfc/rfc7617) over local HTTP
  has no transport encryption. Never expose it to a network. The server
  holds the comparison value in memory. A browser may retain credentials.
  This assumes a trusted OS, browser and terminal. There is no account
  management, lockout, protection from privileged local processes or
  guarantee against denial of service. The passphrase protects HTTP reads,
  not filesystem or CLI access. One viewer sees the entire selected catalog.
- The catalog checks ownership, permissions, regular file type, link count
  and file identity on reopen. A trusted parent directory is required.
  Checks cannot exclude a concurrent filesystem change between inspection
  and SQLite open. No automatic repair, deletion or credential rotation.
- Owners, settings and workspace paths stay out of the portfolio payload.
  Names, repository labels and roster aliases are visible. Never enter
  secrets in display fields. Responses disable caching, omit referrers
  and use empty error bodies. Local pages still use inline scripts.
  Do not publish private pages, diagnostics, journals or resource readings.
- The marker bridge accepts only its exact tool name and scoped arguments.
  Additional command, path and message fields are rejected before dispatch.
  No runtime worker, external service or production system was tested.

## Repeat the checks

Run `python3 -m unittest discover -s tests -p test_hardening.py` from the
checkout. It uses a fresh temporary catalog, hidden-input test doubles,
loopback requests and synthetic markers. Tests cover private route access,
demo separation, escaped display data, changed file access, empty errors,
command scope and output minimization. Reuse the same command with
test_isolation.py, test_bridge.py, test_console.py and test_privacy.py
for workspace scope, single-use calls, telemetry filtering and publication
checks. See [privacy](privacy.md) for scanner limitations.
