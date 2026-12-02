**English** | [Türkçe](PRODUCTION_LOG.tr.md)

# The first sixteen days in production

17 November to 2 December 2026: three scheduled runs a day, nobody at the keyboard. The figures come from the system's own records (the move log, the supervisor's log, the release log and the event log). Invoice numbers, sender names and branch names are left out.

## In numbers

| | |
|---|---|
| Invoices moved automatically | 194 |
| Moves that turned out to be wrong | 2 (below) |
| Failed transfer attempts | 13 |
| Dry runs (decide but don't move) | 12, at go-live |
| Supervisor reviews | 46: 41 completed, 5 stopped by a usage limit |
| Average review time | about 3 minutes |
| Release gate | 29 versions: 27 passed their tests, 11 would have changed decisions, 9 approvals recorded |
| Automatic rollbacks | 1 |
| Rulebook | 70 rules, 54 added during these two weeks |

## Two wrong moves

**An answer that a later rule overturned.** On the first day the team answered one invoice by hand: move it to branch A, and the system did. The next day the team added a rule: an invoice that mentions a vehicle belongs to that vehicle's branch, which for this one was B. In its next review the supervisor noticed that a moved invoice now contradicted the rules and recommended moving it back. The system moves an invoice back at most once, so a rule change can't make it bounce between branches. It went to B, and the next morning's listing confirmed it.

**A routing mistake on one sender.** The system moved an invoice to branch A on a clue that, for this sender, pointed to the wrong place. A colleague had already moved it to the right branch by hand. The next run found it in neither the source nor the target mailbox, flagged it, and from then on left it where the colleague put it. That became a general rule: an invoice someone moves by hand stays there and isn't asked about again.

Both were caught by the system's own checks within a day. Under the old monthly check, neither would have surfaced until month end.

## Incidents

**Login timed out three mornings in a row.** No invoices moved on those runs; they waited for the next one. The supervisor traced it to the login waiting for the page to go quiet, which it sometimes never did. It committed a retry and a check for a specific element instead, and submitted the release. Because the change touched the login code, the gate held it until I approved it.

**Transfers that timed out after they had worked.** Several "failures" were timeouts after the provider had already accepted the move. Blindly retrying could move an invoice twice, so the transfer step stops unless it finds exactly one matching invoice in the source mailbox, and the next listing settles what actually happened. Most of the 13 failed attempts ended this way.

**A rollback that blamed the wrong thing.** On 21 November a run crashed right after a new release, and the system rolled back to the last working version as designed. The supervisor found the new code wasn't the problem: a malformed line in the team's decision file had crashed the reader, and one decision was lost. Two things changed afterwards. Malformed lines are now skipped with a warning, so the engine falls back on its own verdict instead of crashing, and the team was asked to re-enter the lost decision. A rollback can't tell a bad release from bad input, so every rollback is reviewed rather than taken at face value.

**The supervisor's commands were refused.** For two days the supervisor reported "no action" on things it should have looked into. Its commands didn't match the allow-list, because of a path prefix or two commands chained together, so they were refused, which is what the allow-list is for. The fix went into the brief (one command at a time, in an exact form) and into the log, which now records every refusal, so a refused command can't be mistaken for "nothing to do".

**Usage limits.** Five reviews stopped at the subscription's usage limit. The job ran as normal. A failed review doesn't count as done, so the next run reviews the same state again.

## What the supervisor actually did

Most reviews end with no code change. Their value is in the checking and the notes:

- every automatic move checked against the original invoice, and confirmed in the next listing
- a recommendation and its reason for each invoice waiting for the team, so the morning's questions arrive already looked into
- the causes of recurring warnings, written down so the next review doesn't work them out again
- a handful of fixes, each with a test, each released through the gate

## Found while writing this case study

Writing the reference implementation turned up a gap that the production system still has. Trust is counted once per sender and used for two different things: letting strong evidence move an invoice on its own, and leaving an invoice with no evidence where it is without asking. So a sender whose move suggestions were confirmed five times could have an invoice with no evidence left in the wrong mailbox, unasked. In the synthetic data this happened once in eight weeks. The reference implementation counts the two separately and has a test for it. The fix in production is pending.
