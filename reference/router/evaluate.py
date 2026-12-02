"""Run the synthetic weeks end to end and compare with a naive router.

    python -m router.evaluate

Each batch is one week of new invoices. The engine learns from everything before it, moves only what it may move
alone, and puts the rest in front of the (simulated) accounting team, whose answers become labels and trust for
the next week. After week 2 the team adds one rule, as it does in production when the same question keeps coming.

Primary metric: wrong automatic moves. An unnecessary question costs a minute; a wrong move puts an invoice in
another branch's books without anyone looking.
"""
from __future__ import annotations

from collections import Counter

from . import engine, synth
from .engine import Decision, Rule, Settings

INITIAL_RULES = (Rule("Corrin Tyres", "south", "rulebook, day one"),)
RULE_AFTER_WEEK_2 = Rule("Dunmere Logistics", "east", "team, after week 2")


def naive(inv):
    """Move to the first branch the invoice mentions anywhere: address, notes, then the sender's town."""
    text = " ".join([inv.delivery_address, inv.notes, inv.sender_town]).lower()
    for b, d in synth.BRANCHES.items():
        if any(p in text for p in d["places"]) or d["town"].lower() in text or f"{synth.COMPANY} {d['name']}".lower() in text:
            return b
    return None


def simulate(seed=7, weeks=4):
    history, batches = synth.generate(seed=seed, batches=weeks)
    truth = {i.id: i.truth for i in history + [i for b in batches for i in b]}
    settings, decisions, rows, last = Settings(rules=INITIAL_RULES), {}, [], None
    for week, batch in enumerate(batches, 1):
        verdicts = engine.plan(synth.without_truth(batch), synth.without_truth(history), decisions, settings)
        c = Counter(v.action for v in verdicts.values())
        wrong_auto = sum(v.action == "AUTO_MOVE" and v.target != truth[i] for i, v in verdicts.items())
        missed = sum(v.action == "LEAVE" and v.current != truth[i] for i, v in verdicts.items())
        moves = {i: naive(inv) for i, inv in ((i.id, i) for i in batch)}
        naive_moves = {i: b for i, b in moves.items() if b and b != engine.BRANCH_OF_INBOX[next(x.inbox for x in batch if x.id == i)]}
        rows.append({"week": week, "invoices": len(batch), "auto": c["AUTO_MOVE"], "wrong_auto": wrong_auto,
                     "asked": c["APPROVE"] + c["ASK"], "left": c["LEAVE"], "missed": missed,
                     "naive_moves": len(naive_moves), "naive_wrong": sum(b != truth[i] for i, b in naive_moves.items())})
        last = (batch, verdicts, dict(decisions), settings)
        for i, v in verdicts.items():  # the team answers every question with the truth
            if v.action in ("APPROVE", "ASK"):
                t = truth[i]
                decisions[i] = Decision("stay" if t == v.current else t, v.suggestion, v.sender)
        history = history + batch
        if week == 2:
            settings = Settings(rules=settings.rules + (RULE_AFTER_WEEK_2,))
    return rows, last


def robustness(seeds=range(1, 31), weeks=8):
    """Same simulation over many seeds: silent errors in total, average questions in the first and last two weeks."""
    silent, first, last = 0, [], []
    for s in seeds:
        rows, _ = simulate(seed=s, weeks=weeks)
        silent += sum(r["wrong_auto"] + r["missed"] for r in rows)
        first += [r["asked"] for r in rows[:2]]
        last += [r["asked"] for r in rows[-2:]]
    return silent, sum(first) / len(first), sum(last) / len(last)


def main():
    rows, _ = simulate(weeks=8)
    head = ["week", "invoices", "auto", "wrong_auto", "asked", "left", "missed", "naive_moves", "naive_wrong"]
    print("  ".join(f"{h:>11}" for h in head))
    for r in rows:
        print("  ".join(f"{r[h]:>11}" for h in head))
    total = {h: sum(r[h] for r in rows) for h in head[1:]}
    print("  ".join([f"{'total':>11}"] + [f"{total[h]:>11}" for h in head[1:]]))
    print(f"\nEngine: {total['auto']} automatic moves, {total['wrong_auto']} wrong; {total['missed']} misrouted invoices "
          f"left without a question; {total['asked']} questions.")
    print(f"Naive router: {total['naive_moves']} moves, {total['naive_wrong']} of them to the wrong branch.")
    silent, first, last = robustness()
    print(f"30 seeds x 8 weeks: {silent} silent errors; questions per week {first:.1f} in weeks 1-2 -> {last:.1f} in weeks 7-8.")
    assert total["wrong_auto"] == 0 and total["missed"] == 0 and silent == 0, "a silent error got through"


if __name__ == "__main__":
    main()
