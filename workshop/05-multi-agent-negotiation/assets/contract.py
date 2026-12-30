"""Workshop 5. All contract rates are integer Kbit/s, in ambulance, festival order."""

import math
import time

OWNERS = ("ambulance", "festival")
AUTHORIZED = {"ambulance": ("A", "C"), "festival": ("B", "C")}
MINIMUM = (5000, 1000)
REQUEST = (6000, 6000)
BUDGET = 7200
MAX_AGE = 180
MAX_ROUNDS = 3


def require(ok, message):
    if not ok:
        raise ValueError(message)


def offers(minimum=MINIMUM):
    """Keep 800 Kbit/s of the 8 Mbit/s lab budget for overhead and variation."""
    return {letter: [rate, BUDGET - rate]
            for letter, rate in zip("ABC", (6000, 5200, 5600))
            if all(floor <= value <= want for floor, value, want in
                   zip(minimum, (rate, BUDGET - rate), REQUEST))}


def fresh(s):
    return 0 <= time.time() - s["captured_at"] <= MAX_AGE


def eligible(s):
    if not fresh(s):
        return "REMEASURE"
    if sum(s["minimum"]) > BUDGET or not s["offers"]:
        return "INFEASIBLE"
    if sum(s["request"]) <= BUDGET:
        return "NO_CONFLICT"
    if not s["ran_ready"] or s["shared_drops"] <= 0:
        return "REMEASURE"
    return "NEGOTIATE"


def agreement(s, response):
    """Recheck every round locally. A previous vote cannot authorize another offer."""
    require(response.keys() == {"snapshot", "ran", "core", "rounds"}
            and response["snapshot"] == s, "Snapshot mismatch")
    require(response["ran"] in ("READY", "HOLD") and response["core"] in ("CONTENDED", "HOLD"),
            "Invalid domain advice")
    rounds = response["rounds"]
    require(type(rounds) is list and len(rounds) <= MAX_ROUNDS, "Invalid round count")
    if response["ran"] != "READY" or response["core"] != "CONTENDED":
        require(not rounds, "Unexpected offer after domain veto")
        return "ESCALATED", None
    require(bool(rounds), "Missing negotiation")
    used = set()
    for number, row in enumerate(rounds, 1):
        require(row.keys() == {"offer", *OWNERS}, "Unexpected negotiation fields")
        key = row["offer"]
        require(key in s["offers"] and key not in used, "Unknown or repeated offer")
        used.add(key)
        votes = [row[owner] for owner in OWNERS]
        for owner, vote in zip(OWNERS, votes):
            if vote == "REJECT":
                continue
            target = key
            if vote != "ACCEPT":
                require(isinstance(vote, str) and vote.startswith("COUNTER_"),
                        "Invalid vote")
                target = vote.removeprefix("COUNTER_")
                require(target in s["offers"] and target not in used, "Invalid counteroffer")
            require(target in AUTHORIZED[owner], f"{owner} cannot authorize offer {target}")
        if votes == ["ACCEPT", "ACCEPT"]:
            require(number == len(rounds), "A closed negotiation cannot continue")
            rates = s["offers"][key]
            require(rates == offers()[key] and sum(rates) <= BUDGET and
                    all(type(r) is int and m <= r <= cap
                        for r, m, cap in zip(rates, s["minimum"], REQUEST)), "Outside policy")
            if not fresh(s):
                return "REMEASURE", None
            return "AGREED", {
                "agreement_id": s["snapshot_id"], "status": "AGREED",
                "rounds": number, "offer": key, "accepted_by": list(OWNERS),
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
