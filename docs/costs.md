# ACC-020 · Included usage and spending controls

Run `python3 -m scripts.check_costs` in the trusted Codex checkout. This
reads local demo receipts and the existing developer binding, including
the provider's account and limit metadata. No new thread, turn, paid
request or purchase. Keep the output local. A failed check exits with
status 1. Do not retry a task to recover a missing result.

| Report field | Meaning |
| --- | --- |
| token_usage | [Local demo project receipts](usage.md) with coverage. Null if the history cannot be read. |
| included_usage | Permission for ordinary included use at this check only. No reservation. |
| remaining_quota | Unavailable. Neither receipts, percentages nor reset times establish a remaining token count. |
| charges | Unavailable. This tool cannot read invoices or determine a monetary amount. |
| paid_execution | Disabled. No API key, credit purchase, reset purchase or paid fallback is offered. |

## Decision before a model request

The current developer and the automatic endpoint use the same policy.
Require ChatGPT login, a supported personal plan, an explicit provider
grant for ordinary use, explicit negative credit and spend-control flags,
and no indication of an exhausted rate window or individual spending
limit. A reported balance must be zero. If a multi-bucket view is supplied,
the Codex bucket must independently pass the same checks. Missing optional
windows cannot grant permission. The policy deliberately stops on an
unknown spend-control state, including older responses without that flag.

The endpoint checks again before thread creation, before each turn and
before releasing the answer. Changed permission after a turn withholds
the answer. It cannot undo work already performed. Never use a saved
report as authorization. The current policy has no paid execution path.
Any future paid operation requires separate explicit owner approval for
the action and cost and a reviewed implementation. A prompt, provider
field, command option or approval to merge does not enable spending.

## Reproduce

Run `python3 -m unittest discover -s tests -p test_costs.py -v` offline.
The fixtures include missing flags, conflicting views, potential credits,
exhausted windows and revoked access. They verify calls stop before
dispatch or withhold the result after revocation. No account data is
required. A successful live read checks the current instant only.
