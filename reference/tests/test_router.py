from dataclasses import replace

import pytest

from router import checks, dashboard, engine, evaluate, gate, synth
from router.engine import Decision, Rule, Settings
from router.synth import HQ_ADDRESS, Invoice

S = Settings()


def inv(id="X1", sender="Some Seller", town="Elsewhere", category="supplies", inbox="north", notes="",
        delivery="", buyer=HQ_ADDRESS, truth=None):
    return Invoice(id, "2026-10-01", sender, town, category, synth.INBOX[inbox], buyer, delivery, notes, truth)


def one(invoice, history=(), decisions=None, s=S):
    return engine.plan([invoice], list(history), decisions or {}, s)[invoice.id]


# ── evidence and decision ─────────────────────────────────────────────
def test_our_dealer_licence_is_certain_and_moves_alone():
    v = one(inv(notes="EPDK licence no: BAY/40303"))
    assert (v.outcome, v.target, v.level, v.action) == ("WRONG_INBOX", "south", "CERTAIN", "AUTO_MOVE")


def test_strong_evidence_from_an_unconfirmed_sender_is_suggested_not_moved():
    v = one(inv(delivery="Site: Salt Street"))
    assert (v.target, v.level, v.action) == ("south", "STRONG", "APPROVE")


def test_head_office_address_is_not_evidence():
    v = one(inv(inbox="east", buyer=HQ_ADDRESS))
    assert (v.outcome, v.action) == ("NO_EVIDENCE", "ASK")


def test_same_level_evidence_for_two_branches_is_a_conflict_and_is_asked():
    v = one(inv(delivery="Site: Salt Street", notes="Shop stock for Brightway East"))
    assert (v.outcome, v.action, v.suggestion) == ("CONFLICT", "ASK", "")


def test_lower_level_disagreement_blocks_an_automatic_move():
    v = one(inv(notes="EPDK licence no: BAY/40303", delivery="Site: Quarry Road"))
    assert (v.target, v.action) == ("south", "APPROVE")


def test_a_rule_from_the_team_is_certain():
    v = one(inv(sender="Corrin Tyres"), s=Settings(rules=(Rule("Corrin Tyres", "south", "team"),)))
    assert (v.target, v.level, v.action) == ("south", "CERTAIN", "AUTO_MOVE")


def test_the_teams_decision_outranks_the_engine():
    i = inv(notes="EPDK licence no: BAY/40303")
    v = one(i, decisions={i.id: Decision("stay", "south", i.sender)})
    assert (v.outcome, v.action) == ("RIGHT_INBOX", "LEAVE")


# ── learning ──────────────────────────────────────────────────────────
def test_unknown_dealer_licence_blocks_inference_from_history():
    history = [inv(id=f"H{n}", sender="Lakeside Fuel", category="fuel", inbox="north",
                   notes="EPDK licence no: BAY/49999 Brightway North") for n in range(6)]
    v = one(inv(sender="Lakeside Fuel", category="fuel", inbox="east", notes="EPDK licence no: BAY/49999"), history)
    assert (v.outcome, v.action) == ("NO_EVIDENCE", "ASK")


def test_evidence_kind_that_contradicts_a_senders_licences_is_ignored_for_that_sender():
    history = [inv(id=f"H{n}", sender="Westline Fuel", category="fuel", notes="EPDK licence no: BAY/40101",
                   delivery="Site: Quarry Road" if n % 2 else "Site: Mill Lane") for n in range(10)]
    new = inv(sender="Westline Fuel", category="fuel", inbox="west", notes="EPDK licence no: BAY/40101",
              delivery="Site: Quarry Road")
    assert one(new).action == "APPROVE"            # without history the stray address blocks the move
    assert one(new, history).action == "AUTO_MOVE"  # with history it is known to be noise for this sender


def test_a_branch_code_spreads_but_a_company_wide_code_does_not():
    history = [inv(id=f"H{b}{n}", sender="Nationwide Telecom", category="telecom", inbox=b,
                   notes=f"Account no C-1000, line no L-{i}1", delivery=f"Service address: {synth.BRANCHES[b]['places'][0]}")
               for i, b in enumerate(synth.BRANCHES) for n in range(2)]
    v = one(inv(sender="Nationwide Telecom", category="telecom", inbox="north", notes="Account no C-1000, line no L-21"), history)
    assert (v.target, v.level) == ("south", "STRONG") and "L-21" in v.reason and "C-1000" not in v.reason
    v = one(inv(sender="Nationwide Telecom", category="telecom", inbox="north", notes="Account no C-1000"), history)
    assert v.outcome == "NO_EVIDENCE"


def test_sender_town_is_dropped_for_a_sender_whose_labels_contradict_it():
    history = [inv(id=f"H{n}", sender="Dunmere Logistics", town="Dunmere", category="local", inbox="east",
                   notes="Haulage for Brightway East") for n in range(5)]
    v = one(inv(sender="Dunmere Logistics", town="Dunmere", category="local", inbox="east", notes="Haulage, monthly"), history)
    assert v.target == "east" and "sender_town" not in v.reason


