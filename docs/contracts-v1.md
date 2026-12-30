# ACC-003 · Domain and event contracts v1

The [Python validator](../contracts/v1.py) is the executable schema for an
append-only UTF-8 JSON Lines export. It uses only Python 3.9+ standard library
modules. This is a persistence format. Database storage belongs to #11.
Use [two synthetic projects](../tests/fixtures/synthetic.jsonl) for tests.
The revision strings in that example are placeholders.

Every line is one object with exactly the common and kind-specific fields
below. No duplicate keys, optional fields or null values. Common fields are
integer `version` equal to 1, plus strings `kind`, `id` and `timestamp`.
Use UTC seconds in the form `2026-01-01T00:00:00Z`. The time represents
record creation. Put each parent before its children, with a timestamp
no later than theirs. Unrelated records can be interleaved.

| Kind | Additional required fields | Meaning |
| --- | --- | --- |
| project | none | Stable project identity |
| agent | project_id, role | orchestrator, developer or specialist |
| session | project_id, agent_id | Single project and agent |
| issue | project_id, number | Positive integer unique within project, one canonical repository per project in v1 |
| event | project_id, session_id, issue_id, task_id, correlation_id, phase | One command lifecycle within a task |
| evidence | project_id, issue_id, event_id, revision | Terminal event on that issue and full 40-character lowercase Git SHA |

Use an opaque ID with its kind prefix, underscore and 1–48 lowercase ASCII
letters or digits. Producers should generate random UUID4 hex suffixes once
and preserve them across retries. References resolve to the named kind in
the same project. Task and correlation IDs use prefixes `task_` and `corr_`.
A task belongs to one project, session and issue. Each attempt starts with
`start` and a fresh correlation ID, then at most one `finish` or `fail` at
or after the start. Report missing terminals as gaps. Failure evidence does
not convey acceptance. Verify actual revision existence separately.

Replay an identical decoded object by ID without adding a record. Reject
conflicting reuse, including a second terminal with another ID. Revalidate
a complete export on restart. The reader returns no partial state on errors.
Persist only validated output and reconcile gaps before retrying work.

## Migration and rollback

Reject unknown versions, even in a mixed export. Freeze writes, retain the
original read-only snapshot locally and validate it with its own reader.
For each version step, implement a deterministic converter to a separate file.
Preserve IDs, timestamps, links, event order and gap set. Reject ambiguous
values. Validate with the target reader, compare distinct counts by kind and
all references, then run replay and isolation checks before atomic replacement.
On failure discard the candidate and resume with the original reader and
snapshot. No earlier version exists and no migration is performed in R0.

## Reproduce

From the repository root run `python3 -m unittest discover -s tests -v` and
`python3 -m contracts.v1 < tests/fixtures/synthetic.jsonl`. Expect 14 distinct
records, no gaps and exit 0. Piping only the first five lines must return
one unfinished operation and exit 1. Empty exports fail the CLI check.
