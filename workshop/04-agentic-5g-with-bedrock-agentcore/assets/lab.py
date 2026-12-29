"""Closed-loop controller for Workshop 4. Python 3.10+. Only --live touches a cluster or AWS."""

import argparse
import contextlib
import json
import math
import sys
import time
import uuid

SLO_MBPS = 5.0
BACKGROUND_FLOOR_MBPS = 1.0
MAX_ROUNDS = 3
MAX_AGE_S = 120
MEASURES = {"ambulance_mbps": float, "festival_mbps": float,
            "ran_ready": bool, "shared_drops": int}
CHOICES = {"service": {"PROTECT", "RELEASE", "HOLD"}, "ran": {"CLEAR", "HOLD"},
           "core": {"LIMIT_BACKGROUND", "RESTORE", "HOLD"}}
GOOD = {"SATISFIED", "NO_ACTION", "RESTORED"}

# Fictional replay samples: (unconstrained, background capped).
CONTENDED = {"ambulance_mbps": 3.9, "festival_mbps": 3.9, "ran_ready": True, "shared_drops": 1800}
CAPPED = {"ambulance_mbps": 5.8, "festival_mbps": 1.15, "ran_ready": True, "shared_drops": 0}
QUIET = {"ambulance_mbps": 1.19, "festival_mbps": 1.19, "ran_ready": True, "shared_drops": 0}
REPLAYS = {
    "accident": (CONTENDED, CAPPED),
    "normal": (QUIET, QUIET),
    "recovery": (CONTENDED, CAPPED),
    "unknown": ({**CONTENDED, "ambulance_mbps": None}, CAPPED),
    "regression": (CONTENDED, {**CAPPED, "ambulance_mbps": 2.1, "shared_drops": 900}),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_sample(sample):
    require(type(sample) is dict and sample.keys() == MEASURES.keys(),
            "Measurement fields are missing or unexpected")
    for key, kind in MEASURES.items():
        value = sample[key]
        require(type(value) is kind and (kind is bool or (math.isfinite(value) and value >= 0)),
                f"Invalid {key}: {value!r}")
    return dict(sample)


def check_proposals(proposals):
    require(type(proposals) is dict and proposals.keys() == CHOICES.keys()
            and all(type(proposals[k]) is str and proposals[k] in v for k, v in CHOICES.items()),
            f"Invalid role proposals: {proposals!r}")
    return dict(proposals)


def policy(state):
    """The only action the local rules allow. Model output cannot widen it."""
    if state["scenario"] == "recovery":
        return "RESTORE" if state["limited"] else "HOLD"
    if (state["scenario"] == "accident" and not state["limited"]
            and state["ambulance_mbps"] < SLO_MBPS
            and state["festival_mbps"] > BACKGROUND_FLOOR_MBPS
            and state["ran_ready"] and state["shared_drops"] > 0):
        return "LIMIT_BACKGROUND"
    return "HOLD"


def targets_met(sample):
    return (sample["ran_ready"] and sample["ambulance_mbps"] >= SLO_MBPS
            and sample["festival_mbps"] >= BACKGROUND_FLOOR_MBPS)


def agreed(action, proposals):
    if action == "LIMIT_BACKGROUND":
        return proposals == {"service": "PROTECT", "ran": "CLEAR", "core": "LIMIT_BACKGROUND"}
    # Restoring returns to the default state, so it does not wait for the RAN vote.
    return proposals["service"] == "RELEASE" and proposals["core"] == "RESTORE"


def replay_decide(state):
    """Prepared stand-in for the role agents."""
    if state["scenario"] == "recovery" and state["limited"]:
        return {"service": "RELEASE", "ran": "CLEAR", "core": "RESTORE"}
    if state["scenario"] == "accident" and state["ambulance_mbps"] < SLO_MBPS:
        return {"service": "PROTECT", "ran": "CLEAR" if state["ran_ready"] else "HOLD",
                "core": "LIMIT_BACKGROUND" if state["shared_drops"] else "HOLD"}
    return {"service": "HOLD", "ran": "HOLD", "core": "HOLD"}


class Replay:
    def __init__(self, name):
        self.samples, self.limited = REPLAYS[name], name == "recovery"

    def measure(self):
        return dict(self.samples[self.limited])

    def limit(self):
        self.limited = True

    def restore(self):
        self.limited = False


def incident(report, kind, detail):
    report["incidents"].append({"time": int(time.time()), "type": kind, "detail": str(detail)})


def observe(net, scenario, number, limited):
    sample = check_sample(net.measure())
    return {"snapshot_id": uuid.uuid4().hex, "scenario": scenario, "round": number,
            "captured_at": int(time.time()), "limited": limited, **sample}


def restore(net, report):
    net.restore()
    report["limited"] = False


def control(net, decide, report, scenario):
    for number in range(1, MAX_ROUNDS + 1):
        before = observe(net, scenario, number, report["limited"])
        entry = {"snapshot": before}
        report["rounds"].append(entry)
        proposals = check_proposals(decide(dict(before)))
        action = policy(before)
        entry.update(proposals=proposals, policy=action)
        if action == "HOLD":
            if scenario != "accident" or targets_met(before):
                return "NO_ACTION"
            incident(report, "NOT_ACTIONABLE", f"Round {number}: local policy does not allow a cap")
        elif not agreed(action, proposals):
            incident(report, "DISAGREEMENT", f"Round {number}: roles did not all support {action}")
        elif not 0 <= time.time() - before["captured_at"] <= MAX_AGE_S:
            incident(report, "STALE", f"Round {number}: measurement expired before execution")
        elif action == "RESTORE":
            restore(net, report)
            entry["after"] = observe(net, scenario, number, False)
            return "RESTORED"
        else:
            # Mark first: a failed limit() may have changed part of the lab.
            report["limited"] = True
            net.limit()
            after = entry["after"] = observe(net, scenario, number, True)
            if targets_met(after):
                return "SATISFIED"
            incident(report, "REGRESSION", "Could not verify both service targets after the cap")
            restore(net, report)
            entry["rollback"] = observe(net, scenario, number, False)
            return "ROLLED_BACK"
    return "ESCALATED"


def execute(network, decide, report, scenario, recover=False):
    """Run the loop inside the network context. Never exit with a cap left unreported."""
    try:
        with network as net:
            try:
                report["status"] = control(net, decide, report, scenario)
                if recover and report["limited"]:
                    report["recovery"] = control(net, decide, report, "recovery")
            finally:
                if report["limited"]:
                    restore(net, report)
    except (Exception, KeyboardInterrupt) as exc:  # every failure must still produce a report
        incident(report, "ERROR", f"{type(exc).__name__}: {exc}")
        report["status"] = "UNKNOWN"
    if report["limited"]:
        report["status"] = "CLEANUP_FAILED"
        incident(report, "CLEANUP_FAILED", "The background cap may still be active")
    report["finished_at"] = int(time.time())
    with open(f"report-{report['report_id']}.json", "x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
    print(json.dumps(report, indent=2))
    print(f"Status: {report['status']}. Report: report-{report['report_id']}.json")
    return report


def new_report(mode, scenario, limited=False):
    return {"report_id": uuid.uuid4().hex, "started_at": int(time.time()), "mode": mode,
            "scenario": scenario, "status": "UNKNOWN", "limited": limited,
            "rounds": [], "incidents": []}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="op", required=True)
    commands.add_parser("replay", help="simulated, offline").add_argument("name", choices=REPLAYS)
    for op, text in (("run", "live accident, then recovery"), ("restore", "remove the live cap")):
        command = commands.add_parser(op, help=text)
        command.add_argument("--live", action="store_true", required=True)
        command.add_argument("--context", required=True)
    args = parser.parse_args(argv)

    if args.op == "replay":
        scenario = args.name if args.name in ("normal", "recovery") else "accident"
        report = new_report("replay", args.name, limited=args.name == "recovery")
        report = execute(contextlib.nullcontext(Replay(args.name)), replay_decide, report, scenario)
        return 0 if report["status"] in GOOD else 1

    import live

    if args.op == "restore":
        with live.Network(args.context) as net:
            net.restore()
        print("Background cap removed.")
        return 0

    import cloud

    token = f"APPLY {args.context}"
    if input(f"This sends test traffic, calls AWS and may cap background traffic in "
             f"{args.context}.\nType '{token}' to continue: ") != token:
        print("Cancelled. Nothing was sent or changed.")
        return 1
    report = new_report("live", "accident")
    report["context"] = args.context
    report = execute(live.Network(args.context), cloud.decide, report, "accident", recover=True)
    return 0 if report["status"] in GOOD and report.get("recovery", "RESTORED") == "RESTORED" else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"Stopped: {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
