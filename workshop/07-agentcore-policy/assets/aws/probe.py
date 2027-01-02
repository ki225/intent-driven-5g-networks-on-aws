"""Exercise one isolated Workshop 7 stack. Assumes the two roles for all tool calls."""
import argparse
from datetime import datetime, timezone
import json
import re
import time
import uuid


READ = {"traffic___get_snapshot", "traffic___get_traffic_profile"}
MCP_VERSION = "2025-11-25"
WRITE = {"traffic___apply_traffic_profile", "traffic___restore_traffic_profile"}
BASELINE = dict(ambulance_kbps=6000, festival_kbps=6000)
RATES = dict(ambulance_kbps=5500, festival_kbps=1700)


def check(actual, expected):
    if actual != expected:
        raise RuntimeError(f"Expected {expected!r}, got {actual!r}")


def unpack(reply):
    """Distinguish a documented MCP authorization denial from unrelated errors."""
    result = reply.get("result", {})
    if "error" in reply or result.get("isError"):
        # The same "Tool Execution Denied" prefix also covers engine failures.
        message = (reply["error"].get("message", "") if "error" in reply else
                   " ".join(item.get("text", "") for item in result.get("content", [])))
        if "Tool Execution Denied: Tool call not allowed due to policy enforcement" in message:
            return {"status": "DENIED"}
        raise RuntimeError(f"Gateway error: {message}")
    if "tools" in result:
        return {tool["name"] for tool in result["tools"]}
    if "structuredContent" in result:
        return result["structuredContent"]
    return json.loads(result["content"][0]["text"])


def client(region, url, session, role="Caller"):
    from botocore.auth import SigV4Auth
    from botocore.awsrequest import AWSRequest
    from botocore.httpsession import URLLib3Session

    transport = URLLib3Session(timeout=30)
    signer = SigV4Auth(session.get_credentials().get_frozen_credentials(), "bedrock-agentcore", region)

    def invoke(name, **arguments):
        if name == "list":
            method, params = "tools/list", {}
        else:
            method = "tools/call"
            params = {"name": "traffic___" + name, "arguments": arguments}
        body = dict(jsonrpc="2.0", id=uuid.uuid4().hex, method=method, params=params)
        request = AWSRequest(
            method="POST", url=url, data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                     "MCP-Protocol-Version": MCP_VERSION})
        signer.add_auth(request)
        response = transport.send(request.prepare())
        request_id = (response.headers.get("x-amzn-requestid")
                      or response.headers.get("x-amz-request-id") or "unavailable")
        if response.status_code != 200:
            raise RuntimeError(f"HTTP {response.status_code}, request_id {request_id}")
        payload = response.content.decode("utf-8")
        if response.headers.get("content-type", "").startswith("text/event-stream"):
            payload = next(line[5:].strip() for line in payload.splitlines() if line.startswith("data:"))
        try:
            result = unpack(json.loads(payload))
        except (RuntimeError, ValueError, KeyError, IndexError) as exc:
            raise RuntimeError(f"Gateway request_id {request_id}: {exc}") from exc
        print(datetime.now(timezone.utc).isoformat(timespec="milliseconds"), role, name, arguments,
              "=>", result, "request_id", request_id)
        return result

    return invoke


def restore_profile(operator):
    """Clear the override and verify the stored state through a separate read."""
    baseline = dict(status="OK", **BASELINE)
    check(operator("restore_traffic_profile"), baseline)
    check(operator("get_traffic_profile"), baseline)


def exercise(reader, operator, mode):
    """The only mode comparison is a reader restore on this disposable profile."""
    apply = "apply_traffic_profile"
    restore = "restore_traffic_profile"
    read = "get_traffic_profile"
    baseline = dict(status="OK", **BASELINE)
    if mode != "LOG_ONLY":
        check(mode, "ENFORCE")
        check(reader("list"), READ)
        check(operator("list"), READ | WRITE)
        snapshot = reader("get_snapshot", snapshot_id="fresh")
        check((snapshot["status"], snapshot["snapshot_id"]), ("OK", "fresh"))
    try:
        if mode == "LOG_ONLY":
            check(operator(apply, snapshot_id="fresh", **RATES), dict(status="OK", **RATES))
            check(reader(restore), baseline)
            check(operator(read), baseline)
            return

        check(operator(restore), baseline)
        check(reader(apply, snapshot_id="fresh", **RATES), {"status": "DENIED"})
        check(reader(read), baseline)
        check(operator(apply, snapshot_id="fresh", **RATES), dict(status="OK", **RATES))
        for ambulance, festival in [(4999, 1700), (5500, 999), (6001, 1000), (5000, 2201)]:
            check(operator(apply, snapshot_id="fresh", ambulance_kbps=ambulance,
                           festival_kbps=festival), {"status": "DENIED"})
        check(operator(apply, snapshot_id="fresh", ambulance_kbps=5500, festival_kbps=1701),
              {"status": "REJECTED", "reason": "OVER_BUDGET"})
        check(operator(apply, snapshot_id="stale", ambulance_kbps=5000, festival_kbps=1000),
              {"status": "REJECTED", "reason": "STALE_SNAPSHOT"})
        check(reader(restore), {"status": "DENIED"})
        check(reader(read), dict(status="OK", **RATES))
    finally:
        restore_profile(operator)
    check(reader(read), baseline)


