# ACC-025 · Read-only GitHub mapping

Run `python3 -m acc.github --current` from the AI Command Center checkout.
This checks the canonical Git origin and uses anonymous public metadata
for the pinned repository and owner. No SSH key or GitHub login is needed
for this command. Expect anonymous identity, verified owner and repository,
public visibility and read-only access. A rate limit stops the check.

## Registered projects

A trusted operator may check one separately authorized active project at
a time. The [private catalog](project-registry.md) supplies the project ID
and exact owner/repository name. The catalog alone grants no permission.
The operator supplies a separate private JSON file with independently
verified GitHub IDs and visibility. Store it outside the checkout in an
owner-only local directory with owner-only file permissions. Use a unique
file per project. This fictional example contains no credentials.

```json
{
  "project_id": "project_sample",
  "repository": "demo/sample",
  "repository_id": 111,
  "owner_id": 222,
  "visibility": "private",
  "account": "reader",
  "account_id": 333
}
```

    python3 -m acc.github --store PRIVATE_DIRECTORY --approval PRIVATE_MAPPING

Use exact login spelling. Public anonymous mode omits both account fields.
For authenticated access supply both fields and use an existing approved
GitHub user credential restricted to metadata read on the single target.
Enter it only in the hidden local terminal prompt. Never use a token in
a mapping, shell argument, chat, source file or issue. If there is no
approved credential, stop. The verifier never creates credentials or
requests expanded privileges.

An authenticated check verifies the user login and numeric ID before the
repository request, then requires explicit pull access. Both modes check
repository and owner IDs, exact names, visibility and disabled status.
Renames, transfers and replacements require fresh operator review.
The command uses GET only on api.github.com, follows no redirects and has
no automatic fallback. It never opens the referenced workspace or lists
other repositories. The result prints only fixed labels. Read-only describes
the connector's operations. It cannot certify the full scope of a supplied
credential, guarantee future access or authorize publication.

## Reproduce

Run `python3 -m unittest discover -s tests -p test_github.py -v` offline.
The fixtures cover catalog lifecycle, mismatches, private access, hidden
input, invalid permissions and transport failures. Public live verification
is separate from repository-specific SSH Git access. No public project
metadata is written to the catalog. No private repository is needed for
the tests. No background sync is enabled.

## Read-only backlog sync

Run `python3 -m acc.github --current --sync` from the canonical checkout.
Expect JSON counts of issues, closed issues, labeled issues and milestones.
A null project count means the board was not requested. No credentials,
disk cache, automatic retries or GitHub writes are involved in this mode.
Pull requests are excluded. GitHub issue state and board status are separate.

For an approved registered mapping, add `--sync` to the mapping command.
Only use existing access authorized for reading issues and milestones.
To include one approved user-owned Project of that repository owner, also
supply `--project NUMBER --fields STATUS_ID OTHER_ID` with the actual
numeric field IDs authorized by the operator. This requires an authenticated
mapping with Project read access. Do not expand privileges. Organization
boards are outside this increment. See the [GitHub item API](https://docs.github.com/en/rest/projects/items).

For local consumers, create `Sync(mapping, project=None, fields=())` from
`acc.github_sync`. Call `read()` or pass the approved credential in memory
for authenticated mappings. Snapshots index issues and milestones by GitHub
ID. Each issue includes its number, title, state, labels and milestone ID.
The fields dictionary maps issue ID to requested field IDs and their
(name, value) pairs. Include the Status field ID to read its selection.
Only visible, active issue items matching the repository snapshot are joined.
Treat all returned content as private, untrusted data. The CLI prints counts only.

Reuse one instance for a 60-second public cache. Every call verifies the mapping.
Authenticated calls always fetch fresh pages. Use `read(refresh=True)` to
force reconciliation. Successful reads replace the local view, including
changes of state and records no longer visible. Duplicate IDs must agree.
No historical data is modified. Remote edits during a scan can require a
fresh read. Pages are bounded to 20 items, 4 MiB and 100 pages per collection.
Invalid links, conflicting records, missing milestones and denied access
stop the read. No partial result is returned. A failed refresh preserves
the previous public cache until expiry. On a rate limit, wait for GitHub
to reset the quota before retrying.

Offline checks run with `python3 -m unittest discover -s tests -p 'test_github*.py'`.
