# ACC-017 · Local event console

Run `python3 -m acc.portfolio --demo` and open **Console** from the printed
loopback address. Demo uses two synthetic projects and three sessions in
memory. Select Beacon to inspect redacted stderr, a sequence gap and a
disconnected source. Aurora emits a sample event every two seconds.

Run `python3 -m acc.portfolio` for the real local view. The catalog setting
`--store` changes the portfolio catalog only. The console always reads
the one authorized AI Command Center marker session from the current OS
user's [collector](collector.md). An unavailable or missing journal shows
a disconnected state. The console never creates it or starts a command.
The existing [automatic relay](automatic.md) can populate it separately
using the included allowance. Close the server with Ctrl+C.

## Controls and limits

- Select a project, session and type. Search matches the displayed labels,
  UTC time, task alias or approved output within the selected channels.
- Pause or scroll upward to freeze the current view. Collection continues.
  Resume jumps to the latest page. Reset clears filters.
- The browser reads the last 240 events every two seconds. A gap counts
  missing positions within an attempt, before text and type filtering.
  The bounded window can discard older updates during a long pause.
- No new event for over 60 seconds marks data stale. Disconnection retains
  the visible page and polling continues. Freshness describes observations
  and cannot establish whether an agent is currently running.
- The endpoint accepts only fixed paths on loopback with an exact Host
  and a console request header. No CORS access, command input or browser
  writes. This is a trusted local-user view. Other local processes can
  reach the loopback port. Use [private access](hardening.md) and never
  forward it. The reader opens SQLite
  read-only, checks the session and reapplies output minimization.

## Verification

Run `python3 -m unittest discover -s tests -p test_console.py`. In demo,
filter Aurora by session and Comandi, pause, wait for the pending counter,
search for acc-ready and resume. Stop and restart the same port to verify
disconnection and recovery. No provider calls are required for demo.
