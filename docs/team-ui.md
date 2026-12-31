# Local team editor

Start `python3 -m acc.portfolio --demo --port 0`, open the printed loopback
address and select **Team demo**. This route always uses synthetic data,
even when the portfolio displays local projects. For a standalone page
run either command from the repository root with a fresh output name.

```sh
python3 -m acc.team_ui --demo demo.html
python3 -m acc.team_ui plan.html < tests/fixtures/sizing.json
```

Open the file locally with JavaScript enabled. Replace the fixture with
your own [sizing scenario](sizing.md) as needed. Keep the output private.
It contains resource estimates and role choices, omitting project and
agent identifiers. Existing files are preserved.

1. Compare developer counts. The recommendation reflects the original
   scenario. Select any alternative to see its constraints.
2. Keep one orchestrator, select a shared lifetime for developers and
   optionally include one direct QA, reviewer, security or DevOps slot
   each. Nested teams, repeated specialist roles and mixed developer
   lifetimes require a separate plan.
3. Choose an autonomy preference and a developer token budget within
   the original ceiling. Reserve separate resources for other roles.
   Missing estimates, exclusions and insufficient budgets block approval.
4. Approve or reject to lock the draft. **Modifica piano** cancels the
   decision and unlocks the fields. Reload to restore the initial draft.

Decisions exist only in the page. No permissions, sessions, provisioning,
network requests from the editor or changes to project data follow.
An actual activation would require separate authorization.

## Reproduce the checks

Run `python3 -m unittest discover -s tests -p test_team_ui.py` and,
with Node installed, `node --test tests/team_ui.test.js`. For the demo,
select two developers and check that approval is blocked. Return to one,
add temporary QA, choose read-only autonomy and try 4199 then 4200 tokens.
Only the latter enables approval. Approve, edit, reject and reload.
Expect a draft with two planned roles and 5000 tokens.
