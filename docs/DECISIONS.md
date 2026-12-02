**English** | [Türkçe](DECISIONS.tr.md)

# Design decisions

Why the system works the way it does, and what each choice costs. Where a decision can be run in the reference implementation, the function is named in brackets.

## Routing

### 1. Only certain evidence moves an invoice on its own
A wrong move books an invoice to the wrong branch, and nothing later in the process catches it. A question costs the team a minute. So there are three levels of evidence:

- **Certain:** the station's dealer licence number, a rule from the team, or the team's answer for that exact invoice. Moves on its own, as long as nothing weaker points elsewhere.
- **Strong:** a station-specific address, the branch named in the notes, or a code learned from past invoices. Moves on its own only for a sender the team has confirmed five times and never corrected.
- **Medium:** the sender's town or its history. Never moves anything; it only shapes the suggestion.

The cost is more questions in the first weeks. They fall as the team's answers turn into rules and trust. [`engine.route`]

### 2. Conflicts go to a person
If two clues of the same strength point to two branches, one of them is usually misleading, for example a delivery address that's really the customer's site. Only the strongest level counts, and a tie at that level goes to the team with no suggestion. A weaker clue that disagrees doesn't block a suggestion, but it does block an automatic move. [`engine.decide`]

### 3. Clues are judged per sender
The same kind of clue can be reliable for one sender and wrong for another. A national fuel distributor writes the customer's site as the delivery address; a regional utility bills from another town; a haulier based near one branch works only for another.

For each sender, every kind of clue is checked against invoices whose branch is known for sure: by a dealer licence, which can check every kind of clue, or, failing that, by strong evidence, which is only used to check medium clues (it can't check itself). A clue that's wrong more than 10% of the time for a sender is ignored for that sender, and only for that sender. [`engine.learn`]

### 4. Company-wide numbers don't count as branch evidence
Meter numbers and phone lines belong to one branch. An account number may appear on every branch's invoices. A code becomes evidence only if all the known invoices carrying it belong to the same branch and at least half of its invoices are known. Two known examples make it strong; one makes it medium. [`engine.derived_evidence`]

### 5. A licence that isn't ours stops all guessing
Some invoices carry a dealer licence that isn't ours, such as a former dealer's. The sender's history might point somewhere, but the site is unknown. Nothing is inferred; the invoice is asked about. A few invoices are therefore always asked, and that's deliberate. [`engine.derived_evidence`]

### 6. The head-office address isn't evidence
Senders print the registered head-office address whatever the branch, and it happens to be at one of the stations. Taken at face value, it would send everything there. The registered address carries no weight, and neither does the head office's region on its own. [`engine.direct_evidence`]

## People and learning

### 7. Rules come from people
A system that writes its own rules can be wrong with confidence, at scale. Business rules come from the accounting team and are recorded with who gave them and when. The team's answer for a single invoice beats anything the engine worked out. The supervisor can suggest a rule but can't add one. The rulebook grows only as fast as people answer; in the first two weeks it gained 54 rules.

### 8. One correction resets trust
If trust only ever grew, a sender whose habits changed would go unnoticed. A sender earns trust after five confirmations with no corrections, and a single correction resets it. [`engine.Trust`]

### 9. Trust is counted separately for moves and for "leave it"
Confirming a sender's move suggestions says nothing about its invoices that carry no evidence at all. So the two are counted separately. An invoice with no evidence is left where it is without asking only if the team has told the system "leave it" for that sender often enough. A correction resets both counts.

I found this while writing the reference implementation, when an invoice was silently left in the wrong mailbox in the synthetic data. The production system still uses a single count; the fix is pending ([production log](PRODUCTION_LOG.md#found-while-writing-this-case-study)). [`engine.Trust`]

### 10. Nothing is moved retroactively
Earlier months are already closed and their VAT returns filed. Only invoices dated from the go-live month onwards are moved or asked about. The three-year archive is used only for learning, so old misroutings stay where they are.

## Acting on the outside world

### 11. A move counts only when the provider's listing shows it
The transfer can report success and be wrong, or time out after it actually worked. Every run compares the move log with the provider's listing, using only listings taken after the move. Moves that didn't happen, invoices in an unexpected mailbox, moved invoices the rules would now send elsewhere, and repeated failures are all flagged. If someone moved an invoice by hand, it stays where they put it. A moved invoice is moved back at most once, so a rule change can't make it bounce between branches. [`checks.review`]

### 12. The transfer does exactly what a clerk does
There's no integration for moving invoices. The system uses the same transfer function a staff member uses, one invoice at a time, and only after finding exactly one matching invoice in the source mailbox. It doesn't read or change anything else in the provider's system. This works without an integration, but it's the one part that replaying data can't test, which leads to the next decision.

## Changing the system

### 13. Production is a separate copy behind a release gate
An agent that edits and runs code unattended mustn't be able to change how invoices are routed. The scheduled job runs from a separate production copy. A change gets there only if the tests pass and a replay on a copy of the real data shows no difference in decisions. Any difference, and any change to the transfer or login code, needs a person's recorded approval. If a new version crashes, the system switches back to the last version that worked, once, and the rollback is reviewed. So the supervisor can fix a bug at nine in the morning with nobody around, but it can't ship a change in behaviour. [`gate.release`, `gate.Deployment`]

### 14. The job doesn't depend on the supervisor
If the job waited for the reviewer, the reviewer would be one more thing that could stop it, and usage limits do get hit. The job never waits. The supervisor is started only when there's something to look at: findings, errors, a crash, a weekly sample, and in the first two weeks any change in state. A review that fails doesn't count as done. Its notes are kept in files (what it has learned, open issues, approvals it's waiting for), not in a chat session. Five reviews lost to usage limits had no effect on the job.

### 15. The team answers in a spreadsheet, not an app
The team needs to see what's waiting and what has moved, but a web app would be one more thing to run and secure. Each run writes a decision list (an Excel sheet with the suggestion and the reason for each invoice), a run report and a desktop notification. Answers go back through the decision file. The reference implementation adds a read-only page built from the same data; that's the next step for production. [`dashboard`]
