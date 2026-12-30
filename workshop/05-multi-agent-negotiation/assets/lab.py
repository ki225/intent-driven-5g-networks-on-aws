"""Negotiate one short, synthetic pair of uplinks. Replay needs no AWS SDK."""

import argparse
import json
import os
from pathlib import Path
import sys
import time
import uuid

from contract import MINIMUM, OWNERS, RATES, REQUEST, agreement, eligible, fresh, met, require


def save(name, value):
    with Path(name + ".json").open("x", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def snapshot(case, observation):
    floors = (5000, 4000) if case == "impossible" else MINIMUM
    request = (5100, 1500) if case == "normal" else REQUEST
    return dict(snapshot_id=uuid.uuid4().hex, captured_at=int(time.time()) -
                (300 if case == "stale" else 0), minimum=list(floors), request=list(request),
                **observation)


def fixture(before=True, regression=False):
    rates = (3.9, 3.9) if before else (5.48, 1.65 if regression else 1.69)
    loss = (35, 35) if before else (0.3, 3 if regression else 0.4)
    return dict(ran_ready=True, shared_drops=13000 if before else 0,
                **{k: dict(mbps=r, loss_pct=l, jitter_ms=0.12)
                   for k, r, l in zip(OWNERS, rates, loss)})


def scripted(s, case):
    """One fixed teaching example. Live agents choose their own numbers."""
    first, second, third = [dict(zip(RATES, pair)) for pair in
                            ((5800, 1400), (5200, 2000), (5500, 1700))]
    rows = [
        dict(offer=first, ambulance="ACCEPT", festival=second),
        dict(offer=second, ambulance=third, festival="ACCEPT"),
        dict(offer=third, ambulance="ACCEPT", festival="ACCEPT")]
    if case == "disagree":
        rows[-1]["festival"] = "REJECT"
    return dict(snapshot=s, ran="READY", core="CONTENDED", rounds=rows)


def remote(s):
    import cloud  # Workshop 4 host functions, imported only on the AWS path
    region, table, arn = [os.environ[k] for k in cloud.SETTINGS]
    clients = cloud.aws_clients(region)
    key = s["snapshot_id"]
    cloud.put_once(clients["dynamodb"], table, key, "Snapshot", s)
    response = clients["runtime"].invoke_agent_runtime(
        agentRuntimeArn=arn, runtimeSessionId="bargain-" + key,
        contentType="application/json", accept="application/json",
        payload=json.dumps({"snapshot_id": key}).encode())
    return json.loads(response["response"].read())


def check_context(context):
    import subprocess
    current = subprocess.check_output(["kubectl", "config", "current-context"],
                                      text=True, timeout=15).strip()
    require(context == current, "Check your lab context")


def run(mode, case, context, report):
    network = None
    if mode != "replay":
        from measure import Pair
        for name in ("CITY5G_TABLE", "CITY5G_RUNTIME_ARN", "AWS_REGION"):
            require(os.environ.get(name), f"Set {name}")
    if mode == "live":
        check_context(context)
        if input(f"Type BASELINE {context} to send two 6 Mbit/s streams: ") != "BASELINE " + context:
            return "CANCELLED"
        network = Pair(context)
        baseline = network.pair(REQUEST, Path("before"))
    else:
        baseline = fixture()
        if case == "normal":
            baseline = dict(ran_ready=True, shared_drops=0,
                            ambulance=dict(mbps=5.09, loss_pct=0.1, jitter_ms=0.12),
                            festival=dict(mbps=1.49, loss_pct=0.2, jitter_ms=0.1))
    met(baseline, MINIMUM)  # validate both receiver summaries
    s = snapshot(case, baseline)
    save("snapshot", s)
    report["snapshot_id"] = s["snapshot_id"]
    print("Baseline", baseline)
    status = eligible(s)
    if status != "NEGOTIATE":
        return status
    result = scripted(s, case) if mode == "replay" else remote(s)
    save("negotiation", result)
    for row in result["rounds"]:
        print(row)
    status, terms = agreement(s, result)
    if status != "AGREED":
        return status
    terms["mode"] = mode
    save("agreement", terms)
    print(json.dumps(terms, indent=2))
    if mode == "smoke":
        return "AGREED"
    if network:
        rates = [terms["offer"][key] for key in RATES]
        approval = f"APPLY {context} {rates[0]} {rates[1]}"
        if input(f"Type {approval} to run once (ambulance, festival Kbit/s): ") != approval:
            return "CANCELLED"
        if not fresh(s):
            return "REMEASURE"
        after = network.pair(rates, Path("after"))
    else:
        after = fixture(False, case == "regression")
    save("verification", after)
    print("After", after)
    return "SATISFIED" if met(after, MINIMUM) else "UNSATISFIED"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("replay", "smoke", "live"))
    parser.add_argument("--case", default="accident", choices=(
        "accident", "normal", "impossible", "disagree", "stale", "regression"))
    parser.add_argument("--context")
    args = parser.parse_args()
    if args.mode != "replay" and args.case != "accident":
        parser.error("Use replay for additional cases")
    if args.mode == "live" and not args.context:
        parser.error("Live measurements require --context")
    os.umask(0o077)
    folder = Path.cwd() / ("case-" + uuid.uuid4().hex[:12])
    folder.mkdir()
    os.chdir(folder)
    print("Case", folder.resolve(), flush=True)
    report = dict(mode=args.mode, case=args.case, snapshot_id=None)
    try:
        status = run(args.mode, args.case, args.context, report)
    except (Exception, KeyboardInterrupt) as exc:
        status = "INCONCLUSIVE"
        print(type(exc).__name__, str(exc), file=sys.stderr)
    save("report", dict(**report, status=status))
    print("Status", status)
    return int(status not in {"SATISFIED", "AGREED", "NO_CONFLICT"})


if __name__ == "__main__":
    sys.exit(main())
