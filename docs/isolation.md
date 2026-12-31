# ACC-035 · Worktree isolation rehearsal

Use Python 3.9+ and Git with `merge-tree --write-tree` and transactional
`update-ref --stdin`. Tested with Git 2.50.1. From the project root run

    python3 -m acc.isolation rehearsal-one
    python3 -m unittest discover -s tests -p test_isolation.py -v

Choose a fresh lowercase name for each run. The command creates a new
private directory under .acc and refuses to reuse an existing directory.
It retains a synthetic bare repository with no remote, three branches and
three linked worktrees. It never uses the project's main branch as a target.
Run these read-only checks with the same rehearsal name.

    git -C .acc/rehearsal-one/fixture.git worktree list
    git -C .acc/rehearsal-one/fixture.git log --graph --oneline --all
    git -C .acc/rehearsal-one/fixture.git show main:alpha.json
    git -C .acc/rehearsal-one/slot-3 show HEAD:alpha.json

## Expected results

One coordinator simulates three assignments from the same empty baseline.
Each has one allowed flat JSON filename in its own worktree. Submit creates
a new file exclusively and checks branch, repository, cleanliness and scope.
The coordinator checks the exact candidate tree and validates every record
without running submitted code. A review covers the slot, target, head
and tree. The fixture simulates approval. Both refs are checked together
when advancing the local integration branch.

1. An unapproved change is refused. After simulated approval the first
   assignment adds alpha.json.
2. That merge invalidates the second review. Rechecking and approving
   the combined tree allows beta.json to be added.
3. The third assignment also proposes alpha.json. The path conflict
   blocks integration. Main retains slot 1 and the third branch retains
   slot 3. All worktrees remain available for inspection.

The JSON output lists three branch revisions, three refusals, two checked
trees and two merges. Commit IDs vary across runs. Failed checks and dirty
workspaces stop the exercise without automatic reset or cleanup.

## Boundaries

These checks govern writes through this tool. Worktrees share Git metadata
and do not confine arbitrary processes. This tests deterministic interleaving
and a changed branch during publication. It grants no real agent access,
runs no other developers and provides no independent review. Real work
still follows the [delivery conventions](../CONTRIBUTING.md) and repository
protections. Never pass a live repository to the fixture.
