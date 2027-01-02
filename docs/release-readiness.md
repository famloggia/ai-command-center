# ACC-048 · Release readiness and license decision

**Personal use only for now.** On 2027-01-01 the owner [deferred licensing
and publication](iteration-068.md). No license was added. The repository
remains public. ACC-048 stays open in DECISION. No action is required to
continue personal use. Revisit the checklist only if distribution is proposed.

**Hold publication.** The [reviewed main](https://github.com/famloggia/ai-command-center/commit/f820e9b657c24ca30d492bcbbdb500b1da0493a0)
is a development baseline. The [draft notes](../CHANGELOG.md) and
[067 record](evidence/067.json) describe a local build only. R7 is a
roadmap milestone. No version number has been assigned.

## Review checklist

| Area | Evidence on this baseline | Limit or action |
| --- | --- | --- |
| Prerequisites | #43, #44, #46 and #47 accepted and closed | Preserve the owner-approved sequential scope and separate recovery drills. |
| Security | [Local access](hardening.md), workspace isolation and synthetic recovery tests passed | Trusted POSIX host only. Loopback and a shared catalog view do not provide remote multi-user isolation. |
| Privacy | Index and HEAD clean under [project rules](privacy.md). Four known metadata exceptions under #52. All 45 archive names and decoded contents checked. | Pattern checks cannot prove absence of secrets. Inspect the final package, commit metadata, release text and any attachments again. Never include journals, private settings or raw logs. |
| Tests | 611 tests on main. [Install rehearsal](distribution.md) reproduced the archive, eight loopback routes and a preserved synthetic catalog. | [Ubuntu evidence](evidence/052.json) has a different digest. Recheck the final artifact on each intended target before claiming support there. |
| Documentation | Reviewed README, installation, security, recovery, privacy, acceptance scope and draft notes. Checked relative Markdown file targets. | Reconcile version, notices, actual digest and target when chosen. |
| Rollback | Verified retirement and reinstall with the same archive. [Recovery drill](resilience.md) restored synthetic data. | No real upgrade or cross-version downgrade tested. Stop the service, preserve the external catalog and settings, verify the matching kit and retire the installation. Restore only a separately verified compatible build and backup with owner permission. |
| Distribution | No third-party Python packages declared. Static imports are project or standard library. The host supplies Python, SQLite and browser. | No license or notice file in this build. Provenance review and owner choice remain open. |

## Options reviewed in iteration 067

The following options are for discussion. None has been applied.

| Goal | Option | Consequences |
| --- | --- | --- |
| Defer reuse rights | Retain the current position | Default copyright rules apply. A public GitHub repository still permits viewing and forking under GitHub terms. [GitHub guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) |
| Broad reuse with short terms | MIT | Allows modification, redistribution and commercial use. Retain the copyright and permission notices in copies or substantial portions. [MIT text](https://opensource.org/license/mit) |
| Broad reuse with express patent terms | Apache-2.0 | Includes a defined contributor patent grant and termination conditions. Provide the license, mark changed files, preserve relevant notices and carry forward applicable NOTICE attributions. [Apache sections 3 and 4](https://www.apache.org/licenses/LICENSE-2.0) |

If broad reuse with minimal administration is the goal, prefer MIT. If express
patent terms matter, consider Apache-2.0. If the intent is to restrict commercial
reuse, defer both options. Confirm rights to license contributions, the public
rights-holder designation and coverage of code, documentation and fixtures.
A package inventory alone cannot establish ownership. No personal identity
is inferred from Git metadata.

## Only if distribution is reconsidered

1. Obtain the owner's explicit licensing decision. Review any exceptions
   and third-party material. For a licensed distribution include the chosen
   text and applicable notices in the repository **and** the distributed kit.
   The [builder](../distribution/build.py) selects files explicitly. A root
   license alone will not enter the archive. Review lock and installer changes.
2. Agree on version, target and distribution channel. Rebuild a versioned
   artifact on the reviewed commit. Repeat privacy, security, installation,
   smoke and rollback checks on the final bytes. Record the new digest and
   any unsupported targets. Changing license files can change the digest.
3. Present the exact commit, artifact, notes and results to the owner.
   Obtain separate authorization before tagging or publishing. A license
   choice or documentation merge grants neither. Keep #48 and R7 open.
   Follow [delivery conventions](../CONTRIBUTING.md) and the
   [Definition of Done](definition-of-done.md).
