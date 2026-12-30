"""Workshop 5. All contract rates are integer Kbit/s, in ambulance, festival order."""

import math
import time

OWNERS = ("ambulance", "festival")
RATES = ("ambulance_kbps", "festival_kbps")
MINIMUM = (5000, 1000)
REQUEST = (6000, 6000)
BUDGET = 7200  # Keeps 800 Kbit/s of the 8 Mbit/s lab limit for overhead and variation.
MAX_AGE = 180
MAX_ROUNDS = 3


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fresh(s):
    return 0 <= time.time() - s["captured_at"] <= MAX_AGE


def eligible(s):
    if not fresh(s):
        return "REMEASURE"
    if sum(s["minimum"]) > BUDGET or any(
            low > high for low, high in zip(s["minimum"], s["request"], strict=True)):
        return "INFEASIBLE"
    if sum(s["request"]) <= BUDGET:
        return "NO_CONFLICT"
    if not s["ran_ready"] or s["shared_drops"] <= 0:
        return "REMEASURE"
    return "NEGOTIATE"


class OfferError(ValueError):
    """A well-formed numeric pair failed a negotiation rule."""

    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def check_offer(offer, s, offered):
    """Validate a proposed or countered pair against the limits and earlier offers."""
    require(type(offer) is dict and offer.keys() == set(RATES), "Invalid offer fields")
    rates = [offer[key] for key in RATES]
    require(all(type(rate) is int for rate in rates), "Rates must be integer Kbit/s")
    if not all(low <= rate <= high
               for low, rate, high in zip(s["minimum"], rates, s["request"], strict=True)):
        raise OfferError("outside_limits", "Rate outside owner limits")
    if sum(rates) > BUDGET:
        raise OfferError("over_budget", "Offer exceeds the budget")
    if offer in offered:
        raise OfferError("repeated_offer", "Offer repeats an earlier one")
    return rates


def agreement(s, response):
    """Recheck every round locally. A previous vote cannot authorize another offer."""
    require(type(response) is dict
            and response.keys() == {"snapshot", "ran", "core", "rounds"}
            and response["snapshot"] == s, "Snapshot mismatch")
    require(response["ran"] in ("READY", "HOLD") and response["core"] in ("CONTENDED", "HOLD"),
            "Invalid domain advice")
    rounds = response["rounds"]
    require(type(rounds) is list and len(rounds) <= MAX_ROUNDS, "Invalid round count")
    if response["ran"] != "READY" or response["core"] != "CONTENDED":
        require(not rounds, "Unexpected offer after domain veto")
        return "ESCALATED", None
    require(bool(rounds), "Missing negotiation")
    offered = []
    for number, row in enumerate(rounds, 1):
        require(type(row) is dict and row.keys() == {"offer", *OWNERS},
                "Unexpected negotiation fields")
        rates = check_offer(row["offer"], s, offered)
        offered.append(row["offer"])
        votes = [row[owner] for owner in OWNERS]
        for vote in votes:
            if vote not in ("ACCEPT", "REJECT"):
                check_offer(vote, s, offered)  # A counteroffer must be a new, valid pair.
        if votes == ["ACCEPT", "ACCEPT"]:
            require(number == len(rounds), "A closed negotiation cannot continue")
            if not fresh(s):
                return "REMEASURE", None
            return "AGREED", {
                "agreement_id": s["snapshot_id"], "status": "AGREED",
                "rounds": number, "offer": dict(row["offer"]), "accepted_by": list(OWNERS),
                "services": {owner: {"minimum_mbps": floor / 1000,
                                     "offered_mbps": rate / 1000}
                             for owner, floor, rate in zip(OWNERS, s["minimum"], rates)}}
        if "REJECT" in votes:
            require(number == len(rounds), "A veto closes negotiation")
    return "ESCALATED", None


def met(measurement, floors):
    for owner, floor in zip(OWNERS, floors):
        sample = measurement[owner]
        for key in ("mbps", "loss_pct", "jitter_ms"):
            x = sample[key]
            require(type(x) in (int, float) and math.isfinite(x) and x >= 0,
                    f"Invalid {owner} {key}")
        require(sample["loss_pct"] <= 100, "Invalid loss")
    return measurement["ran_ready"] and all(
        measurement[owner]["mbps"] * 1000 >= floor and measurement[owner]["loss_pct"] <= 1
        for owner, floor in zip(OWNERS, floors))
