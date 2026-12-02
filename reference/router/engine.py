"""Evidence-based routing: which branch does an incoming invoice belong to, and is it safe to move it unasked?

Three steps, the same as in production:
  direct_evidence()  what the invoice itself says: (branch, level, kind, detail) tuples
  learn()            what history says: per-sender unreliable evidence kinds, branch-specific codes, sender history.
                     The accounting team's decisions are the most trusted labels.
  route()            one invoice -> target branch, confidence, action, reason

Levels: CERTAIN > STRONG > MEDIUM. The verdict comes from the highest level only; two branches at that level is a
conflict, and a conflict is asked, never guessed. Only CERTAIN evidence, or STRONG evidence from a sender the team
has confirmed often enough, moves an invoice without asking.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import NamedTuple

from .synth import BRANCHES, COMPANY, HQ_ADDRESS, INBOX

LEVEL = {"CERTAIN": 3, "STRONG": 2, "MEDIUM": 1}
DERIVED = ("code", "sender_history")
NO_TOWN_EVIDENCE = ("fuel", "utility", "telecom")  # national or regional billers: their own town says nothing
BRANCH_OF_INBOX = {v: k for k, v in INBOX.items()}
LICENCE = {b["licence"]: k for k, b in BRANCHES.items()}
LICENCE_RE = re.compile(r"licence no:\s*bay/(\d{5})")
CODE_RE = re.compile(r"\b(?:meter|line|account) no ([A-Z]-\d+)", re.I)


class Evidence(NamedTuple):
    branch: str
    level: str
    kind: str
    detail: str


@dataclass(frozen=True)
class Rule:
    """A rule the accounting team gave: this sender's invoices always belong to this branch."""
    sender: str
    branch: str
    source: str


@dataclass(frozen=True)
class Decision:
    """The team's answer for one invoice: a branch, or 'stay'. engine_said is what the engine suggested."""
    choice: str
    engine_said: str
    sender: str


@dataclass(frozen=True)
class Settings:
    """Everything that changes a decision. In this reference a 'version' of the engine is a Settings value."""
    rules: tuple[Rule, ...] = ()
    unreliable_rate: float = 0.10   # a kind that contradicts a sender's gold labels more often is ignored for it
    min_coverage: float = 0.5       # a code or history spreads only if at least half its invoices are labelled
    history_min: int = 3
    trust_after: int = 5            # confirmations with no correction before a sender's STRONG evidence moves alone


def norm(s):
    return (s or "").lower()


def places_in(text):
    return {b for b, d in BRANCHES.items() if any(p in text for p in d["places"])}


def direct_evidence(inv, rules):
    """-> (evidence, unknown licences, codes). Reads only what is printed on the invoice, plus the team's rules."""
    ev, unknown = [], set()
    notes = norm(inv.notes)
    for no in LICENCE_RE.findall(notes):
        if no in LICENCE:
            ev.append(Evidence(LICENCE[no], "CERTAIN", "licence", f"dealer licence {no}"))
        else:
            unknown.add(no)
    for kind, value in (("delivery_place", inv.delivery_address), ("buyer_place", inv.buyer_address)):
        if value and value != HQ_ADDRESS:
            ev += [Evidence(b, "STRONG", kind, value) for b in places_in(norm(value))]
    for b, d in BRANCHES.items():
        if f"{COMPANY} {d['name']}".lower() in notes:
            ev.append(Evidence(b, "STRONG", "branch_name", f"'{COMPANY} {d['name']}' in notes"))
    town = next((b for b, d in BRANCHES.items() if d["town"] == inv.sender_town), None)
    if town and inv.category not in NO_TOWN_EVIDENCE:
        ev.append(Evidence(town, "MEDIUM", "sender_town", inv.sender_town))
    ev += [Evidence(r.branch, "CERTAIN", "rule", f"{r.sender} -> always {r.branch} ({r.source})")
           for r in rules if r.sender == inv.sender]
    return list({(e.branch, e.kind): e for e in ev}.values()), unknown, set(CODE_RE.findall(inv.notes))


