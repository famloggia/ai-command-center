# ACC-005 · Threat model and privacy baseline

This is the R0 design and a local publication check. Runtime controls below
must be implemented and verified before enabling their respective adapters.

## Data handling

| Class | Examples | Boundary and retention |
| --- | --- | --- |
| Secrets | Provider credentials, cookies, authorization headers, private keys | Use the platform credential store. Pass only to the intended service. Never persist in project records, logs, fixtures or reports. Revoke temporary grants after use. |
| Private | Conversations, commands and arguments, paths, repository names for private work, identities, usage traces, quota, event IDs | Do not capture raw content by default. Keep necessary state outside the checkout in a project-specific owner-only directory (0700, files 0600). No cloud sync. Drop transient buffers at session end. |
| Restricted evidence | Local correlation maps, diagnostic summaries, failed actions | Minimize and keep per project. Delete after review unless the owner approves a retention period. Apply the same restrictions to backups and restore into the same project only. |
| Public | Reviewed source, synthetic examples, public issue references, test counts and decisions | Publish only reviewed fields. Git history can outlive deletion from the current revision. |

## Threats and decisions

| Boundary and threat | Required control | Verification |
| --- | --- | --- |
| Untrusted issue, prompt or tool output requests a command or secret | Treat content as data. Resolve the authorized task, project and operation separately. Reject unknown operations and credential export. | Negative test before enabling dispatch |
| Adapter routes events across projects | Bind project, agent, session and task before storage. Reject mismatches and replay conflicts. Resolve workspace roots and reject path traversal and symlink escapes before file access. | Current contract tests cover record relationships. Filesystem enforcement remains a runtime gate. |
| Local reader or backup exposes diagnostics | Restrict permissions, minimize collection, enforce retention, deny shared stores and require owner approval for external export. | Test permissions and restore isolation before storage rollout |
| Public Git, PR, issue or screenshot leaks private content | Use a non-personal commit identity. Examine staged bytes, commit metadata, all new revisions and every public field. Omit screenshots containing private information. | Local checks below and human review |
| Provider or GitHub grant permits excess actions | Read-only by default. Request only necessary operations for the selected repository. Isolate temporary authorization and revoke it. Do not copy tokens between agents. | Verify identity, destination and operation before writes. Independently confirm revocation. |
| Unexpected cost or destructive action | Stop on missing entitlement or ambiguous scope. Require explicit owner approval for spending, outside-project access, changing permissions, history rewrites and production. Keep live inference disabled. | No automatic retry with higher privilege or paid fallback |

## Redaction and incident handling

Build outgoing summaries from an allowlist of public issue numbers, reviewed
revision references, test names, aggregate counts and decisions. Drop raw
payloads before logging or serialization. Suppress values and paths even on
errors. Do not publish a hash or fragment of a secret. Review messages and
attachments separately because Git checks cannot inspect those surfaces.

On a finding stop publication of the affected change, notify the owner
privately, revoke exposed credentials if authorized and preserve only minimal
local evidence. Recheck after remediation. For historical exposure, separate
containment from removal. Obtain a specific owner decision before changing
published history, account settings or other people's clones. Keep unresolved
findings visible and never waive them silently.

## Reproduce locally

From the repository root with Git and Python 3.9 or later, run:

    python3 -m unittest discover -s tests -v
    python3 scripts/check_privacy.py index
    python3 scripts/check_privacy.py head
    python3 scripts/check_privacy.py history

The index check reads staged objects even if the working file changed.
The head check inspects the current commit message, author, committer,
tracked names and content. Run it at each proposed commit before pushing.
The history check examines commits reachable from local refs and HEAD,
including removed content. Fetch current branches first. Shallow history
is incomplete. The scanner prints only counts and category labels.
Exit 0 means no matching rule, 1 means findings and 2 means no usable result.
Treat both nonzero outcomes as requiring investigation. A clean snapshot
cannot clear a historical finding.

The checks flag common credential shapes, personal email patterns, local
paths, raw telemetry fields, sensitive filenames and unsupported entries.
Only text is eligible for automated review. Binary, LFS pointers, symlinks
and submodules require separate inspection. Pattern matching can miss
free text, unfamiliar formats and encoded data. It cannot certify absence
of all private data. Remote-only refs, unreachable objects, tag annotations,
untracked files and non-Git services are outside the scan. Use manual review
in addition to these checks.

References include [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
and [GitHub commit email settings](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/setting-your-commit-email-address).
