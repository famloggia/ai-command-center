# ACC-027 · Backlog workflow

The Project Status field is canonical. The reader accepts exactly TODO,
DOING, VERIFY, DEPLOYED, DONE, BLOCKED and DECISION. See the
[acceptance rules](definition-of-done.md). Missing fields, unknown options
and missing revision data stop the operation. Closed issues that lack DONE
and open issues marked DONE require reconciliation. A matching state alone
does not establish acceptance.

## Preview

Use an existing [approved mapping](github.md) for a registered repository,
an authorized user-owned Project and its numeric Status field ID. Use a
trusted terminal and existing authorized access only. Do not grant broader
access for a test. Keep credentials and project details out of Git and logs.

    python3 -m acc.workflow --store PRIVATE_DIRECTORY --approval PRIVATE_MAPPING \
      --project PROJECT_NUMBER --field STATUS_ID --issue ISSUE_NUMBER --target VERIFY

The default is read-only. The result is a preview, aligned or conflict.
The CLI reads a credential from a hidden terminal prompt. It needs access
to the mapped repository, issue and selected Project field. The reader
skips archived items and refreshes the board for every comparison.

## Optional writeback

Only when authorized to publish, add `--append-proposal` to the same command.
An existing authorized account must be able to comment on that issue.
Review the account, destination, visibility and exact text. Typing APPEND
approves one attempt to add the displayed proposal as an issue comment.
Other responses cancel. Do not publish a private board state to a public
issue without permission. The program sends no titles, descriptions or
credentials in the comment. The operator must apply accepted transitions
on GitHub separately and rerun preview to check alignment.

The reader rechecks the catalog, issue and board after approval. Changes
to identity, item ID, state or revision stop the attempt. A concurrent
move to the target is reported as aligned. A comment is read back by ID
and checked against the issue, actor and text. The board is checked again.
If the response is lost, the quota exhausted or the board changes, inspect
the issue before any retry. Concurrent edits may still occur between reads.
There is no automatic retry or guarantee of deduplication across runs.

GitHub does not document conditional updates for the
[Project item endpoint](https://docs.github.com/en/rest/projects/items).
See [conditional request limits](https://docs.github.com/en/rest/using-the-rest-api/best-practices-for-using-the-rest-api).
The tool therefore never replaces a field, edits an issue body, closes an
issue or deletes data. A proposal remains pending until independently applied.
A live authenticated Project and comment test remains outstanding.

Run `python3 -m unittest discover -s tests -p test_workflow.py` and
`python3 -m unittest discover -s tests -p test_github_sync.py` offline.
