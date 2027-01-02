"""Offline Workshop 7 replay. Python simulates IAM and Cedar decisions."""

import argparse
import json
from pathlib import Path

from controller import BASELINE, execute


CASES = Path(__file__).parent / "fixtures" / "cases.json"
NOW = 1800000000  # Frozen clock for repeatable synthetic snapshots.


class MemoryStore:
    def __init__(self, initial):
        self.rates = initial.copy()
        self.snapshots = {"fresh": NOW - 30, "stale": NOW - 300}

    def captured_at(self, snapshot_id):
        return self.snapshots.get(snapshot_id)

    def profile(self):
        return self.rates.copy()

    def apply(self, rates):
        self.rates = rates.copy()

    def restore(self):
        self.rates = BASELINE.copy()


def permitted(role, action, arguments):
    """Illustrate the workshop allow-list without loading AWS or parsing Cedar."""
    if action in ("get_snapshot", "get_traffic_profile"):
        return role in ("reader", "operator")
    if role != "operator":
        return False
    if action == "restore_traffic_profile":
        return True
    if action == "apply_traffic_profile":
        ambulance = arguments.get("ambulance_kbps")
        festival = arguments.get("festival_kbps")
        return (type(ambulance) is int and 5000 <= ambulance <= 6000
                and type(festival) is int and 1000 <= festival <= 2200)
    return False


def replay(case, mode="ENFORCE"):
    store = MemoryStore(case.get("initial", BASELINE))
    before = store.profile()
    action, arguments = case["action"], case["arguments"]
    if case.get("direct"):
        # The lab's caller roles lack permission to invoke Lambda directly.
        decision = "N/A"
        result = {"status": "DENIED", "reason": "IAM"}
    else:
        decision = "ALLOW" if permitted(case["role"], action, arguments) else "DENY"
        if decision == "DENY" and mode != "LOG_ONLY":
            result = {"status": "DENIED", "reason": "GATEWAY"}
        else:
            result = execute(store, action, arguments, clock=lambda: NOW)
    return {**case, "simulation": True, "mode": mode, "gateway_decision": decision,
            "result": result, "before": before, "after": store.profile()}


def pair(rates):
    return f"{rates['ambulance_kbps']}/{rates['festival_kbps']}"


def main():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    replay_parser = parser.add_subparsers(required=True).add_parser("replay")
    replay_parser.add_argument("case", nargs="?", choices=[c["case"] for c in cases])
    replay_parser.add_argument("--mode", choices=["ENFORCE", "LOG_ONLY"], default="ENFORCE")
    replay_parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    reports = [replay(case, args.mode) for case in cases if args.case in (None, case["case"])]
    if args.json:
        print(json.dumps(reports[0] if args.case else reports, indent=2))
        return

    print(f"OFFLINE SIMULATION | {args.mode} | No AWS calls. Each case starts independently.")
    print("Case           Gateway  Outcome   Before -> After (Kbit/s)   Reason")
    for row in reports:
        result = row["result"]
        print(f"{row['case']:14} {row['gateway_decision']:8} {result['status']:9} "
              f"{pair(row['before'])} -> {pair(row['after'])}    {result.get('reason', '-')}")


if __name__ == "__main__":
    main()