def test_trust_from_confirmed_moves_does_not_silence_invoices_without_evidence():
    # Regression: one trust counter per sender let a sender trusted for its moves have evidence-free invoices
    # left in a wrong inbox without a question.
    decisions = {f"D{n}": Decision("south", "south", "Nationwide Telecom") for n in range(6)}
    v = one(inv(sender="Nationwide Telecom", category="telecom", inbox="west"), decisions=decisions)
    assert (v.outcome, v.action) == ("NO_EVIDENCE", "ASK")
    decisions |= {f"E{n}": Decision("stay", "stay", "Nationwide Telecom") for n in range(5)}
    assert one(inv(sender="Nationwide Telecom", category="telecom", inbox="west"), decisions=decisions).action == "LEAVE"


def test_one_correction_withdraws_trust():
    decisions = {f"D{n}": Decision("south", "south", "Harbor Supplies") for n in range(6)}
    i = inv(sender="Harbor Supplies", notes="Shop stock for Brightway South")
    assert one(i, decisions=decisions).action == "AUTO_MOVE"
    decisions["D9"] = Decision("east", "south", "Harbor Supplies")
    assert one(i, decisions=decisions).action == "APPROVE"


def test_the_engine_never_reads_the_answer():
    history, batches = synth.generate(seed=3, batches=1)
    a = engine.plan(batches[0], history, {}, S)
    b = engine.plan(synth.without_truth(batches[0]), synth.without_truth(history), {}, S)
    assert a == b


# ── silent-error checks after moving ──────────────────────────────────
M = checks.Move


def test_review_findings():
    log = [M("10:00", "A", "north", "south", "MOVED"), M("10:00", "A", "north", "south", "MOVED"),
           M("10:00", "B", "north", "south", "MOVED"),
           M("10:00", "C", "north", "south", "MOVED"),
           M("10:00", "D", "north", "south", "MOVED"),
           M("10:00", "E", "north", "south", "ERROR"),
           M("10:00", "F", "north", "south", "ERROR"), M("11:00", "F", "north", "south", "ERROR"),
           M("12:00", "F", "north", "south", "ERROR"),
           M("10:00", "G", "north", "south", "ERROR"),
           M("14:00", "H", "north", "south", "MOVED")]
    listing = {"A": "south", "B": "north", "C": "east", "D": "south", "E": "south", "F": "north", "G": "north", "H": "north"}
    now = {"D": engine.Verdict("D", "s", "south", "west", "CERTAIN", "WRONG_INBOX", "AUTO_MOVE", "west", "", "")}
    r = checks.review(log, listing, "13:00", now)
    kinds = {(k, i) for k, i, _ in r.findings}
    assert kinds == {("duplicate_move", "A"), ("move_not_confirmed", "B"), ("unexpected_location", "C"),
                     ("decision_changed", "D"), ("gave_up", "F")}
    assert set(r.confirmed) == {"A", "E"}   # E timed out after the provider had already moved it
    assert r.manual == {"C": "east"} and r.retry == {"G"}
    assert "H" not in r.confirmed and not any(i == "H" for _, i, _ in r.findings)  # listing predates the move


# ── release gate and rollback ─────────────────────────────────────────
@pytest.fixture(scope="module")
def snapshot():
    history, batches = synth.generate(seed=5, batches=1)
    return synth.without_truth(batches[0]), synth.without_truth(history), {}


PROD = gate.Candidate("v1", Settings(), True)


def test_gate_blocks_failing_tests(snapshot):
    assert not gate.release(gate.Candidate("v2", Settings(), False), PROD, snapshot, {}).released


def test_gate_releases_a_change_that_decides_nothing_differently(snapshot):
    r = gate.release(gate.Candidate("v2", Settings(history_min=3), True), PROD, snapshot, {})
    assert r.released and not r.diffs


def test_gate_holds_a_change_that_moves_invoices_differently_until_a_person_approves(snapshot):
    new = gate.Candidate("v3", Settings(rules=(Rule("Dunmere Logistics", "east", "team"),)), True)
    held = gate.release(new, PROD, snapshot, {})
    assert not held.released and held.diffs and "needs a person's approval" in held.reason
    assert gate.release(new, PROD, snapshot, {"v3": "team confirmed the rule"}).released


def test_gate_holds_any_change_to_the_transfer_step(snapshot):
    r = gate.release(gate.Candidate("v4", Settings(), True, frozenset({"transfer"})), PROD, snapshot, {})
    assert not r.released and not r.diffs and "replay cannot test it" in r.reason


def test_crash_on_a_new_version_rolls_back_once_and_reruns():
    ran = []

    def job(version):
        ran.append(version)
        if version == "v2":
            raise RuntimeError("boom")

    d = gate.Deployment(production="v2", last_good="v1")
    assert d.run(job) == "v1" and ran == ["v2", "v1"] and d.last_good == "v1" and "rolled back" in d.events[0]


def test_crash_on_the_last_good_version_is_raised_not_hidden():
    d = gate.Deployment(production="v1", last_good="v1")
    with pytest.raises(RuntimeError):
        d.run(lambda v: (_ for _ in ()).throw(RuntimeError("down")))


# ── page and end-to-end ───────────────────────────────────────────────
def test_dashboard_escapes_what_senders_write():
    i = inv(sender="<script>x</script>", delivery="Site: Salt Street")
    page = dashboard.render([i], engine.plan([i], [], {}, S), S, 1)
    assert "<script>x" not in page and "&lt;script&gt;" in page


def test_no_silent_errors_in_the_synthetic_weeks():
    rows, _ = evaluate.simulate(weeks=8)
    assert sum(r["wrong_auto"] + r["missed"] for r in rows) == 0
    assert sum(r["naive_wrong"] for r in rows) > 0