def decide(ev):
    """-> (branch | 'CONFLICT' | None, level, branches below the top level)"""
    if not ev:
        return None, None, []
    top = max(LEVEL[e.level] for e in ev)
    level = next(k for k, v in LEVEL.items() if v == top)
    at_top = sorted({e.branch for e in ev if LEVEL[e.level] == top})
    if len(at_top) > 1:
        return "CONFLICT", level, at_top
    return at_top[0], level, sorted({e.branch for e in ev} - set(at_top))


def strong_label(ev):
    branch, level, _ = decide([e for e in ev if e.kind not in DERIVED])
    return branch if branch not in (None, "CONFLICT") and LEVEL[level] >= 2 else None


@dataclass
class Knowledge:
    unreliable: dict = field(default_factory=dict)  # (sender, kind) -> [agree, contradict]
    codes: dict = field(default_factory=lambda: defaultdict(lambda: {"branches": Counter(), "total": 0}))
    senders: dict = field(default_factory=lambda: defaultdict(lambda: {"branches": Counter(), "total": 0}))

    def usable(self, sender, ev):
        return [e for e in ev if (sender, e.kind) not in self.unreliable]


def learn(history, decisions, s: Settings):
    k, direct = Knowledge(), {i.id: direct_evidence(i, s.rules) for i in history}
    # 1. Per-sender reliability, measured against gold labels: a dealer licence measures every kind; without one, a
    #    STRONG direct label measures only MEDIUM kinds (a STRONG kind would be grading itself).
    tally = defaultdict(lambda: [0, 0])
    for inv in history:
        ev = direct[inv.id][0]
        lic = {e.branch for e in ev if e.kind == "licence"}
        gold, measured = (next(iter(lic)), "all") if len(lic) == 1 else (None, None) if lic else (strong_label(ev), "medium")
        for e in ev if gold else ():
            if e.kind != "licence" and (measured == "all" or e.level == "MEDIUM"):
                tally[(inv.sender, e.kind)][e.branch != gold] += 1
    k.unreliable = {key: v for key, v in tally.items() if v[1] >= 2 and v[1] / sum(v) > s.unreliable_rate}
    # 2. Labels: the team's decision first, otherwise a strong label from evidence that survived step 1.
    for inv in history:
        ev, _, codes = direct[inv.id]
        d = decisions.get(inv.id)
        label = (BRANCH_OF_INBOX[inv.inbox] if d.choice == "stay" else d.choice) if d else strong_label(k.usable(inv.sender, ev))
        for key, table in [((inv.sender, c), k.codes) for c in codes] + [(inv.sender, k.senders)]:
            table[key]["total"] += 1
            if label:
                table[key]["branches"][label] += 1
    return k


def derived_evidence(inv, codes, unknown, has_our_licence, k, s):
    if unknown and not has_our_licence:
        return []  # a dealer licence that is not ours: an unknown site, infer nothing
    out = []
    for c in codes:
        d = k.codes.get((inv.sender, c))
        if d and len(d["branches"]) == 1 and sum(d["branches"].values()) / d["total"] >= s.min_coverage:
            b, n = next(iter(d["branches"].items()))
            out.append(Evidence(b, "STRONG" if n >= 2 else "MEDIUM", "code", f"{c}: {n} labelled invoices, all {b}"))
    d = k.senders.get(inv.sender)
    if d and len(d["branches"]) == 1:
        b, n = next(iter(d["branches"].items()))
        if n >= s.history_min and n / d["total"] >= s.min_coverage:
            out.append(Evidence(b, "MEDIUM", "sender_history", f"{n} labelled invoices, all {b}"))
    return out


