"""Run one isolated change through the signed Workshop 7 MCP client."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import re
import sys
import time
import uuid

from lab import BASELINE, READ, check, exercise, request, restore
from tool import NoOpenRequest, Store, decision

sys.path.append(str(Path(__file__).resolve().parents[2] / "07-agentcore-policy" / "assets" / "aws"))
from probe import assume, client


def operator(region, url, session, restore_only):
    def connect():
        invoke = client(region, url, session, "Operator", policy_session=str(uuid.uuid4()))

        def call(name, **args):
            time.sleep(0.3)
            return invoke(name, **args)
        return call

    call = connect()
    if restore_only:
        restore(call)
        return
    check("initial profile", call(READ), BASELINE)
    args = request(call)
    print("Give the reviewer this change ID:", args["change_id"], flush=True)
    action = input("After review, type APPROVED or REJECTED to check the recorded decision: ")
    if action not in ("APPROVED", "REJECTED"):
        raise SystemExit("Cancelled before apply")
    try:
        exercise(call, connect(), args, action == "APPROVED")
    finally:
        restore(call)


def review(store, key):
    change = store.get("change#" + key)
    if not change or change["used"] or change["deadline"] <= time.time():
        raise SystemExit("No open request. Start a new request.")
    print("Snapshot", change["snapshot_id"])
    print("Ambulance and festival (Kbit/s)", change["ambulance_kbps"], change["festival_kbps"])
    print("Expires", datetime.fromtimestamp(change["deadline"], timezone.utc))
    action = input(f"Type APPROVE {key} or REJECT {key}: ")
    if action not in (f"APPROVE {key}", f"REJECT {key}"):
        raise SystemExit("Cancelled without recording a decision")
    approved = action == f"APPROVE {key}"
    try:
        decision(store, key, approved, int(time.time()))
    except NoOpenRequest:
        raise SystemExit("No open request. Start a new request.") from None
    print("APPROVED" if approved else "REJECTED")


def main():
    import boto3

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("request", "review", "restore"))
    parser.add_argument("stack")
    args = parser.parse_args()
    match = re.fullmatch(r"arn:aws:cloudformation:([a-z0-9-]+):(\d{12}):stack/(w9[a-f0-9]{12})/[a-f0-9-]+",
                         args.stack)
    if not match:
        parser.error("Use the Workshop 9 stack ARN")
    region, account, name = match.groups()
    caller = boto3.Session(region_name=region)
    sts = caller.client("sts")
    check("account", sts.get_caller_identity()["Account"], account)
    stack = caller.client("cloudformation").describe_stacks(StackName=args.stack)["Stacks"][0]
    check("stack", stack["StackStatus"], "CREATE_COMPLETE")
    out = {row["OutputKey"]: row["OutputValue"] for row in stack["Outputs"]}
    if args.action == "review":
        key = input("Change ID: ").strip()
        if not re.fullmatch("[a-f0-9]{32}", key):
            parser.error("Expected the operator's change ID")
        reviewer = assume(sts, out["Approver"], region, "Lab9Review")
        review(Store(reviewer.client("dynamodb"), out["Table"]), key)
    else:
        if not re.fullmatch(rf"https://{name}-[a-z0-9]+\.gateway\.bedrock-agentcore\.{region}\.amazonaws\.com/mcp",
                            out["Url"]):
            raise ValueError("Unexpected Gateway endpoint")
        session = assume(sts, out["Operator"], region, "Lab9Operator")
        operator(region, out["Url"], session, args.action == "restore")


if __name__ == "__main__":
    main()
