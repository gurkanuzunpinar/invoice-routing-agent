"""The release gate and automatic rollback: how an unattended agent may change a system that moves invoices.

The scheduled job always runs the *production* version. Anyone (a person or the supervising agent) changes a
*development* version, and it reaches production only through release():

  1. its tests pass,
  2. replayed on a copy of the real data, it makes exactly the same decisions as production, or a person has
     approved the listed differences,
  3. it does not touch the transfer step, which replay cannot exercise, unless a person approved it.

In production a version is a git commit and replay runs it in a separate worktree on copied databases. Here a
version is an engine.Settings value; the gate logic is the same.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import engine

CRITICAL = {"transfer", "login"}  # the only parts that touch the provider; replay cannot test them


@dataclass(frozen=True)
class Candidate:
    version: str
    settings: engine.Settings
    tests_passed: bool
    touched: frozenset = frozenset()


@dataclass(frozen=True)
class GateResult:
    released: bool
    reason: str
    diffs: tuple = ()


def replay(settings, snapshot):
    invoices, history, decisions = snapshot
    return {i: (v.action, v.target) for i, v in engine.plan(invoices, history, decisions, settings).items()}


def release(candidate, production, snapshot, approvals):
    """production: Candidate currently live. approvals: {version: reason} written only by a person."""
    if not candidate.tests_passed:
        return GateResult(False, "tests failed")
    old, new = replay(production.settings, snapshot), replay(candidate.settings, snapshot)
    diffs = tuple(sorted((i, old.get(i), new.get(i)) for i in old.keys() | new.keys() if old.get(i) != new.get(i)))
    approved = candidate.version in approvals
    if candidate.touched & CRITICAL and not approved:
        return GateResult(False, f"touches {', '.join(sorted(candidate.touched & CRITICAL))}: replay cannot test it, "
                                 "needs a person's approval", diffs)
    if diffs and not approved:
        return GateResult(False, f"changes {len(diffs)} invoice decisions: needs a person's approval", diffs)
    return GateResult(True, "approved: " + approvals[candidate.version] if approved else "no decision changed", diffs)


@dataclass
class Deployment:
    """Which version is live, and the last one that completed a run. A crash on a new version rolls back once."""
    production: str
    last_good: str
    events: list = field(default_factory=list)

    def run(self, job):
        """job(version) -> None, raises on crash. Returns the version that completed, or raises."""
        try:
            job(self.production)
        except Exception as e:  # noqa: BLE001 (any crash of the scheduled job)
            if self.production == self.last_good:
                self.events.append(f"{self.production} crashed ({e}); it is the last good version, nothing to roll back to")
                raise
            self.events.append(f"{self.production} crashed ({e}); rolled back to {self.last_good}")
            self.production = self.last_good
            job(self.production)
        self.last_good = self.production
        return self.production
