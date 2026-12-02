"""Synthetic network and invoices. Every name, place, licence and code here is invented.

A company with four branches receives all supplier e-invoices under one tax ID. The provider drops each invoice
into a branch inbox chosen by the sender, and senders often choose the wrong one. Each sender below models a
behaviour seen in production, including the traps that make naive routing move invoices to the wrong branch.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, replace
from datetime import date, timedelta

COMPANY = "Brightway"
# Senders print the registered head-office address whatever the branch. It sits on North's street, so read
# naively it would send everything to North: the engine treats it as no evidence at all.
HQ_ADDRESS = "Head Office, 1 Mill Lane, Arden"

BRANCHES = {
    "north": {"name": "North", "town": "Arden", "places": ["mill lane", "arden ring road"], "licence": "40101"},
    "east": {"name": "East", "town": "Bellmoor", "places": ["quarry road", "bellmoor junction"], "licence": "40202"},
    "south": {"name": "South", "town": "Corrin", "places": ["salt street", "corrin harbour"], "licence": "40303"},
    "west": {"name": "West", "town": "Dunmere", "places": ["old forge", "dunmere bypass"], "licence": "40404"},
}
INBOX = {b: f"INBOX-{b[0].upper()}" for b in BRANCHES}


@dataclass(frozen=True)
class Invoice:
    id: str
    date: str
    sender: str
    sender_town: str
    category: str          # fuel | utility | telecom | local | supplies
    inbox: str             # where the provider dropped it
    buyer_address: str
    delivery_address: str
    notes: str
    truth: str | None = None  # the branch it really belongs to; the engine never reads this


def place(branch, rng):
    return rng.choice(BRANCHES[branch]["places"]).title()


def other(branch, rng):
    return rng.choice([b for b in BRANCHES if b != branch])


# Each sender: (name, town, category, weight, maker(rng, truth) -> fields). The maker decides what is printed.
def _westline(rng, t):
    # National fuel distributor: always prints the station's dealer licence (certain evidence). Its delivery
    # address is often the customer's site at another branch: a trap for address-based routing.
    delivery = f"Site: {place(other(t, rng) if rng.random() < 0.35 else t, rng)}"
    return {"notes": f"Diesel 18,000 L. EPDK licence no: BAY/{BRANCHES[t]['licence']}", "delivery_address": delivery}


def _bright(rng, t):
    # Utility billed from a regional office in another town; each branch has its own meter numbers.
    meter = f"M-{list(BRANCHES).index(t)}{rng.choice('12')}"
    delivery = f"Installation: {place(t, rng)}" if rng.random() < 0.6 else ""
    return {"notes": f"Electricity, meter no {meter}", "delivery_address": delivery}


def _telecom(rng, t):
    # One company-wide account number on every invoice (must not be learned as a branch code) plus a line per branch.
    line = f"L-{list(BRANCHES).index(t)}{rng.choice('12')}"
    delivery = f"Service address: {place(t, rng)}" if rng.random() < 0.6 else ""
    return {"notes": f"Account no C-1000, line no {line}", "delivery_address": delivery}


def _corrin_tyres(rng, t):
    return {"notes": "Tyre change, 4 pcs", "delivery_address": ""}


def _dunmere_logistics(rng, t):
    # Based in Dunmere (West) but works only for East: the sender's own town is a trap here.
    notes = f"Haulage for {COMPANY} {BRANCHES[t]['name']}" if rng.random() < 0.6 else "Haulage, monthly"
    return {"notes": notes, "delivery_address": ""}


def _harbor(rng, t):
    return {"notes": f"Shop stock for {COMPANY} {BRANCHES[t]['name']}", "delivery_address": ""}


def _lakeside(rng, t):
    # Prints a dealer licence that is not ours (a former dealer's): nothing may be inferred from it.
    return {"notes": "Fuel oil. EPDK licence no: BAY/49999", "delivery_address": ""}


def _paper(rng, t):
    return {"notes": "Office paper and toner", "delivery_address": ""}


SENDERS = [
    ("Westline Fuel", "Arden", "fuel", 25, _westline, None, 0.30),
    ("Bright Utilities", "Bellmoor", "utility", 12, _bright, None, 0.25),
    ("Nationwide Telecom", "Arden", "telecom", 12, _telecom, None, 0.25),
    ("Corrin Tyres", "Corrin", "local", 10, _corrin_tyres, "south", 0.30),
    ("Dunmere Logistics", "Dunmere", "local", 12, _dunmere_logistics, "east", 0.30),
    ("Harbor Supplies", "Corrin", "supplies", 12, _harbor, "south", 0.30),
    ("Lakeside Fuel", "Arden", "fuel", 4, _lakeside, "north", 0.50),
    ("Paper & Pen Co.", "Kelby", "supplies", 13, _paper, None, 0.0),  # no evidence at all; always lands right
]


def invoice(rng, n, day):
    name, town, category, _, maker, fixed, wrong_rate = rng.choices(SENDERS, weights=[s[3] for s in SENDERS])[0]
    truth = fixed or rng.choice(list(BRANCHES))
    inbox_branch = other(truth, rng) if rng.random() < wrong_rate else truth
    fields = {"notes": "", "delivery_address": "", **maker(rng, truth)}
    return Invoice(id=f"INV{n:05d}", date=day.isoformat(), sender=name, sender_town=town, category=category,
                   inbox=INBOX[inbox_branch], buyer_address=HQ_ADDRESS, truth=truth, **fields)


def generate(seed=7, history_months=8, batches=4, history_per_month=70, batch_size=50):
    """-> (history, [batch, ...]). History precedes the batches in time."""
    rng = random.Random(seed)
    start, n, history, out = date(2026, 1, 1), 0, [], []
    for m in range(history_months):
        for _ in range(history_per_month):
            n += 1
            history.append(invoice(rng, n, start + timedelta(days=30 * m + rng.randrange(28))))
    for b in range(batches):
        batch = []
        for _ in range(batch_size):
            n += 1
            batch.append(invoice(rng, n, start + timedelta(days=30 * history_months + 7 * b + rng.randrange(7))))
        out.append(batch)
    return history, out


def without_truth(invoices):
    return [replace(i, truth=None) for i in invoices]
