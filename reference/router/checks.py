"""Silent-error checks: after a move, the provider's own inbox listing is the only proof that it happened.

A transfer step can report success and be wrong, or time out after it already worked. So every run re-reads the
listing and compares it with the move log. A move is only checked against a listing taken after it; earlier
listings cannot show it yet.

Findings (each one goes to the supervisor and, if it matters, to a person):
  duplicate_move          the same move logged as done twice
  move_not_confirmed      logged as done, but the invoice is still in the source inbox
  unexpected_location     neither source nor target: someone moved it by hand. From now on it belongs where it is.
  decision_changed        the engine now routes a moved invoice elsewhere (a rule or decision changed later)
  gave_up                 failed MAX_ATTEMPTS times; a person has to look
"""
from __future__ import annotations

from dataclasses import dataclass, field

MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class Move:
    time: str
    id: str
    source: str
    target: str
    result: str  # MOVED | ERROR


@dataclass
class Review:
    confirmed: list = field(default_factory=list)
    findings: list = field(default_factory=list)   # (kind, id, detail)
    manual: dict = field(default_factory=dict)     # id -> inbox a person chose; respected from now on
    retry: set = field(default_factory=set)        # failed moves still worth another attempt


def review(log, listing, listed_at, verdicts):
    """log: [Move]; listing: id -> branch now (from the provider); verdicts: id -> engine.Verdict for this run."""
    r, done, failures = Review(), {}, {}
    for m in log:
        if m.result == "MOVED":
            if m.id in done and (done[m.id].source, done[m.id].target) == (m.source, m.target):
                r.findings.append(("duplicate_move", m.id, f"logged at {done[m.id].time} and {m.time}"))
            done[m.id] = m
        else:
            failures.setdefault(m.id, []).append(m)
    for inv, m in done.items():
        if m.time >= listed_at:
            continue  # the listing predates the move
        now, v = listing.get(inv), verdicts.get(inv)
        if now == m.source:
            r.findings.append(("move_not_confirmed", inv, f"moved {m.source} -> {m.target} at {m.time}, still in {m.source}"))
        elif now != m.target:
            r.manual[inv] = now
            r.findings.append(("unexpected_location", inv, f"moved to {m.target}, now in {now}: treated as a manual move"))
        elif v and v.outcome == "WRONG_INBOX":
            r.findings.append(("decision_changed", inv, f"moved to {m.target}; the engine now says {v.target}"))
        else:
            r.confirmed.append(inv)
    for inv, fails in failures.items():
        if inv in done:
            continue
        last = fails[-1]
        if last.time < listed_at and listing.get(inv) == last.target:
            r.confirmed.append(inv)  # timed out after the provider had already done it
        elif len(fails) >= MAX_ATTEMPTS:
            r.findings.append(("gave_up", inv, f"{len(fails)} failed attempts {last.source} -> {last.target}"))
        else:
            r.retry.add(inv)
    return r
