"""Synthetic change records shared by local replay and the Gateway Lambda target."""
import json
import os
import re
import time
import uuid

BASELINE = {"ambulance_kbps": 6000, "festival_kbps": 6000}
WINDOW = 300


def item(key, data):
    row = {"id": {"S": key}, "body": {"S": json.dumps(data, sort_keys=True)}}
    if "deadline" in data:
        row["deadline"] = {"N": str(data["deadline"])}
    return row


class Store:
    def __init__(self, client, table):
        self.client, self.table = client, table

    def get(self, key):
        reply = self.client.get_item(TableName=self.table, Key={"id": {"S": key}}, ConsistentRead=True)
        return json.loads(reply["Item"]["body"]["S"]) if "Item" in reply else None

    def put(self, key, data):
        self.client.put_item(TableName=self.table, Item=item(key, data))

    def restore(self):
        self.client.delete_item(TableName=self.table, Key={"id": {"S": "profile"}})

    def activate(self, change, now):
        """Compare both records and consume the request in the same write as the profile."""
        key = change["change_id"]
        pending = item("change#" + key, change)
        approved = item("approval#" + key, dict(change, approved=True))
        profile = item("profile", {k: change[k] for k in BASELINE})
        writes = [
            {"ConditionCheck": dict(TableName=self.table, Key={"id": approved["id"]},
                                    ConditionExpression="#b = :approved",
                                    ExpressionAttributeNames={"#b": "body"},
                                    ExpressionAttributeValues={":approved": approved["body"]})},
            {"Put": dict(TableName=self.table, Item=item("change#" + key, dict(change, used=True)),
                         ConditionExpression="#b = :pending AND #d > :now",
                         ExpressionAttributeNames={"#b": "body", "#d": "deadline"},
                         ExpressionAttributeValues={":pending": pending["body"], ":now": {"N": str(now)}})},
            {"Put": dict(TableName=self.table, Item=profile)},
        ]
        try:
            self.client.transact_write_items(TransactItems=writes)
        except self.client.exceptions.TransactionCanceledException as exc:
            if not any(r.get("Code") == "ConditionalCheckFailed"
                       for r in exc.response.get("CancellationReasons", [])):
                raise
            return False
        return True


class NoOpenRequest(ValueError):
    """The change is missing, expired or already used."""


def decision(store, change_id, approved, now):
    """Called by the human reviewer outside the Gateway."""
    change = store.get("change#" + change_id)
    if not change or change["used"] or change["deadline"] <= now or type(approved) is not bool:
        raise NoOpenRequest("No open request")
    store.put("approval#" + change_id, dict(change, approved=approved))


def valid_rates(data):
    a, f = (data.get(k) for k in BASELINE)
    return (type(a) is int and type(f) is int and 5000 <= a <= 6000 and 1000 <= f <= 6000
            and a + f <= 7200)


def execute(store, name, args, now):
    if name == "get_snapshot" and not args:
        key = uuid.uuid4().hex
        store.put("snapshot#" + key, {"deadline": now + WINDOW})
        return {"snapshot_id": key}
    if name == "restore_traffic_profile" and not args:
        store.restore()
        return {"status": "RESTORED"}
    if name == "get_traffic_profile" and not args:
        return store.get("profile") or dict(BASELINE)

    bad = {"status": "REJECTED", "reason": "INVALID_ARGUMENTS"}
    for field in ("change_id", "snapshot_id"):
        if field in args and (type(args[field]) is not str or not re.fullmatch("[a-f0-9]{32}", args[field])):
            return bad
    fields = set(BASELINE) | {"snapshot_id"}
    if name == "create_change_request" and set(args) == fields and valid_rates(args):
        s = store.get("snapshot#" + args["snapshot_id"])
        if not s or now >= s["deadline"]:
            return {"status": "REJECTED", "reason": "STALE_SNAPSHOT"}
        key = uuid.uuid4().hex
        store.put("change#" + key, dict(args, change_id=key, deadline=s["deadline"], used=False))
        return {"change_id": key}
    if "change_id" not in args:
        return bad
    key = args["change_id"]
    change = store.get("change#" + key)
    if name == "get_approval_status" and set(args) == {"change_id"}:
        return {"approved": bool(change and not change["used"] and now < change["deadline"]
                                 and store.get("approval#" + key) == dict(change, approved=True))}
    if name != "apply_traffic_profile" or set(args) != fields | {"change_id"} or not valid_rates(args):
        return bad
    if not change or any(change[k] != value for k, value in args.items()):
        return {"status": "REJECTED", "reason": "CHANGE_MISMATCH"}
    if change["used"] or now >= change["deadline"] or not store.activate(change, now):
        return {"status": "REJECTED", "reason": "NOT_CURRENT"}
    return {"status": "APPLIED"}


def handler(event, context):
    import boto3
    name = context.client_context.custom["bedrockAgentCoreToolName"]
    if not name.startswith("traffic___"):
        raise ValueError("Unknown target")
    store = Store(boto3.client("dynamodb"), os.environ["TABLE_NAME"])
    return execute(store, name.removeprefix("traffic___"), event, int(time.time()))
