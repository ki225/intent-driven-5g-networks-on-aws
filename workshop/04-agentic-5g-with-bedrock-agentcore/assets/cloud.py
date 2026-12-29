"""Ask the AgentCore specialists about one snapshot. See CLOUD.md. Needs boto3 for live calls."""

import json
import os
import re
import sys
import time

import lab

NAMESPACE = "City5G/Agentic"
CONTEXT = {"snapshot_id": str, "scenario": str, "round": int, "captured_at": int, "limited": bool}
SETTINGS = ("AWS_REGION", "CITY5G_TABLE", "CITY5G_RUNTIME_ARN")


def check_snapshot(snapshot):
    """Only the fields and values lab.py produces may reach the model."""
    lab.require(type(snapshot) is dict and snapshot.keys() == CONTEXT.keys() | lab.MEASURES.keys()
                and all(type(snapshot[key]) is kind for key, kind in CONTEXT.items())
                and re.fullmatch(r"[0-9a-f]{32}", snapshot["snapshot_id"])
                and snapshot["scenario"] in ("accident", "normal", "recovery")
                and snapshot["round"] >= 1 and snapshot["captured_at"] >= 0,
                "Unexpected snapshot")
    lab.check_sample({key: snapshot[key] for key in lab.MEASURES})
    return dict(snapshot)


def aws_clients(region):
    import boto3
    from botocore.config import Config

    # One attempt: a retry would run the three agents again. Answers over 120 s are stale anyway.
    once = Config(connect_timeout=10, read_timeout=110, retries={"total_max_attempts": 1})
    return {"dynamodb": boto3.client("dynamodb", region_name=region),
            "runtime": boto3.client("bedrock-agentcore", region_name=region, config=once),
            "cloudwatch": boto3.client("cloudwatch", region_name=region)}


def put_once(client, table, key, attribute, value):
    client.put_item(TableName=table,
                    Item={"SnapshotId": {"S": key},
                          attribute: {"S": json.dumps(value, allow_nan=False)}},
                    ConditionExpression="attribute_not_exists(SnapshotId)")


def decide(snapshot, clients=None):
    """Return {"service", "ran", "core"} proposals, or raise. Never changes the network."""
    snapshot = check_snapshot(snapshot)
    missing = [name for name in SETTINGS if not os.environ.get(name)]
    lab.require(not missing, f"Set {', '.join(missing)} (see CLOUD.md)")
    region, table, runtime_arn = (os.environ[name] for name in SETTINGS)
    clients = clients or aws_clients(region)
    snapshot_id = snapshot["snapshot_id"]
    put_once(clients["dynamodb"], table, snapshot_id, "Snapshot", snapshot)

    started = time.monotonic()
    status, proposals, error = "INCONCLUSIVE", {}, None
    try:
        response = clients["runtime"].invoke_agent_runtime(
            # AgentCore session IDs need at least 33 characters; the snapshot ID has 32.
            agentRuntimeArn=runtime_arn, runtimeSessionId="city5g-" + snapshot_id,
            contentType="application/json", accept="application/json",
            payload=json.dumps({"snapshot_id": snapshot_id}).encode())
        reply = json.loads(response["response"].read())
        status = "REJECTED"
        # The echoed snapshot is what the agents actually read through the Gateway.
        lab.require(type(reply) is dict
                    and reply.keys() == lab.CHOICES.keys() | {"snapshot_id", "snapshot"}
                    and reply["snapshot_id"] == snapshot_id and reply["snapshot"] == snapshot,
                    "Reply does not match the snapshot")
        proposals = lab.check_proposals({role: reply[role] for role in lab.CHOICES})
        status = "ACCEPTED"
    except Exception as exc:  # any service or parsing failure must still leave a record
        error = type(exc).__name__
    latency = (time.monotonic() - started) * 1000

    put_once(clients["dynamodb"], table, "decision#" + snapshot_id, "Decision",
             {"snapshot_id": snapshot_id, "status": status, "time": int(time.time()),
              **proposals})
    try:
        dimensions = [{"Name": "Status", "Value": status}]
        clients["cloudwatch"].put_metric_data(Namespace=NAMESPACE, MetricData=[
            {"MetricName": "Decisions", "Value": 1, "Unit": "Count", "Dimensions": dimensions},
            {"MetricName": "DecisionLatency", "Value": latency, "Unit": "Milliseconds",
             "Dimensions": dimensions}])
    except Exception as exc:  # telemetry must not discard a recorded decision
        print(f"Metrics not published: {type(exc).__name__}", file=sys.stderr)

    lab.require(status == "ACCEPTED",
                f"No decision issued ({status}: {error}). Snapshot {snapshot_id}")
    return proposals