class Trust:
    """Per sender and per kind of answer: how often the team confirmed the engine, and whether it ever corrected it.

    'move' trust (confirmed move suggestions) lets STRONG evidence move alone. 'stay' trust (confirmed 'leave it
    where it is' on invoices with no evidence) lets such invoices stop being asked. The two are kept apart: a sender
    whose moves were always right has proved nothing about invoices that carry no evidence at all.
    """

    def __init__(self, decisions, s: Settings):
        self.agree, self.corrected, self.need = Counter(), Counter(), s.trust_after
        for d in decisions.values():
            if not d.engine_said:  # a conflict had no suggestion: nothing to confirm or correct
                continue
            kind = "stay" if d.engine_said == "stay" else "move"
            (self.agree if d.choice == d.engine_said else self.corrected)[(d.sender, kind)] += 1
            if d.choice != d.engine_said:
                self.corrected[(d.sender, "stay" if kind == "move" else "move")] += 1  # any correction costs both

    def trusted(self, sender, kind):
        return self.corrected[(sender, kind)] == 0 and self.agree[(sender, kind)] >= self.need

    def status(self, sender):
        return ", ".join(f"{k} {'trusted' if self.trusted(sender, k) else f'{self.agree[(sender, k)]}/{self.need}'}"
                         + (f" ({self.corrected[(sender, k)]} corrected)" if self.corrected[(sender, k)] else "")
                         for k in ("move", "stay"))


@dataclass(frozen=True)
class Verdict:
    id: str
    sender: str
    current: str
    target: str | None
    level: str | None
    outcome: str     # RIGHT_INBOX | WRONG_INBOX | NO_EVIDENCE | CONFLICT
    action: str      # LEAVE | AUTO_MOVE | APPROVE (suggest a move) | ASK (branch unknown)
    suggestion: str  # what the engine would answer: a branch, 'stay', or '' when it cannot say
    reason: str
    trust: str


def route(inv, k, trust, decisions, s: Settings):
    ev, unknown, codes = direct_evidence(inv, s.rules)
    ev = k.usable(inv.sender, ev)
    ev += derived_evidence(inv, codes, unknown, any(e.kind == "licence" for e in ev), k, s)
    target, level, lower = decide(ev)
    current = BRANCH_OF_INBOX[inv.inbox]
    reason = "; ".join(f"{e.kind}: {e.detail}" for e in ev if e.level == level) if target != "CONFLICT" else \
        "same-level evidence for " + ", ".join(lower)
    d = decisions.get(inv.id)
    if d:  # the team's decision on this invoice outranks everything the engine inferred
        target, level, lower = (current if d.choice == "stay" else d.choice), "CERTAIN", []
        reason = f"team decision: {d.choice}"
    if target is None:
        outcome = "NO_EVIDENCE"
    elif target == "CONFLICT":
        outcome, target = "CONFLICT", None
    else:
        outcome = "RIGHT_INBOX" if target == current else "WRONG_INBOX"
    if outcome == "RIGHT_INBOX":
        action = "LEAVE"
    elif outcome == "WRONG_INBOX":
        clean = level in ("CERTAIN", "STRONG") and not lower
        action = "AUTO_MOVE" if clean and (level == "CERTAIN" or trust.trusted(inv.sender, "move")) else "APPROVE"
    elif outcome == "NO_EVIDENCE":
        # A sender the team has told to 'stay' often enough, and never otherwise, is no longer asked about.
        action = "LEAVE" if trust.trusted(inv.sender, "stay") else "ASK"
    else:
        action = "ASK"
    suggestion = target if outcome == "WRONG_INBOX" else "stay" if outcome in ("RIGHT_INBOX", "NO_EVIDENCE") else ""
    return Verdict(inv.id, inv.sender, current, target, level, outcome, action, suggestion, reason[:200],
                   trust.status(inv.sender))


def plan(invoices, history, decisions, s: Settings):
    """One scheduled run: learn from history, route every new invoice. No side effects."""
    k, trust = learn(history, decisions, s), Trust(decisions, s)
    return {i.id: route(i, k, trust, decisions, s) for i in invoices}
