**English** | [Türkçe](README.tr.md)

# Invoice Routing Agent

Supplier e-invoices keep landing in the wrong branch's mailbox. This system finds them and moves them to the right branch three times a day, without anyone at the keyboard. When it isn't sure, it asks the accounting team, and their answers become rules it follows from then on. An AI agent reviews each run and can fix the code, but it can't ship a change that would route an invoice differently without a person's approval.

It has been in production since 17 November 2026. It runs on a single office PC today and could move to a server and run 24/7 ([below](#ready-to-run-247-on-a-server)).

> The production code belongs to my employer and contains business data, so it isn't published here. This repository is the case study: the problem, how the system works, the decisions behind it, and its first weeks in production. Business data has been removed and the e-invoice provider isn't named. The code in [`reference/`](reference/) is a small reimplementation written from scratch on synthetic data. It is not the production system.

---

## The problem

A fuel retail group runs its stations under a single tax ID. In Turkish e-invoicing, each branch can have its own receiving mailbox (an *alias*), and **the sender picks which one to deliver to**. Senders often pick the wrong one: a default, whatever they used last time, or the head office.

An invoice in the wrong mailbox gets booked to the wrong branch. Nothing fails, so nobody notices until someone checks each branch's purchases by hand. That check used to happen every month while preparing the VAT return. It caught most of them, but not all: in the three-year archive, even after the monthly check, between 2% and 23% of invoices with clear evidence of their branch were still in the wrong mailbox, depending on the period. Before the check, the share was far higher.

## No integration, so it works like a clerk

An API integration would have made this much simpler, but it wasn't an option here. So the system does what a clerk would do. It reads the same mailbox listings, weighs the same clues, and moves invoices with the **same transfer function a staff member uses**.

That's what makes the approach useful elsewhere: a lot of back-office work is still manual simply because the systems involved have no integration. It also shapes the design. The transfer step is the only part that touches the outside world, it can't be tested by replaying data, and it changes real accounting records. So it's kept as small as possible and has the strictest release rules ([see below](#how-changes-reach-production)).

## How it works

```mermaid
flowchart LR
    A[Scheduled run<br/>3× a day] --> B[Update the invoice archive<br/>read-only]
    B --> C[Re-learn<br/>rules, team decisions, history]
    C --> D{Evidence}
    D -- certain --> E[Move<br/>like a clerk would]
    D -- unclear --> F[Decision list<br/>for the accounting team]
    F -- answers --> C
    E --> G[Next run: check the move<br/>in the provider's listing]
    G --> H[AI supervisor<br/>reviews the run]
    H -- recommendations --> F
```

- **Archive.** On first install the system downloaded every incoming invoice: 13,741 invoices from six branch mailboxes, October 2023 to October 2026. Each run updates the archive to pick up new invoices. Reading the archive never marks an invoice as read.
- **Rules.** It started from a rulebook the accounting team wrote. When the same question keeps coming up, the team's answer becomes a new rule, recorded with who gave it and when.
- **Evidence.** Each invoice is checked for clues about its branch. A station's dealer licence number is *certain*. A station-specific address or the branch's name in the notes is *strong*. The sender's town or its past invoices are *medium*. Only the strongest level counts. If it points to two branches, the invoice goes to the team.
- **Learning.** Every answer the team gives becomes a label for that invoice and history for that sender. The system also learns which clues mislead for a particular sender: a fuel distributor that writes the customer's site as the delivery address, a utility that bills from another town, an account number shared by every branch. Those clues are ignored for that sender only.
- **What moves without asking.** Certain evidence, as long as nothing else points elsewhere. Strong evidence too, but only for a sender whose suggestions the team has confirmed five times without a single correction; one correction resets that. Everything else goes on the team's decision list with a suggestion and the reason for it.
- **Checking the move.** A move counts as done only when the provider's own listing shows it. The next run compares the listing with the move log and flags anything that doesn't add up: a move that didn't happen, an invoice someone moved by hand, or a moved invoice that the rules would now send somewhere else.

[docs/DECISIONS.md](docs/DECISIONS.md) explains the reasoning behind each of these.

This is the page the team would see, from the reference implementation. All names, branches and invoice numbers in it are made up.

![The decision page from the reference implementation](docs/dashboard.png)

## The AI supervisor

After a run, the system can start a coding agent (Claude Code, headless) to review it. It doesn't review every run: in the first two weeks it looked at every change in state; now it's called when there's a finding, a failed transfer, or for a weekly sample.

| It can | It can't |
|---|---|
| read the run report and query the data | move an invoice, or touch the transfer or login code |
| check suspicious moves against the original invoice | decide where an invoice goes; it recommends, the team decides |
| find the cause of an error, fix the code, add a test, commit | add a business rule nobody asked for |
| submit a release to the gate | approve its own release, or change the gate, its permissions or its instructions |
| keep notes for the next review | read credentials or use network tools |

These limits are enforced, not just written in its instructions. The agent runs with an allow-list of commands and paths, and anything else is refused ([`supervisor/permissions.json`](supervisor/permissions.json); the full brief is in [`supervisor/SUPERVISOR.md`](supervisor/SUPERVISOR.md)). More importantly, the scheduled job runs from a separate production copy the agent can't edit, and the only way in is the release gate.

If the agent fails, say it hits a usage limit or times out, the job carries on as normal.

## How changes reach production

Changes are made in a development copy, either by me in a session or by the supervisor. They reach production only through a release step:

1. **Tests.** They have to pass.
2. **Replay.** The new version and the current one both run on a copy of the real data. If any invoice would be handled differently, the release stops and lists the differences. It goes ahead only if a person approves, and the approval is recorded with a reason.
3. **Transfer code.** Any change to the transfer or login code needs approval, because replaying data can't test it.
4. **Rollback.** If a new version crashes, the next run switches back to the last version that worked and runs again. The supervisor reviews what happened.

In the first sixteen days, 29 versions went through the gate. Two failed their tests, eleven would have changed decisions and waited for approval, and one crashed and was rolled back.

## The first sixteen days

| | 17 Nov – 2 Dec 2026 |
|---|---|
| Invoices moved automatically | 194 |
| Moves that turned out to be wrong | 2, both caught by the system's own checks ([details](docs/PRODUCTION_LOG.md#two-wrong-moves)) |
| Failed transfer attempts | 13, mostly provider timeouts; none sent an invoice to the wrong branch |
| Supervisor reviews | 46: 41 completed, 5 stopped by a usage limit; about 3 minutes each |
| Release gate | 29 versions: 2 failed tests, 11 held for approval, 9 approved |
| Automatic rollbacks | 1 |
| Rulebook | 70 rules, 54 of them added from the team's answers during these two weeks |

[docs/PRODUCTION_LOG.md](docs/PRODUCTION_LOG.md) has the full record, including what went wrong. Before go-live I ran a backtest: the system learned only from invoices dated before September 2026 and then handled September's 584 invoices. It moved 24 automatically, suggested 15 for approval and left 545 where they were.

## Ready to run 24/7 on a server

Today it runs on one Windows PC in the office, three times a day, started by Task Scheduler. That's a budget decision, not a technical limit.

Nothing ties it to that machine. It's a set of scripts with one data folder and a git repository, and the supervising agent is a command-line tool. On a server it would:

- **run 24/7**, without depending on an office PC being switched on;
- check for new invoices **every few minutes** instead of three times a day, so a misrouted invoice doesn't sit for hours;
- need no change to the design, only the scheduler moved.

That move hasn't been made yet.

## Not just for invoices

Only two things here are specific to invoices: the rules and the transfer step. The rest of the structure works for many manual back-office jobs:

1. The program runs on a schedule and picks up new work.
2. It judges each item against the rules. If it's sure, it acts; if not, it asks a person.
3. The person's answer becomes a new rule, so it asks less over time.
4. On the next run it checks that every action it took actually happened.
5. An AI agent reviews each run and fixes bugs, but a fix that changes outcomes doesn't go live without a person's approval.

Moving another job onto this structure means rewriting three things: what gets read, what the decision is based on, and where the action happens.

| Job | What's read | What decides | Where it acts |
|---|---|---|---|
| **Invoice routing (this system)** | the branches' e-invoice mailboxes | dealer licence, address, sender history | moves the invoice to the right branch at the e-invoice provider |
| Payment matching | bank transactions | amount, description, the customer's past payments | closes the right invoice in the accounting software |
| Bank reconciliation | bank statement and ledger entries | date, amount, counterparty | lists unmatched items for accounting |
| Document routing | incoming emails and attachments | sender, subject, document type | forwards the document to the right folder or person |

The rows other than invoices are examples; they haven't been built.

What these jobs share is software that can't talk to each other. Without an API or integration, the work usually falls to a person. This structure does what that person does, step by step, and asks them when it isn't sure.

A second, smaller job at the same company already runs on it: a daily stock and pricing check. Fixed rules produce the report, and an AI analyst on top interprets the data. The analyst can't change anything and has to finish within a time limit.

## How it was built

I'm self-taught, and coding agents wrote most of the code, under the method I describe in my [Z-report case study](https://github.com/gurkanuzunpinar/z-report-pipeline#how-it-was-built-ai-native-with-the-same-distrust): whatever an agent produces is a draft until something independent confirms it. Here that applies to the agent running in production too. It proposes; the gate, the replay and a person decide.

| Who | What they decide |
|---|---|
| The accounting team | which branch an invoice belongs to; every business rule comes from them |
| Me | what may happen without a person, what counts as evidence, the risk levels, releases |
| Coding agent, in my sessions | the architecture, worked out with me; code and tests |
| Coding agent, as supervisor | reviews runs, checks moves, proposes fixes; ships only through the gate |

## In numbers

| | |
|---|---|
| Archive | 13,741 invoices, six branch mailboxes, three years |
| Schedule | 3 runs a day, unattended, since 17 Nov 2026 |
| Code | Python, 47 tests, 39 commits |
| Stack | Python · SQLite · Excel (decision list) · pytest · git worktrees · Claude Code (headless) · Windows Task Scheduler |

## In this repository

- [`docs/DECISIONS.md`](docs/DECISIONS.md): the design decisions and their trade-offs
- [`docs/PRODUCTION_LOG.md`](docs/PRODUCTION_LOG.md): the first sixteen days, including the incidents
- [`supervisor/`](supervisor/): the supervisor's brief and permission list, translated and anonymised
- [`reference/`](reference/): a small runnable version on synthetic invoices, with tests run in CI. Over eight simulated weeks it moves 81 invoices on its own and gets none wrong; a naive approach sends 148 to the wrong branch. Questions to the team drop from about 13 a week to 3.

---

Gürkan Uzunpınar · [LinkedIn](https://www.linkedin.com/in/gurkanuzunpinar) · [GitHub](https://github.com/gurkanuzunpinar)
