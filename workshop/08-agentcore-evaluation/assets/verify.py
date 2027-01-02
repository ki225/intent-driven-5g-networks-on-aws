"""Measure one candidate pair under a new operator approval in the two-UE lab."""
import argparse
import json
from pathlib import Path
import uuid

from compare import lab, pair, save
from contract import MINIMUM, REQUEST, check_offer, eligible, fresh, met, require
from measure import Pair


def verify(context, candidate):
    data = json.loads(candidate.read_text(encoding="utf-8"))
    require(data.get("mode") == "bedrock" and data.get("case") == "accident",
            "Choose a Bedrock accident result")
    require((data["arm"], data["status"]) in (("single", "VALID"), ("multi", "AGREED")),
            "No candidate pair")
    rates = check_offer(data["offer"], {"minimum": MINIMUM, "request": REQUEST}, [])
    lab.check_context(context)
    if input(f"Type BASELINE {context} to send two 6 Mbit/s streams: ") != f"BASELINE {context}":
        return "CANCELLED"
    folder = Path.cwd() / f"measurement-{uuid.uuid4().hex[:12]}"
    folder.mkdir(mode=0o700)
    print("Measurements", folder, flush=True)
    network = Pair(context)
    before = network.pair(REQUEST, folder / "before")
    met(before, MINIMUM)
    s = lab.snapshot("accident", before)
    save(folder / "snapshot.json", s)
    gate = eligible(s)
    if gate != "NEGOTIATE":
        return gate
    approval = f"APPLY {context} {rates[0]} {rates[1]}"
    if input(f"Type {approval} for a 30-second trial: ") != approval:
        return "CANCELLED"
    lab.check_context(context)
    if not fresh(s):
        return "REMEASURE"
    after = network.pair(rates, folder / "after")
    passed = met(after, MINIMUM)
    save(folder / "verification.json", dict(candidate=candidate.name, offer=pair(rates),
                                             receivers=after, satisfied=passed))
    return "SATISFIED" if passed else "UNSATISFIED"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--context", required=True)
    args = parser.parse_args()
    status = verify(args.context, args.candidate)
    print(status)
    raise SystemExit(int(status != "SATISFIED"))
