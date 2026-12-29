"""Read-only AgentCore Gateway target: get_snapshot(snapshot_id)."""

import json
import os
import re


def handler(event, context, client=None):
    # 32 hex characters cannot address the "decision#..." records in the same table.
    snapshot_id = event["snapshot_id"]
    if not (type(snapshot_id) is str and re.fullmatch(r"[0-9a-f]{32}", snapshot_id)):
        raise ValueError("Invalid snapshot_id")
    if client is None:
        import boto3
        client = boto3.client("dynamodb")
    item = client.get_item(TableName=os.environ["TABLE_NAME"],
                           Key={"SnapshotId": {"S": snapshot_id}},
                           ConsistentRead=True).get("Item")
    if not item:
        raise ValueError("Snapshot not found")
    return json.loads(item["Snapshot"]["S"])