def assume(sts, arn, region):
    import boto3

    credentials = sts.assume_role(RoleArn=arn, RoleSessionName="Lab7Probe")["Credentials"]
    return boto3.Session(
        aws_access_key_id=credentials["AccessKeyId"],
        aws_secret_access_key=credentials["SecretAccessKey"],
        aws_session_token=credentials["SessionToken"], region_name=region)


def check_stack(status, mode, restore_only, url, admin):
    if status in ("CREATE_COMPLETE", "UPDATE_COMPLETE"):
        return
    if status != "UPDATE_ROLLBACK_COMPLETE" or not restore_only or mode != "ENFORCE":
        raise RuntimeError(status)
    # Stack outputs can lag the live Gateway after a failed mode switch.
    gateway_id = url.split("/")[2].split(".")[0]
    gateway = admin.client("bedrock-agentcore-control").get_gateway(gatewayIdentifier=gateway_id)
    check(gateway["status"], "READY")
    check(gateway["policyEngineConfiguration"]["mode"], "ENFORCE")


def main():
    import boto3
    from botocore.exceptions import ClientError

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stack_id")
    parser.add_argument("mode", choices=["ENFORCE", "LOG_ONLY"])
    parser.add_argument("--restore-only", action="store_true",
                        help="Restore and verify the baseline without running the write trials")
    args = parser.parse_args()
    match = re.fullmatch(r"arn:aws:cloudformation:([a-z0-9-]+):(\d{12}):stack/(w7[a-f0-9]{12})/[a-f0-9-]+",
                         args.stack_id)
    if not match:
        parser.error("Use the Workshop 7 stack ARN from AWS.md")
    region, account, stack_name = match.groups()
    admin = boto3.Session(region_name=region)
    sts = admin.client("sts")
    check(sts.get_caller_identity()["Account"], account)
    stack = admin.client("cloudformation").describe_stacks(StackName=args.stack_id)["Stacks"][0]
    outputs = {x["OutputKey"]: x["OutputValue"] for x in stack["Outputs"]}
    if "Mode" not in outputs:
        raise RuntimeError(stack["StackStatus"])
    check(outputs["Mode"], args.mode)
    if not re.fullmatch(rf"https://{stack_name}-[a-z0-9]+\.gateway\.bedrock-agentcore\."
                        rf"{region}\.amazonaws\.com/mcp", outputs["Url"]):
        raise RuntimeError("Unexpected Gateway URL")
    check_stack(stack["StackStatus"], args.mode, args.restore_only, outputs["Url"], admin)
    if args.restore_only:
        session = assume(sts, outputs["Operator"], region)
        restore_profile(client(region, outputs["Url"], session, "Operator"))
        print("Baseline restored and verified")
        return

    callers = {}
    for role in ["Reader", "Operator"]:
        session = assume(sts, outputs[role], region)
        try:
            session.client("lambda").invoke(FunctionName=outputs["ToolArn"], InvocationType="DryRun")
        except ClientError as exc:
            check(exc.response["Error"]["Code"], "AccessDeniedException")
            print(role, "direct Lambda DryRun => AccessDeniedException")
        else:
            raise RuntimeError(f"{role} can invoke Lambda directly")
        callers[role] = client(region, outputs["Url"], session, role)

    # Seed trusted evidence with the deployer only. Tool arguments contain no timestamps.
    db = admin.client("dynamodb")
    now = int(time.time())
    for key, stamp in [("fresh", now), ("stale", now - 300)]:
        db.put_item(TableName=outputs["Table"],
                    Item={"id": {"S": "snapshot#" + key}, "captured_at": {"N": str(stamp)}})
    exercise(callers["Reader"], callers["Operator"], args.mode)
    print(args.mode, "checks passed")


if __name__ == "__main__":
    main()
