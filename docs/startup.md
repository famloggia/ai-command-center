# ACC-012 · Local startup

For an installation outside the checkout, see the [local kit](distribution.md).

Use Python 3.9+ with SQLite from the checkout root. No package install,
provider, API key or paid service is needed. Try these commands in order.

    python3 -m acc.portfolio --demo --check
    python3 -m acc.portfolio --demo --port 0

Expect OK and a loopback URL. Open the printed address or append
`health` to its trailing slash for JSON status. Stop with Ctrl+C.
Use `--help` for settings. Only 127.0.0.1 is supported. Never forward
the port. Only the synthetic demo runs without a browser login.
Real serving requires an interactive terminal and a new temporary
passphrase. Follow [private access](hardening.md).

For a real catalog, read [storage precautions](local-storage.md) first.
Remove --demo and optionally specify --store with a private directory.
Even --check initializes or migrates the catalog. It checks SQLite integrity,
history consistency and rendering, without testing port availability.
Default storage is ~/.ai-command-center and the default port is 8765.
Use --port 0 for an available port. Invalid flags exit 2 before opening
storage. Startup failures exit 1. Check owner-only permissions and schema
before retrying. GET /health checks current portfolio reads (503 on read
failure), without exposing project data or measuring provider availability.

Add `--resources` for a single [private worker snapshot](resources.md) at startup.
