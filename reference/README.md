**English** | [Türkçe](README.tr.md)

# Reference implementation

A small, runnable version of the routing engine and its checks, written from scratch on synthetic data. Every name, place, licence number and code is made up. It uses only the standard library, plus `pytest` for the tests.

```
python -m router.evaluate     # eight simulated weeks, compared with a naive approach
python -m router.dashboard    # writes out/dashboard.html
python -m pytest -q
```

## What's inside

| Module | What it does |
|---|---|
| `synth.py` | A company with four branches and eight senders whose habits come from production, traps included: a distributor that writes the customer's site as the delivery address, a utility that bills from another town, an account number shared by every branch, a haulier that works for a branch far from its own town, a dealer licence that isn't ours, and a head-office address on one branch's street |
| `engine.py` | Evidence levels, conflicts, learning which clues mislead for each sender, branch codes, the team's answers as labels, and trust per sender, counted separately for moves and for "leave it" |
| `checks.py` | The checks after a move: not confirmed, logged twice, moved by hand, rules changed since, timed out after it worked, given up |
| `gate.py` | The release gate (tests, plus a replay that must show no change in decisions unless a person approves; transfer code always needs approval) and automatic rollback |
| `dashboard.py` | The read-only page for the accounting team: what's waiting for them, what moved on its own, which rules apply |
| `evaluate.py` | A week-by-week simulation in which a simulated team answers every question, with a naive approach alongside for comparison |

## Results

```
       week     invoices         auto   wrong_auto        asked         left       missed  naive_moves  naive_wrong
          1           50            6            0           13           31            0           29           21
          2           50            8            0           14           28            0           28           17
          3           50           10            0            6           34            0           32           27
          4           50            9            0            6           35            0           25           15
          5           50            8            0            5           37            0           21           16
          6           50           11            0            6           33            0           23           15
          7           50           17            0            2           31            0           24           17
          8           50           12            0            1           37            0           28           20
      total          400           81            0           53          266            0          210          148

Engine: 81 automatic moves, 0 wrong; 0 misrouted invoices left without a question; 53 questions.
Naive router: 210 moves, 148 of them to the wrong branch.
30 seeds x 8 weeks: 0 silent errors; questions per week 13.3 in weeks 1-2 -> 3.4 in weeks 7-8.
```

- **wrong_auto** is an invoice moved without asking, to the wrong branch. **missed** is an invoice left in the wrong mailbox without a question. Both are silent errors, and `evaluate` fails if either is above zero.
- The **naive** approach moves an invoice to the first branch it mentions anywhere. It sounds reasonable, but every trap above fools it.
- Questions drop as the team's answers turn into trust and rules. They never reach zero, because an invoice with a licence that isn't ours is always asked about. That's intended.

## Limits

- The traps were written by me, so this shows that the mechanisms work, not how accurate the engine is on real invoices. Real figures are in the [production log](../docs/PRODUCTION_LOG.md).
- The simulated team never makes a mistake. A real one does, which is one reason a single correction resets trust.
- In production a version is a git commit, replayed in a separate worktree against copies of the databases. Here it's a `Settings` value. The gate works the same way.
- The transfer step isn't included. It's the only part that acts on the outside world, and this repository doesn't describe how it works.

## Do the tests catch anything?

To check, I broke each safeguard on purpose in a copy of the code and ran the tests: a single trust count for both kinds of answer, no per-sender check of clues, weaker disagreeing evidence ignored, the unknown-licence guard removed, the head-office address treated as evidence, a gate that ignores changed decisions, a gate that ignores the transfer code, a move checked against a listing taken before it, and no HTML escaping. The tests failed in all nine cases.
